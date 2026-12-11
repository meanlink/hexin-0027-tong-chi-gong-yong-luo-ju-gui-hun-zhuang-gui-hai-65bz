from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import intake, loans, seating, witnesses
from domain.contracts import ConfirmationIn, PieceIn, WitnessIn

router = APIRouter(prefix="/loans/{loan_id}/pieces", tags=["Mixed pieces and discrepancy witnesses"])


@router.post("", status_code=201)
def receive_piece(loan_id: int, body: PieceIn, _user=Depends(allow("operator"))):
    with transaction() as conn:
        row = loans.loan(conn, loan_id, lock=True)
        return intake.add_piece(conn, row, body)


@router.delete("/{piece_id}")
def remove_piece(loan_id: int, piece_id: int, _user=Depends(allow("operator"))):
    with transaction() as conn:
        row = loans.loan(conn, loan_id, lock=True)
        return intake.remove_piece(conn, row, piece_id)


@router.post("/{piece_id}/seat")
def seat_piece(loan_id: int, piece_id: int, _user=Depends(allow("operator"))):
    with transaction() as conn:
        row = loans.loan(conn, loan_id, lock=True)
        piece = seating.piece_for_loan(conn, loan_id, piece_id)
        return seating.accept_suggestion(conn, row, piece)


@router.post("/{piece_id}/inspect")
def inspect_piece(loan_id: int, piece_id: int, body: WitnessIn, user=Depends(allow("operator"))):
    with transaction() as conn:
        row = loans.loan(conn, loan_id, lock=True)
        piece = seating.piece_for_loan(conn, loan_id, piece_id)
        return witnesses.inspect(conn, row, piece, body, user["id"])


@router.post("/{piece_id}/confirm")
def confirm_piece(loan_id: int, piece_id: int, body: ConfirmationIn, user=Depends(allow("admin"))):
    with transaction() as conn:
        row = loans.loan(conn, loan_id, lock=True)
        piece = seating.piece_for_loan(conn, loan_id, piece_id)
        return witnesses.confirm(conn, row, piece, body.observed_stamp, user["id"])
