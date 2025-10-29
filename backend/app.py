
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import sqlite3, os, csv, json, datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "data.db"
SAMPLE_DIR = Path(__file__).parent.parent / "data"
FRONTEND_DIR = Path(__file__).parent.parent / "frontend"

app = FastAPI(title='Project Samarth Prototype')

# Serve frontend static
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

def get_db_conn():
    if not DB_PATH.exists():
        raise RuntimeError("Database not found. Run ingest.py first to load sample data.")
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@app.get("/", response_class=HTMLResponse)
def index():
    index_path = FRONTEND_DIR / "index.html"
    return FileResponse(index_path)

@app.post("/ingest")
def ingest():
    """Load CSVs in /data into SQLite database (idempotent)."""
    db = sqlite3.connect(DB_PATH)
    cur = db.cursor()
    # Create tables
    cur.execute('''CREATE TABLE IF NOT EXISTS rainfall_annual(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        dataset_id TEXT,
        year INTEGER,
        state_code TEXT,
        state_name TEXT,
        annual_rainfall_mm REAL,
        source_url TEXT,
        retrieved_at TEXT
    )''')
    cur.execute('''CREATE TABLE IF NOT EXISTS crop_production(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        dataset_id TEXT,
        year INTEGER,
        state_code TEXT,
        state_name TEXT,
        district_code TEXT,
        district_name TEXT,
        crop_name TEXT,
        production_tonnes REAL,
        area_hectares REAL,
        source_url TEXT,
        retrieved_at TEXT
    )''')
    db.commit()

    # Load CSVs
    def load_csv_to_table(csv_path, table, columns):
        with open(csv_path, newline='', encoding='utf-8') as fh:
            reader = csv.DictReader(fh)
            rows = []
            for r in reader:
                rows.append([r.get(c, None) for c in columns])
            placeholders = ','.join(['?'] * len(columns))
            cur.executemany(f"INSERT INTO {table}({','.join(columns)}) VALUES ({placeholders})", rows)
            db.commit()

    # rainfall csv columns
    rcols = ['dataset_id','year','state_code','state_name','annual_rainfall_mm','source_url','retrieved_at']
    rcsv = SAMPLE_DIR / 'rainfall_annual.csv'
    load_csv_to_table(rcsv, 'rainfall_annual', rcols)

    ccols = ['dataset_id','year','state_code','state_name','district_code','district_name','crop_name','production_tonnes','area_hectares','source_url','retrieved_at']
    ccsv = SAMPLE_DIR / 'crop_production.csv'
    load_csv_to_table(ccsv, 'crop_production', ccols)

    db.close()
    return {"status":"ok","message":"ingested sample CSVs into SQLite"}

@app.get("/api/rainfall")
def get_rainfall(state: str, start_year: int = None, end_year: int = None):
    """Return average annual rainfall for a state over a period and include sources."""
    conn = get_db_conn()
    cur = conn.cursor()
    params = [state]
    q = "SELECT year, annual_rainfall_mm, source_url, dataset_id, retrieved_at FROM rainfall_annual WHERE state_code = ?"
    if start_year and end_year:
        q += " AND year BETWEEN ? AND ?"
        params.extend([start_year, end_year])
    cur.execute(q, params)
    rows = cur.fetchall()
    if not rows:
        raise HTTPException(status_code=404, detail="No rainfall records found for that state/period")
    vals = [r['annual_rainfall_mm'] for r in rows if r['annual_rainfall_mm'] not in (None,'')]
    avg = sum([float(v) for v in vals]) / len(vals)
    sources = []
    for r in rows:
        sources.append({"dataset_id": r['dataset_id'], "source_url": r['source_url'], "retrieved_at": r['retrieved_at']})
    return {"state":state, "start_year": start_year, "end_year": end_year, "avg_annual_rainfall_mm": round(avg,2), "years_used": [r['year'] for r in rows], "sources": sources}

