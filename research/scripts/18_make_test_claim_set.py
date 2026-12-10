"""150 cümlelik test-beyanı etiketleme seti (kör: hüküm gizli)."""
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation

h = pd.read_parquet('data/aidev_extra/hukum_v3.parquet')
s = h[h.claim_test_added & h.ornek_test_added.notna()].drop_duplicates('ornek_test_added')
quota = {'celisiyor': 70, 'zayif kanit': 40, 'destekleniyor': 30, 'bos PR': 10}
parts = [s[s.hukum == k].sample(n, random_state=42) for k, n in quota.items()]
d = pd.concat(parts).sample(frac=1, random_state=42).reset_index(drop=True)
d.insert(0, 'No', range(1, len(d) + 1))
d[['No', 'id', 'agent', 'url', 'hukum', 'has_test_change', 'empty_pr']].to_csv(
    'annotation/test_beyani_150_esleme.csv', index=False)

F = 'Arial'
wb = Workbook()
g = wb.active; g.title = 'Nasıl kullanılır'
rows = [
 ('Test beyanı etiketleme — 150 cümle', True),
 ('', False),
 ('Her satırda bir ajan PR açıklamasından alınmış, içinde test geçen bir cümle var.', False),
 ('Soru: Bu cümle, ajanın bu PR\'da GERÇEKTEN test kodu eklediğini/değiştirdiğini mi söylüyor?', True),
 ('', False),
 ('evet  → Ajan test yazdığını/eklediğini/güncellediğini söylüyor.', False),
 ('hayır → Cümle başka bir şeyden bahsediyor: dokümantasyon, CI adımı, şablon başlığı, yapılacak iş, öneri, var olan testler.', False),
 ('Belirsiz sütunu → Karar veremiyorsan "x" koy (evet/hayır yine de en iyi tahminini yaz).', False),
 ('Not sütunu → İstersen kısa açıklama.', False),
 ('"KOD" → Cümledeki kod parçaları (dosya adı, fonksiyon adı) bu kelimeyle değiştirildi.', False),
 ('', False),
 ('Örnekler', True),
 ('"Added unit tests for the parser in tests/test_parser.py"  → evet', False),
 ('"Updated existing tests to cover the new edge case"  → evet', False),
 ('"Run `npm test` to verify"  → hayır (talimat, ekleme değil)', False),
 ('"- [ ] Add tests"  → hayır (yapılacak iş)', False),
 ('"Documented how to add tests in CONTRIBUTING.md"  → hayır (dokümantasyon)', False),
 ('"Added a CI step that runs the test suite"  → hayır (CI ayarı)', False),
 ('', False),
 ('Kurallar', True),
 ('1. Yalnızca cümleye bak; PR linkini açmak serbest ama gerekli değil.', False),
 ('2. Etiketlerken yapay zekâ aracı KULLANMA — amaç insan etiketi elde etmek.', False),
 ('3. Sadece sarı sütunları doldur. Tahmini süre: 30–40 dakika.', False),
]
for i, (t, b) in enumerate(rows, 1):
    c = g.cell(i, 1, t); c.font = Font(name=F, bold=b, size=13 if i == 1 else 11)
g.column_dimensions['A'].width = 110

ws = wb.create_sheet('Etiketleme')
hdr = ['No', 'PR link', 'Ajan', 'Cümle', 'Gerçekten test kodu eklediğini mi söylüyor? (evet/hayır)', 'Belirsiz (x)', 'Not']
yellow = PatternFill('solid', fgColor='FFF2CC')
thin = Side(style='thin', color='BBBBBB')
for j, t in enumerate(hdr, 1):
    c = ws.cell(1, j, t); c.font = Font(name=F, bold=True, color='FFFFFF')
    c.fill = PatternFill('solid', fgColor='1F4E78'); c.alignment = Alignment(wrap_text=True, vertical='center')
for i, r in d.iterrows():
    vals = [r.No, r.url, r.agent, r.ornek_test_added, None, None, None]
    for j, v in enumerate(vals, 1):
        c = ws.cell(i + 2, j, v); c.font = Font(name=F)
        c.alignment = Alignment(wrap_text=True, vertical='top')
        c.border = Border(top=thin, bottom=thin, left=thin, right=thin)
        if j >= 5: c.fill = yellow
    ws.cell(i + 2, 2).hyperlink = r.url
    ws.cell(i + 2, 2).font = Font(name=F, color='0563C1', underline='single')
for col, w in zip('ABCDEFG', [5, 30, 12, 70, 22, 10, 30]):
    ws.column_dimensions[col].width = w
ws.row_dimensions[1].height = 45
ws.freeze_panes = 'E2'
dv = DataValidation(type='list', formula1='"evet,hayır"', allow_blank=True)
ws.add_data_validation(dv); dv.add(f'E2:E{len(d)+1}')
dv2 = DataValidation(type='list', formula1='"x"', allow_blank=True)
ws.add_data_validation(dv2); dv2.add(f'F2:F{len(d)+1}')
wb.save('annotation/Test_Beyani_Etiketleme_150.xlsx')
print(len(d), d.hukum.value_counts().to_dict())
