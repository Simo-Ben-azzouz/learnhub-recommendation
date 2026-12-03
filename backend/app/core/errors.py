from __future__ import annotations

from typing import Any

from fastapi import HTTPException


def api_error(status_code: int, code: str, message: str, details: Any = None) -> HTTPException:
    """Construit une erreur HTTP au format unifié `{code, message, details}`."""
    return HTTPException(
        status_code=status_code,
        detail={"code": code, "message": message, "details": details},
    )
