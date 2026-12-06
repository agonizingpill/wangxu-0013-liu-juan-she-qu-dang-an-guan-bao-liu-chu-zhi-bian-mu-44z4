"""Queue inventory-specific catalog assessments and persist reproducible suggestions."""
from psycopg.types.json import Jsonb

from core.errors import DomainError
from core.jobs import enqueue
from domain.accessions import box
from domain.text_model import assess
from domain.training_register import training_snapshot


def queue_assessment(conn, accession):
    box(conn, accession)
    if conn.execute(
        "SELECT 1 FROM disposition_manifest_lines WHERE accession=%s", (accession,),
    ).fetchone():
        raise DomainError(409, "The accession is already on a signed manifest")
    return enqueue(conn, "catalog_retention", {"accession": accession})


def find_assessment(conn, accession, assessment_id):
    row = conn.execute(
        "SELECT * FROM catalog_assessments WHERE accession=%s AND id=%s",
        (accession, assessment_id),
    ).fetchone()
    if row is None:
        raise DomainError(404, "Catalog assessment not found for this box")
    return row


def calculate(conn, accession):
    inventory = box(conn, accession)
    training, digest = training_snapshot(conn)
    result = assess(inventory["description"], training)
    assessment = conn.execute(
        "INSERT INTO catalog_assessments "
        "(accession,category,confidence,scores,training_digest,training_count,matched_terms) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id",
        (accession, result["category"], result["confidence"], Jsonb(result["scores"]),
         digest, len(training), result["matched_terms"]),
    ).fetchone()
    return {**result, "assessment_id": assessment["id"], "accession": accession,
            "training_digest": digest, "training_count": len(training)}
