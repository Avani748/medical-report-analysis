"""MedReport AI - AI-Based Medical Report Analysis (Streamlit UI).

Run:  python -m streamlit run app.py
"""

from __future__ import annotations

import html
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pandas as pd
import streamlit as st

from core import storage
from core.analyzer import analyze_text
from core.ocr import extract_text

st.set_page_config(
    page_title="MedReport AI",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)

storage.init_db()
storage.ensure_demo_user()

SAMPLE = """LABORATORY REPORT - SAMPLE DATA
Report date: 2026-11-20

COMPLETE BLOOD COUNT
Hemoglobin: 10.8 g/dL
RBC Count: 3.9 million/µL
WBC Count: 7,200 /µL
Platelets: 210,000 /µL
Hematocrit: 33 %

LIPID PROFILE
Total Cholesterol: 238 mg/dL
LDL Cholesterol: 158 mg/dL
HDL Cholesterol: 38 mg/dL
Triglycerides: 190 mg/dL

METABOLIC
Fasting Glucose: 126 mg/dL
HbA1c: 6.4 %

LIVER FUNCTION
SGOT (AST): 32 U/L
SGPT (ALT): 48 U/L

KIDNEY FUNCTION
Creatinine: 1.1 mg/dL
Urea: 28 mg/dL

VITAMINS
Vitamin D: 18 ng/mL
"""

STATUS_COLOR = {"NORMAL": "#1a9850", "LOW": "#2166ac", "HIGH": "#d73027"}
STATUS_ICON = {"NORMAL": "🟢", "LOW": "🔵", "HIGH": "🔴"}


for key, default in {
    "user": None, "result": None, "raw": "", "source": "", "filename": "", "nav": "Analyze Report",
}.items():
    if key not in st.session_state:
        st.session_state[key] = default


# --------------------------------------------------------------------------
# Sidebar : authentication + navigation
# --------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🩺 MedReport AI")
    st.caption("AI-Based Medical Report Analysis")
    st.divider()

    if st.session_state.user is None:
        mode = st.radio("Account", ["Login", "Register"], horizontal=True)
        username = st.text_input("Username", key="auth_user")
        password = st.text_input("Password", type="password", key="auth_pass")

        if mode == "Login":
            if st.button("Sign in", use_container_width=True, type="primary"):
                user = storage.login_user(username, password)
                if user:
                    st.session_state.user = user
                    st.rerun()
                else:
                    st.error("Invalid username or password.")
        else:
            if st.button("Create account", use_container_width=True, type="primary"):
                ok, msg = storage.add_user(username, password)
                (st.success if ok else st.error)(msg)

        st.markdown("---")
        if st.button("Continue as demo user", use_container_width=True):
            st.session_state.user = storage.login_user("demo", "demo1234")
            st.rerun()
        st.caption("Demo login: **demo** / **demo1234**")
    else:
        st.success(f"Signed in as **{st.session_state.user['username']}**")
        st.session_state.nav = st.radio(
            "Navigate",
            ["Analyze Report", "History", "Dashboard"],
        )
        if st.button("Sign out", use_container_width=True):
            st.session_state.user = None
            st.session_state.result = None
            st.rerun()

    st.divider()
    st.caption("Educational decision-support tool. Not a medical diagnosis.")


# --------------------------------------------------------------------------
# Landing page for signed-out visitors
# --------------------------------------------------------------------------
if st.session_state.user is None:
    st.title("AI-Based Medical Report Analysis")
    st.markdown(
        "A web application that reads a medical report (PDF or image), extracts the health "
        "parameters, compares them with reference ranges, explains the results in simple "
        "language, keeps a history, and shows health trends on a dashboard."
    )
    st.markdown("#### What it does")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.info("**1. Read the report**\n\nOCR for scans and images; text layer for PDFs.")
    with c2:
        st.info("**2. Understand the results**\n\nPlain-language explanations and flagged values.")
    with c3:
        st.info("**3. Track over time**\n\nSaved history and interactive trend charts.")
    st.warning("This system supports informed discussion with a clinician — it does not replace professional medical advice.")
    st.info("Sign in, or use **Continue as demo user** in the sidebar, to try it.")
    st.stop()


UID = st.session_state.user["id"]
NAV = st.session_state.nav


# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------
def build_html_report(raw: str, result: dict, source: str, filename: str) -> str:
    rows = ""
    for f in result["findings"]:
        color = STATUS_COLOR.get(f["status"], "#333")
        rows += (
            "<tr>"
            f"<td>{html.escape(f['parameter'])}</td>"
            f"<td>{f['value']:g} {html.escape(f['unit'])}</td>"
            f"<td>{html.escape(f['reference'])}</td>"
            f"<td style='color:{color};font-weight:bold'>{f['status']}</td>"
            f"<td>{html.escape(f['message'])}</td>"
            "</tr>"
        )
    tips = "".join(f"<li>{html.escape(t)}</li>" for t in result["recommendations"])
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>MedReport AI Report</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:32px;color:#222}}
h1{{color:#0b6e6e}} table{{border-collapse:collapse;width:100%;margin-top:18px}}
th,td{{border:1px solid #ccc;padding:8px;text-align:left;font-size:14px}}
th{{background:#eef6f6}} .banner{{padding:12px;border-radius:8px;background:#eef6f6}}
small{{color:#666}}
</style></head><body>
<h1>🩺 MedReport AI — Report Analysis</h1>
<p><small>Source: {html.escape(filename)} · Extraction: {html.escape(source)}</small></p>
<div class="banner"><strong>Overall:</strong> {html.escape(result['overall'])} — {html.escape(result['overall_note'])}</div>
<p>Parameters detected: {result['parameter_count']} · Flagged: {result['abnormal_count']}</p>
<table><tr><th>Parameter</th><th>Value</th><th>Reference</th><th>Status</th><th>Interpretation</th></tr>{rows}</table>
<h3>General suggestions</h3><ul>{tips}</ul>
<p><small>Reference ranges are indicative adult values. This is an educational decision-support
report, not a diagnosis. Consult a qualified healthcare professional.</small></p>
</body></html>"""


def show_findings(findings):
    for f in findings:
        icon = STATUS_ICON.get(f["status"], "⚪")
        label = f"{icon} {f['parameter']} — {f['value']:g} {f['unit']} · {f['status']}"
        with st.expander(label):
            st.write(f"**Reference range:** {f['reference']} {f['unit']}")
            st.write(f"**What it is:** {f['about']}")
            st.write(f"**What this may mean:** {f['message']}")
            st.caption(f"Category: {f['category']} · Severity: {f['severity']}/3")


def all_result_rows():
    rows = []
    for rep in storage.get_reports(UID):
        _, results = storage.get_report(rep["id"], UID)
        for r in results:
            rows.append({
                "date": rep["report_date"],
                "parameter": r["parameter"],
                "value": r["value"],
                "unit": r["unit"],
                "status": r["status"],
                "category": r["category"],
            })
    return rows


# --------------------------------------------------------------------------
# Page 1 : Analyze
# --------------------------------------------------------------------------
if NAV == "Analyze Report":
    st.title("🔬 Analyze a Medical Report")
    st.caption(
        "Upload a PDF or image of a lab report, or paste its text. The system extracts known "
        "health parameters, compares them with indicative ranges and explains the results."
    )
    st.warning("⚠️ Educational decision-support only — this is not a medical diagnosis.", icon="⚠️")

    left, right = st.columns([2, 1])
    with left:
        uploaded = st.file_uploader(
            "Upload report (PDF, PNG, JPG, WEBP or TXT)",
            type=["pdf", "png", "jpg", "jpeg", "webp", "txt"],
        )
    with right:
        st.markdown("**No file handy?**")
        if st.button("Load sample report"):
            st.session_state.paste_area = SAMPLE
            st.session_state.result = None
            st.rerun()
        if st.button("Clear all"):
            st.session_state.paste_area = ""
            st.session_state.result = None
            st.rerun()

    paste = st.text_area("Or paste report text here", height=190, key="paste_area")

    if st.button("Analyze Report", type="primary"):
        if uploaded is not None:
            with st.spinner("Reading the uploaded file…"):
                raw, source = extract_text(uploaded.name, uploaded.getvalue())
            filename = uploaded.name
        elif paste and paste.strip():
            raw, source = paste, "Pasted text"
            filename = "pasted_report.txt"
        else:
            st.warning("Please upload a file or paste some text first.")
            st.stop()

        if not raw or not raw.strip():
            st.error("No text could be extracted. Try a clearer image or paste the text manually.")
        else:
            with st.spinner("Analyzing parameters…"):
                result = analyze_text(raw)
            st.session_state.result = result
            st.session_state.raw = raw
            st.session_state.source = source
            st.session_state.filename = filename

    if st.session_state.result:
        res = st.session_state.result
        st.divider()
        st.subheader("Analysis result")

        banner = f"**{res['overall']}** — {res['overall_note']}"
        if res["overall"] == "HIGH":
            st.error(banner)
        elif res["overall"] in ("MODERATE", "LOW-MODERATE"):
            st.warning(banner)
        elif res["overall"] == "NO DATA":
            st.info(banner)
        else:
            st.success(banner)

        m1, m2, m3 = st.columns(3)
        m1.metric("Parameters detected", res["parameter_count"])
        m2.metric("Flagged results", res["abnormal_count"])
        m3.metric("Overall assessment", res["overall"])

        with st.expander("View extracted text"):
            st.text(st.session_state.raw)
            st.caption(f"Extraction method: {st.session_state.source}")

        st.markdown("#### Parameter-by-parameter")
        if res["findings"]:
            show_findings(res["findings"])
        else:
            st.info("No known parameters were recognised in this text.")

        st.markdown("#### General suggestions")
        for tip in res["recommendations"]:
            st.write(f"- {tip}")

        st.divider()
        report_html = build_html_report(
            st.session_state.raw, res, st.session_state.source, st.session_state.filename
        )
        b1, b2 = st.columns(2)
        with b1:
            st.download_button(
                "⬇️ Download analysis report (HTML)",
                data=report_html.encode("utf-8"),
                file_name="medreport_analysis.html",
                mime="text/html",
                use_container_width=True,
            )
        with b2:
            if st.button("💾 Save to my history", use_container_width=True):
                rid = storage.save_analysis(
                    UID, st.session_state.filename, st.session_state.source,
                    st.session_state.raw, res,
                )
                st.success(f"Saved as record #{rid}. View it under History.")


# --------------------------------------------------------------------------
# Page 2 : History
# --------------------------------------------------------------------------
elif NAV == "History":
    st.title("📚 Analysis History")
    reports = storage.get_reports(UID)
    if not reports:
        st.info("No saved analyses yet. Analyze a report and click **Save to my history**.")
    else:
        labels = [
            f"{r['report_date']} · {r['filename']} · {r['overall']} · {r['abnormal_count']} flagged"
            for r in reports
        ]
        idx = st.selectbox("Select a saved report", range(len(reports)), format_func=lambda i: labels[i])
        rep, results = storage.get_report(reports[idx]["id"], UID)
        if rep:
            st.caption(f"Extraction: {rep['source']} · Saved {rep['created_at']}")
            st.markdown(f"**Overall:** {rep['overall']} — {rep['overall_note']}")
            show_findings([
                {
                    "parameter": r["parameter"], "value": r["value"], "unit": r["unit"],
                    "status": r["status"], "reference": r["reference"],
                    "about": "", "message": r["message"], "category": r["category"],
                    "severity": r["severity"],
                }
                for r in results
            ])
            with st.expander("View original extracted text"):
                st.text(rep["raw_text"])


# --------------------------------------------------------------------------
# Page 3 : Dashboard
# --------------------------------------------------------------------------
else:
    st.title("📊 Health Dashboard")
    rows = all_result_rows()
    reports = storage.get_reports(UID)
    if not rows:
        st.info("Save a few analyses first — charts appear here once you have data.")
    else:
        df = pd.DataFrame(rows)
        a, b, c, d = st.columns(4)
        a.metric("Reports analysed", len(reports))
        b.metric("Parameters read", len(df))
        c.metric("Flagged results", int((df["status"] != "NORMAL").sum()))
        d.metric("Distinct parameters", df["parameter"].nunique())

        cc1, cc2 = st.columns(2)
        with cc1:
            st.markdown("#### Results by status")
            sc = df["status"].value_counts().rename_axis("status").reset_index(name="count").set_index("status")
            st.bar_chart(sc)
        with cc2:
            st.markdown("#### Findings by category")
            cat = df[df["status"] != "NORMAL"]["category"].value_counts().rename_axis("category").reset_index(name="count").set_index("category")
            if cat.empty:
                st.info("No flagged results to chart.")
            else:
                st.bar_chart(cat)

        st.markdown("#### Parameter trend over time")
        params = sorted(df["parameter"].unique())
        chosen = st.selectbox("Choose a parameter", params)
        trend = (
            df[df["parameter"] == chosen]
            .groupby("date", as_index=False)["value"]
            .mean()
            .sort_values("date")
        )
        if len(trend) < 2:
            st.info("At least two saved reports with this parameter are needed for a trend line.")
            st.dataframe(trend, use_container_width=True)
        else:
            st.line_chart(trend.set_index("date")["value"])
            st.caption(f"Values shown in the unit recorded for {chosen}.")

st.divider()
st.caption(
    "MedReport AI · Indicative adult reference ranges · Educational use only · "
    "Always consult a qualified healthcare professional."
)
