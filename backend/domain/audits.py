"""Create reproducible audit batches and collect the two reviewers' box checks."""
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from core.errors import DomainError
from domain import audit_sampling
from domain.accessions import Reference
from domain.retention_policy import Retention

ReviewNote = Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=400)]


class AuditBatchInput(BaseModel):
    batch_no: Reference
    expected_reviews: int = Field(default=2, ge=1, le=2)


class AuditReviewInput(BaseModel):
    actual_category: Retention
    note: ReviewNote | None = None


def _short_term_population(conn):
    """Short-retention proposals that have not been handed off on a manifest."""
    rows = conn.execute(
        "SELECT p.accession, a.scores "
        "FROM disposition_proposals p "
        "JOIN catalog_assessments a ON a.accession=p.accession AND a.id=p.assessment_id "
        "LEFT JOIN disposition_manifest_lines m ON m.accession=p.accession "
        "WHERE p.chosen_category='short' AND p.withdrawn_at IS NULL AND m.accession IS NULL "
        "ORDER BY p.accession",
    ).fetchall()
    members = []
    for row in rows:
        permanent_score = float(row["scores"].get(Retention.PERMANENT.value, 0.0))
        members.append((row["accession"], permanent_score))
    return members


def _get_batch(conn, batch_id, *, lock=False):
    row = conn.execute(
        "SELECT * FROM audit_batches WHERE id=%s" + (" FOR UPDATE" if lock else ""),
        (batch_id,),
    ).fetchone()
    if row is None:
        raise DomainError(404, "Audit batch not found")
    return row


def find_batch(conn, batch_no, *, lock=False):
    row = conn.execute(
        "SELECT * FROM audit_batches WHERE batch_no=%s" + (" FOR UPDATE" if lock else ""),
        (batch_no,),
    ).fetchone()
    if row is None:
        raise DomainError(404, "Audit batch not found")
    return row


def create_batch(conn, body, actor):
    if conn.execute(
        "SELECT 1 FROM audit_batches WHERE batch_no=%s", (body.batch_no,),
    ).fetchone():
        raise DomainError(409, "An audit batch already uses this reference")
    members = _short_term_population(conn)
    if not members:
        raise DomainError(409, "No short-term disposition proposals are available to audit")

    drawn = audit_sampling.draw(members)
    target_size = len(drawn)
    selected = [item for item in drawn if item.selected]
    batch = conn.execute(
        "INSERT INTO audit_batches "
        "(batch_no,requested_by,expected_reviews,target_size,sample_size,min_inclusion,draw_seed,status) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,'open') RETURNING *",
        (body.batch_no, actor, body.expected_reviews, target_size, len(selected),
         audit_sampling.floor_for(target_size), body.batch_no),
    ).fetchone()
    with conn.cursor() as cursor:
        cursor.executemany(
            "INSERT INTO audit_batch_boxes "
            "(batch_id,accession,permanent_score,draw_weight,inclusion_probability,selected,selection_rank) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s)",
            [
                (batch["id"], item.accession, item.permanent_score, item.draw_weight,
                 item.inclusion_probability, item.selected, item.selection_rank)
                for item in drawn
            ],
        )
    return get_batch_detail(conn, batch["id"])


def get_batch_detail(conn, batch_id):
    batch = _get_batch(conn, batch_id)
    members = conn.execute(
        "SELECT accession,permanent_score,draw_weight,inclusion_probability,selected,selection_rank "
        "FROM audit_batch_boxes WHERE batch_id=%s ORDER BY accession",
        (batch_id,),
    ).fetchall()
    reviews = conn.execute(
        "SELECT accession,reviewer,is_misclassified,actual_category,note,reviewed_at "
        "FROM audit_reviews WHERE batch_id=%s ORDER BY accession,reviewer",
        (batch_id,),
    ).fetchall()
    return {**batch, "boxes": members, "reviews": reviews}


def record_review(conn, batch_no, accession, body, actor):
    # Lock the batch so the two reviewers serialize and completion plus the HT
    # estimate stay consistent under concurrent submissions.
    batch = find_batch(conn, batch_no, lock=True)
    if batch["status"] != "open":
        raise DomainError(409, "The audit batch has already been reported")
    selected = conn.execute(
        "SELECT inclusion_probability FROM audit_batch_boxes "
        "WHERE batch_id=%s AND accession=%s AND selected",
        (batch["id"], accession),
    ).fetchone()
    if selected is None:
        raise DomainError(404, "This box is not on the batch's audit list")
    if conn.execute(
        "SELECT 1 FROM audit_reviews WHERE batch_id=%s AND accession=%s AND reviewer=%s",
        (batch["id"], accession, actor),
    ).fetchone():
        raise DomainError(409, "This reviewer already recorded a check for the box")

    is_misclassified = body.actual_category == Retention.PERMANENT
    conn.execute(
        "INSERT INTO audit_reviews (batch_id,accession,reviewer,is_misclassified,actual_category,note) "
        "VALUES (%s,%s,%s,%s,%s,%s)",
        (batch["id"], accession, actor, is_misclassified, body.actual_category.value, body.note),
    )
    return _maybe_report(conn, batch["id"])


def _review_progress(conn, batch_id):
    """One row per sampled box: review count and whether every review flags it."""
    return conn.execute(
        "SELECT b.accession, b.inclusion_probability, count(r.id) AS reviews, "
        "count(r.id) FILTER (WHERE r.is_misclassified) AS flagged "
        "FROM audit_batch_boxes b LEFT JOIN audit_reviews r "
        "ON r.batch_id=b.batch_id AND r.accession=b.accession "
        "WHERE b.batch_id=%s AND b.selected GROUP BY b.accession, b.inclusion_probability",
        (batch_id,),
    ).fetchall()


def _maybe_report(conn, batch_id):
    batch = _get_batch(conn, batch_id)
    progress = _review_progress(conn, batch_id)
    complete = all(row["reviews"] >= batch["expected_reviews"] for row in progress)
    if not complete:
        return get_batch_detail(conn, batch_id)

    # Both auditors work from the same list; a box counts as a misjudgement only when
    # every expected reviewer independently opened it and found permanent retention.
    lines = []
    estimate = 0.0
    for row in progress:
        probability = row["inclusion_probability"]
        weight = audit_sampling.representative_weight(probability)
        misclassified = (
            row["reviews"] == batch["expected_reviews"] and row["flagged"] == batch["expected_reviews"]
        )
        if misclassified:
            estimate += weight
        lines.append({
            "accession": row["accession"],
            "inclusion_probability": probability,
            "representative_weight": weight,
            "misclassified": misclassified,
            "reviews": row["reviews"],
        })

    conn.execute(
        "UPDATE audit_batches SET status='reported', estimated_misclassifications=%s, reported_at=now() "
        "WHERE id=%s",
        (estimate, batch_id),
    )
    detail = get_batch_detail(conn, batch_id)
    detail["estimate"] = {
        "estimated_misclassifications": estimate,
        "method": "Horvitz-Thompson",
        "reviewed_boxes": batch["sample_size"],
        "target_boxes": batch["target_size"],
        "sampled_lines": sorted(lines, key=lambda line: line["accession"]),
    }
    return detail
