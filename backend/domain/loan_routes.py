from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import intake, loan_reads, loans
from domain.contracts import BagIn, LoanIn, LoanState

router = APIRouter(prefix="/loans", tags=["Checkout, intake and stock-in"])


@router.get("")
def browse(state: LoanState | None = None, _user=Depends(allow())):
    with transaction() as conn:
        return loan_reads.browse(conn, state)


@router.get("/{loan_id}")
def detail(loan_id: int, _user=Depends(allow())):
    with transaction() as conn:
        return loan_reads.detail(conn, loan_id)


@router.post("", status_code=201)
def issue(body: LoanIn, user=Depends(allow("operator"))):
    with transaction() as conn:
        return loans.issue(conn, body, user["id"])


@router.post("/{loan_id}/receive")
def receive(loan_id: int, body: BagIn, _user=Depends(allow("operator"))):
    with transaction() as conn:
        row = loans.loan(conn, loan_id, lock=True)
        return intake.receive(conn, row, body.bag_seal)


@router.post("/{loan_id}/seal", status_code=202)
def seal(loan_id: int, _user=Depends(allow("operator"))):
    with transaction() as conn:
        row = loans.loan(conn, loan_id, lock=True)
        return intake.seal(conn, row)


@router.post("/{loan_id}/restock")
def restock(loan_id: int, _user=Depends(allow("operator"))):
    with transaction() as conn:
        row = loans.loan(conn, loan_id, lock=True)
        return loans.close(conn, row)
