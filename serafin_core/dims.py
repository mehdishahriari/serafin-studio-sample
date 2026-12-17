"""serafin_core/dims.py - one place that reads a product size written by a human ("1 m x 40 cm x 250 mm", "25 x 25 x 25 cm", "width 210 cm").

Rules (nothing is guessed):
  * every axis keeps ITS OWN unit; "10 x 20 x 30 cm" is a shared trailing unit; a unit-less axis next to other units is ambiguous -> the line stays a note;
  * when the axes are all in one unit the written numbers are kept as they are; when the units differ everything is converted to metres;
  * `stated_axes_m` is the only reader the 3D stage uses: it returns metres per axis or None, never a made-up number.
"""
from __future__ import annotations

import re

TO_M = {"mm": 0.001, "cm": 0.01, "m": 1.0}
NUM = r"(\d+(?:[.,]\d+)?)"
UNIT = r"(mm|cm|m)?"
BOX = re.compile(rf"{NUM}\s*{UNIT}\s*[x×*]\s*{NUM}\s*{UNIT}(?:\s*[x×*]\s*{NUM}\s*{UNIT})?", re.I)


def _fmt(v: float) -> str:
    return f"{v:.6g}"


def parse_box(line: str) -> dict | None:
    """-> {"values": [..], "unit": "cm"|"m"|"mm"|None, "axes_m": [..]|None, "ambiguous": bool} or None when the line is not a box."""
    m = BOX.fullmatch(line.strip())
    if not m:
        return None
    g = m.groups()
    vals = [float(x.replace(",", ".")) for x in (g[0], g[2], g[4]) if x]
    units = [(g[1], g[3], g[5])[i] for i in range(len(vals))]
    units = [u.lower() if u else None for u in units]
    given = [u for u in units if u]
    if not given:
        return {"values": vals, "unit": None, "axes_m": None, "ambiguous": False}
    if len(set(given)) == 1 and (len(given) == len(vals) or (len(given) == 1 and units[-1])):   # all the same unit, or one trailing unit shared by every axis
        u = given[0]
        return {"values": vals, "unit": u, "axes_m": [round(v * TO_M[u], 9) for v in vals], "ambiguous": False}
    if all(units):                                                                                 # different units on every axis: convert, keep the three numbers distinct
        mm = [round(v * TO_M[u], 9) for v, u in zip(vals, units)]
        return {"values": mm, "unit": "m", "axes_m": mm, "ambiguous": False}
    return {"values": vals, "unit": None, "axes_m": None, "ambiguous": True}                      # "1 m x 40 x 250": which unit has the 40? the line stays a note


def box_dimension(line: str, verified: bool) -> dict | None:
    b = parse_box(line)
    if not b:
        return None
    if b["ambiguous"]:
        return {"name": "note", "value": line, "unit": None, "verified": False, "ambiguous_units": True}
    return {"name": "overall_size", "value": " x ".join(_fmt(v) for v in b["values"]), "unit": b["unit"], "verified": verified}


def stated_axes_m(dimensions: list[dict] | None) -> dict:
    """What the owner stated, in metres: {"box": [a, b, c] (unordered, from overall_size), "width"/"depth"/"height": m, "origin": {...}}. Missing = absent."""
    out: dict = {"origin": {}}
    for d in dimensions or []:
        name, val, unit = (d.get("name") or "").lower(), d.get("value"), (d.get("unit") or "").lower() or None
        if name == "overall_size" and isinstance(val, str):
            nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?(?:e[-+]?\d+)?", val)]
            if unit in TO_M and len(nums) in (2, 3):
                out["box"] = [n * TO_M[unit] for n in nums]
                out["origin"]["box"] = "verified by the client" if d.get("verified") else "stated by the client (not verified)"
        elif name in ("width", "depth", "height") and unit in TO_M and isinstance(val, (int, float)):
            out[name] = float(val) * TO_M[unit]
            out["origin"][name] = "verified by the client" if d.get("verified") else "stated by the client (not verified)"
    return out
