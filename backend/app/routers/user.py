import hmac
import logging

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from .. import db
from ..config import settings
from ..deps import device_id_dep

log = logging.getLogger("billing")
router = APIRouter()


@router.get("/user/status")
def status(device_id: str = Depends(device_id_dep)):
    u = db.get_user(device_id)
    return {"is_pro": bool(u["is_pro"]), "credits": u["credits"]}


def _check_secret(provided: str, expected: str) -> None:
    if not expected:
        raise HTTPException(503, "Not configured")
    if not hmac.compare_digest(provided.encode(), expected.encode()):
        raise HTTPException(401, "Unauthorized")


class GrantBody(BaseModel):
    device_id: str
    is_pro: bool | None = None
    credits_add: int = 0


@router.post("/admin/grant")
def grant(body: GrantBody, x_admin_key: str = Header(default="")):
    """Manual testing / support tool. Disabled unless ADMIN_KEY is set."""
    _check_secret(x_admin_key, settings.admin_key)
    if body.is_pro is not None:
        db.set_pro(body.device_id, body.is_pro)
    if body.credits_add:
        db.add_credits(body.device_id, body.credits_add)
    u = db.get_user(body.device_id)
    return {"is_pro": bool(u["is_pro"]), "credits": u["credits"]}


@router.post("/billing/revenuecat")
async def revenuecat_webhook(payload: dict, authorization: str = Header(default="")):
    """RevenueCat webhook. Set the app user id in RevenueCat to the app's device id.
    Configure the same value as REVENUECAT_WEBHOOK_SECRET in the RevenueCat dashboard's Authorization header."""
    _check_secret(authorization, settings.revenuecat_webhook_secret)
    ev = payload.get("event", {})
    user, kind, product = ev.get("app_user_id"), ev.get("type"), ev.get("product_id", "")
    if not user:
        return {"ok": True}

    if kind in ("INITIAL_PURCHASE", "RENEWAL", "UNCANCELLATION", "PRODUCT_CHANGE"):
        if product in settings.credit_packs:
            db.add_credits(user, settings.credit_packs[product])
        else:
            db.set_pro(user, True)
    elif kind == "NON_RENEWING_PURCHASE" and product in settings.credit_packs:
        db.add_credits(user, settings.credit_packs[product])
    elif kind == "EXPIRATION":
        db.set_pro(user, False)  # CANCELLATION alone keeps Pro until the period ends
    log.info("revenuecat %s %s %s", kind, user, product)
    return {"ok": True}
