"""Record a librarian's retention decision and control proposal withdrawal."""
from typing import Annotated

from pydantic import BaseModel, StringConstraints

from core.errors import DomainError
from domain.accessions import lock_series_for_box
from domain.assessments import find_assessment
from domain.retention_policy import DispositionState, Retention, check_review, eligible_on

ReviewNote = Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=400)]


class ProposalInput(BaseModel):
    assessment_id: int
    category: Retention
    review_note: ReviewNote | None = None


def active_proposal(conn, accession):
    return conn.execute(
        "SELECT p.*, l.manifest_no FROM disposition_proposals p "
        "LEFT JOIN disposition_manifest_lines l ON l.proposal_id=p.id "
        "WHERE p.accession=%s AND p.withdrawn_at IS NULL",
        (accession,),
    ).fetchone()


def view_proposal(inventory, proposal):
    if proposal is None:
        return {"accession": inventory["accession"], "state": DispositionState.SHELVED}
    state = DispositionState.SIGNED if proposal.get("manifest_no") else DispositionState.PROPOSED
    return {
        **proposal,
        "state": state,
        "eligible_on": eligible_on(inventory["closed_on"], Retention(proposal["chosen_category"])),
    }


def propose(conn, accession, body, actor):
    inventory = lock_series_for_box(conn, accession)
    if active_proposal(conn, accession):
        raise DomainError(409, "The box already has an active disposition proposal")
    assessment = find_assessment(conn, accession, body.assessment_id)
    due = eligible_on(inventory["closed_on"], body.category)
    today = conn.execute("SELECT current_date AS today").fetchone()["today"]
    if due > today:
        raise DomainError(409, f"Box retention has not elapsed; eligible on {due.isoformat()}")
    check_review(assessment, body.category, body.review_note)
    written = conn.execute(
        "INSERT INTO disposition_proposals (accession,assessment_id,chosen_category,review_note,proposed_by) "
        "VALUES (%s,%s,%s,%s,%s) RETURNING *",
        (accession, body.assessment_id, body.category.value, body.review_note, actor),
    ).fetchone()
    return view_proposal(inventory, written)


def withdraw(conn, accession, actor, role):
    lock_series_for_box(conn, accession)
    proposal = active_proposal(conn, accession)
    if proposal is None or proposal["manifest_no"]:
        raise DomainError(409, "Only an unsigned active proposal can be withdrawn")
    if proposal["proposed_by"] != actor and role != "admin":
        raise DomainError(403, "Only the proposing librarian or chief custodian may withdraw it")
    row = conn.execute(
        "UPDATE disposition_proposals SET withdrawn_at=now() WHERE id=%s RETURNING *",
        (proposal["id"],),
    ).fetchone()
    return {**row, "state": DispositionState.SHELVED}
