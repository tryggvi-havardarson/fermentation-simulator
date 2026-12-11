from bisect import bisect_left
from csv import DictReader
from functools import lru_cache
from math import isfinite
from pathlib import Path

WATER_DENSITY_20C_G_PER_L = 998.2067


def brix_to_volume(m_honey, brix_honey, brix_target):
    m_sugar = (brix_honey * m_honey) / 100
    m_total = 100 * (m_sugar / brix_target)
    m_water = m_total - m_honey

    volume_of_water_litres = m_water / WATER_DENSITY_20C_G_PER_L

    return volume_of_water_litres


def linear_interpolation(x, x1, x2, y1, y2):
    y = y1 + (y2 - y1) * ((x - x1) / (x2 - x1))

    return y


@lru_cache(maxsize=1)
def _table() -> tuple[list[float], list[float], list[float]]:
    path = Path(__file__).resolve().parents[1] / "database" / "brix_data.csv"
    with path.open(encoding="utf-8-sig", newline="") as csv_file:
        rows = list(DictReader(csv_file))

    brix_values = [float(row["Brix"]) for row in rows]
    gravities = [float(row["Specific Gravity 20°C"]) for row in rows]
    concentrations = [
        brix_to_sugar_mass(brix, sg * WATER_DENSITY_20C_G_PER_L)
        for brix, sg in zip(brix_values, gravities)
    ]
    for values in (brix_values, gravities, concentrations):
        if len(values) < 2 or any(not isfinite(value) for value in values) or any(
            current >= following for current, following in zip(values, values[1:])
        ):
            raise ValueError("The SG/Brix table must contain increasing, finite values.")
    return brix_values, gravities, concentrations


def _lookup(value: float, xs: list[float], ys: list[float], label: str) -> float:
    if not isfinite(value) or not xs[0] <= value <= xs[-1]:
        raise ValueError(f"{label} must be between {xs[0]:g} and {xs[-1]:g}.")
    index = bisect_left(xs, value)
    if xs[index] == value:
        return ys[index]
    return linear_interpolation(
        value, xs[index - 1], xs[index], ys[index - 1], ys[index]
    )


def gravity_brix(x: float, command: str) -> float:
    brix_values, gravities, _ = _table()
    if command == "brix":
        return _lookup(x, gravities, brix_values, "Original gravity")
    if command == "gravity":
        return _lookup(x, brix_values, gravities, "Brix")
    raise ValueError("Conversion must be 'brix' or 'gravity'.")


def gravity_from_sugar_concentration(sugar_g_per_l: float) -> float:
    _, gravities, concentrations = _table()
    return _lookup(sugar_g_per_l, concentrations, gravities, "Sugar concentration (g/L)")


def brix_to_sugar_mass(brix, m_tot):
    m_sugar = (brix / 100) * m_tot

    return m_sugar


def brix_to_tot_mass(brix, m_sugar):
    m_tot = (m_sugar / brix) * 100

    return m_tot
