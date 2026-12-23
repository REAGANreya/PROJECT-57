"""Read the raw WFP CSV without changing it.

The raw file is opened read-only. Its SHA-256 can be checked against the value
recorded in the configuration, so a changed dataset is detected before any
analysis runs. Nothing here writes to, renames or cleans the raw file.
"""

from __future__ import annotations

import csv
import hashlib
import math
from dataclasses import dataclass
from pathlib import Path

from ..timeutil import month_from_date

EXPECTED_COLUMNS = (
    "date", "admin1", "admin2", "market", "market_id", "latitude", "longitude",
    "category", "commodity", "commodity_id", "unit", "priceflag", "pricetype",
    "currency", "price", "usdprice",
)


class DataIntegrityError(RuntimeError):
    """The raw file differs from what the configuration expects."""


class SchemaError(ValueError):
    """The raw file has unexpected columns or unparsable values."""


@dataclass(frozen=True)
class PriceRecord:
    """One row of the raw file. `row` is the 1-based data row number.

    `usdprice` is kept only so that validation can inspect it. It is derived
    from `price` and must never be used as a model input (see leakage.py).
    """

    row: int
    date: str
    month: int
    admin1: str
    admin2: str
    market: str
    market_id: int
    latitude: float
    longitude: float
    category: str
    commodity: str
    commodity_id: int
    unit: str
    priceflag: str
    pricetype: str
    currency: str
    price: float
    usdprice: float


def sha256_file(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _number(text: str, column: str, row: int) -> float:
    try:
        value = float(text)
    except ValueError as exc:
        raise SchemaError(f"row {row}: column '{column}' is not numeric: {text!r}") from exc
    if math.isnan(value) or math.isinf(value):
        raise SchemaError(f"row {row}: column '{column}' is not finite: {text!r}")
    return value


def _integer(text: str, column: str, row: int) -> int:
    value = _number(text, column, row)
    if value != int(value):
        raise SchemaError(f"row {row}: column '{column}' is not an integer: {text!r}")
    return int(value)


def load_raw(
    path: str | Path,
    expected_sha256: str | None = None,
    expected_rows: int | None = None,
) -> list[PriceRecord]:
    """Load every row of the raw CSV as an immutable record, in file order."""
    path = Path(path)
    if expected_sha256 is not None:
        actual = sha256_file(path)
        if actual != expected_sha256:
            raise DataIntegrityError(
                f"{path} checksum {actual} does not match expected {expected_sha256}"
            )

    records: list[PriceRecord] = []
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != EXPECTED_COLUMNS:
            raise SchemaError(f"unexpected columns: {reader.fieldnames}")
        for number, row in enumerate(reader, start=1):
            try:
                month = month_from_date(row["date"])
            except ValueError as exc:
                raise SchemaError(f"row {number}: {exc}") from exc
            records.append(
                PriceRecord(
                    row=number,
                    date=row["date"],
                    month=month,
                    admin1=row["admin1"],
                    admin2=row["admin2"],
                    market=row["market"],
                    market_id=_integer(row["market_id"], "market_id", number),
                    latitude=_number(row["latitude"], "latitude", number),
                    longitude=_number(row["longitude"], "longitude", number),
                    category=row["category"],
                    commodity=row["commodity"],
                    commodity_id=_integer(row["commodity_id"], "commodity_id", number),
                    unit=row["unit"],
                    priceflag=row["priceflag"],
                    pricetype=row["pricetype"],
                    currency=row["currency"],
                    price=_number(row["price"], "price", number),
                    usdprice=_number(row["usdprice"], "usdprice", number),
                )
            )
    if expected_rows is not None and len(records) != expected_rows:
        raise DataIntegrityError(f"expected {expected_rows} rows, found {len(records)}")
    return records
