"""Maintain series-wide and box-specific retention orders and their release history."""
from typing import Annotated

from pydantic import BaseModel, StringConstraints

from core.errors import DomainError
from domain.accessions import Reference, box, series


Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=280)]


class HoldInput(BaseModel):
    hold_no: Reference
    accession: Reference | None = None
    reason: Reason


class HoldRelease(BaseModel):
    note: Reason


def impose(conn, series_code, body, actor):
    series(conn, series_code, lock=True)
    if body.accession:
        inventory = box(conn, body.accession)
        if inventory["series_code"] != series_code:
            raise DomainError(409, "A box-specific hold must belong to the same series")
        if conn.execute(
            "SELECT 1 FROM disposition_manifest_lines WHERE accession=%s", (body.accession,),
        ).fetchone():
            raise DomainError(409, "Box has already been handed off on a signed manifest")
    return conn.execute(
        "INSERT INTO retention_holds (hold_no,series_code,accession,reason,imposed_by) "
        "VALUES (%s,%s,%s,%s,%s) RETURNING *",
        (body.hold_no, series_code, body.accession, body.reason, actor),
    ).fetchone()


def lift(conn, series_code, hold_no, body, actor):
    series(conn, series_code, lock=True)
    row = conn.execute(
        "UPDATE retention_holds SET lifted_at=now(), lifted_by=%s, release_note=%s "
        "WHERE hold_no=%s AND series_code=%s AND lifted_at IS NULL RETURNING *",
        (actor, body.note, hold_no, series_code),
    ).fetchone()
    if row is None:
        raise DomainError(409, "No active hold with that reference in this series")
    return row


def blocking_holds(conn, series_code, accession):
    return conn.execute(
        "SELECT hold_no, accession FROM retention_holds WHERE series_code=%s "
        "AND (accession IS NULL OR accession=%s) AND lifted_at IS NULL ORDER BY hold_no",
        (series_code, accession),
    ).fetchall()
