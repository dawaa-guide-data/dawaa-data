#!/usr/bin/env python3
"""Turn the public eg-drugs CSV into the xlsx snapshot that make_delta.py expects.
usage: make_snapshot.py eg_drugs.csv out.xlsx

Source: https://github.com/mahmoudfalous/eg-drugs (data/eg_drugs.csv, CC-BY-4.0).
Columns written, in the shipped export's order:
 0 id, 1 الاسم التجاري عربي, 2 الاسم التجاري إنجليزي, 3 المادة الفعالة, 4 الشكل الدوائي,
 5 السعر للجمهور, 6 السعر السابق, 7 الباركود, 8 باركود صحيح؟, 9 الشركة المنتجة, 10 التصنيف
"""
import csv, re, sys, openpyxl

# longest / most specific first; values are keys of build_db.FORM_MAP
FORMS = [
    ('لبوس', 'لبوس (تحاميل)'), ('تحاميل', 'لبوس (تحاميل)'),
    ('قطرة', 'قطرة'), ('قطره', 'قطرة'), ('drops', 'قطرة'), ('eye drop', 'قطرة'),
    ('بخاخ', 'بخاخ'), ('spray', 'بخاخ'),
    ('فوار', 'فوار'), ('effervescent', 'فوار'),
    ('معلق', 'معلق (شراب)'), ('suspension', 'معلق (شراب)'),
    ('شراب', 'شراب'), ('syrup', 'شراب'),
    ('كبسول', 'كبسولات'), ('capsule', 'كبسولات'), ('caps', 'كبسولات'),
    ('أقراص', 'أقراص'), ('اقراص', 'أقراص'), ('قرص', 'أقراص'), ('tablet', 'أقراص'), ('tabs', 'أقراص'),
    ('حقن', 'حقن'), ('أمبول', 'حقن'), ('امبول', 'حقن'), ('فيال', 'حقن'), ('ampoule', 'حقن'), ('vial', 'حقن'), ('injection', 'حقن'),
    ('كريم', 'كريم'), ('cream', 'كريم'),
    ('مرهم', 'مرهم'), ('ointment', 'مرهم'),
    ('جل', 'جل'), ('gel', 'جل'),
    ('لوشن', 'لوشن'), ('lotion', 'لوشن'),
    ('شامبو', 'شامبو'), ('shampoo', 'شامبو'),
    ('غسول', 'غسول/محلول'), ('wash', 'غسول/محلول'),
    ('سيروم', 'سيروم'), ('serum', 'سيروم'),
    ('صابون', 'صابون'), ('soap', 'صابون'),
    ('محلول', 'محلول'), ('solution', 'محلول'),
    ('أكياس', 'أكياس (ساشيه)'), ('اكياس', 'أكياس (ساشيه)'), ('ساشيه', 'أكياس (ساشيه)'), ('sachet', 'أكياس (ساشيه)'),
    ('بودرة', 'بودرة'), ('powder', 'بودرة'),
    ('زيت', 'زيت'), ('oil', 'زيت'),
    ('معجون', 'معجون أسنان'), ('toothpaste', 'معجون أسنان'),
    ('لاصقة', 'لاصقة'), ('patch', 'لاصقة'),
    ('شاي', 'أعشاب/شاي'), ('أعشاب', 'أعشاب/شاي'), ('herbal', 'أعشاب/شاي'),
]

ILLEGAL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')

def clean(v):
    return ILLEGAL.sub(' ', v).strip() if isinstance(v, str) else v

def form_of(name_ar, name_en):
    hay_ar = (name_ar or '')
    hay_en = (name_en or '').lower()
    for needle, form in FORMS:
        if needle.isascii():
            if needle in hay_en:
                return form
        elif needle in hay_ar:
            return form
    return 'أخرى'

def main(src, out):
    wb = openpyxl.Workbook(write_only=True)
    ws = wb.create_sheet('الأدوية')
    ws.append(['#', 'الاسم التجاري عربي', 'الاسم التجاري إنجليزي', 'المادة الفعالة', 'الشكل الدوائي',
               'السعر للجمهور ج.م', 'السعر السابق ج.م', 'الباركود', 'باركود صحيح؟', 'الشركة المنتجة', 'التصنيف'])
    n = 0
    with open(src, newline='', encoding='utf-8-sig') as fh:
        for row in csv.DictReader(fh):
            name_ar = clean((row.get('arabic') or '').strip())
            name_en = clean((row.get('name') or '').strip())
            if not name_en and not name_ar:
                continue
            price = (row.get('price') or '').strip()
            old = (row.get('oldprice') or '').strip()
            barcode = (row.get('barcode') or '').strip()
            valid = (row.get('barcode_valid') or '').strip()
            ws.append([
                row.get('id') or None, name_ar, name_en, clean((row.get('active') or '').strip()),
                form_of(name_ar, name_en),
                float(price) if price else None,
                float(old) if old else None,
                barcode or None,
                'نعم' if valid == '1' else ('لا' if barcode else None),
                clean((row.get('company') or '').strip()),
                clean((row.get('description') or '').strip()),
            ])
            n += 1
    wb.save(out)
    print('rows written', n, '->', out)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
