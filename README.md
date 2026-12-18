# dawaa-data

The update channel for the **دليل الأدوية** Android app. GitHub Pages serves one static file:

**https://dawaa-guide-data.github.io/dawaa-data/delta.json**

## What is here

| path | what it is |
| --- | --- |
| `delta.json` | the delta the app downloads (GitHub Pages serves it over https) |
| `data/drugs.db` | the exact baseline shipped inside the app (27,617 rows, `meta.built = 2026-12-15`, data version 0) |
| `tools/make_delta.py` | builds a delta: baseline db + fresh xlsx snapshot -> delta.json |
| `tools/build_db.py` | imported by `make_delta.py` (strength/pack/ingredient parsing) |
| `tools/publish_delta.py` | writes the new delta only when its content actually changed |
| `tools/make_snapshot.py` | turns the public eg-drugs CSV into the xlsx shape `make_delta.py` reads |
| `tools/fetch_barcodes.py` | pulls the worker's barcode candidates and keeps only usable ones |
| `.github/workflows/update-delta.yml` | daily job (03:17 UTC) that fetches a snapshot, rebuilds and commits |

## The delta contract (app 1.3)

- `baseline` must equal the app's baseline string (`2026-12-15`), otherwise the whole file is skipped.
- `version` is an integer; the app applies the file only if it is higher than the version on the phone.
- `prices[]`: `{"id": <drugs.id>, "price": <number > 0>}`. `new[]`: a new product with a stable id >= 1,000,000.
- `barcodes[]`: `{"id": <drugs.id>, "barcode": "<digits>", "source": "...", "date": "YYYY-MM-DD"}`. The app applies a pair only to a product that has no barcode of its own, and never overwrites a barcode already in the app.
- `barcodes[]` is rebuilt from the worker's current candidate list on every run, so one file still covers a phone that was offline for weeks, and a candidate that disappears from that list (withdrawn, or no longer qualifying) disappears from the file on the next run instead of being carried forward. If the contribution endpoint is unreachable the job publishes the price delta alone and leaves the published barcodes untouched. Barcode ingestion is off by default: unless the repository variable **`BARCODE_INGEST`** is set to `on`, the job skips the endpoint and publishes an empty `barcodes[]`.
- One invalid item rolls the whole file back, so a bad file changes nothing on the phone.
- The file is cumulative: it always diffs the newest snapshot against the original `data/drugs.db`, never against the previous delta, because a phone may have been offline for weeks.

## Running the daily job

1. The job downloads `data/eg_drugs.csv` from **github.com/mahmoudfalous/eg-drugs** (CC-BY-4.0), converts it with `tools/make_snapshot.py`, and diffs it against `data/drugs.db`.
2. A different source is one repository variable away: set **`SNAPSHOT_CSV_URL`** (Settings -> Secrets and variables -> Actions -> Variables) and the job downloads that CSV instead. It must have the eg-drugs columns (`name`, `arabic`, `active`, `company`, `price`, `oldprice`, `barcode`, `barcode_valid`, `description`).
3. Manual run: Actions -> update-delta -> Run workflow.
4. Barcode candidates come from `https://dawaa-barcodes.musi-ai-egypt.workers.dev/promoted.json` (override with the repository variable `BARCODES_URL`). Ingestion is gated by the repository variable **`BARCODE_INGEST`**: it runs only when that variable is `on`, otherwise the step is skipped and `delta.json` gets an empty `barcodes[]`. The worker returns an array of `{"barcode", "product", "installs", "status", "source", "promoted_at"}`; only `status: "candidate"` rows count, `product` is the `drugs.id` to attach to, and the pair is kept only when that product is in the baseline and has no barcode of its own. Each kept pair is published as `{"id", "barcode", "source": "مساهمة مستخدمين (غير متحقق)", "date": "<UTC day of promoted_at>"}`. An empty array means nothing new and is a normal run. The step is optional: if it fails, the price delta still publishes and the published barcodes are left alone.
5. The version is bumped only when the content really changed, so a quiet day leaves the file alone.

Checked on 2026-12-16: the current upstream CSV produces **0 price changes and 0 new products** against the shipped baseline, so the first published delta will contain only real changes.

## Publishing a new app baseline

When a new APK ships with refreshed data, replace `data/drugs.db`, reset `delta.json` to `{"baseline": "<new meta.built>", "version": 1, "prices": [], "new": []}` and point the app's `UPDATE_URL` at this URL. Old deltas are skipped automatically by the baseline check.

## Notes

- `UPDATE_URL` in the app (1.4 build) must be exactly `https://dawaa-guide-data.github.io/dawaa-data/delta.json`.
- GitHub pauses scheduled workflows on a repository with no activity for 60 days. If that happens, open Actions -> update-delta -> "Enable workflow"; it is a one-click fix and GitHub also emails about it.
- The app limits a delta to 8 MB; the daily file is a few KB.
- Drug data upstream: github.com/mahmoudfalous/eg-drugs, data licensed CC-BY-4.0.
