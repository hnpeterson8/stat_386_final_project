import requests
from pathlib import Path

raw_dir = Path("data/raw")
raw_dir.mkdir(parents=True, exist_ok=True)

for year in range(2020, 2026):
    url = f"https://air.utah.gov/dataarchive/{year}-PM2.5.csv"

    response = requests.get(url, timeout=60)
    response.raise_for_status()

    filepath = raw_dir / f"{year}-PM2.5.csv"
    filepath.write_bytes(response.content)

    print(f"Saved: {filepath}")