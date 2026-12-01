"""Dot dimension presets, ranges, and the checks on them. All sizes in mm."""

from dataclasses import dataclass, replace

from .errors import BrlError

# 2010 ADA Standards, Table 703.3.1: (low, high) in mm.
ADA_RANGES = {
    "base": (1.5, 1.6),
    "height": (0.6, 0.9),
    "dot_pitch": (2.3, 2.5),
    "cell_pitch": (6.1, 7.6),
    "line_pitch": (10.0, 10.2),
}
# Allowed values for custom options.
CUSTOM_RANGES = {
    "base": (1.0, 2.0),
    "height": (0.2, 1.2),
    "dot_pitch": (2.0, 3.0),
    "cell_pitch": (5.0, 8.0),
    "line_pitch": (8.0, 15.0),
    "max_cells": (1, 40),
    "max_lines": (1, 10),
    "margin": (2.0, 15.0),
    "thickness": (1.2, 5.0),
}
DIM_NAMES = ("base", "height", "dot_pitch", "cell_pitch", "line_pitch")
OTHER_NAMES = ("max_cells", "max_lines", "margin", "thickness")


@dataclass(frozen=True)
class Params:
    name: str
    base: float
    height: float
    dot_pitch: float
    cell_pitch: float
    line_pitch: float
    max_cells: int = 20
    max_lines: int = 4
    margin: float = 4.0
    thickness: float = 2.0


def _midpoint(key):
    lo, hi = ADA_RANGES[key]
    return round((lo + hi) / 2, 6)


PRESETS = {
    "ada-2010": Params("ada-2010", *(_midpoint(k) for k in DIM_NAMES)),
    "ukaaf-b008": Params("ukaaf-b008", 1.50, 0.50, 2.50, 6.00, 10.00),
    "nls-800": Params("nls-800", 1.44, 0.48, 2.34, 6.22, 10.16),
}
PRESET_SOURCES = {
    "ada-2010": "Midpoints of 2010 ADA Standards Table 703.3.1",
    "ukaaf-b008": "UKAAF B008, April 2017 (paper braille)",
    "nls-800": "NLS Specification 800, Feb 2008, sect. 3.2 (paper)",
}
DEFAULT_PRESET = "ada-2010"


def resolve(preset=None, custom=None, others=None):
    """Build Params from a preset name or from custom dimension values.

    custom: dict of dimension name to value. others: dict with max_cells and so on.
    Raise BRL005 when the preset is unknown or mixed with custom values.
    """
    custom = {k: v for k, v in (custom or {}).items() if v is not None}
    others = {k: v for k, v in (others or {}).items() if v is not None}
    if preset is not None and custom:
        raise BrlError("BRL005", "a preset cannot be mixed with custom dot options")
    if preset is not None:
        if preset not in PRESETS:
            raise BrlError("BRL005", f"unknown preset {preset!r}; use one of {', '.join(PRESETS)}")
        params = PRESETS[preset]
    elif custom:
        params = replace(PRESETS[DEFAULT_PRESET], name="custom", **custom)
    else:
        params = PRESETS[DEFAULT_PRESET]
    return replace(params, **others) if others else params


def validate(params, custom):
    """Raise BRL010 to BRL014 when the values break a rule.

    custom: True when the dot dimensions came from custom options.
    """
    keys = list(CUSTOM_RANGES) if custom else list(OTHER_NAMES)
    for key in keys:
        lo, hi = CUSTOM_RANGES[key]
        value = getattr(params, key)
        if not lo <= value <= hi:
            raise BrlError("BRL010", f"{key} {value} is outside {lo}..{hi}")
    if params.dot_pitch < params.base + 0.4:
        raise BrlError("BRL011", "dot_pitch is less than base + 0.4 (dots touch)")
    if params.cell_pitch - params.dot_pitch < params.base + 1.0:
        raise BrlError("BRL012", "cell_pitch - dot_pitch is less than base + 1.0 (cells run together)")
    if params.line_pitch < 2 * params.dot_pitch + params.base + 1.0:
        raise BrlError("BRL013", "line_pitch is less than 2 * dot_pitch + base + 1.0")
    if params.height > params.base / 2:
        raise BrlError("BRL014", "height is more than base / 2 (taller than a half sphere)")


def ada_report(params):
    """Return (name, value, low, high, 'inside' or 'outside') for each dimension."""
    rows = []
    for key in DIM_NAMES:
        lo, hi = ADA_RANGES[key]
        value = getattr(params, key)
        state = "inside" if lo - 1e-9 <= value <= hi + 1e-9 else "outside"
        rows.append((key, value, lo, hi, state))
    return rows
