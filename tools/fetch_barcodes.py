#!/usr/bin/env python3
"""Fetch the barcode candidates the app's contribution endpoint has collected.
usage: fetch_barcodes.py <url> <drugs.db> <out.json>

The endpoint returns a JSON array of candidates, each like
  {"barcode":"6221049123456","product":18511,"installs":4,"status":"candidate",
   "source":"user_contribution_unverified","promoted_at":"2026-12-17T19:37:12.222Z"}
Only "candidate" rows are considered: anything the endpoint reports as withdrawn,
rejected or authoritative is not a promotion and is ignored. "product" is the
catalogue row id (drugs.id), not a name.

Writes a JSON array of {"id","barcode","source","date"} and exits 0. Only pairs the app
can actually use are kept: the product must be in the baseline, must have no barcode of
its own, and the barcode must not already belong to another product. The published
source label is the Arabic one the app shows for unverified user data, and the date is
the UTC day of "promoted_at".

Any failure (network, bad JSON, wrong shape) exits non-zero and writes nothing, so the
caller can publish the price delta alone.
"""
import json, re, sqlite3, sys, urllib.request
from datetime import datetime, timezone

ILLEGAL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')
SOURCE_LABEL = 'مساهمة مستخدمين (غير متحقق)'
CANDIDATE = 'candidate'

def clean(v):
    return ILLEGAL.sub('', str(v)).strip() if v is not None else ''

def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'dawaa-data-delta/1.0', 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read()
    data = json.loads(raw.decode('utf-8'))
    if isinstance(data, dict):
        for key in ('candidates', 'barcodes', 'items', 'pairs', 'data'):
            if isinstance(data.get(key), list):
                return data[key]
        raise ValueError('object without a candidate list')
    if not isinstance(data, list):
        raise ValueError('expected a JSON array')
    return data

def promoted_day(value):
    """UTC day of an ISO-8601 promoted_at, or None when it is missing or unparsable."""
    s = clean(value)
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace('Z', '+00:00'))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime('%Y-%m-%d')

def main(url, db_path, out_path):
    rows = fetch(url)
    db = sqlite3.connect(db_path)
    known = {r[0]: r[1] for r in db.execute("select id, barcode from drugs")}
    taken = {}
    for did, barcode in known.items():
        b = (barcode or '').strip()
        if b:
            taken.setdefault(b, did)
    by_id = {}
    dropped = {'bad_row': 0, 'not_candidate': 0, 'unknown_id': 0, 'has_barcode': 0,
               'bad_date': 0, 'barcode_taken': 0, 'duplicate': 0}
    for row in rows:
        if not isinstance(row, dict):
            dropped['bad_row'] += 1
            continue
        if clean(row.get('status')).lower() != CANDIDATE:
            dropped['not_candidate'] += 1
            continue
        try:
            did = int(row.get('product'))
        except (TypeError, ValueError):
            dropped['bad_row'] += 1
            continue
        barcode = clean(row.get('barcode'))
        if did < 1 or not barcode or not barcode.isdigit():
            dropped['bad_row'] += 1
            continue
        if did not in known:
            dropped['unknown_id'] += 1
            continue
        if (known[did] or '').strip():
            dropped['has_barcode'] += 1
            continue
        date = promoted_day(row.get('promoted_at'))
        if not date:
            dropped['bad_date'] += 1
            continue
        owner = taken.get(barcode)
        if owner is not None and owner != did:
            dropped['barcode_taken'] += 1
            continue
        entry = {'id': did, 'barcode': barcode, 'source': SOURCE_LABEL, 'date': date}
        if clean(row.get('source')) != 'user_contribution_unverified':
            print('note: id %d came with source %r; labelling it as a user contribution'
                  % (did, clean(row.get('source'))))
        prev = by_id.get(did)
        if prev is not None:
            dropped['duplicate'] += 1
            if prev['date'] > date or (prev['date'] == date and prev['barcode'] <= barcode):
                continue                      # keep the newest promotion for a product
        by_id[did] = entry
        taken[barcode] = did
    out = [by_id[k] for k in sorted(by_id)]
    json.dump(out, open(out_path, 'w'), ensure_ascii=False)
    print('candidates=%d kept=%d dropped=%s' % (len(rows), len(out), dropped))

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3])
