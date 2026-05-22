"""Distance calculations for screening-level shipping routes."""

from __future__ import annotations

import math

import pandas as pd


EARTH_RADIUS_KM = 6371.0088


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance between two points in kilometers.

    Haversine is used as the baseline distance because it only requires port
    coordinates and remains available offline. Maritime route tables can later
    replace this value for the cost-driving distance.
    """

    # Convert degrees to radians before applying the spherical distance formula.
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_KM * c


def add_shipping_distance(corridors: pd.DataFrame) -> pd.DataFrame:
    """Add the Haversine baseline shipping distance.

    The column `shipping_distance_km` is kept for backward compatibility with
    earlier versions of the project. It now represents the straight-line
    Haversine baseline, while `sea_distance_km` can be merged later from the
    dedicated maritime route table and used as the cost-driving distance.
    """

    df = corridors.copy()
    # Keep row-wise evaluation readable here. The MVP corridor set is small,
    # and explicit column names help later maintainers verify unit direction.
    df["shipping_distance_km"] = df.apply(
        lambda row: haversine_distance_km(
            float(row["export_lat"]),
            float(row["export_lon"]),
            float(row["import_lat"]),
            float(row["import_lon"]),
        ),
        axis=1,
    )
    df["haversine_distance_km"] = df["shipping_distance_km"]
    return df
