# Deploy Spend It Right

Netlify hosts the Vite frontend. The existing FastAPI service needs a separate Python host because the supported Netlify server runtimes do not run this Python ASGI application. This deployment uses a Linux VM with Docker Compose, Python 3.12, and Caddy for HTTPS. An Ubuntu 24.04 x86-64 VM with a persistent SSD is suitable. Size memory and disk for the original dataset and any model rebuild you plan to run on the VM.

## Prepare the VM and data

1. Install Docker Engine and the Compose plugin. Check out the repository on a persistent disk. Point an API hostname you control at the VM's public address and allow inbound TCP 80 and 443. Caddy obtains the TLS certificate and proxies to FastAPI on the private Compose network.
2. From the repository root, run `mkdir -p deploy/state/cache deploy/state/processed deploy/state/database`. Keep these directories on the persistent disk. Use the original project artifacts from the matching revision to populate them.

   | Original asset | Path on the VM, relative to the repository root |
   | --- | --- |
   | `data/cache/planner_snapshot_v1.json` | `deploy/state/cache/planner_snapshot_v1.json` |
   | `data/processed/youniverse_creators.csv` | `deploy/state/processed/youniverse_creators.csv` |
   | `data/processed/youniverse_videos.jsonl.gz` | `deploy/state/processed/youniverse_videos.jsonl.gz` |
   | `data/cache/intel_v2_features_*.pkl` from the matching Phase 3B run | `deploy/state/cache/` |
   | Consistent SQLite backup of the existing database, if retaining history | `deploy/state/database/spend_it_right.db` |

   The repository contains the ML source, frozen manifests, and evaluation reports. The cache, datasets, and database are kept outside Git and the container image. Copy a matching planner snapshot to start from the original model-generated results. If the snapshot is missing or fails its manifest check, FastAPI rebuilds it from the original processed files and Phase 3B feature cache. If the feature cache is missing, run `python -m ml.evaluation.run_phase3_intel` in the matching source checkout with the original processed files, manifests, and pinned dependencies, then transfer its feature cache. Use only trusted pickle files from this project. See the [data provenance notes](../docs/DATA_NOTE.md) for the dataset source and frozen subset details.

   If moving existing campaign history, take a SQLite backup from the source database and place it at the destination before first startup. Preserve a separate copy of the backup. Without a backup, the service initializes a new database on the persistent disk. Keep one API instance when using this SQLite configuration.

3. Copy `deploy/.env.example` to `deploy/.env` and fill in the settings below. Ensure `APP_UID` and `APP_GID` can read the processed files and write to the cache and database directories. The process uses the existing locked ML and backend versions. No external AI key is required by the current backend.

   | Setting | Purpose |
   | --- | --- |
   | `API_DOMAIN` | Public DNS hostname for Caddy, without a scheme or path. |
   | `CORS_ORIGINS` | Comma-separated frontend origins, including the production Netlify origin and each Deploy Preview origin that should connect. Use scheme and hostname without a trailing path. |
   | `APP_UID`, `APP_GID` | IDs of the non-root Linux user and group that own the persistent files. Both default to `1000`. |
   | `DB_URL` | Set by Compose to the SQLite file in the mounted database directory. |

4. Run the service from the `deploy` directory.

   ```sh
   docker compose up -d --build
   docker compose ps
   docker compose logs --tail 100 api caddy
   ```

## Connect Netlify

Check the real API before routing the frontend to it. Replace `api.example.com` with the API hostname.

```sh
curl --fail https://api.example.com/api/v1/health
curl --fail 'https://api.example.com/api/v1/creators?limit=1'
curl --fail https://api.example.com/api/v1/trends
curl --fail https://api.example.com/api/v1/evaluation/summary
```

Confirm health reports the expected `creators_loaded`, `trends_loaded`, and model provenance. Verify that FastAPI allows the Netlify origin to perform JSON POST requests.

```sh
curl --fail --include -X OPTIONS https://api.example.com/api/v1/campaigns \
  -H 'Origin: https://srijanx-sharad-jain-spend-it-right.netlify.app' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type'
```

In Netlify, open Manage and search for 'environment variables'. Set `VITE_API_BASE_URL` for the builds that should reach this API. Use the public HTTPS base URL ending in `/api/v1`. Vite includes this setting in the browser bundle at build time, so redeploy the frontend after setting it. When testing a Deploy Preview, add its exact origin to `CORS_ORIGINS` before using it. Local Vite development can still use its built-in `/api` proxy with FastAPI on port 8000.

After redeploying, load `/app` directly and refresh it. With a test campaign, create a plan, request an edit, and approve the intended revision. Restart the API and verify that the campaign and its revisions remain in history. The existing API has no login, so a publicly reachable deployment exposes its campaign and plan routes to anyone who can reach the API. CORS controls browser access and provides no sign-in or authorization.
