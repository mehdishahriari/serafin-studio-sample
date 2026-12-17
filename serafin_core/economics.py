"""serafin_core/economics.py - cost per ACCEPTED deliverable. Pure; reads receipts it is given, assumes no price.

No vendor price, failure rate or exchange rate is assumed anywhere. A missing number stays None ("unknown").
  estimate_matrix()            the blank matrix for the four planning scenarios (every value None until a dated source exists)
  cost_per_accepted(rows, ...) net confirmed charges of ALL attributable attempts (failures included) / accepted outputs
"""
from __future__ import annotations

SCENARIOS = ("silent_15s", "single_speaker_15s", "multi_shot_30s", "dialogue_interaction_30s")
FIELDS = ("route", "quality", "duration_s", "aspect", "unit", "source", "source_date", "billed_inputs", "billed_outputs", "generation",
          "retries", "edits", "voice", "sync", "upscale", "currency", "cap", "uncertainty")


def estimate_matrix() -> dict:
    """blank by design: filled only from a dated capability record of the actual route and account."""
    return {s: {f: None for f in FIELDS} for s in SCENARIOS}


def cost_per_accepted(rows: list[dict], accepted_outputs: list[str], accepted_seconds: float | None = None, shared: dict | None = None) -> dict:
    """rows: receipts [{"receipt_id", "output", "kind": "estimate|reservation|charge|refund", "usd": float|None, "confirmed": bool}].
    Estimates and reservations are reported but never counted as cost; refunds count only when confirmed; duplicate receipts
    count once; any attributable charge with an unknown amount makes the result unknown."""
    seen, dup = set(), 0
    by = {"estimate": 0.0, "reservation": 0.0, "charge": 0.0, "refund": 0.0}
    unknown = []
    for r in rows:
        rid = r.get("receipt_id")
        if rid in seen:
            dup += 1
            continue
        seen.add(rid)
        k = r.get("kind")
        if k not in by:
            raise ValueError(f"receipt {rid}: unknown kind {k}")
        if r.get("usd") is None:
            if k == "charge" or (k == "refund" and r.get("confirmed")):
                unknown.append(rid)
            continue
        if k == "refund" and not r.get("confirmed"):
            continue                                           # an expected refund is not money back
        if k == "charge" and not r.get("confirmed"):
            unknown.append(rid)                                # an unconfirmed final charge is not known yet
            continue
        by[k] += float(r["usd"])
    net = None if unknown else round(by["charge"] - by["refund"] + float((shared or {}).get("usd") or 0.0), 6)
    n = len(set(accepted_outputs))
    per = None if net is None or n == 0 else round(net / n, 6)
    state = "unknown" if unknown else ("undefined: no accepted output" if n == 0 else "known")
    return {"net_confirmed_usd": net, "accepted_outputs": n, "cost_per_accepted_usd": per, "state": state,
            "cost_per_accepted_second_usd": None if per is None or not accepted_seconds else round(net / accepted_seconds, 6),
            "estimates_usd": round(by["estimate"], 6), "reservations_usd": round(by["reservation"], 6), "unknown_receipts": unknown,
            "duplicates_ignored": dup, "shared_allocation": shared or None,
            "not_included": "human time and local render time are reported separately, never priced here"}
