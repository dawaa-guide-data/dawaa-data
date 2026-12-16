#!/usr/bin/env python3
"""Build a delta JSON from the shipped baseline db + a fresh xlsx snapshot.
usage: make_delta.py baseline_drugs.db new.xlsx out.json VERSION
Products are matched to the baseline by English name (not by the xlsx row number). Differing prices -> 'prices';
unknown names -> 'new' with a stable id (>=1,000,000). Always diff against the ORIGINAL baseline so each file is cumulative."""
import sys, json, sqlite3, openpyxl
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_db as B
base, xlsx, out, ver = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
db = sqlite3.connect(base)
baseline = db.execute("select v from meta where k='built'").fetchone()[0]
import zlib, collections
rows = db.execute("select id, lower(name_en), price from drugs").fetchall()
cnt = collections.Counter(r[1] for r in rows)
by_name = {r[1]: (r[0], r[2]) for r in rows if cnt[r[1]] == 1}   # ambiguous names are never auto-matched
all_names = set(cnt)
taken = set(r[0] for r in rows)
def stable_id(key):
    # same product -> same id on every run, so each delta can be cumulative
    i = 1000000 + zlib.crc32(key.encode('utf-8')) % 8000000
    while i in taken: i += 1
    taken.add(i); return i
ws = openpyxl.load_workbook(xlsx, read_only=True)['الأدوية']
prices, new = [], []
srcrows = [r for r in ws.iter_rows(min_row=2, values_only=True) if r[0] is not None]
for r in sorted(srcrows, key=lambda r: (r[2] or '').lower()):
    en = (r[2] or '').strip(); key = en.lower(); price = r[5]
    if key in by_name:
        did, old = by_name[key]
        if price not in (None, '') and float(price) > 0 and old != float(price):
            prices.append({"id": did, "price": float(price)})
    elif key not in all_names:
        ar = (r[1] or '').strip(); form = (r[4] or '').strip(); fk = B.FORM_MAP.get(form, 'other')
        st, _, _, _ = B.parse_strength(en, ar, fk)
        new.append({"id": stable_id(key), "name_ar": ar, "name_en": en, "ingredient": (r[3] or '').strip(),
                    "ing_key": B.ing_key(r[3]), "form": form, "form_key": fk, "strength": st,
                    "pack": B.parse_pack(ar, en), "price": float(price) if price not in (None, '') else None,
                    "barcode": str(r[7]) if r[7] else None, "company": (r[9] or '').strip(), "category": (r[10] or '').strip()})
json.dump({"baseline": baseline, "version": ver, "prices": prices, "new": new}, open(out, 'w'), ensure_ascii=False)
print(f"baseline={baseline} version={ver} prices={len(prices)} new={len(new)}")
