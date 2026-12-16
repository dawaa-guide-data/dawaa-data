import openpyxl, re, sqlite3, os, sys, collections, unicodedata

SRC = '/downloads/egypt-drugs-2026-12-15-2f11fcd5.xlsx'
OUT = '/downloads/work/assets/drugs.db'

AR_DIAC = dict.fromkeys(range(0x064B, 0x0653))
def norm(s):
    if not s: return ''
    s = unicodedata.normalize('NFKC', str(s)).lower()
    s = s.replace('\u0640','')
    for a,b in [('أ','ا'),('إ','ا'),('آ','ا'),('ٱ','ا'),('ى','ي'),('ة','ه'),('ؤ','و'),('ئ','ي'),('گ','ك'),('پ','ب'),('ڤ','ف')]:
        s = s.replace(a,b)
    s = ''.join(ch for ch in s if not (0x064B <= ord(ch) <= 0x0652) and ord(ch) != 0x0670)
    s = s.translate({0x660+i: ord('0')+i for i in range(10)})
    s = s.translate({0x6F0+i: ord('0')+i for i in range(10)})
    out=[]
    for ch in s:
        if ch.isalnum(): out.append(ch)
        else: out.append(' ')
    return re.sub(r'\s+',' ',''.join(out)).strip()

UNIT_MAP = {'mg':('mg',1.0),'ملجم':('mg',1.0),'مجم':('mg',1.0),'mcg':('mcg',1.0),'µg':('mcg',1.0),'gm':('g',1.0),'g':('g',1.0),'جم':('g',1.0),'جرام':('g',1.0),'غرام':('g',1.0),'iu':('iu',1.0),'وحدة':('iu',1.0),'%':('%',1.0)}
NUM = r'(\d+(?:[.,]\d+)?)'
STRENGTH_RE = re.compile(NUM + r'\s*(mg|mcg|µg|gm|g|iu|%|ملجم|مجم|جم|جرام|غرام|وحدة)\s*(?:دولية|international)?\s*(?:/\s*' + NUM + r'?\s*(ml|مل|gm|g|جم|جرام|قطرة|drop|drops)?)?', re.I)
CREAM_FORMS = {'cream','ointment','gel','soap','lotion','shampoo','serum','solution','wash','powder','oil','cosmetic','toothpaste','herbal','supplies','medical_milk','supplement_powder'}
COUNT_WORDS = r'(?:tabs?|tablets?|f\.?c\.?t\.?|caps?|capsules?|قرص|اقراص|أقراص|كبسوله|كبسولات|كبسولة|كيس|اكياس|أكياس|sachet|sachets|امبول|أمبول|amp|amps|ampoule|vial|فيال|قطره|قطرة)'
PACK_RE = re.compile(NUM + r'\s*' + COUNT_WORDS, re.I)
VOL_RE = re.compile(NUM + r'\s*(ml|مل)\b', re.I)

def clean_num(t):
    t = t.replace(',', '.')
    if re.match(r'^\d{1,3}(\.\d{3})+$', t):
        return float(t.replace('.', ''))
    return float(t)

def parse_strength(name_en, name_ar, form_key='other'):
    for name in (name_en or '', name_ar or ''):
        n = re.sub(r'(?<=\d),(?=\d{3}\b)', '', name)
        for m in STRENGTH_RE.finditer(n):
            val = clean_num(m.group(1))
            unit_raw = m.group(2).lower()
            if unit_raw not in UNIT_MAP: continue
            unit, mult = UNIT_MAP[unit_raw]
            # skip if this number is actually a pack count (e.g. "20 قرص" won't match unit anyway)
            per = None
            if m.group(3):
                per = (clean_num(m.group(3)), (m.group(4) or 'ml').lower())
            elif m.group(4):
                per = (None, m.group(4).lower())
            base_val = val
            text = None
            if unit == 'g' and not per and form_key in CREAM_FORMS:
                continue
            if unit == 'mg':
                text = f"{fmt(val)} مجم"
            elif unit == 'mcg':
                text = f"{fmt(val)} ميكروجرام"
            elif unit == 'g':
                text = f"{fmt(val)} جم"
            elif unit == 'iu':
                text = f"{fmt(val)} وحدة"
            else:
                text = f"{fmt(val)}%"
            if per:
                punit = 'مل' if per[1] in ('ml','مل') else ('جم' if per[1] in ('gm','g','جم') else per[1])
                if per[0] is None:
                    text += f"/{punit}"
                else:
                    text += f"/{fmt(per[0])} {punit}"
            # normalized value in mg for comparison
            if unit == 'mg': mgval = val
            elif unit == 'g': mgval = val*1000
            elif unit == 'mcg': mgval = val/1000
            else: mgval = None
            if per and per[0]:
                pass
            return text, mgval, unit, val
    return None, None, None, None

def fmt(v):
    if v == int(v): return str(int(v))
    return ('%.3f' % v).rstrip('0').rstrip('.')

def parse_pack(name_en, name_ar):
    for name in (name_ar or '', name_en or ''):
        m = PACK_RE.search(name)
        if m:
            return f"{fmt(clean_num(m.group(1)))}"
        m = VOL_RE.search(name)
        if m:
            return f"{fmt(clean_num(m.group(1)))} مل"
    return None

