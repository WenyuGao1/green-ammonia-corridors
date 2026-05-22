"""Small shared utilities."""

from __future__ import annotations

import html
from typing import Iterable

import numpy as np
import pandas as pd


def clip_0_100(value: float) -> float:
    """Clamp a metric to the dashboard's standard 0-100 score interval."""

    return float(np.clip(value, 0.0, 100.0))


def inverse_linear_score(
    value: float, best_value: float, worst_value: float, *, low: float = 0.0, high: float = 100.0
) -> float:
    """Return high score for low value, clipped to [low, high]."""

    if worst_value == best_value:
        return high
    raw = high - ((value - best_value) / (worst_value - best_value)) * (high - low)
    return float(np.clip(raw, low, high))


def linear_score(
    value: float, worst_value: float, best_value: float, *, low: float = 0.0, high: float = 100.0
) -> float:
    """Return high score for high value, clipped to [low, high]."""

    if best_value == worst_value:
        return high
    raw = low + ((value - worst_value) / (best_value - worst_value)) * (high - low)
    return float(np.clip(raw, low, high))


def score_to_color(score: float, alpha: float = 1.0) -> str:
    """Map score to a professional red-amber-teal ramp."""

    score = clip_0_100(score)
    stops = [
        (0.0, (166, 55, 58)),
        (50.0, (214, 145, 58)),
        (75.0, (73, 156, 133)),
        (100.0, (21, 115, 105)),
    ]
    for idx, (stop, rgb) in enumerate(stops):
        if score <= stop:
            prev_stop, prev_rgb = stops[max(idx - 1, 0)]
            if stop == prev_stop:
                r, g, b = rgb
            else:
                ratio = (score - prev_stop) / (stop - prev_stop)
                r = round(prev_rgb[0] + ratio * (rgb[0] - prev_rgb[0]))
                g = round(prev_rgb[1] + ratio * (rgb[1] - prev_rgb[1]))
                b = round(prev_rgb[2] + ratio * (rgb[2] - prev_rgb[2]))
            return f"rgba({r},{g},{b},{alpha})"
    r, g, b = stops[-1][1]
    return f"rgba({r},{g},{b},{alpha})"


def format_usd(value: float, decimals: int = 0) -> str:
    """Format a monetary number for compact dashboard labels."""

    return f"${value:,.{decimals}f}"


def format_number(value: float, decimals: int = 0) -> str:
    """Format a numeric label with thousands separators."""

    return f"{value:,.{decimals}f}"


def html_escape(value: object) -> str:
    """Escape dynamic text before placing it into generated HTML markup."""

    return html.escape(str(value), quote=True)


def compact_corridor_label(row: pd.Series) -> str:
    """Return a short exporter-to-importer label from one corridor row."""

    exporter = str(row["exporter_short"])
    importer = str(row["importer_short"])
    return f"{exporter} -> {importer}"


def unique_preserving_order(values: Iterable[str]) -> list[str]:
    """Return unique strings while retaining their first-seen order."""

    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value not in seen:
            result.append(value)
            seen.add(value)
    return result
