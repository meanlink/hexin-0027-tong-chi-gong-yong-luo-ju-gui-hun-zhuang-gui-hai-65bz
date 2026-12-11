from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import calibration, cases
from domain.contracts import CaseIn, ReferenceIn, SlotIn

router = APIRouter(prefix="/cases", tags=["Case registry and calibration"])


@router.get("/{code}")
def view_case(code: str, _user=Depends(allow())):
    with transaction() as conn:
        return cases.view(conn, code)


@router.post("", status_code=201)
def create_case(body: CaseIn, _user=Depends(allow("admin"))):
    with transaction() as conn:
        return cases.create(conn, body)


@router.post("/{code}/slots", status_code=201)
def register_slot(code: str, body: SlotIn, _user=Depends(allow("admin"))):
    with transaction() as conn:
        return cases.add_slot(conn, code, body)


@router.post("/{code}/slots/{slot_code}/reference", status_code=201)
def add_reference(code: str, slot_code: str, body: ReferenceIn, _user=Depends(allow("admin"))):
    with transaction() as conn:
        return calibration.add_reference(conn, code, slot_code, body)
