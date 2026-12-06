"""Run catalog assessments claimed by the shared durable worker."""
from core.errors import DomainError
from domain.assessments import calculate


def run(conn, kind, payload):
    if kind == "catalog_retention":
        return calculate(conn, payload["accession"])
    raise DomainError(422, "Unknown archive worker job")
