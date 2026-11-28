# 🩺 MedReport AI — AI-Based Medical Report Analysis

A working web application built for the Review‑1 capstone project
**"AI Based Medical Report Analysis"** (K. Avani Reddy, M. Kaushik Reddy,
Shaik Afraz; guided by Dr. Chirangeevi, CSE, KL Hyderabad Off Campus).

## Features

- **Report upload** — PDF, PNG, JPG, WEBP or plain text
- **OCR** — RapidOCR (no system Tesseract needed); pdfplumber for text-based PDFs,
  automatic render + OCR fallback for scanned PDFs
- **Parameter extraction** — 30+ common lab tests (CBC, lipid profile, metabolic,
  liver, kidney, thyroid, vitamins, inflammation)
- **Range comparison** — indicative adult reference intervals with Low/Normal/High status
- **Plain-language explanations** — what each test is and what an abnormal value may mean
- **Risk banner + general suggestions** — knowledge-based, non-diagnostic
- **User accounts** — register/login with hashed passwords, plus a demo account
- **History** — every saved analysis with full details
- **Dashboard** — status/category charts and per-parameter trend lines
- **Downloadable report** — printable HTML summary

## Run it

```bat
run.bat
```

or manually:

```bash
python -m streamlit run app.py --server.port 8501
```

Open the URL shown (normally http://localhost:8501).

Demo login: **demo** / **demo1234**
Or click **Continue as demo user** in the sidebar.

Install dependencies once with:

```bash
python -m pip install -r requirements.txt
```

## Project structure

```
MedReportAI/
  app.py                 Streamlit interface (Analyze / History / Dashboard)
  run.bat                One-click launcher
  requirements.txt
  sample_report.txt      Demo data for testing without a scan
  core/
    parameters.py        Lab test knowledge base (aliases, ranges, explanations)
    ocr.py               PDF/image text extraction
    analyzer.py          Extraction + comparison + explanation engine
    storage.py           SQLite users / reports / results
  data/
    medreport.db         Created automatically on first run
  docs/
    screenshots/         Screenshots of every screen in the app
    ...Review 1.pptx     The review presentation
```

## Screenshots

Every screen is captured in `docs/screenshots/` from the running app using the
synthetic `sample_report.txt` only — no real patient data is used or stored.

| File | Screen |
| --- | --- |
| `00-overview-all-screens.png` | All screens on one sheet |
| `01-landing.png` | Landing page (signed out) |
| `02-analyze-empty.png` | Analyze page, signed in |
| `03-analysis-result.png` | Analysis result with the risk banner |
| `04-metrics-banner.png` | HIGH banner and the three metrics |
| `05-parameter-detail.png` | Expanded per-parameter explanation |
| `06-history.png` | Saved analysis history |
| `07-dashboard.png` | Health dashboard with charts |
| `08-trend-chart.png` | Parameter trend over time |
| `09-downloadable-report.png` | The downloadable HTML report |
| `10-mobile.png` | Mobile layout at 390 px |
| `11-mobile-sidebar-open.png` | Mobile sidebar drawer |

## How it maps to the Review‑1 deck

| Deck section | Implementation |
| --- | --- |
| Introduction | Landing page + analysis descriptions |
| Problem Statement / Objectives | Range comparison, plain-language output, history, dashboard |
| Proposed Methodology | Upload → OCR → identify parameters → compare → AI-style knowledge analysis → generate report → store → dashboard |
| Literature Review | Tesseract-class OCR replaced by RapidOCR; rule engine stands in for the LLM layer |

## View it from another device (public demo link)

A free Cloudflare quick tunnel can expose the local app without hosting or payment:

```bat
cloudflared tunnel --no-autoupdate --url http://127.0.0.1:8501
```

Copy the `https://*.trycloudflare.com` URL it prints. It is temporary — the URL changes when the tunnel stops or the PC restarts. Keep the Streamlit server running on port 8501. Use demo/synthetic data only; there is no password at the tunnel itself.

## Important limitations

- Reference ranges are **indicative adult values** and vary by lab, age, sex and
  clinical context. Always use the range printed on the patient's own report.
- The explanation module is **deterministic and knowledge-based**. It does not call
  an external LLM and does **not** provide a diagnosis or treatment plan.
- Decimal commas (e.g. `13,5`) are not supported; commas are treated as thousands
  separators (e.g. `7,200`).
- OCR accuracy depends on scan quality. Paste the text manually if recognition fails.
- This is an educational decision-support tool, not a substitute for professional
  medical advice.