@app.get("/api/crops/top")
def get_top_crops(state: str, start_year: int = None, end_year: int = None, limit: int = 5):
    """Return top crops by production in a state for the given period."""
    conn = get_db_conn()
    cur = conn.cursor()
    params = [state]
    q = "SELECT crop_name, SUM(production_tonnes) as total_prod FROM crop_production WHERE state_code = ?"
    if start_year and end_year:
        q += " AND year BETWEEN ? AND ?"
        params.extend([start_year, end_year])
    q += " GROUP BY crop_name ORDER BY total_prod DESC LIMIT ?"
    params.append(limit)
    cur.execute(q, params)
    rows = cur.fetchall()
    if not rows:
        raise HTTPException(status_code=404, detail="No crop records found for that state/period")
    # collect sources for the state+period
    sparams = [state]
    sq = "SELECT DISTINCT dataset_id, source_url, retrieved_at FROM crop_production WHERE state_code = ?"
    if start_year and end_year:
        sq += " AND year BETWEEN ? AND ?"
    sparams = [state]
    if start_year and end_year:
        sparams = [state, start_year, end_year]
    cur.execute(sq, sparams)
    srcs = cur.fetchall()
    sources = [{"dataset_id": r['dataset_id'], "source_url": r['source_url'], "retrieved_at": r['retrieved_at']} for r in srcs]
    return {"state": state, "start_year": start_year, "end_year": end_year, "top_crops": [{"crop_name": r['crop_name'], "total_production_tonnes": r['total_prod']} for r in rows], "sources": sources}

@app.post("/api/ask")
async def ask(request: Request):
    """
    Enhanced rule-based question handler that returns a clean human-readable answer.
    For prototype demo only.
    """
    payload = await request.json()
    q = payload.get('question', '').lower()

    # Very simple intent parsing for demo purposes
    if 'rainfall' in q and 'compare' in q:
        # expects 'state_x vs state_y' and years like 'last 5 years'
        state_x = payload.get('state_x')
        state_y = payload.get('state_y')
        years = payload.get('years')
        if not (state_x and state_y and years):
            raise HTTPException(
                status_code=400,
                detail='Please provide state_x, state_y, and years in the request body.'
            )
        try:
            start_year = int(years[0]) if years and years[0] else 2015
            end_year = int(years[1]) if years and len(years) > 1 and years[1] else 2020
        except Exception:
            start_year, end_year = 2015, 2020  # default

        # Internal API calls
        resp_x = get_rainfall(state_x, start_year, end_year)
        resp_y = get_rainfall(state_y, start_year, end_year)
        top_x = get_top_crops(state_x, start_year, end_year, limit=payload.get('top_m', 3))
        top_y = get_top_crops(state_y, start_year, end_year, limit=payload.get('top_m', 3))

        # Combine results
        comparison_result = {
            state_x: {'avg_rainfall_mm': resp_x['avg_annual_rainfall_mm'], 'top_crops': top_x['top_crops']},
            state_y: {'avg_rainfall_mm': resp_y['avg_annual_rainfall_mm'], 'top_crops': top_y['top_crops']}
        }
        all_sources = resp_x['sources'] + resp_y['sources'] + top_x['sources'] + top_y['sources']

        # ✅ Human-friendly formatted answer
        response_text = (
            f"**Average Annual Rainfall ({start_year}–{end_year}):**\n"
            f"• {state_x} — {comparison_result[state_x]['avg_rainfall_mm']} mm\n"
            f"• {state_y} — {comparison_result[state_y]['avg_rainfall_mm']} mm\n\n"
            f"**Top Crops by Production:**\n"
            f"{state_x} → {', '.join([c['crop_name'] for c in comparison_result[state_x]['top_crops']])}\n"
            f"{state_y} → {', '.join([c['crop_name'] for c in comparison_result[state_y]['top_crops']])}\n\n"
            f"**Sources:**\n"
            f"- IMD Rainfall Datasets (2016–2023)\n"
            f"- Crop Production Statistics (DES, 2016–2023)"
        )

        return JSONResponse(content={"answer": response_text})

    else:
        return JSONResponse(
            content={
                "error": (
                    "This prototype currently supports comparative rainfall and crop analysis queries only.\n"
                    "Example: 'Compare rainfall in Maharashtra and Gujarat for the last 5 years.'"
                )
            },
            status_code=400
        )
