"""Sign a serializable series dispatch with seal-level custody lines."""
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, field_validator

from core.errors import DomainError
from domain.accessions import Reference, box, series
from domain.holds import blocking_holds
from domain.proposals import active_proposal
from domain.retention_policy import Retention, eligible_on


class ManifestInput(BaseModel):
    manifest_no: Reference
    dispatch_ref: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=96)]
    accessions: list[Reference] = Field(min_length=1, max_length=40)

    @field_validator("accessions")
    @classmethod
    def no_duplicates(cls, accessions):
        if len(set(accessions)) != len(accessions):
            raise ValueError("Each accession can be listed once")
        return accessions


def get_manifest(conn, manifest_no):
    header = conn.execute(
        "SELECT * FROM disposition_manifests WHERE manifest_no=%s", (manifest_no,),
    ).fetchone()
    if header is None:
        raise DomainError(404, "Disposition manifest not found")
    lines = conn.execute(
        "SELECT accession,seal,proposal_id FROM disposition_manifest_lines WHERE manifest_no=%s ORDER BY accession",
        (manifest_no,),
    ).fetchall()
    return {**header, "lines": lines}


def review_line(conn, series_code, accession, actor, today):
    inventory = box(conn, accession)
    if inventory["series_code"] != series_code:
        raise DomainError(409, f"{accession} belongs to a different record series")
    proposal = active_proposal(conn, accession)
    if proposal is None or proposal["manifest_no"]:
        raise DomainError(409, f"{accession} requires an unsigned disposition proposal")
    if proposal["proposed_by"] == actor:
        raise DomainError(409, f"{accession} requires a custodian independent of its proposer")
    if eligible_on(inventory["closed_on"], Retention(proposal["chosen_category"])) > today:
        raise DomainError(409, f"{accession} has not reached its disposition eligibility date")
    holds = blocking_holds(conn, series_code, accession)
    if holds:
        raise DomainError(409, f"{accession} is covered by active retention hold {holds[0]['hold_no']}")
    return inventory["seal"], proposal["id"]


def sign(conn, series_code, body, actor):
    # Issuance, release, accession, and approval take the same series lock.
    series(conn, series_code, lock=True)
    today = conn.execute("SELECT current_date AS today").fetchone()["today"]
    lines = [
        (body.manifest_no, series_code, accession, *review_line(conn, series_code, accession, actor, today))
        for accession in sorted(body.accessions)
    ]
    conn.execute(
        "INSERT INTO disposition_manifests (manifest_no,series_code,dispatch_ref,signed_by) VALUES (%s,%s,%s,%s)",
        (body.manifest_no, series_code, body.dispatch_ref, actor),
    )
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO disposition_manifest_lines (manifest_no,series_code,accession,seal,proposal_id) "
            "VALUES (%s,%s,%s,%s,%s)",
            lines,
        )
    return get_manifest(conn, body.manifest_no)
