"""serafin_core/timebase.py - exact frame arithmetic for campaigns. Pure functions, no I/O.

Rules
 * Rates are exact rationals (Fraction), e.g. 25, 24, 30000/1001. Floats are refused: they cannot represent 30000/1001.
 * Frames are zero-based integers; spans are half-open [in, out).
 * Times are converted ONLY on absolute boundaries, never by summing durations, so no error accumulates.
 * One rounding policy everywhere: round half up (floor(x + 1/2)) on the absolute boundary.
 * A Blender guide may number frames from 1; `guide_to_zero` / `zero_to_guide` are the only translation.
"""
from __future__ import annotations

from fractions import Fraction
import math

ROUNDING = "half_up_on_absolute_boundary"


class TimebaseError(ValueError):
    pass


def rate(value) -> Fraction:
    """Parse an exact rate: int, Fraction, "25", "30000/1001", [num, den] or {"num":..,"den":..}."""
    if isinstance(value, bool) or isinstance(value, float):
        raise TimebaseError(f"rate must be exact (int or 'num/den'), got {value!r}")
    try:
        if isinstance(value, dict):
            value = (value["num"], value["den"])
        if isinstance(value, (list, tuple)) and len(value) == 2:
            if any(isinstance(v, bool) or not isinstance(v, int) for v in value):
                raise TimebaseError(f"rate parts must be integers, got {value!r}")
            r = Fraction(value[0], value[1])
        elif isinstance(value, (int, Fraction)):
            r = Fraction(value)
        elif isinstance(value, str) and value.strip():
            if any(c in value for c in ".eE"):
                raise TimebaseError(f"rate must be exact, not decimal: {value!r}")
            r = Fraction(value.strip())
        else:
            raise TimebaseError(f"unreadable rate {value!r}")
    except (ValueError, ZeroDivisionError, KeyError, TypeError) as e:
        raise TimebaseError(f"unreadable rate {value!r}: {e}") from None
    if r <= 0 or r > 1000:
        raise TimebaseError(f"rate out of range: {r}")
    return r


def rate_json(r: Fraction) -> list[int]:
    return [r.numerator, r.denominator]


def exact_time(value) -> Fraction:
    """Seconds as an exact Fraction. Accepts int, Fraction, 'a/b' or a finite decimal string; refuses NaN/inf/float."""
    if isinstance(value, bool):
        raise TimebaseError("time must be a number")
    if isinstance(value, float):
        if not math.isfinite(value):
            raise TimebaseError(f"non-finite time {value!r}")
        raise TimebaseError("time must be exact: pass a string such as '2.48' or 'num/den', not a float")
    if isinstance(value, (int, Fraction)):
        return Fraction(value)
    if isinstance(value, str):
        s = value.strip().lower()
        if s in ("nan", "inf", "-inf", "+inf", "infinity", "-infinity") or not s:
            raise TimebaseError(f"non-finite time {value!r}")
        try:
            return Fraction(s)
        except (ValueError, ZeroDivisionError) as e:
            raise TimebaseError(f"unreadable time {value!r}: {e}") from None
    raise TimebaseError(f"unreadable time {value!r}")


def round_half_up(x: Fraction) -> int:
    return math.floor(x + Fraction(1, 2))


def seconds_to_frame(t, r) -> int:
    """Absolute time -> absolute frame boundary at rate r (one rounding, on the boundary)."""
    return round_half_up(exact_time(t) * rate(r))


def frame_to_seconds(frame: int, r) -> Fraction:
    _int(frame, "frame")
    return Fraction(frame) / rate(r)


def convert_frame(frame: int, src_rate, dst_rate) -> int:
    """An absolute boundary at one rate expressed at another. Never chain this over durations."""
    return round_half_up(frame_to_seconds(frame, src_rate) * rate(dst_rate))


def convert_boundaries(bounds: list[int], src_rate, dst_rate) -> list[int]:
    """Every boundary converted independently from its absolute position: no cumulative drift."""
    out = [convert_frame(b, src_rate, dst_rate) for b in bounds]
    if any(b2 < b1 for b1, b2 in zip(out, out[1:])):
        raise TimebaseError("conversion produced non-monotonic boundaries")
    return out


