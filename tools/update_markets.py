"""Refresh data/markets/*.csv from FRED (Federal Reserve Bank of St. Louis). Keeps the old file if a download fails."""
import csv, io, pathlib, subprocess, sys
OUT = pathlib.Path(__file__).resolve().parent.parent / "data/markets"
SERIES = {"brent": "DCOILBRENTEU", "gasoline": "GASREGW", "vix": "VIXCLS", "sp500": "SP500"}
bad = 0
OUT.mkdir(parents=True, exist_ok=True)
for name, sid in SERIES.items():
    try:
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd=2026-01-01"
        # FRED stalls Python's HTTP client, so use curl.
        raw = subprocess.run(["curl", "-sfL", "-m", "30", "--retry", "2", url], capture_output=True, text=True, check=True).stdout
        rows = [(r[0], float(r[1])) for r in list(csv.reader(io.StringIO(raw)))[1:] if len(r) > 1 and r[1] not in ("", ".")]
        if len(rows) < 20:
            raise ValueError(f"only {len(rows)} rows")
        (OUT / f"{name}.csv").write_text("date,value\n" + "".join(f"{d},{v:g}\n" for d, v in rows))
        print(f"{name}: {len(rows)} rows to {rows[-1][0]} ({rows[-1][1]:g})")
    except Exception as e:
        bad += 1
        print(f"{name}: kept previous data ({e})", file=sys.stderr)
sys.exit(1 if bad == len(SERIES) else 0)
