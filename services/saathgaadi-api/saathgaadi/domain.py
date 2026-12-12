"""Core domain: districts, loads, vehicles, trips, and the cost model shared by every solver."""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

# ---- cost model (same numbers as the mobile app's engine.js) ----
ROAD = 1.3            # straight-line km -> road km
FIXED = 400.0         # Rs per trip: loading, driver time
PER_KM = 28.0         # Rs per vehicle km
BACKHAUL_RATE = 0.6   # a return-load shipper never pays more than 60% of a solo trip
PREMIUM = 0.10        # transporters are paid 10% more per km than a solo hire
FEE = 0.05            # platform fee on shipper payments
SPEED_KMH = 30.0      # average rural road speed
SERVICE_MIN = 10      # minutes to load at each pickup


@dataclass
class Load:
    id: str
    shipper: str
    goods: str
    kg: int
    frm: str
    to: str
    window: str
    perishable: bool = False
    type: str = "out"  # "out": village -> mandi, "back": mandi -> village

    @property
    def village(self) -> str:
        return self.frm if self.type == "out" else self.to

    @classmethod
    def from_dict(cls, d: dict) -> "Load":
        return cls(id=d["id"], shipper=d["shipper"], goods=d["goods"], kg=int(d["kg"]), frm=d["from"], to=d["to"],
                   window=d["window"], perishable=bool(d.get("perishable", False)), type=d.get("type", "out"))

    def to_dict(self) -> dict:
        return {"id": self.id, "shipper": self.shipper, "goods": self.goods, "kg": self.kg, "from": self.frm,
                "to": self.to, "window": self.window, "perishable": self.perishable, "type": self.type}


@dataclass
class Vehicle:
    id: str
    owner: str
    type: str
    reg: str
    cap: int
    base: str

    @classmethod
    def from_dict(cls, d: dict) -> "Vehicle":
        return cls(**{k: d[k] for k in ("id", "owner", "type", "reg", "cap", "base")})

    def to_dict(self) -> dict:
        return dict(self.__dict__)


@dataclass
class Trip:
    window: str
    reqs: list[Load]
    back: list[Load] = field(default_factory=list)
    vehicle: Vehicle | None = None
    stops: list[str] = field(default_factory=list)   # pickup villages, in order
    drops: list[str] = field(default_factory=list)   # return-load villages, in order
    id: str = ""
    status: str = "offered"
    queue: list[Vehicle] = field(default_factory=list)
    # filled by pricing
    out_km: float = 0.0
    ret_km: float = 0.0
    fare: float = 0.0
    earn_out: float = 0.0
    earn_back: float = 0.0
    shares: list[dict] = field(default_factory=list)
    back_shares: list[dict] = field(default_factory=list)
    subsidy: float = 0.0

    @property
    def out_load(self) -> int:
        return sum(r.kg for r in self.reqs)

    @property
    def back_load(self) -> int:
        return sum(b.kg for b in self.back)

    @property
    def fill(self) -> float:
        return (self.out_load + self.back_load) / (2 * self.vehicle.cap) if self.vehicle else 0.0

    @property
    def empty_km(self) -> float:
        return 0.0 if self.back else self.ret_km


class District:
    """A mandi, the villages around it, today's loads and the vehicles that can carry them."""

    def __init__(self, name: str, mandi: str, villages: dict[str, tuple[float, float]], windows: dict[str, tuple[int, int]],
                 requests: list[Load], backhauls: list[Load], vehicles: list[Vehicle]):
        self.name, self.mandi, self.villages, self.windows = name, mandi, villages, windows
        self.requests, self.backhauls, self.vehicles = requests, backhauls, vehicles
        self.key, self.home, self.samples = "", "", []
        self._d: dict[tuple[str, str], float] = {}

    @classmethod
    def from_json(cls, path: str | Path) -> "District":
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        out = cls(d["name"], d["mandi"], {k: tuple(v) for k, v in d["villages"].items()},
                  {k: tuple(v) for k, v in d["windows"].items()},
                  [Load.from_dict(x) for x in d["requests"]], [Load.from_dict(x) for x in d["backhauls"]],
                  [Vehicle.from_dict(x) for x in d["vehicles"]])
        out.key = Path(path).stem.replace("_demo", "")
        out.home, out.samples = d.get("home", ""), d.get("samples", [])
        return out

    @classmethod
    def demo(cls, key: str = "khanna") -> "District":
        """Built-in demo districts, both in Punjab: "khanna" and "jalandhar"."""
        return cls.from_json(Path(__file__).parent / "data" / f"{key}_demo.json")

    @staticmethod
    def available() -> list[str]:
        return sorted(p.stem.replace("_demo", "") for p in (Path(__file__).parent / "data").glob("*_demo.json"))

    def copy(self) -> "District":
        return District(self.name, self.mandi, dict(self.villages), dict(self.windows),
                        [Load(**r.__dict__) for r in self.requests], [Load(**b.__dict__) for b in self.backhauls],
                        [Vehicle(**v.__dict__) for v in self.vehicles])

    # ---- geometry ----
    def dist(self, a: str, b: str) -> float:
        key = (a, b) if a <= b else (b, a)
        if key not in self._d:
            p, q = self.villages[a], self.villages[b]
            self._d[key] = math.hypot(p[0] - q[0], p[1] - q[1]) * ROAD
        return self._d[key]

    def to_mandi(self, v: str) -> float:
        return self.dist(v, self.mandi)

    def angle(self, v: str) -> float:
        x, y = self.villages[v]
        m = self.villages[self.mandi]
        return math.degrees(math.atan2(y - m[1], x - m[0]))

    def route_km(self, stops: list[str]) -> float:
        return sum(self.dist(stops[i - 1], stops[i]) for i in range(1, len(stops)))


def solo_price(km_to_mandi: float) -> float:
    """What a shipper pays today: a whole vehicle, including the empty drive back."""
    return FIXED + PER_KM * 2 * km_to_mandi
