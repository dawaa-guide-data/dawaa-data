#!/usr/bin/env python3
"""Replace delta.json with a freshly built one, but only when its content really changed.
usage: publish_delta.py /tmp/new.json [/tmp/barcodes.json]   (run from the repository root)

The price delta comes from make_delta.py. Barcodes are additive and cumulative: what is
already in delta.json is kept and the newly fetched pairs are merged over it (same id wins),
so a phone that was offline for weeks still gets everything in one file. When the barcode
file is missing (endpoint down) the existing barcodes stay exactly as they are.
"""
import json, sys

def main():
    old = json.load(open('delta.json'))
    new = json.load(open(sys.argv[1]))

    merged = {e['id']: e for e in (old.get('barcodes') or [])}
    if len(sys.argv) > 2:
        try:
            for e in json.load(open(sys.argv[2])):
                merged[e['id']] = e
        except Exception as exc:                      # never fail the job over barcodes
            print('barcode merge skipped:', exc)
    barcodes = [merged[k] for k in sorted(merged)]

    new = {'baseline': new['baseline'], 'version': new['version'],
           'prices': new['prices'], 'new': new['new'], 'barcodes': barcodes}

    same = (old.get('baseline') == new['baseline']
            and (old.get('prices') or []) == new['prices']
            and (old.get('new') or []) == new['new']
            and (old.get('barcodes') or []) == barcodes)
    if same:
        print('no content change; keeping version', old.get('version'))
        return
    json.dump(new, open('delta.json', 'w'), ensure_ascii=False, indent=1)
    print('delta.json -> version %s, prices %d, new %d, barcodes %d'
          % (new['version'], len(new['prices']), len(new['new']), len(barcodes)))

main()