def guide_to_zero(guide_frame: int, first: int = 1) -> int:
    """A Blender guide frame (one-based by default) -> zero-based frame."""
    _int(guide_frame, "guide frame")
    z = guide_frame - first
    if z < 0:
        raise TimebaseError(f"guide frame {guide_frame} is before the guide start {first}")
    return z


def zero_to_guide(frame: int, first: int = 1) -> int:
    _int(frame, "frame")
    if frame < 0:
        raise TimebaseError("negative frame")
    return frame + first


def _int(v, name: str) -> int:
    if isinstance(v, bool) or not isinstance(v, int):
        raise TimebaseError(f"{name} must be an integer, got {v!r}")
    return v


def check_span(a, b, total: int | None = None, name: str = "span") -> tuple[int, int]:
    """A half-open integer span [a, b): a < b, a >= 0 and b <= total when given."""
    _int(a, name + ".in")
    _int(b, name + ".out")
    if a < 0:
        raise TimebaseError(f"{name}: negative start {a}")
    if b <= a:
        raise TimebaseError(f"{name}: empty or negative span [{a},{b})")
    if total is not None and b > total:
        raise TimebaseError(f"{name}: [{a},{b}) is past the end {total}")
    return a, b


def check_tiling(spans: list[tuple[str, int, int]], total: int) -> None:
    """Spans (id, in, out) must tile [0, total) exactly: no gap, no overlap, no duplicate id."""
    seen = set()
    pos = 0
    for sid, a, b in sorted(spans, key=lambda s: (s[1], s[2])):
        if sid in seen:
            raise TimebaseError(f"duplicate id {sid}")
        seen.add(sid)
        check_span(a, b, total, sid)
        if a > pos:
            raise TimebaseError(f"gap [{pos},{a}) before {sid}")
        if a < pos:
            raise TimebaseError(f"overlap: {sid} starts at {a}, before the previous end {pos}")
        pos = b
    if pos != total:
        raise TimebaseError(f"gap [{pos},{total}) at the end")


def master_to_local(frame: int, shot_in: int, local_in: int) -> int:
    """Master frame -> the shot's own (source/guide-local) frame, same rate."""
    return local_in + (frame - shot_in)


def local_to_master(local: int, shot_in: int, local_in: int) -> int:
    return shot_in + (local - local_in)


# ------------------------------------------------------------------ audio samples and segments
def sample_to_frame(sample: int, sample_rate: int, fps, source_start_s=0) -> int:
    """absolute frame of an audio sample whose stream starts at source_start_s (exact rational; rounded half up ONCE)."""
    t = Fraction(_int(sample, "sample"), _int(sample_rate, "sample_rate")) + exact_time(source_start_s)
    return round_half_up(t * rate(fps))


def frame_to_sample(frame: int, fps, sample_rate: int, source_start_s=0) -> int:
    """first audio sample of a frame (exact; the source start is subtracted before rounding)."""
    t = frame_to_seconds(_int(frame, "frame"), rate(fps)) - exact_time(source_start_s)
    if t < 0:
        raise TimebaseError("frame lies before the audio source starts")
    return round_half_up(t * _int(sample_rate, "sample_rate"))


def segment_to_global(local_frame: int, segment_start: int, segment_frames: int) -> int:
    """a segment-local frame -> global frame; outside the segment is an error (never clamped)."""
    f = _int(local_frame, "local_frame")
    if not 0 <= f < _int(segment_frames, "segment_frames"):
        raise TimebaseError(f"local frame {f} outside the segment [0, {segment_frames})")
    return _int(segment_start, "segment_start") + f


def global_to_segment(frame: int, segments: list[tuple[str, int, int]]) -> tuple[str, int]:
    """global frame -> (segment id, local frame) over half-open [start, end) segments that must not overlap."""
    hit = [(sid, a, b) for sid, a, b in segments if a <= frame < b]
    if len(hit) != 1:
        raise TimebaseError(f"frame {frame} is in {len(hit)} segments")
    sid, a, _ = hit[0]
    return sid, frame - a
