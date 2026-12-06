"""Keep human-verified retention examples separate from model suggestions."""
from collections import Counter
from hashlib import sha256
import json

from pydantic import BaseModel, StringConstraints
from typing import Annotated

from core.errors import DomainError
from domain.accessions import CatalogText, Reference
from domain.retention_policy import Retention


class ExampleInput(BaseModel):
    sample_no: Reference
    description: CatalogText
    category: Retention
    source_ref: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=96)]


def add_example(conn, body, actor):
    return conn.execute(
        "INSERT INTO retention_examples (sample_no,description,category,source_ref,verified_by) "
        "VALUES (%s,%s,%s,%s,%s) RETURNING *",
        (body.sample_no, body.description, body.category.value, body.source_ref, actor),
    ).fetchone()


def coverage(conn):
    groups = conn.execute(
        "SELECT category,count(*) AS examples FROM retention_examples GROUP BY category ORDER BY category"
    ).fetchall()
    counts = {group["category"]: group["examples"] for group in groups}
    return {category.value: counts.get(category.value, 0) for category in Retention}


def training_snapshot(conn):
    rows = conn.execute("SELECT * FROM retention_examples ORDER BY sample_no").fetchall()
    counts = Counter(row["category"] for row in rows)
    if any(counts[category.value] < 3 for category in Retention):
        raise DomainError(409, "Each retention category needs at least three verified examples")
    raw = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return rows, sha256(raw).hexdigest()
