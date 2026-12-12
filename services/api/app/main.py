"""Disaster OS API - FastAPI modular monolith."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
import uuid
from collections import defaultdict, deque
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import Response

from app.api.routes import alerts, auth, incidents, map, operations, people, sync, system, ws
from app.core.config import get_settings
from app.core.logging import configure_logging, log_event, request_id_var
from app.db import base as db_base
from app.services import simulation_service
from app.services.realtime import hub
from app.services.routing_service import get_graph

log = logging.getLogger("disasteros.api")
API = "/api/v1"


def run_migrations() -> None:
    from pathlib import Path

    from alembic import command
    from alembic.config import Config

    ini = Path(__file__).resolve().parents[1] / "alembic.ini"
    cfg = Config(str(ini))
    cfg.set_main_option("script_location", str(ini.parent / "alembic"))
    cfg.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))
    command.upgrade(cfg, "head")


def startup_tasks() -> None:
    s = get_settings()
    if s.run_migrations_on_start:
        run_migrations()
    get_graph()  # warm the routing graph
    if s.seed_on_start:
        from app.services.seed import ensure_seeded
        from app.services.uow import commit

        db = db_base.SessionLocal()
        try:
            if ensure_seeded(db):
                log_event(log, "empty database seeded with the DEMO scenario")
            commit(db)
        finally:
            db.close()


async def simulation_loop() -> None:
    """When the simulator is running, advance the storyline / radio rounds automatically."""
    interval = get_settings().simulation_autorun_interval_s

    def step() -> None:
        from app.services.uow import commit, rollback

        db = db_base.SessionLocal()
        try:
            st = simulation_service.get_state(db)
            if st.running:
                simulation_service.mesh_tick(db, st)
                commit(db)
        except Exception:
            rollback(db)
            log.exception("simulation autorun step failed")
        finally:
            db.close()

    while True:
        await asyncio.sleep(interval)
        await run_in_threadpool(step)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    s = get_settings()
    configure_logging(s.log_level)
    s.validate_for_runtime()
    hub.attach_loop(asyncio.get_running_loop())
    await run_in_threadpool(startup_tasks)
    task = asyncio.create_task(simulation_loop()) if s.demo_mode else None
    log_event(log, "api started", env=s.app_env, demo=s.demo_mode, db=s.database_url.split(":")[0])
    yield
    if task:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(
        title="Disaster OS API",
        version="0.1.0",
        description="Resilient, offline-first disaster response coordination. Internet down. Response stays connected.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-Client", "X-Gateway", "X-Device-ID"],
        expose_headers=["X-Request-ID"],
    )

    windows: dict[tuple[str, str], deque[float]] = defaultdict(deque)
    degraded_counter = {"n": 0}

    @app.middleware("http")
    async def pipeline(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        token = request_id_var.set(rid)
        start = time.perf_counter()
        path = request.url.path
        try:
            # 1) Rate limiting for public/auth endpoints (per client IP, sliding 60 s window).
            if path.startswith(f"{API}/auth/"):
                ip = request.client.host if request.client else "unknown"
                win = windows[(ip, "auth")]
                now = time.monotonic()
                while win and now - win[0] > 60:
                    win.popleft()
                if len(win) >= s.auth_rate_limit_per_min:
                    return _json(429, "RATE_LIMITED", "too many attempts, try again in a minute", rid)
                win.append(now)
            # 2) Failure simulator: really cut mobile clients off (the command centre keeps its backhaul).
            if s.demo_mode and path.startswith(API) and request.headers.get("x-client") == "mobile":
                state, gateway = await run_in_threadpool(simulation_service.cached_network, db_base.SessionLocal)
                if state == "OFFLINE" and not (gateway and request.headers.get("x-gateway") == "1"):
                    return _json(503, "SIMULATED_OUTAGE", "field network is OFFLINE (failure simulator)", rid)
                if state == "DEGRADED":
                    await asyncio.sleep(1.2)
                    degraded_counter["n"] += 1
                    if degraded_counter["n"] % 3 == 0:
                        return _json(
                            503, "SIMULATED_DEGRADED", "request dropped by degraded network (failure simulator)", rid
                        )
            response = await call_next(request)
        except Exception:
            log.exception("unhandled error")
            response = _json(500, "SERVER_ERROR", "unexpected server error", rid)
        finally:
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = rid
        ms = round((time.perf_counter() - start) * 1000, 1)
        if not path.startswith(("/health", "/ready")):
            log.info(
                "request",
                extra={
                    "fields": {
                        "method": request.method,
                        "path": path,
                        "status": response.status_code,
                        "ms": ms,
                        "request_id": rid,
                    }
                },
            )
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [{"loc": list(e.get("loc", [])), "msg": e.get("msg"), "type": e.get("type")} for e in exc.errors()][
            :20
        ]
        return JSONResponse(
            status_code=422,
            content={"detail": {"code": "VALIDATION_ERROR", "message": "invalid request", "errors": errors}},
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        detail: Any = (
            exc.detail
            if isinstance(exc.detail, dict)
            else {"code": f"HTTP_{exc.status_code}", "message": str(exc.detail)}
        )
        return JSONResponse(
            status_code=exc.status_code, content={"detail": detail}, headers=getattr(exc, "headers", None)
        )

    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready", tags=["system"])
    def ready() -> JSONResponse:
        checks: dict[str, str] = {}
        try:
            with db_base.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            checks["database"] = "ok"
        except Exception as exc:
            checks["database"] = f"error: {type(exc).__name__}"
        try:
            checks["roadGraph"] = f"ok ({get_graph().node_count} nodes)"
        except Exception as exc:
            checks["roadGraph"] = f"error: {type(exc).__name__}"
        ok = all(v.startswith("ok") for v in checks.values())
        return JSONResponse(
            status_code=200 if ok else 503, content={"status": "ready" if ok else "not_ready", "checks": checks}
        )

    for r in (
        auth.router,
        incidents.router,
        alerts.router,
        operations.router,
        map.router,
        people.router,
        sync.router,
        system.router,
        ws.router,
    ):
        app.include_router(r, prefix=API)
    return app


def _json(status: int, code: str, message: str, rid: str) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"detail": {"code": code, "message": message, "requestId": rid}},
        headers={"X-Request-ID": rid},
    )


app = create_app()
