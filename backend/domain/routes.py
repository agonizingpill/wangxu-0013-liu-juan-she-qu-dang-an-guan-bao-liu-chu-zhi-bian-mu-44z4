"""Assemble the archive accession, catalog, hold, audit and disposition desks."""
from fastapi import APIRouter

from domain import (
    audit_routes,
    catalog_routes,
    disposition_routes,
    hold_routes,
    inventory_routes,
)

router = APIRouter()
for section in (
    inventory_routes,
    catalog_routes,
    hold_routes,
    audit_routes,
    disposition_routes,
):
    router.include_router(section.router)
