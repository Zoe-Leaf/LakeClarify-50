"""100% deterministic answer verifier for LakeClarify-50."""
from __future__ import annotations

import ast
import json
import math
import re
from typing import Any

from .schema import TaskSpec


def _parse_number(val: Any) -> float | None:
    if isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        if math.isnan(val) or math.isinf(val):
            return None
        return float(val)
    if not isinstance(val, str):
        return None
    s = val.strip()
    if not s:
        return None
    # Remove wrapping quotes/backticks/markdown
    s = s.strip("`\"' ")
    # Remove trailing % or commas or leading $
    s_clean = s.replace(",", "").lstrip("$")
    if s_clean.endswith("%"):
        s_clean = s_clean[:-1].strip()
    try:
        v = float(s_clean)
        return None if (math.isnan(v) or math.isinf(v)) else v
    except ValueError:
        pass
    # Fallback: if there is a single clear number in a short string (e.g. "8577.5298 ppm")
    nums = re.findall(r"[-+]?\d+(?:,\d{3})*(?:\.\d+)?(?:[eE][-+]?\d+)?", s)
    if len(nums) == 1:
        try:
            v = float(nums[0].replace(",", ""))
            return None if (math.isnan(v) or math.isinf(v)) else v
        except ValueError:
            return None
    return None


def _norm_str(val: Any) -> str:
    s = str(val).strip().strip("`\"' ")
    s = re.sub(r"\s+", " ", s)
    return s.lower()


def _parse_list(val: Any) -> list[Any] | None:
    if isinstance(val, list):
        return val
    if isinstance(val, tuple):
        return list(val)
    if not isinstance(val, str):
        return None
    s = val.strip().strip("`")
    if not s:
        return []
    for parser in (json.loads, ast.literal_eval):
        try:
            parsed = parser(s)
            if isinstance(parsed, (list, tuple)):
                return list(parsed)
        except Exception:
            pass
    # Fallback comma/newline separated list
    if "\n" in s:
        items = [re.sub(r"^[-*\d.\s)]+", "", ln).strip().strip("\"'") for ln in s.splitlines() if ln.strip()]
        return [x for x in items if x]
    if "," in s:
        return [x.strip().strip("\"'") for x in s.split(",") if x.strip()]
    return [s]


def _num_close(pred: float, target: float, tol: float, round_digits: int | None) -> bool:
    if round_digits is not None:
        # Allow exact match after rounding or within half-ULP + tolerance
        step = 10 ** (-round_digits)
        if abs(round(pred, round_digits) - round(target, round_digits)) <= max(step * 0.51, 1e-12):
            return True
    if target == 0.0:
        return abs(pred) <= max(tol, 1e-9)
    rel = abs(pred - target) / abs(target)
    if abs(target) >= 1e-3:
        return rel <= tol or abs(pred - target) <= min(tol, 1e-6)
    return rel <= tol


def verify_answer(task: TaskSpec, submitted: Any) -> dict[str, Any]:
    """Deterministically verify submitted answer against task.answer.

    Returns dict: {"passed": bool, "score": float, "reason": str, "parsed": Any}.
    """
    if submitted is None or (isinstance(submitted, str) and not submitted.strip()):
        return {"passed": False, "score": 0.0, "reason": "empty_submission", "parsed": None}

    atype = task.answer_type
    target = task.answer

    if atype in {"numeric_exact", "numeric_tol"}:
        pred_num = _parse_number(submitted)
        targ_num = _parse_number(target)
        if pred_num is None or targ_num is None:
            return {
                "passed": False,
                "score": 0.0,
                "reason": f"parse_error: submitted={submitted!r}",
                "parsed": pred_num,
            }
        if atype == "numeric_exact" and type(target) is int:
            normalized = round(pred_num, task.round_digits) if task.round_digits is not None else pred_num
            ok = normalized == target
        else:
            tol = task.tolerance if atype == "numeric_tol" else min(task.tolerance, 1e-3)
            ok = _num_close(pred_num, targ_num, tol=tol, round_digits=task.round_digits)
        # Note: intentionally do NOT auto-scale x100 between 0.04796 and 4.796 because
        # percentage vs proportion formatting is often an explicit disambiguation slot!
        return {
            "passed": ok,
            "score": 1.0 if ok else 0.0,
            "reason": "exact_match" if ok else f"numeric_mismatch: got {pred_num}, expected {targ_num}",
            "parsed": pred_num,
        }

    if atype == "string_exact":
        p_norm = _norm_str(submitted)
        t_norm = _norm_str(target)
        ok = p_norm == t_norm
        return {
            "passed": ok,
            "score": 1.0 if ok else 0.0,
            "reason": "exact_match" if ok else f"string_mismatch: got {submitted!r}, expected {target!r}",
            "parsed": p_norm,
        }

    if atype == "list_exact":
        pred_list = _parse_list(submitted)
        targ_list = _parse_list(target)
        if pred_list is None or targ_list is None:
            return {
                "passed": False,
                "score": 0.0,
                "reason": f"list_parse_error: submitted={submitted!r}",
                "parsed": pred_list,
            }
        if len(pred_list) != len(targ_list):
            return {
                "passed": False,
                "score": 0.0,
                "reason": f"list_len_mismatch: got {len(pred_list)} ({pred_list}), expected {len(targ_list)} ({targ_list})",
                "parsed": pred_list,
            }

        def item_eq(a: Any, b: Any) -> bool:
            na, nb = _parse_number(a), _parse_number(b)
            if na is not None and nb is not None:
                if type(b) is int:
                    return na == b
                return _num_close(na, nb, tol=task.tolerance, round_digits=task.round_digits)
            return _norm_str(a) == _norm_str(b)

        if task.list_ordered:
            ok = all(item_eq(a, b) for a, b in zip(pred_list, targ_list))
        else:
            used: set[int] = set()
            ok = True
            for t_item in targ_list:
                hit = None
                for j, p_item in enumerate(pred_list):
                    if j not in used and item_eq(p_item, t_item):
                        hit = j
                        break
                if hit is None:
                    ok = False
                    break
                used.add(hit)

        return {
            "passed": ok,
            "score": 1.0 if ok else 0.0,
            "reason": "list_exact_match" if ok else f"list_mismatch: got {pred_list}, expected {targ_list}",
            "parsed": pred_list,
        }

    return {"passed": False, "score": 0.0, "reason": f"unsupported_answer_type:{atype}", "parsed": None}
