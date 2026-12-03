from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query
from pydantic import BaseModel


@dataclass(frozen=True, slots=True)
class PageParams:
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def page_params(
    page: Annotated[int, Query(ge=1, description="Numéro de page, à partir de 1")] = 1,
    page_size: Annotated[int, Query(ge=1, le=48, description="Nombre d'éléments par page")] = 12,
) -> PageParams:
    return PageParams(page=page, page_size=page_size)


PageDep = Annotated[PageParams, Depends(page_params)]


class Page[T](BaseModel):
    """Enveloppe de pagination commune à toutes les listes de l'API."""

    items: list[T]
    page: int
    page_size: int
    total: int
