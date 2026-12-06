"""Expose the auditors' weighted spot-check batches and HT misclassification estimates."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain.audits import (
    AuditBatchInput,
    AuditReviewInput,
    create_batch,
    find_batch,
    get_batch_detail,
    record_review,
)

router = APIRouter(tags=["Retention audits"])


@router.post("/audits/batches", status_code=201)
def open_batch(body: AuditBatchInput, actor=Depends(allow("admin", "operator"))):
    with transaction() as conn:
        return create_batch(conn, body, actor["username"])


@router.get("/audits/batches/{batch_no}")
def batch_detail(batch_no: str, _actor=Depends(allow())):
    with transaction() as conn:
        batch = find_batch(conn, batch_no)
        return get_batch_detail(conn, batch["id"])


@router.post("/audits/batches/{batch_no}/boxes/{accession}/reviews", status_code=201)
def submit_review(batch_no: str, accession: str, body: AuditReviewInput,
                  actor=Depends(allow("admin", "operator", "viewer"))):
    with transaction() as conn:
        return record_review(conn, batch_no, accession, body, actor["username"])
