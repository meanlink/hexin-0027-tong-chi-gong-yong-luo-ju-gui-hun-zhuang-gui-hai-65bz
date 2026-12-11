from fastapi import APIRouter

from domain import bench_routes, case_routes, loan_routes, piece_routes

router = APIRouter()
router.include_router(case_routes.router)
router.include_router(loan_routes.router)
router.include_router(piece_routes.router)
router.include_router(bench_routes.router)
