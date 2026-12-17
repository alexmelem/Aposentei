# RCA — "Latest changes not visible in PRODUCTION web" (inss-facil-1)

Run investigated: `c3db6a2f-3c6d-4fef-b51e-9509752dd05f` (redeploy, status **success**, image `...customers-app-2@sha256:d37f1ebf...`)
Deployed URL: https://inss-facil-1.emergent.host
Template: `expo_mongo_base_image_eas`, frontend_type=kubernetes.

## TL;DR
The deploy **succeeded** and the **backend image** and the **EAS/OTA mobile bundle** are both fresh (contain the bc241201 work). The problem is the **WEB frontend**: in production the web app is served by FastAPI from a **pre-built static Expo web export committed in the repo at `backend/webapp/`**, and that committed bundle is **STALE**. The deploy pipeline (`Dockerfile.cloudbuild`) does **not** run `expo export --platform web` — it only `COPY . /app` + installs the backend. So every redeploy just re-ships the same old `backend/webapp/` bundle. Redeploying again will NOT help until `backend/webapp/` is regenerated from the current frontend and committed.

## Evidence

### 1. Backend image is FRESH and HAS the new endpoints — OK
- Pulled source of the active run has, in `backend/server.py`:
  - L27090 `@api.get("/office/pendencias")`
  - L27102 `@api.post("/office/panorama/relatorio-link")`
- Build log for this run shows a full fresh backend build (pip install + `compileall`) and push of the live image `sha256:d37f1ebf...`.
- Therefore in production these endpoints are deployed and should return **401/403 (not 404)**. (Could not be curl-verified live because the public URL returns an edge-level 520 to the probe — see note below — but source + fresh image confirm presence.)

### 2. EAS/OTA mobile bundle is FRESH and PUBLISHED — OK
Build log, eas-update lane:
```
✔ Published!
Branch             production
Runtime version    1.0.1
Update group ID    7c3c8712-d54e-4018-81c3-f9cee1ef86a0
Android update ID  01a285b5-2292-7b7b-8a18-f6f4964bb88d
iOS update ID      01a285b5-2292-72a3-90a5-90643be3b2e5
[EAS_LOG] EAS update completed successfully!
```
Mobile (Expo Go) users get the new UI on next app reload. Note the EAS export produced **only ios + android bundles — no web bundle** (expected: `eas update` does not publish web).

### 3. WEB frontend is STALE — ROOT CAUSE
How web is served in production:
- Deployed image is built from `Dockerfile.cloudbuild`, which only does `COPY . /app`, backend pip install, `compileall`. **There is no `npx expo export --platform web` step.**
- Root `nginx.conf` (→ `/etc/nginx/nginx.conf`) proxies `/` to the FastAPI backend on `:8001`.
- `backend/server.py` serves the web app itself: `@api.get("/web")` / `@api.get("/web/{path:path}")` return files from `_WEBAPP_DIR = backend/webapp/` (falling back to `backend/webapp/index.html`).
- So the web frontend served in prod = whatever static export is committed at **`backend/webapp/`**.
- NOTE: `frontend/Dockerfile` + `frontend/nginx.conf` DO run `npx expo export --platform web` and serve a static `dist` — but that standalone Dockerfile is **not used by the deploy pipeline**. The pipeline uses `Dockerfile.cloudbuild` only.

Proof the committed `backend/webapp/` bundle is stale (searched the whole committed export; these are verbatim user-facing / API-path literals a minifier preserves):
- `Pendências de hoje e amanhã` → **absent** from `backend/webapp/`
- `Resumo do escritório` → **absent**
- `office/pendencias` → **absent**
- `panorama/relatorio-link` → **absent**

Same literals ARE present in the current frontend source:
- `frontend/src/components/office/PainelInicio.tsx` L69 `<Secao t="Pendências de hoje e amanhã" />`, L76 `<Secao t="Resumo do escritório" />`, and references to `office/pendencias` and `panorama/relatorio-link`.

Conclusion: source (bc241201) is correct; the built artifact `backend/webapp/` was NOT regenerated for these features, so the production web shows old UI (old office menu still has `Início do app`, no new section headers) and never calls the new endpoints. This is NOT a CDN/browser cache issue and NOT a failed build — it is a stale committed build artifact that the pipeline never rebuilds.

## Fix (Source — applied in the preview/source env by E1, then redeploy)
1. Regenerate the web export from the current frontend into `backend/webapp/`, e.g.:
   ```
   cd frontend
   npx expo export --platform web --output-dir ../backend/webapp
   ```
   (Match whatever existing process produced `backend/webapp/`; ensure `EXPO_PUBLIC_BACKEND_URL` is set appropriately — the pipeline's sed only rewrites preview→prod URLs inside `.env`, not inside an already-built bundle.)
2. Verify the regenerated bundle now contains the new literals:
   ```
   grep -rl "Pendências de hoje e amanhã" backend/webapp
   grep -rl "office/pendencias" backend/webapp
   ```
3. Commit the regenerated `backend/webapp/` and redeploy (Publish). The backend + EAS/OTA are already correct; this redeploy will finally ship the fresh web bundle.

### Optional hardening
Add an `expo export --platform web → backend/webapp/` step to the deploy build (or wire the committed artifact into CI) so the web bundle can never drift from source again.

## Note on the 520 probe
Direct probes to `https://inss-facil-1.emergent.host/`, `/api/`, `/api/office/pendencias` returned `520 "App not available"` to the health-checker, while runtime logs show real Cloudflare client traffic (172.70.x.x) getting 200s on `/api/office/*`, `/api/web/`, `/health`, and both pods are Ready (0 restarts). So the 520 is an edge/probe-path artifact, not a real outage — the app is serving users normally.
