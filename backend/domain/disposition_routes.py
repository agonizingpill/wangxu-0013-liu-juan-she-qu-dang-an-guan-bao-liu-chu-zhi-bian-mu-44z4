"""Expose the proposal desk and chief custodian's two-person dispatch workflow."""
from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain.accessions import box
from domain.manifests import ManifestInput, get_manifest, sign
from domain.proposals import ProposalInput, active_proposal, propose, view_proposal, withdraw

router = APIRouter(tags=["Disposition and manifest"])


@router.get("/boxes/{accession}/proposal")
def proposal_detail(accession: str, _actor=Depends(allow())):
    with transaction() as conn:
        return view_proposal(box(conn, accession), active_proposal(conn, accession))


@router.post("/boxes/{accession}/proposal", status_code=201)
def create_proposal(accession: str, body: ProposalInput, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return propose(conn, accession, body, actor["username"])


@router.post("/boxes/{accession}/proposal/withdraw")
def withdraw_proposal(accession: str, actor=Depends(allow("operator", "admin"))):
    with transaction() as conn:
        return withdraw(conn, accession, actor["username"], actor["role"])


@router.post("/series/{code}/manifests", status_code=201)
def sign_manifest(code: str, body: ManifestInput, actor=Depends(allow("admin"))):
    with transaction() as conn:
        return sign(conn, code, body, actor["username"])


@router.get("/manifests/{manifest_no}")
def manifest_detail(manifest_no: str, _actor=Depends(allow())):
    with transaction() as conn:
        return get_manifest(conn, manifest_no)
