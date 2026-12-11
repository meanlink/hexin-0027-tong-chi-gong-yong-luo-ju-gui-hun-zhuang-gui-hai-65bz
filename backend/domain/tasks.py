from core.errors import DomainError
from domain.sorting import sort_return


def run(conn, kind, payload):
    if kind == "sort_gauge_return":
        return sort_return(conn, payload["loan_id"])
    raise DomainError(400, "Unknown worker calculation")
