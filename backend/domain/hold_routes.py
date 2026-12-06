"""Expose the custody desk's explicit hold issuance and release actions."""
from fastapi import APIRouter, Depends, Query

from core.access import allow
from core.db import transaction
from domain.accessions import series
from domain.holds import HoldInput, HoldRelease, impose, lift

router = APIRouter(tags=["Retention holds"])


@router.get("/series/{code}/holds")
def list_holds(code: str, limit: int = Query(30, ge=1, le=100), _actor=Depends(allow())):
    with transaction() as conn:
        series(conn, code)
        return {"holds": conn.execute(
            "SELECT * FROM retention_holds WHERE series_code=%s ORDER BY imposed_at DESC,hold_no LIMIT %s",
            (code, limit),
        ).fetchall()}


@router.post("/series/{code}/holds", status_code=201)
def impose_hold(code: str, body: HoldInput, actor=Depends(allow("admin"))):
    with transaction() as conn:
        return impose(conn, code, body, actor["username"])


@router.post("/series/{code}/holds/{hold_no}/release")
def lift_hold(code: str, hold_no: str, body: HoldRelease, actor=Depends(allow("admin"))):
    with transaction() as conn:
        return lift(conn, code, hold_no, body, actor["username"])
