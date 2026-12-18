"""Build the online demo's seed (backend/seed/) on a normal machine: prepare each city with the real backend, store a few forecasts,
then copy the result into seed/sites/<slug>/. Run from backend/:  python scripts/build_seed.py --work <empty scratch dir> [slug ...]

Aditya: added so the demo's prepared sites can be rebuilt (e.g. to move the data date forward) with one command. Cities run one after
another because site setup already uses every CPU core but one. Each takes about 6 minutes.
"""
import argparse, datetime as dt, json, os, shutil, subprocess, sys, time, urllib.request
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
SEED = BACKEND / "seed"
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


def build(slug, name, lat, lon, work):
    data = work / slug / "data"
    env = {**os.environ, "WINDKRAFT_DATA_DIR": str(data), "WINDKRAFT_MODELS_DIR": str(work / slug / "models"),
           "WINDKRAFT_REPORTS_DIR": str(work / slug / "reports"), "WINDKRAFT_DEMO_MODE": "false"}
    p = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT)], cwd=BACKEND, env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                call("GET", "/api/health")
                break
            except Exception:
                time.sleep(1)
        if not wait(call("PUT", "/api/site", {"latitude": lat, "longitude": lon, "name": name})["job"]["id"], f"{slug} setup"):
            return False
        latest = dt.date.fromisoformat(call("GET", "/api/site")["forecast_dates"]["latest_date"])
        for back in (7, 30):
            d = (latest - dt.timedelta(days=back)).isoformat()
            if not wait(call("POST", "/api/site/forecast", {"origin": d})["id"], f"{slug} forecast {d}"):
                return False
        print(slug, "stored forecasts:", call("GET", "/api/site")["forecast_origins_cached"], flush=True)
    finally:
        p.terminate()
        p.wait(30)
    out = SEED / "sites" / slug
    shutil.rmtree(out, ignore_errors=True)
    (out / "site").mkdir(parents=True)
    shutil.copy2(data / "windkraft.db", out / "windkraft.db")
    for f in (data / "site").iterdir():
        if f.name not in SKIP:
            shutil.copy2(f, out / "site" / f.name)
    return True


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True, type=Path, help="scratch folder for the temporary data (outside the repo)")
    ap.add_argument("slugs", nargs="*", help="only these cities (default: all)")
    a = ap.parse_args()
    failed = [c[0] for c in CITIES if (not a.slugs or c[0] in a.slugs) and not build(*c, a.work)]
    built = [c for c in CITIES if (SEED / "sites" / c[0] / "windkraft.db").exists()]
    SEED.mkdir(exist_ok=True)
    (SEED / "sites.json").write_text(json.dumps([{"slug": s, "name": n, "latitude": la, "longitude": lo} for s, n, la, lo in built], indent=1), encoding="utf-8")
    print("seed sites:", [c[0] for c in built], "failed:", failed, flush=True)
    sys.exit(1 if failed else 0)
