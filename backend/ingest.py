
"""Simple ingestion script to load included CSVs into a local SQLite DB (backend/data.db)"""
import sqlite3, csv, os, pathlib, datetime
ROOT = pathlib.Path(__file__).parent
DB = ROOT / 'data.db'
DATA_DIR = ROOT.parent / 'data'

def ensure_db():
    conn = sqlite3.connect(DB)
    cur = conn.cursor()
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
    conn.commit()
    conn.close()

def load_csv(csv_path, table, columns):
    conn = sqlite3.connect(DB)
    cur = conn.cursor()
    with open(csv_path, newline='', encoding='utf-8') as fh:
        reader = csv.DictReader(fh)
        rows = []
        for r in reader:
            rows.append([r.get(c, None) for c in columns])
        placeholders = ','.join(['?'] * len(columns))
        cur.executemany(f"INSERT INTO {table}({','.join(columns)}) VALUES ({placeholders})", rows)
        conn.commit()
    conn.close()

if __name__ == '__main__':
    print('Creating DB and loading sample CSVs...')
    ensure_db()
    rcols = ['dataset_id','year','state_code','state_name','annual_rainfall_mm','source_url','retrieved_at']
    ccols = ['dataset_id','year','state_code','state_name','district_code','district_name','crop_name','production_tonnes','area_hectares','source_url','retrieved_at']
    load_csv(DATA_DIR / 'rainfall_annual.csv', 'rainfall_annual', rcols)
    load_csv(DATA_DIR / 'crop_production.csv', 'crop_production', ccols)
    print('Done. DB created at', DB)
