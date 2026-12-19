# Deploy checklist

Every manual step for deploying the AgroOrbit API. It is written for someone who has never deployed it before. Run commands from `backend/`, with the project's Python virtual environment (`.venv`) active.

> **Merging to `main` deploys automatically.** Render and Vercel both build from `main` as soon as it changes. Finish the steps this checklist asks for **before** you merge: the backup (B1), and the Supabase settings (C, E) if you use them. Do not merge first and fix later.

## What runs where

| Part | Where | Made by |
|---|---|---|
| Website | Vercel, and the Render static site in `render.yaml` | `render.yaml` and the Vercel dashboard |
| API | Render web service `agroorbit-api` (free plan, 512 MB) | **By hand** in the Render dashboard |
| Database | Render PostgreSQL `agroorbit-db` (free plan, **expires 10 January 2027**) | **By hand** in the Render dashboard |
| Soil photos | Supabase Storage, private bucket (after step C) | By hand in the Supabase dashboard |

**Do not add the API or the database to `render.yaml`.** They were created by hand. A Blueprint entry with the same names can create a second copy instead of adopting the existing one.

## A. API settings (unchanged)

| Setting | Value |
|---|---|
| Build command | `cd backend && pip install -r requirements-render.txt` |
| Start command | `cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| `DATABASE_URL` | the database's **Internal** URL |
| Optional | `NVIDIA_API_KEY`, `LANGSMITH_API_KEY`, `CORS_ORIGINS` |

`requirements-render.txt` must never gain torch, pandas, LightGBM, XGBoost or AquaCrop. Training packages live in `requirements-train.txt`.

## B. Database: move to Alembic (once)

The API no longer runs `create_all`. At start it:
- creates an empty database with Alembic;
- upgrades a database that Alembic already tracks;
- leaves a database made by `create_all` untouched and reports it.

The live database was made by `create_all`, so it needs a one-time, checked stamp.

You need `pg_dump` and `pg_restore` of the same major version as the database or newer. The version is on the database's page in the Render dashboard. You also need the database's **External** URL from that page. The steps below call it `EXTERNAL_URL`. Never paste it into a file in the repository.

1. **Back up.**
   ```
   pg_dump "EXTERNAL_URL" -Fc -f agroorbit-YYYY-MM-DD.dump
   ```
   Check that the file is larger than zero bytes. Keep it outside the repository.
2. **Check the backup restores.** Load it into any scratch PostgreSQL:
   ```
   createdb restored && pg_restore -d restored --no-owner agroorbit-YYYY-MM-DD.dump
   psql -d restored -c "select count(*) from crops"
   ```
   The count should be 6.
3. **Deploy the new code.** Open `https://agroorbit-api-drgu.onrender.com/health`. Expect `"database_kind": "postgresql"` and `"schema": "unversioned"`. The API keeps working at this point.
4. **Verify the schema.** On your laptop, point the app at the live database for this command only:
   ```
   DATABASE_URL="EXTERNAL_URL" python -m app.db.migrate check
   ```
   It must print `schema matches the models`. If it prints differences instead, **stop and do not stamp**. Keep the output and ask before changing anything.
5. **Stamp once.**
   ```
   DATABASE_URL="EXTERNAL_URL" python -m app.db.migrate stamp
   ```
   This runs `alembic stamp 0f920eac81da` only after re-running the check. It refuses a database that is already versioned. Expect `'schema': 'current'`.
6. **Upgrade.**
   ```
   DATABASE_URL="EXTERNAL_URL" python -m app.db.migrate upgrade
   ```
   Today there is nothing newer than `0f920eac81da`, so this changes nothing. From now on the API also upgrades by itself at start.
7. **Confirm.** `/health` shows `"schema": "current"`.

**Rollback.** Steps 1 to 4 change nothing in the database. If step 5 or 6 goes wrong, restore the backup into a new database with `pg_restore` and point `DATABASE_URL` at it.

This path was rehearsed on PostgreSQL 16: `create_all` and seed, then the new code starts (`unversioned`), backup, test restore, check, stamp, restart (`current`).

## C. Soil photos: private Supabase bucket

Render's disk is wiped on every deploy, so photos saved there are lost. Photos already saved there cannot be recovered.

