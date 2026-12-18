"""Build the online demo's seed (backend/seed/) on a normal machine: prepare each city with the real backend, store a few forecasts,
then copy the result into seed/sites/<slug>/. Run from backend/:  python scripts/build_seed.py --work <empty scratch dir> [slug ...]

Aditya: added so the demo's prepared sites can be rebuilt (e.g. to move the data date forward) with one command. Cities run one after
another because site setup already uses every CPU core but one. Each takes about 6 minutes.

--update (the daily scheduled job, .github/workflows/daily-update.yml): instead of a full rebuild, take each city's existing seed, pull the
newer archive data and train a fresh model at the new cutoff for the new forecast date. The tuned settings and the evaluation tables are kept
(they are only recomputed by a full rebuild), so a city takes about a minute, not six.
"""
import argparse, contextlib, datetime as dt, json, os, shutil, sqlite3, subprocess, sys, time, urllib.request
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
SEED = BACKEND / "seed"      # --seed overrides it (used to test the update on a copy)
KEEP_FORECASTS = 10          # --update keeps the newest stored forecasts per city, so the date chips do not grow forever
PORT = 8198
BASE = f"http://127.0.0.1:{PORT}"
# the first city is the demo's default
CITIES = [
    ("ahmedabad", "Ahmedabad", 23.0225, 72.5714),
    ("vadodara", "Vadodara", 22.3072, 73.1812),
    ("rajkot", "Rajkot", 22.3039, 70.8022),
    ("surat", "Surat", 21.1702, 72.8311),
    ("bhuj", "Bhuj", 23.2420, 69.6669),
]
SKIP = {"raw.csv", "report.md"}      # nothing in the online demo reads these (raw.csv is 1.4 MB)


def call(method, path, body=None):
    req = urllib.request.Request(BASE + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def wait(job_id, label):
    t = time.time()
    while True:
        j = call("GET", f"/api/jobs/{job_id}")
        if j["status"] in ("done", "failed"):
            print(label, j["status"], round(time.time() - t), "s", j.get("error") or "", flush=True)
            return j["status"] == "done"
        time.sleep(5)


@contextlib.contextmanager
def serve(data, work):
    """The real backend (not demo mode) on `data`, stopped on exit."""
    env = {**os.environ, "WINDKRAFT_DATA_DIR": str(data), "WINDKRAFT_MODELS_DIR": str(work / "models"),
           "WINDKRAFT_REPORTS_DIR": str(work / "reports"), "WINDKRAFT_DEMO_MODE": "false"}
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT)], cwd=BACKEND, env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                call("GET", "/api/health")
                break
            except Exception:
                time.sleep(1)
        yield
    finally:
        p.terminate()
        p.wait(30)


def publish(data, slug):
    """Copy a prepared data folder into seed/sites/<slug>/ (replacing it)."""
    out = SEED / "sites" / slug
    shutil.rmtree(out, ignore_errors=True)
    (out / "site").mkdir(parents=True)
    shutil.copy2(data / "windkraft.db", out / "windkraft.db")
    for f in (data / "site").iterdir():
        if f.name not in SKIP:
            shutil.copy2(f, out / "site" / f.name)


def build(slug, name, lat, lon, work):
    data = work / slug / "data"
    with serve(data, work / slug):
        if not wait(call("PUT", "/api/site", {"latitude": lat, "longitude": lon, "name": name})["job"]["id"], f"{slug} setup"):
            return False
        latest = dt.date.fromisoformat(call("GET", "/api/site")["forecast_dates"]["latest_date"])
        for back in (7, 30):
            d = (latest - dt.timedelta(days=back)).isoformat()
            if not wait(call("POST", "/api/site/forecast", {"origin": d})["id"], f"{slug} forecast {d}"):
                return False
        print(slug, "stored forecasts:", call("GET", "/api/site")["forecast_origins_cached"], flush=True)
    publish(data, slug)
    return True


def update(slug, name, lat, lon, work):
    """Pull newer data and store a forecast for the newest forecast date. Leaves the seed alone if nothing new is available."""
    data = work / slug / "data"
    shutil.rmtree(work / slug, ignore_errors=True)
    shutil.copytree(SEED / "sites" / slug, data)
    with serve(data, work / slug):
        if not wait(call("POST", "/api/site/data/refresh")["id"], f"{slug} refresh"):
            return False
        dates = call("GET", "/api/site")["forecast_dates"]
        if dates["latest_origin_utc"] in call("GET", "/api/site")["forecast_origins_cached"]:
            print(slug, "no newer data than the seed; unchanged", flush=True)
            return True
        if not wait(call("POST", "/api/site/forecast", {"origin": dates["latest_date"]})["id"], f"{slug} forecast {dates['latest_date']}"):
            return False
    with sqlite3.connect(data / "windkraft.db") as db:        # the server is stopped, so the file is free to edit
        db.execute("DELETE FROM forecast_run WHERE id NOT IN (SELECT id FROM forecast_run ORDER BY origin_utc DESC LIMIT ?)", (KEEP_FORECASTS,))
    publish(data, slug)
    return True


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True, type=Path, help="scratch folder for the temporary data (outside the repo)")
    ap.add_argument("--update", action="store_true", help="daily update of the existing seed instead of a full rebuild")
    ap.add_argument("--seed", type=Path, default=SEED, help="seed folder to read and write (default backend/seed)")
    ap.add_argument("slugs", nargs="*", help="only these cities (default: all)")
    a = ap.parse_args()
    SEED = a.seed
    job = update if a.update else build
    failed = [c[0] for c in CITIES if (not a.slugs or c[0] in a.slugs) and not job(*c, a.work)]
    built = [c for c in CITIES if (SEED / "sites" / c[0] / "windkraft.db").exists()]
    SEED.mkdir(exist_ok=True)
    (SEED / "sites.json").write_text(json.dumps([{"slug": s, "name": n, "latitude": la, "longitude": lo} for s, n, la, lo in built], indent=1), encoding="utf-8")
    print("seed sites:", [c[0] for c in built], "failed:", failed, flush=True)
    sys.exit(1 if failed else 0)
