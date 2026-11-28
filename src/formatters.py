"""Display formatting helpers (Indian currency notation, percentages, and ratios)."""

from __future__ import annotations


def format_inr(value: float | int | None, decimals: int = 0) -> str:
    """Format a numeric amount in Indian numbering system (e.g., ₹20,23,981)."""
    if value is None:
        return "—"
    sign = "-" if value < 0 else ""
    num = abs(float(value))
    if decimals > 0:
        formatted = f"{num:.{decimals}f}"
        int_part, dec_part = formatted.split(".")
        suffix = f".{dec_part}"
    else:
        int_part = str(int(round(num)))
        suffix = ""

    if len(int_part) <= 3:
        grouped = int_part
    else:
        last3 = int_part[-3:]
        rest = int_part[:-3]
        chunks: list[str] = []
        while len(rest) > 2:
            chunks.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            chunks.append(rest)
        grouped = ",".join(reversed(chunks)) + "," + last3

    return f"{sign}₹{grouped}{suffix}"


def format_inr_compact(value: float | int | None) -> str:
    """Format INR compactly using Lakhs/Crores for chart annotations."""
    if value is None:
        return "—"
    sign = "-" if value < 0 else ""
    num = abs(float(value))
    if num >= 1e7:
        return f"{sign}₹{num / 1e7:.2f} Cr"
    if num >= 1e5:
        return f"{sign}₹{num / 1e5:.2f} L"
    if num >= 1e3:
        return f"{sign}₹{num / 1e3:.1f}K"
    return f"{sign}₹{num:.0f}"


def format_pct(value: float | None, decimals: int = 2) -> str:
    """Format percentage or return em-dash when denominator is zero."""
    if value is None:
        return "—"
    return f"{value:.{decimals}f}%"


def format_roas(value: float | None) -> str:
    """Format ROAS multiple or mark Unavailable."""
    if value is None:
        return "Unavailable"
    return f"{value:.2f}x"
