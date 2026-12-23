"""Apply the confirmed project scope. Never merges or renames anything."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from .loading import PriceRecord


@dataclass
class ScopeSummary:
    n_input: int
    n_in_scope: int
    n_excluded: int
    excluded_categories: dict[str, int]
    excluded_commodities: list[str]
    in_scope_commodities: list[str]
    in_scope_markets: int
    in_scope_districts: int

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def apply_scope(
    records: list[PriceRecord], exclude_categories: tuple[str, ...]
) -> tuple[list[PriceRecord], ScopeSummary]:
    """Keep food commodities: drop only rows whose category is excluded.

    The kept records are the same objects, unchanged: commodity names and ids,
    price types and units are preserved, so 'Maize' and 'Maize (white)' stay
    separate and Retail and Wholesale are not combined.
    """
    excluded = set(exclude_categories)
    kept = [r for r in records if r.category not in excluded]
    dropped = [r for r in records if r.category in excluded]
    summary = ScopeSummary(
        n_input=len(records),
        n_in_scope=len(kept),
        n_excluded=len(dropped),
        excluded_categories=dict(sorted(Counter(r.category for r in dropped).items())),
        excluded_commodities=sorted({r.commodity for r in dropped}),
        in_scope_commodities=sorted({r.commodity for r in kept}),
        in_scope_markets=len({r.market_id for r in kept}),
        in_scope_districts=len({r.admin1 for r in kept}),
    )
    return kept, summary