1. In Supabase, open **Storage**, create a bucket named `soil-photos`, and leave **Public bucket** off.
2. In **Project Settings → API**, copy the project URL and the `service_role` key. The key bypasses row-level security. Put it only in the Render dashboard, never in the repository or the website.
3. In Render, open `agroorbit-api` → **Environment** and set:

   | Variable | Value |
   |---|---|
   | `STORAGE_BACKEND` | `supabase` |
   | `SUPABASE_URL` | the project URL |
   | `SUPABASE_SERVICE_KEY` | the `service_role` key |
   | `SUPABASE_BUCKET` | `soil-photos` |

   If any value is missing, the API refuses to start and says which ones.
4. Confirm `/health` shows `"storage": "supabase"`. Add a soil report with a photo in the website, then check the file appears in the bucket. If an upload fails, the API answers 502 and saves no report.

New photos are stored as `supabase:soil-photos/<name>`. Older rows hold a bare file name from the local disk.

## D. Before 10 January 2027: the free database expires

Pick a new PostgreSQL host (a paid Render database, a new free one, or Supabase PostgreSQL; for Supabase follow E instead), then:

1. Take a fresh backup (B1).
2. Restore it into the new database: `pg_restore -d "NEW_URL" --no-owner agroorbit-YYYY-MM-DD.dump`. The dump contains `alembic_version`, so a stamped database stays `current`.
3. Set the API's `DATABASE_URL` to the new database's internal URL (or its pooled URL if it is outside Render).
4. Confirm `/health` shows `"database_kind": "postgresql"` and `"schema": "current"`, and that your plots and soil reports are there.

## E. Option: Supabase PostgreSQL

Use this when the database moves to Supabase (D). Nothing here is done yet.

1. **Connection URL: use the session pooler.** In Supabase, open **Connect**, choose **Session pooler**, and copy its URL. It looks like:
   ```
   postgresql://postgres.PROJECT_REF:PASSWORD@aws-N-REGION.pooler.supabase.com:5432/postgres?sslmode=require
   ```
   - Copy the host from the dialog; do not type it.
   - Render reaches the internet over IPv4. The direct URL (`db.PROJECT_REF.supabase.co`) is IPv6-only on the free plan, so it will not connect from Render.
   - Use port 5432 (session mode). Do not use the transaction pooler (port 6543): it breaks the prepared statements the API's driver uses.
   - If the password has symbols such as `@`, `:`, `/` or `#`, percent-encode them (`@` becomes `%40`).
   - **SSL:** keep `?sslmode=require` at the end.
2. **Restore.** Take a fresh backup (B1), then:
   ```
   pg_restore -d "SUPABASE_URL" --no-owner --no-privileges agroorbit-YYYY-MM-DD.dump
   ```
   `--no-privileges` skips Render's grants, which do not exist in Supabase.
3. **Check and stamp.**
   ```
   DATABASE_URL="SUPABASE_URL" python -m app.db.migrate status
   ```
   - `current`: done. The dump had `alembic_version`.
   - `unversioned` (a dump taken before step B): run B4 `check`, B5 `stamp` and B6 `upgrade` with `DATABASE_URL="SUPABASE_URL"`. Stop if `check` prints differences.
4. **Lock the tables (Row Level Security).** Supabase publishes every table in the `public` schema through its Data API. Without RLS anyone with the project's public key can read and change them. Do one of these, in the **SQL Editor**:
   - **RLS on every table (preferred):**
     ```
     do $$ declare t record; begin
       for t in select tablename from pg_tables where schemaname = 'public' loop
         execute format('alter table public.%I enable row level security', t.tablename);
       end loop;
     end $$;
     ```
     Add no policies. The API connects as the table owner, which RLS does not restrict, so it keeps working.
   - **Or turn the Data API off for this schema:** in **Project Settings → API**, remove `public` from **Exposed schemas**.

   Then check. Every row must show `true`, including `alembic_version`:
   ```
   select tablename, rowsecurity from pg_tables where schemaname = 'public';
   ```
   **Run the RLS step again after any migration that adds a table.**
5. **Switch.** Set the API's `DATABASE_URL` in Render to the session pooler URL. Do this before merging any change that depends on it.
6. **Confirm.** `/health` shows `"database_kind": "postgresql"` and `"schema": "current"`, and your plots and soil reports are there.

**Rollback.** Set `DATABASE_URL` back to the Render database while it still exists (before 10 January 2027), or restore the backup into another PostgreSQL.

## F. After every deploy

- `/health` answers `"status": "ok"`, `"schema": "current"` and the expected `"storage"`.
- `/docs` loads.
- The website loads data. The first request after idle can take up to a minute on the free plan.
