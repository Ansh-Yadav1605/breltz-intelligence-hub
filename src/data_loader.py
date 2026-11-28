"""CSV data loader supporting local directories and uploaded file streams.

Uses Python standard-library ``csv`` and ``io`` so core ingestion runs cleanly
in environments without external dataframe dependencies.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
import io
from pathlib import Path
from typing import Any, BinaryIO, TextIO

from config.settings import SYNTHETIC_DATA_DIR, TABLE_FILENAMES


@dataclass
class LoadResult:
    """Container for loaded datasets and non-fatal ingestion warnings."""

    tables: dict[str, list[dict[str, str]]] = field(default_factory=dict)
    headers: dict[str, list[str]] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def _decode_stream(raw: bytes | str | BinaryIO | TextIO) -> tuple[str, str | None]:
    """Read text content from bytes, string, or file-like stream with UTF-8/latin-1 fallback."""
    if isinstance(raw, str):
        return raw, None
    if isinstance(raw, bytes):
        try:
            return raw.decode("utf-8-sig"), None
        except UnicodeDecodeError:
            return raw.decode("latin-1"), "Decoded using latin-1 fallback (non-UTF-8 bytes detected)."

    content = raw.read()
    if isinstance(content, bytes):
        try:
            return content.decode("utf-8-sig"), None
        except UnicodeDecodeError:
            return content.decode("latin-1"), "Decoded using latin-1 fallback (non-UTF-8 bytes detected)."
    return str(content), None


def parse_csv_content(
    raw: bytes | str | BinaryIO | TextIO,
    table_name: str = "uploaded_table",
) -> tuple[list[str], list[dict[str, str]], list[str], list[str]]:
    """Parse a CSV payload into ``(headers, rows, warnings, errors)``."""
    warnings: list[str] = []
    errors: list[str] = []

    try:
        text, enc_warn = _decode_stream(raw)
        if enc_warn:
            warnings.append(f"{table_name}: {enc_warn}")
    except Exception as exc:  # pragma: no cover - defensive IO guard
        return [], [], warnings, [f"{table_name}: Failed to read CSV payload ({exc})."]

    if not text.strip():
        return [], [], warnings, [f"{table_name}: File is empty."]

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return [], [], warnings, [f"{table_name}: No CSV header row found."]

    headers = [h.strip() if h is not None else "" for h in reader.fieldnames]
    if any(h == "" for h in headers):
        warnings.append(f"{table_name}: Contains one or more blank column headers.")

    rows: list[dict[str, str]] = []
    malformed_rows = 0
    for row in reader:
        if None in row:
            malformed_rows += 1
        cleaned: dict[str, str] = {}
        for h in headers:
            if h == "":
                continue
            val = row.get(h)
            cleaned[h] = val.strip() if isinstance(val, str) else ("" if val is None else str(val))
        rows.append(cleaned)

    if malformed_rows > 0:
        warnings.append(
            f"{table_name}: {malformed_rows} row(s) had extra trailing columns beyond the header."
        )
    if len(rows) == 0:
        warnings.append(f"{table_name}: Header found, but dataset contains 0 data rows.")

    return headers, rows, warnings, errors


def load_tables_from_directory(data_dir: str | Path = SYNTHETIC_DATA_DIR) -> LoadResult:
    """Load all 8 Breltz tables from ``data_dir`` without silently ignoring missing files."""
    base = Path(data_dir)
    result = LoadResult()

    if not base.exists():
        result.errors.append(f"Data directory not found: {base}")
        return result

    for table_key, filename in TABLE_FILENAMES.items():
        path = base / filename
        if not path.exists():
            result.errors.append(f"Missing required dataset file: {filename}")
            result.tables[table_key] = []
            result.headers[table_key] = []
            continue

        raw_bytes = path.read_bytes()
        headers, rows, warnings, errors = parse_csv_content(raw_bytes, table_name=table_key)
        result.headers[table_key] = headers
        result.tables[table_key] = rows
        result.warnings.extend(warnings)
        result.errors.extend(errors)

    return result


def load_tables_from_uploads(
    uploaded_files: dict[str, bytes | str | BinaryIO | TextIO],
    fallback_dir: str | Path | None = SYNTHETIC_DATA_DIR,
) -> LoadResult:
    """Load uploaded tables, optionally filling non-uploaded tables from ``fallback_dir``."""
    base_result = load_tables_from_directory(fallback_dir) if fallback_dir else LoadResult()
    result = LoadResult(
        tables=dict(base_result.tables),
        headers=dict(base_result.headers),
        warnings=list(base_result.warnings),
        errors=list(base_result.errors),
    )

    for table_key, payload in uploaded_files.items():
        if payload is None:
            continue
        headers, rows, warnings, errors = parse_csv_content(payload, table_name=table_key)
        if errors:
            result.errors.extend(errors)
            result.warnings.extend(warnings)
            # Keep previous valid table out if upload failed; mark empty so caller sees error
            result.tables[table_key] = []
            result.headers[table_key] = []
        else:
            result.headers[table_key] = headers
            result.tables[table_key] = rows
            result.warnings.extend(warnings)

    return result


def export_rows_to_csv(rows: list[dict[str, Any]], fieldnames: list[str] | None = None) -> str:
    """Serialize a list of dictionaries to a UTF-8 CSV string for download."""
    if not rows and not fieldnames:
        return ""
    cols = fieldnames or list(rows[0].keys())
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({c: row.get(c, "") for c in cols})
    return buf.getvalue()
