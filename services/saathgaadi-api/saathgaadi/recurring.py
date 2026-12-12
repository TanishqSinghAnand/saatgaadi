"""Recurring orders: a farmer's repeat shipment (goods, kg, village, window, days of the week).

The planner only plans tomorrow's two pickup windows, so only tomorrow's occurrence becomes a real booking
that is pooled. The other dates in the next 7 days are shown as scheduled. Each occurrence has a fixed booking
id (order id + date), so saving, editing, pausing or resuming an order can never create a duplicate booking.
"""
from __future__ import annotations

from datetime import date, timedelta

HORIZON_DAYS = 7
STATUSES = ("active", "paused", "cancelled")


def booking_id(order_id: str, day: date) -> str:
    return f"{order_id}-{day.isoformat()}"


def next_dates(days: list[int], today: date, horizon: int = HORIZON_DAYS) -> list[date]:
    """Dates from tomorrow up to `horizon` days ahead whose weekday (0 = Monday) is in `days`."""
    wanted = set(days)
    return [d for d in (today + timedelta(days=i) for i in range(1, horizon + 1)) if d.weekday() in wanted]


def wanted_booking(order: dict, today: date) -> str | None:
    """The one booking id this order should have in the planner right now: tomorrow's, if the order is
    active and runs tomorrow. None means the order should have no booking in the planner."""
    tomorrow = today + timedelta(days=1)
    if order.get("status") == "active" and tomorrow.weekday() in set(order.get("days", [])):
        return booking_id(order["id"], tomorrow)
    return None


def upcoming(order: dict, today: date, booked: set[str]) -> list[dict]:
    """The next 7 days for the farmer's screen. `booked` = booking ids that exist in the planner."""
    out = []
    for d in next_dates(order.get("days", []), today):
        bid = booking_id(order["id"], d)
        if order.get("status") != "active":
            state = order.get("status")
        elif bid in booked:
            state = "booked"      # tomorrow: a real booking, pooled now
        else:
            state = "scheduled"   # later: pooled the day before
        out.append({"date": d.isoformat(), "weekday": d.weekday(), "booking_id": bid if bid in booked else None, "state": state})
    return out

