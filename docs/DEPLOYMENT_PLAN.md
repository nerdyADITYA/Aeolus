# Aeolus deployment plan (Vercel + Render, free tier)

**Target:** React frontend on **Vercel** (Hobby, free), FastAPI backend on **Render** (free web service). Nothing else.

**What gets deployed is a read-only demo of a precomputed site.** Render's free tier (0.1 CPU, 512 MB RAM, no persistent disk, sleeps when idle) cannot train the models, so five Gujarat cities (Ahmedabad, Vadodara, Rajkot, Surat, Bhuj) are prepared once on a normal machine and their data is committed in `backend/seed/`; a **Demo site** dropdown at the top switches between them. The online server only shows it. A banner at the top of the page says so, and the buttons that would need training (Prepare site, Run forecast, Refresh data, Apply settings) are switched off.

## 1. How it works

```
Browser --> Vercel (static React build, vercel.json rewrite)
                |  /api/*  (proxied)
                v
            Render free web service (FastAPI, WINDKRAFT_DEMO_MODE=true)
                |  on start: copies backend/seed/ into its (temporary) data folder
                v
            SQLite + Parquet of the precomputed site  (read only)
```

| Piece | What it does |
|---|---|
| `WINDKRAFT_DEMO_MODE=true` | The backend refuses every `POST`, `PUT`, `PATCH` and `DELETE` with a 403 "read-only" message, copies `backend/seed/` into an empty data folder on start, and reports `demo: true` in `/api/health`. |
| `backend/seed/` | `sites.json` (the list) and `sites/<city>/` (database, cleaned data, reports, stored forecasts for that city). Rebuilt on your own machine whenever you want fresher results (section 5). |
| `?site=<city>` | Every API call from the page carries the chosen city; the backend reads that city's folder per request (unknown names fall back to the first city). `GET /api/sites` lists them. |
| Frontend banner | Appears only when `/api/health` says `demo: true`: "Demo only. This live site shows a precomputed site ... deployed on the free tiers of Vercel and Render". |
| `frontend/vercel.json` | Proxies `/api/*` to the Render URL, so the browser sees one origin (no CORS setup). |

Free-tier behaviour to expect: the Render service **sleeps after about 15 minutes idle**, so the first visit after a pause takes around a minute to wake it. The disk is temporary, which does not matter here because the demo only reads and the seed is copied again on every start.

## 2. Backend on Render

Easiest: **New > Blueprint**, pick the repo. It reads [`render.yaml`](../render.yaml). To fill the manual form instead:

| Setting | Value |
|---|---|
| Name | `aeolus-api` (the URL becomes `https://aeolus-api.onrender.com`; keep it in step with `frontend/vercel.json`) |
| Language / Branch | Python 3 / `main` |
| Root directory | `backend` |
| Build command | `pip install -r requirements-tested.txt` |
| Start command | `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1 --proxy-headers --forwarded-allow-ips='*'` |
| Instance type | Free |
| Health check path (Advanced) | `/api/health` |
| Env `PYTHON_VERSION` | `3.13.5` (`turbine-models` does not install on Python 3.14) |
| Env `WINDKRAFT_DEMO_MODE` | `true` |

No disk and no other variables are needed. Check `https://<service>.onrender.com/api/health`: it should show `status: ok` and `demo: true`.

## 3. Frontend on Vercel

Import the same repo (Add New > Project) with **Root Directory** `frontend`. The Vite preset, `npm run build` and `dist` are detected; Node 22 is requested by `frontend/package.json`. If Render gave the service a different URL, change the host in [`frontend/vercel.json`](../frontend/vercel.json) first. No environment variables are needed.

## 4. Rollout steps

1. Rotate the NREL key and remove `inputs.txt` from the repo (section 6). Commit and push everything, including `backend/seed/`.
2. Create the Render service (section 2) and wait for the deploy to go green. First start may take a minute.
3. Open `/api/health` on the Render URL and confirm `demo: true`.
4. Deploy the frontend on Vercel (section 3).
5. Open the Vercel URL: the banner is shown, the site is already "ready" with a forecast, the model-quality pages and the 3D turbine page work, and the action buttons are disabled.

## 5. Refreshing the demo data

The demo shows the day it was prepared (the newest 5 days of the archive are left out on purpose, so the data ends about 5 days before the build). To update it, from `backend/` run `python scripts/build_seed.py --work <empty scratch folder>` (about 6 minutes per city, about 30 for all five; add city names such as `surat` to rebuild only those). It prepares each city with the real backend, stores forecasts for the latest date and 7 and 30 days earlier, and rewrites `backend/seed/`. Commit and push; Render redeploys on its own. To add a city, add a line to `CITIES` in that script.

### Automatic daily update

`.github/workflows/daily-update.yml` (GitHub Actions, free) runs every day at 03:30 UTC. For each city it pulls the newest archive data, trains a fresh model with the new cutoff, stores the forecast for the newest forecast date and commits `backend/seed/`; Render then redeploys by itself. It uses `python scripts/build_seed.py --update`, which reuses each city's tuned settings and evaluation tables (about a minute per city) and keeps the 10 newest stored forecasts. The page shows an "evaluation stale" badge afterwards, because the data is newer than the evaluation; a full rebuild clears it. Run it by hand from the repo's **Actions** tab (**Run workflow**, mode `update` or `full`). The forecast date still trails today by about 5 days, because the archive does.

Things to know: the workflow only runs once it is on GitHub's default branch; it needs the repo setting **Actions > Workflow permissions > Read and write**; a protected `main` branch would block its push; each day adds roughly 2-3 MB to the git history; Vercel also rebuilds on every push.

## 6. Risks and limits

- **Read-only on purpose.** Visitors can pick one of the prepared cities, but cannot choose another location, turbine settings or new forecast dates; they can only open the stored forecasts.
- **Committed secret.** `inputs.txt` is tracked in git and holds an NREL API key. Rotate it and remove the file **before** connecting a hosted repo; the old key stays in git history, so treat it as exposed.
- **Seed contents.** `backend/seed/` is generated data (weather reanalysis for five locations plus model results). Check you are happy to publish it before pushing.
- **Cold starts and the 512 MB limit.** Locally the demo server used about 280 MB after every read endpoint had been called once (Windows, Python 3.14), inside the 512 MB limit. It has not been measured on Render itself; if it restarts with an out-of-memory message in the logs, tell me.
- **Open-Meteo comparison chart.** It calls Open-Meteo live from the server, so it needs outbound internet (Render allows it) and can show a message if Open-Meteo is slow.
- **Going beyond a demo** (live setup and forecasts) needs a paid Render instance with a persistent disk (about 2 GB RAM and 1 CPU or more, and `WINDKRAFT_PARALLEL_WORKERS` set to the CPU count); remove `WINDKRAFT_DEMO_MODE` for that.

## 7. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Build fails on `turbine-models` | Python 3.14 | Set `PYTHON_VERSION` to a 3.13 release |
| Page says "No site yet" and the Prepare button is disabled | `backend/seed/` is missing from the repo, so there was nothing to copy | Build and commit the seed (section 5) |
| Browser shows "Cannot reach the backend" | Service asleep, wrong rewrite host, or the service is down | Wait a minute and reload; test the Render URL directly; recheck `vercel.json` |
| No banner | Backend not in demo mode | Set `WINDKRAFT_DEMO_MODE=true` on Render and redeploy |
