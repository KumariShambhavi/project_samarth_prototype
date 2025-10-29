
# Project Samarth - Prototype (Deliverable)

This is a minimal, self-contained prototype for **Project Samarth** — an intelligent Q&A system over Indian agriculture and climate datasets.
It is designed to be easy to run locally without external DB ports or complex setup (uses SQLite).

## What is included
- `backend/` - FastAPI server that serves:
  - ingestion endpoint to load included sample CSVs into SQLite
  - REST endpoints to query rainfall and crop production aggregates and a simple `/ask` wrapper
  - serves the frontend static files
- `data/` - small sample CSVs (representative slices). Replace these with full datasets from data.gov.in in `ingestion/fetch_data.py`
- `frontend/` - Single-page chat UI (HTML + JS) that talks to the backend
- `project_samarth_prototype.zip` - this archive

## Run locally (fastest)
1. Ensure Python 3.10+ is installed.
2. Create a virtual env and activate it:
   ```bash
   python -m venv venv
   source venv/bin/activate   # on Windows use `venv\Scripts\activate`
   pip install -r requirements.txt
   ```
3. Load the sample data into the local SQLite DB:
   ```bash
   python backend/ingest.py
   ```
   This creates `backend/data.db` containing two tables: `rainfall_annual` and `crop_production`.
4. Start the API:
   ```bash
   uvicorn backend.app:app --reload --host 0.0.0.0 --port 8000
   ```
5. Open `http://localhost:8000` in your browser to use the UI.

## Notes
- The included CSVs are small, synthetic/representative samples to make the demo robust and self-contained. For real deployment, replace `data/rainfall_annual.csv` and `data/crop_production.csv` with full datasets from data.gov.in and update `backend/ingest.py` to fetch programmatically.
- All numeric answers returned by the backend include a `sources` field with dataset page links (catalog pages on data.gov.in) and retrieval timestamps.
- This prototype uses **SQLite** to avoid external DB ports or setup issues. You can swap to Postgres/PostGIS when scaling up.

## References (datasets used as sources in this prototype)
- District-wise crop production catalog (example): https://www.data.gov.in/resource/district-wise-season-wise-crop-production-statistics-1997
- Rainfall in India (IMD example): https://www.data.gov.in/catalog/rainfall-india

