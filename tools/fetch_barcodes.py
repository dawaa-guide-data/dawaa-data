#!/usr/bin/env python3
"""Fetch the barcode pairs the app's contribution endpoint has promoted.
usage: fetch_barcodes.py <url> <drugs.db> <out.json>

Writes a JSON array of {"id","barcode","source","date"} and exits 0.
Only pairs the app can actually use are kept: the id must be a product in the baseline,
and that product must have no barcode of its own.
Any failure (network, bad JSON, wrong shape) exits non-zero and writes nothing, so the
caller can publish the price delta alone.
"""
import json, re, sqlite3, sys, urllib.request

ILLEGAL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')

def clean(v):
    return ILLEGAL.sub('', str(v)).strip() if v is not None else ''

def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'dawaa-data-delta/1.0', 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read()
    data = json.loads(raw.decode('utf-8'))
    if isinstance(data, dict):
        for key in ('barcodes', 'items', 'pairs', 'data'):
            if isinstance(data.get(key), list):
                return data[key]
        raise ValueError('object without a barcode list')
    if not isinstance(data, list):
        raise ValueError('expected a JSON array')
    return data

def main(url, db_path, out_path):
    pairs = fetch(url)
    db = sqlite3.connect(db_path)
    known = {r[0]: r[1] for r in db.execute("select id, barcode from drugs")}
    by_id = {}
    dropped = {'unknown_id': 0, 'has_barcode': 0, 'bad_row': 0}
    for row in pairs:
        if not isinstance(row, dict):
            dropped['bad_row'] += 1
            continue
        try:
            did = int(row.get('id'))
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
        entry = {'id': did, 'barcode': barcode}
        src = clean(row.get('source'))
        date = clean(row.get('date'))
        if src:
            entry['source'] = src
        if date:
            entry['date'] = date
        by_id[did] = entry
    out = [by_id[k] for k in sorted(by_id)]
    json.dump(out, open(out_path, 'w'), ensure_ascii=False)
    print('promoted=%d kept=%d dropped=%s' % (len(pairs), len(out), dropped))

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3])
