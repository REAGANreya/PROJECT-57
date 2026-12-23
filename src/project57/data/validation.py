"""Data quality checks. They report problems and never change the data."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Iterable

from ..timeutil import format_month
from .loading import PriceRecord

ERROR, WARNING, INFO = "error", "warning", "info"
ALLOWED_PRICETYPES = {"Retail", "Wholesale"}


@dataclass
class Finding:
    severity: str
    code: str
    message: str
    count: int = 0
    examples: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "severity": self.severity,
            "code": self.code,
            "message": self.message,
            "count": self.count,
            "examples": self.examples,
        }


@dataclass
class ValidationReport:
    n_records: int
    findings: list[Finding]

    @property
    def ok(self) -> bool:
        """True when there is no finding with severity 'error'."""
        return not any(f.severity == ERROR for f in self.findings)

    def by_code(self, code: str) -> Finding | None:
        return next((f for f in self.findings if f.code == code), None)

    def to_dict(self) -> dict:
        return {
            "n_records": self.n_records,
            "ok": self.ok,
            "findings": [f.to_dict() for f in self.findings],
        }


def _describe(r: PriceRecord) -> str:
    return f"row {r.row}: {r.date} {r.market} / {r.commodity} / {r.pricetype} price={r.price}"


def _inconsistent_mapping(pairs: Iterable[tuple], label: str, findings: list[Finding]) -> None:
    """Each left value must map to exactly one right value."""
    seen: dict = defaultdict(set)
    for left, right in pairs:
        seen[left].add(right)
    bad = {k: sorted(map(str, v)) for k, v in seen.items() if len(v) > 1}
    if bad:
        examples = [f"{k!r} -> {v}" for k, v in list(bad.items())[:5]]
        findings.append(Finding(ERROR, f"inconsistent_{label}", f"{label} is not one-to-one", len(bad), examples))


def validate_records(records: list[PriceRecord], expected_day: int = 15) -> ValidationReport:
    findings: list[Finding] = []

    # Fields that must not be empty or padded
    empty = [r for r in records if not all(
        (r.date, r.admin1, r.admin2, r.market, r.category, r.commodity, r.unit, r.pricetype, r.currency)
    )]
    if empty:
        findings.append(Finding(ERROR, "empty_text_field", "required text field is empty",
                                len(empty), [_describe(r) for r in empty[:5]]))
    padded = [r for r in records if any(
        v != v.strip() for v in (r.admin1, r.admin2, r.market, r.category, r.commodity, r.unit, r.pricetype)
    )]
    if padded:
        findings.append(Finding(WARNING, "padded_text", "text with leading or trailing spaces",
                                len(padded), [_describe(r) for r in padded[:5]]))

    # Prices
    bad_price = [r for r in records if r.price <= 0]
    if bad_price:
        findings.append(Finding(ERROR, "non_positive_price", "price <= 0",
                                len(bad_price), [_describe(r) for r in bad_price[:5]]))
    bad_usd = [r for r in records if r.usdprice <= 0]
    if bad_usd:
        findings.append(Finding(WARNING, "non_positive_usdprice", "usdprice <= 0",
                                len(bad_usd), [_describe(r) for r in bad_usd[:5]]))

    # Allowed categorical values
    bad_type = [r for r in records if r.pricetype not in ALLOWED_PRICETYPES]
    if bad_type:
        findings.append(Finding(ERROR, "unknown_pricetype", f"pricetype not in {sorted(ALLOWED_PRICETYPES)}",
                                len(bad_type), [_describe(r) for r in bad_type[:5]]))
    non_ugx = [r for r in records if r.currency != "UGX"]
    if non_ugx:
        findings.append(Finding(ERROR, "unexpected_currency", "currency is not UGX",
                                len(non_ugx), [_describe(r) for r in non_ugx[:5]]))

    # Day of month (monthly data nominally dated the 15th)
    days = Counter(int(r.date[8:10]) for r in records)
    if set(days) != {expected_day}:
        findings.append(Finding(WARNING, "unexpected_day_of_month",
                                f"dates are not all on day {expected_day}", sum(days.values()),
                                [f"day {d}: {n} rows" for d, n in sorted(days.items())[:5]]))
    else:
        findings.append(Finding(INFO, "all_dates_on_day_15",
                                f"all {len(records)} records are dated day {expected_day}; "
                                "no intra-month information exists", len(records)))

    # Duplicates
    full_rows = Counter(
        (r.date, r.admin1, r.admin2, r.market, r.market_id, r.category, r.commodity, r.commodity_id,
         r.unit, r.pricetype, r.price, r.usdprice) for r in records)
    dup_rows = sum(n - 1 for n in full_rows.values() if n > 1)
    if dup_rows:
        findings.append(Finding(ERROR, "duplicate_rows", "exact duplicate rows", dup_rows))
    keys = Counter((r.month, r.market_id, r.commodity_id, r.pricetype, r.unit) for r in records)
    dup_keys = [k for k, n in keys.items() if n > 1]
    if dup_keys:
        findings.append(Finding(ERROR, "duplicate_series_month",
                                "more than one record for (month, market, commodity, pricetype, unit)",
                                len(dup_keys), [str(k) for k in dup_keys[:5]]))

    # Identifier and attribute consistency
    _inconsistent_mapping(((r.market, r.market_id) for r in records), "market_to_market_id", findings)
    _inconsistent_mapping(((r.market_id, r.market) for r in records), "market_id_to_market", findings)
    _inconsistent_mapping(((r.commodity, r.commodity_id) for r in records), "commodity_to_commodity_id", findings)
    _inconsistent_mapping(((r.commodity_id, r.commodity) for r in records), "commodity_id_to_commodity", findings)
    _inconsistent_mapping(((r.market_id, (r.latitude, r.longitude)) for r in records), "market_to_coordinates", findings)
    _inconsistent_mapping(((r.market_id, r.admin1) for r in records), "market_to_district", findings)
    _inconsistent_mapping(((r.commodity_id, r.category) for r in records), "commodity_to_category", findings)
    _inconsistent_mapping(((r.commodity_id, r.unit) for r in records), "commodity_to_unit", findings)

    # Coverage facts (informational)
    if records:
        months = sorted({r.month for r in records})
        present = set(months)
        missing = [m for m in range(months[0], months[-1] + 1) if m not in present]
        findings.append(Finding(INFO, "date_range",
                                f"{format_month(months[0])} to {format_month(months[-1])}; "
                                f"{len(months)} distinct months; {len(missing)} calendar months absent from the whole file",
                                len(months)))
        findings.append(Finding(INFO, "coverage",
                                f"{len({r.market_id for r in records})} markets, "
                                f"{len({r.admin1 for r in records})} districts, "
                                f"{len({r.commodity_id for r in records})} commodities, "
                                f"{len({r.category for r in records})} categories", len(records)))
        names = {r.commodity for r in records}
        if {"Maize", "Maize (white)"} <= names:
            findings.append(Finding(INFO, "maize_entries_separate",
                                    "'Maize' and 'Maize (white)' are separate dataset entries and are kept separate",
                                    2))
        usd = [r.price / r.usdprice for r in records if r.usdprice > 0]
        if usd:
            findings.append(Finding(INFO, "implied_exchange_rate_range",
                                    f"price/usdprice ranges {min(usd):.0f} to {max(usd):.0f} UGX per USD; "
                                    "usdprice is derived from price and is excluded from model inputs",
                                    len(usd)))

    return ValidationReport(n_records=len(records), findings=findings)
