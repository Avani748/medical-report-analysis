@echo off
cd /d "%~dp0"
echo Starting MedReport AI...
python -c "import streamlit" >nul 2>nul
if %errorlevel%==0 (
  python -m streamlit run app.py --server.port 8501
) else (
  "C:\Python314\python.exe" -m streamlit run app.py --server.port 8501
)
pause
