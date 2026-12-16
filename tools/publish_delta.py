#!/usr/bin/env python3
"""Replace delta.json with a freshly built one, but only when its content really changed.
usage: publish_delta.py /tmp/new.json   (run from the repository root)
Exit 0 either way; delta.json is untouched when nothing changed."""
import json, sys
old = json.load(open('delta.json'))
new = json.load(open(sys.argv[1]))
same = (old.get('baseline') == new.get('baseline')
        and old.get('prices') == new['prices']
        and old.get('new') == new['new'])
if same:
    print('no content change; keeping version', old.get('version'))
    sys.exit(0)
json.dump(new, open('delta.json', 'w'), ensure_ascii=False, indent=1)
print('delta.json -> version %s, prices %d, new %d' % (new['version'], len(new['prices']), len(new['new'])))
