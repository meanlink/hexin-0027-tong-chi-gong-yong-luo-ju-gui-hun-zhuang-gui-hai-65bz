from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import bench
from domain.contracts import BenchShiftIn

router = APIRouter(prefix="/loans/{loan_id}/bench", tags=["Remeasurement bench scheduling"])


@router.post("/reserve", status_code=201)
def reserve_bench(loan_id: int, body: BenchShiftIn | None = None, _user=Depends(allow("operator"))):
    shift_key = body.shift_key if body else None
    with transaction() as conn:
        return bench.reserve(conn, loan_id, shift_key)


@router.get("")
def bench_status(loan_id: int, shift_key: str | None = None, _user=Depends(allow())):
    with transaction() as conn:
        return bench.lookup(conn, loan_id, shift_key)
