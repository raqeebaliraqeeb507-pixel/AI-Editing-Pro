from dataclasses import dataclass

from fastapi import HTTPException

from . import db
from .config import settings

# Credit cost per Pro action. Pro subscribers don't spend credits but are capped per day.
COSTS = {"text_to_video": 10, "scene_replace": 8, "scene_extend": 6}


@dataclass
class Charge:
    device_id: str
    amount: int


def authorize(device_id: str, action: str) -> Charge:
    """Server-side Pro gate. Call BEFORE doing any paid work; call refund() if the work fails."""
    cost = COSTS[action]
    user = db.get_user(device_id)

    if user["is_pro"]:
        if db.usage_today(device_id) >= settings.pro_daily_generations:
            raise HTTPException(429, "Daily AI generation limit reached. Try again tomorrow.")
        db.bump_usage(device_id)
        return Charge(device_id, 0)

    if not db.try_deduct(device_id, cost):
        # The app reads detail.message and opens the paywall on any 402
        raise HTTPException(
            402,
            detail={
                "message": f"This feature needs Pro or {cost} credits.",
                "required": cost,
                "credits": user["credits"],
            },
        )
    return Charge(device_id, cost)


def refund(charge: Charge) -> None:
    if charge.amount:
        db.add_credits(charge.device_id, charge.amount)