RELEASE_RE = re.compile(r'\b(sr|xr|cr|er|mr|xl|od|retard|retard\.|sustained|extended[- ]release|prolonged|24h|24 hr|24hr)\b|مديد|ممتد|مستمر|طويل المفعول', re.I)
def parse_release(name_en, name_ar):
    m = RELEASE_RE.search((name_en or '') + ' ' + (name_ar or ''))
    return 'prolonged' if m else None

FORM_MAP = {
 'أقراص':'tablet','شراب':'syrup','بخاخ':'spray','كبسولات':'capsule','جل':'gel','حقن':'injection','صابون':'soap',
 'كريم':'cream','مستحضر تجميل':'cosmetic','سيروم':'serum','أكياس (ساشيه)':'sachet','قطرة':'drops','لبوس (تحاميل)':'suppository',
 'حلوى/مضغ':'gummy','محلول':'solution','لوشن':'lotion','شامبو':'shampoo','فوار':'effervescent','معلق (شراب)':'suspension',
 'أخرى':'other','غسول/محلول':'wash','زيت':'oil','مرهم':'ointment','ألبان طبية':'medical_milk','بودرة':'powder',
 'أعشاب/شاي':'herbal','مستلزمات':'supplies','لاصقة':'patch','معجون أسنان':'toothpaste','مكمل غذائي (بودرة)':'supplement_powder'}

DOSE_RE = re.compile(r'\d+(?:[.,]\d+)?\s*(?:mg|mcg|µg|gm|g|iu|%|ml|ملجم|مجم|جم|مل|وحدة)', re.I)
def ing_key(ing):
    if not ing: return ''
    s = str(ing).lower()
    s = re.sub(r'\([^)]*\)', ' ', s)
    s = DOSE_RE.sub(' ', s)
    s = re.sub(r'[^a-z0-9\u0600-\u06FF+ ]', ' ', s)
    parts = [p.strip() for p in re.split(r'[+,/]', s) if p.strip()]
    parts = [re.sub(r'\s+',' ',p) for p in parts]
    seen=[]; 
    for p in parts:
        if p not in seen: seen.append(p)
    return '+'.join(sorted(seen))

def build():
    wb = openpyxl.load_workbook(SRC, read_only=True)
    ws = wb['الأدوية']
    if os.path.exists(OUT): os.remove(OUT)
    db = sqlite3.connect(OUT)
    db.executescript('''
      CREATE TABLE drugs(
        id INTEGER PRIMARY KEY, name_ar TEXT, name_en TEXT, norm_ar TEXT, norm_en TEXT,
        ingredient TEXT, ing_key TEXT, form TEXT, form_key TEXT,
        strength TEXT, strength_mg REAL, strength_unit TEXT, strength_val REAL,
        pack TEXT, release_key TEXT, price REAL, old_price REAL,
        barcode TEXT, barcode_ok INTEGER, company TEXT, category TEXT);
      CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT);
    ''')
    stats = collections.Counter()
    rows=[]
    for r in ws.iter_rows(min_row=2, values_only=True):
        if r[0] is None: continue
        did = int(r[0]); name_ar=(r[1] or '').strip(); name_en=(r[2] or '').strip()
        ing=(r[3] or '').strip(); form=(r[4] or '').strip()
        price=r[5]; old=r[6]; bc=(str(r[7]).strip() if r[7] not in (None,'') else None)
        bok = 1 if (r[8]=='نعم') else (0 if r[8]=='لا' else None)
        comp=(r[9] or '').strip(); cat=(r[10] or '').strip()
        fk = FORM_MAP.get(form,'other')
        st, mgv, unit, sval = parse_strength(name_en, name_ar, fk)
        pk = parse_pack(name_ar, name_en)
        if not pk and fk in CREAM_FORMS:
            mm = re.search(r'(\d+(?:[.,]\d+)?)\s*(?:gm|g|جم|جرام)\b', (name_ar or '') + ' ' + (name_en or ''), re.I)
            if mm: pk = fmt(clean_num(mm.group(1))) + ' جم'
        ik = ing_key(ing)
        rows.append((did, name_ar, name_en, norm(name_ar), norm(name_en), ing, ik,
                     form, fk, st, mgv, unit, sval,
                     pk, parse_release(name_en,name_ar),
                     float(price) if price not in (None,'') else None,
                     float(old) if old not in (None,'') else None,
                     bc, bok, comp, cat))
        if st: stats['strength'] += 1
        if bc: stats['barcode'] += 1
        if ik: stats['ing'] += 1
    db.executemany('INSERT INTO drugs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', rows)
    db.executescript('''
      CREATE INDEX idx_barcode ON drugs(barcode);
      CREATE INDEX idx_ing ON drugs(ing_key);

      CREATE VIRTUAL TABLE drug_fts USING fts4(norm_text);
    ''')
    db.executemany('INSERT INTO drug_fts(rowid, norm_text) VALUES (?,?)',
                   [(r[0], (r[3]+' '+r[4]+' '+norm(r[5])+' '+norm(r[20])).strip()) for r in rows])
    db.execute("INSERT INTO meta VALUES('source','Egyptian Drug Database (eg-drugs), Oct/Nov 2026 snapshot')")
    db.execute("INSERT INTO meta VALUES('built','2026-12-15')")
    db.execute("INSERT INTO meta VALUES('count',?)", (str(len(rows)),))
    db.commit()
    db.execute('ANALYZE'); db.commit()
    print('rows', len(rows), dict(stats))
    print('db size MB', round(os.path.getsize(OUT)/1048576,1))
    db.close()

if __name__ == '__main__':
    build()
