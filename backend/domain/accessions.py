"""Store record-series ownership and sealed physical box inventory."""
from datetime import date
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from core.errors import DomainError


Reference = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Z0-9-]{3,32}$")]
CatalogText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=800)]


class SeriesInput(BaseModel):
    code: Reference
    title: str = Field(min_length=3, max_length=120)
    custodian: str = Field(min_length=2, max_length=80)


class BoxInput(BaseModel):
    accession: Reference
    series_code: Reference
    closed_on: date
    description: CatalogText
    seal: Reference
    shelf: str = Field(min_length=2, max_length=40)


def series(conn, code, *, lock=False):
    sql = "SELECT * FROM record_series WHERE code=%s"
    row = conn.execute(sql + (" FOR UPDATE" if lock else ""), (code,)).fetchone()
    if row is None:
        raise DomainError(404, "Record series not found")
    return row


def box(conn, accession):
    row = conn.execute("SELECT * FROM archive_boxes WHERE accession=%s", (accession,)).fetchone()
    if row is None:
        raise DomainError(404, "Archive box not found")
    return row


def lock_series_for_box(conn, accession):
    inventory = box(conn, accession)
    series(conn, inventory["series_code"], lock=True)
    return inventory


def register_series(conn, body):
    return conn.execute(
        "INSERT INTO record_series (code,title,custodian) VALUES (%s,%s,%s) RETURNING *",
        (body.code, body.title, body.custodian),
    ).fetchone()


def accession_box(conn, body):
    series(conn, body.series_code, lock=True)
    today = conn.execute("SELECT current_date AS today").fetchone()["today"]
    if not date(1800, 1, 1) <= body.closed_on <= today:
        raise DomainError(422, "Closing date must be a historical archive date")
    return conn.execute(
        "INSERT INTO archive_boxes (accession,series_code,description,closed_on,seal,shelf) "
        "VALUES (%s,%s,%s,%s,%s,%s) RETURNING *",
        (body.accession, body.series_code, body.description, body.closed_on, body.seal, body.shelf),
    ).fetchone()
