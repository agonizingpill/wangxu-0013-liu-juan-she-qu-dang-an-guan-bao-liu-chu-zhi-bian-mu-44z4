"""Expose archive intake, series search, and box locations."""
from fastapi import APIRouter, Depends, Query

from core.access import allow
from core.db import transaction
from domain.accessions import BoxInput, SeriesInput, accession_box, box, register_series, series

router = APIRouter(tags=["Series and inventory"])


@router.post("/series", status_code=201)
def create_series(body: SeriesInput, _actor=Depends(allow("admin"))):
    with transaction() as conn:
        return register_series(conn, body)


@router.get("/series")
def series_list(limit: int = Query(30, ge=1, le=100), _actor=Depends(allow())):
    with transaction() as conn:
        return {"series": conn.execute(
            "SELECT s.*, count(b.accession) AS boxes FROM record_series s "
            "LEFT JOIN archive_boxes b ON b.series_code=s.code GROUP BY s.code ORDER BY s.code LIMIT %s",
            (limit,),
        ).fetchall()}


@router.get("/series/{code}/boxes")
def series_inventory(code: str, limit: int = Query(30, ge=1, le=100), _actor=Depends(allow())):
    with transaction() as conn:
        owner = series(conn, code)
        boxes = conn.execute(
            "SELECT b.*, l.manifest_no FROM archive_boxes b "
            "LEFT JOIN disposition_manifest_lines l USING (accession) "
            "WHERE b.series_code=%s ORDER BY b.accession LIMIT %s", (code, limit),
        ).fetchall()
        return {"series": owner, "inventory": boxes}


@router.post("/boxes", status_code=201)
def create_box(body: BoxInput, _actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return accession_box(conn, body)


@router.get("/boxes/{accession}")
def box_detail(accession: str, _actor=Depends(allow())):
    with transaction() as conn:
        return box(conn, accession)
