"""Expose verified-example intake and asynchronous retention suggestions."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain.assessments import find_assessment, queue_assessment
from domain.training_register import ExampleInput, add_example, coverage

router = APIRouter(tags=["Catalog modeling"])


@router.get("/catalog/coverage")
def training_coverage(_actor=Depends(allow())):
    with transaction() as conn:
        return {"verified_examples": coverage(conn)}


@router.post("/catalog/examples", status_code=201)
def verify_example(body: ExampleInput, actor=Depends(allow("admin"))):
    with transaction() as conn:
        return add_example(conn, body, actor["username"])


@router.post("/boxes/{accession}/assessments", status_code=202)
def enqueue_assessment(accession: str, _actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return {"job": queue_assessment(conn, accession)}


@router.get("/boxes/{accession}/assessments/{assessment_id}")
def assessment_detail(accession: str, assessment_id: int, _actor=Depends(allow())):
    with transaction() as conn:
        return find_assessment(conn, accession, assessment_id)
