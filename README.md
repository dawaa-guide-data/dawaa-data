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
| `.github/workflows/update-delta.yml` | daily job (03:17 UTC) that fetches a snapshot, rebuilds and commits |

## The delta contract (app 1.3)

- `baseline` must equal the app's baseline string (`2026-12-15`), otherwise the whole file is skipped.
- `version` is an integer; the app applies the file only if it is higher than the version on the phone.
- `prices[]`: `{"id": <drugs.id>, "price": <number > 0>}`. `new[]`: a new product with a stable id >= 1,000,000.
- One invalid item rolls the whole file back, so a bad file changes nothing on the phone.
- The file is cumulative: it always diffs the newest snapshot against the original `data/drugs.db`, never against the previous delta, because a phone may have been offline for weeks.

## Running the daily job

1. Put the daily snapshot URL (an .xlsx with the same sheet `الأدوية` and columns as the shipped export) in the repository variable **`SNAPSHOT_URL`** (Settings -> Secrets and variables -> Actions -> Variables).
2. Until `SNAPSHOT_URL` is set, the scheduled run exits without touching `delta.json`.
3. Manual run: Actions -> update-delta -> Run workflow.

The workflow bumps the version only when the content really changed, so a quiet day leaves the file alone.

## Publishing a new app baseline

When a new APK ships with refreshed data, replace `data/drugs.db`, reset `delta.json` to `{"baseline": "<new meta.built>", "version": 1, "prices": [], "new": []}` and point the app's `UPDATE_URL` at this URL. Old deltas are skipped automatically by the baseline check.

## Notes

- `UPDATE_URL` in the app (1.4 build) must be exactly `https://dawaa-guide-data.github.io/dawaa-data/delta.json`.
- GitHub pauses scheduled workflows on a repository with no activity for 60 days. If that happens, open Actions -> update-delta -> "Enable workflow"; it is a one-click fix and GitHub also emails about it.
- The app limits a delta to 8 MB; the daily file is a few KB.
