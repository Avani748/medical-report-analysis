"""Rule-based analysis engine.

Extracts numeric values for known parameters, compares them to indicative
reference ranges, assigns a simple severity, and produces patient-friendly
explanations plus general (non-diagnostic) lifestyle suggestions.

This is a deterministic knowledge-based module: it does not call an external
LLM or make a medical diagnosis. It can be swapped for an LLM later.
"""

from __future__ import annotations

import re
from .parameters import PARAMETERS

_NUM = r"(\d[\d,]*(?:\.\d+)?)"


def _compact(text: str) -> str:
    return re.sub(r"\s+", "", text.lower())


def _clean_number(raw: str) -> float:
    # Labs in India commonly use a comma as a thousands separator (7,200).
    return float(raw.replace(",", ""))


def _find_value(text: str, alias: str):
    """Find a value for one alias in original or whitespace-compacted text.

    The compact pass repairs OCR artefacts such as "He moglobin".
    A number that is immediately followed by a dash and another number is
    treated as a printed reference range, not a patient result.
    """
    _SEP = r"[\s:\-=]*?(?:\([^)]*\))?[\s:\-=]*?"
    candidates = []
    for pattern in (rf"\b{alias}\b{_SEP}{_NUM}",):
        candidates += list(re.finditer(pattern, text, re.IGNORECASE))
    compact_alias = alias.replace(r"\s+", "")
    compact_pattern = rf"{compact_alias}{_SEP}{_NUM}"
    candidates += list(re.finditer(compact_pattern, _compact(text)))

    for m in candidates:
        tail = text[m.end(): m.end() + 6]
        # Skip a printed range like "12 - 17" or "12–17"
        if re.match(r"\s*[-–]\s*\d", tail):
            continue
        try:
            return _clean_number(m.group(1))
        except ValueError:
            continue
    return None


def _severity(value: float, low: float | None, high: float | None) -> int:
    """0 normal, 1 mild, 2 moderate, 3 marked."""
    span = max((high or low or 1) - (low or 0), 1)
    if low is not None and value < low:
        dev = (low - value) / span
    elif high is not None and value > high:
        dev = (value - high) / span
    else:
        return 0
    if dev < 0.10:
        return 1
    if dev < 0.35:
        return 2
    return 3


def _lifestyle(findings) -> list[str]:
    cats = {f["category"] for f in findings if f["status"] != "NORMAL"}
    tips = []
    if "Metabolic" in cats:
        tips.append("Consider regular physical activity and limiting sugary drinks and refined carbohydrates.")
    if "Lipid Profile" in cats:
        tips.append("A heart-healthy diet (more fibre, less saturated fat) and regular exercise can help manage lipids.")
    if "Liver Function" in cats:
        tips.append("Limit alcohol and avoid self-medicating; discuss liver results with your doctor.")
    if "Kidney Function" in cats:
        tips.append("Stay hydrated and avoid unnecessary painkillers; have kidney results reviewed clinically.")
    if "Complete Blood Count" in cats:
        tips.append("Ensure adequate iron, folate and vitamin B12 through diet; discuss persistent abnormalities with a doctor.")
    if "Vitamins & Minerals" in cats:
        tips.append("Balanced nutrition and safe sunlight exposure support vitamin D and mineral levels; supplement only on advice.")
    if not tips:
        tips.append("No specific flags in this report. Continue a balanced diet, regular activity and routine check-ups.")
    tips.append("These are general suggestions only, not a treatment plan or a substitute for medical advice.")
    return tips


def analyze_text(text: str) -> dict:
    """Analyse report text and return a structured result dictionary."""
    findings = []
    seen = set()
    for p in PARAMETERS:
        value = None
        used_alias = None
        for alias in p["aliases"]:
            value = _find_value(text, alias)
            if value is not None:
                used_alias = alias
                break
        if value is None:
            continue
        key = p["name"]
        if key in seen:
            continue
        seen.add(key)

        low, high = p["low"], p["high"]
        if low is not None and value < low:
            status, message = "LOW", p["low_msg"]
        elif high is not None and value > high:
            status, message = "HIGH", p["high_msg"]
        else:
            status, message = "NORMAL", "This value falls within the typical adult reference range."
        severity = _severity(value, low, high)

        findings.append({
            "parameter": key,
            "value": value,
            "unit": p["unit"],
            "low": low,
            "high": high,
            "reference": _format_range(low, high),
            "status": status,
            "severity": severity,
            "category": p["category"],
            "about": p["about"],
            "message": message,
            "alias": used_alias,
        })

    abnormal = [f for f in findings if f["status"] != "NORMAL"]
    max_sev = max((f["severity"] for f in abnormal), default=0)
    if not findings:
        overall, overall_note = "NO DATA", "No known parameters could be read from the text. Try a clearer image or paste the report text."
    elif not abnormal:
        overall, overall_note = "LOW", "All detected parameters are within the indicative reference ranges."
    elif max_sev >= 3 or len(abnormal) >= 6:
        overall, overall_note = "HIGH", "Several results are notably outside the indicative ranges. Please review this report with a healthcare professional."
    elif max_sev == 2 or len(abnormal) >= 3:
        overall, overall_note = "MODERATE", "Some results are outside the indicative ranges. A clinician should interpret them in context."
    else:
        overall, overall_note = "LOW-MODERATE", "A few results are mildly outside the indicative ranges. Keep an eye on them and discuss any concerns with a doctor."

    return {
        "findings": findings,
        "abnormal": abnormal,
        "overall": overall,
        "overall_note": overall_note,
        "recommendations": _lifestyle(findings),
        "parameter_count": len(findings),
        "abnormal_count": len(abnormal),
    }


def _format_range(low, high) -> str:
    if low is not None and high is not None:
        return f"{low:g} – {high:g}"
    if low is not None:
        return f"≥ {low:g}"
    if high is not None:
        return f"≤ {high:g}"
    return "—"
