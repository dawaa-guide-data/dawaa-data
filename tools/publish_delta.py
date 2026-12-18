#!/usr/bin/env python3
"""Replace delta.json with a freshly built one, but only when its content really changed.
usage: publish_delta.py /tmp/new.json [/tmp/barcodes.json] [--empty-barcodes]   (run from the repository root)

The price delta comes from make_delta.py. Barcodes are rebuilt from the candidate list on
every run: /tmp/barcodes.json is the worker's whole current set of usable candidates, so a
pair that disappeared from the worker's list disappears from delta.json on the next run
instead of being carried forward forever.

  barcodes file given     -> barcodes[] is exactly that list
  --empty-barcodes        -> barcodes[] is empty (barcode ingestion turned off)
  neither (endpoint down) -> the published barcodes stay exactly as they are
"""
import json, sys

FLAGS = {'--empty-barcodes'}

def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    flags = {a for a in sys.argv[1:] if a.startswith('--')}
    unknown = flags - FLAGS
    if unknown or not args:
        sys.exit('usage: publish_delta.py new.json [barcodes.json] [--empty-barcodes]')
    old = json.load(open('delta.json'))
    new = json.load(open(args[0]))
    published = old.get('barcodes') or []

    if '--empty-barcodes' in flags:
        barcodes = []
    elif len(args) > 1:
        try:
            fetched = json.load(open(args[1]))
            if not isinstance(fetched, list):
                raise ValueError('expected a JSON array')
            barcodes = sorted((e for e in fetched if isinstance(e, dict) and 'id' in e),
                              key=lambda e: e['id'])
        except Exception as exc:                      # never fail the job over barcodes
            print('barcode list unusable, keeping the published ones:', exc)
            barcodes = published
    else:
        barcodes = published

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
