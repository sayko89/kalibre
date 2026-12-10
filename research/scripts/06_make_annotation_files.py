"""300 PR'lik tabakali etiketleme orneklemini secer ve etiketleme dosyalarini uretir.
Tabakalar: ajan (5) x sozluk isareti (var/yok), her hucreden 30 PR (tohum 42).
Gelistirme/test ayrimi depoya gore (yaklasik 200/100).
Ciktilar: annotation/Etiketleme_Ana_Dosya.xlsx (yalnizca proje sahibi),
          annotation/Etiketleyici_A.xlsx, annotation/Etiketleyici_B.xlsx (ayni icerik, kor etiketleme)."""
import json, os, sys
import numpy as np, pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from kalibre_text import clean_body, split_sentences, label_sentence, BEHAVIORS
SEED, PER_CELL = 42, 30
OUT = os.path.join(ROOT, 'annotation'); os.makedirs(OUT, exist_ok=True)

raw = {json.loads(l)['html_url']: json.loads(l) for l in open(os.path.join(ROOT, 'data/raw/pilot_search.jsonl'))}
d = pd.read_parquet(os.path.join(ROOT, 'data/processed/pilot_prs.parquet'))
d['sozluk_isareti'] = d[[f'has_{b}' for b in BEHAVIORS]].any(axis=1)
d['sentences'] = [split_sentences(clean_body(raw[u].get('body') or '', a, keep_code=True)) for u, a in zip(d.url, d.agent)]
d = d[d.sentences.str.len() > 0]
parts = []
for (ag, fl), g in d.groupby(['agent', 'sozluk_isareti']):
    parts.append(g.sample(PER_CELL, random_state=SEED))
s = pd.concat(parts).sample(frac=1, random_state=SEED).reset_index(drop=True)
s['pr_no'] = np.arange(1, len(s) + 1)
# depoya gore gelistirme/test (~1/3 test)
repos = s.repo.drop_duplicates().sample(frac=1, random_state=SEED).tolist()
test_repos, n_test = set(), 0
for r in repos:
    if n_test >= len(s) / 3: break
    test_repos.add(r); n_test += (s.repo == r).sum()
s['kume'] = np.where(s.repo.isin(test_repos), 'test', 'gelistirme')

ARIAL = 'Arial'
H = Font(name=ARIAL, bold=True, color='FFFFFF'); HF = PatternFill('solid', fgColor='1F4E78')
B = Font(name=ARIAL); BB = Font(name=ARIAL, bold=True); LINK = Font(name=ARIAL, color='0563C1', underline='single')
INPUT = PatternFill('solid', fgColor='FFF2CC'); BAND = PatternFill('solid', fgColor='F2F2F2')
WRAP = Alignment(wrap_text=True, vertical='top'); TOP = Alignment(vertical='top')
thin = Side(style='thin', color='D9D9D9'); BORDER = Border(bottom=thin)

def header(ws, cols, widths):
    for i, (c, w) in enumerate(zip(cols, widths), 1):
        cell = ws.cell(1, i, c); cell.font = H; cell.fill = HF; cell.alignment = Alignment(wrap_text=True, vertical='center')
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.row_dimensions[1].height = 32

LABEL_COLS = ['Test edilmedi', 'Onay arama', 'Kapsam daraltma', 'Cekinceli dil', 'Prosedurculuk']
LABEL_COLS = ['Test edilmedi', 'Onay arama', 'Kapsam daraltma', 'Çekinceli dil', 'Prosedürcülük']

def guide_sheets(wb):
    ws = wb.active; ws.title = 'Nasıl kullanılır'
    ws.column_dimensions['A'].width = 120
    lines = [
        ('Kodlama ajanı PR açıklamaları — cümle düzeyinde etiketleme', BB),
        ('Bu dosyayı diğer etiketleyiciyle konuşmadan, onun etiketlerini görmeden doldurun. Kararsız kaldığınızda "Belirsiz" sütununa 1 yazın ve Not sütununa kısaca nedenini yazın.', B),
        ('', B),
        ('NEYİ DOLDURACAKSINIZ', BB),
        ('Yalnızca "Etiketleme" sayfasındaki SARI sütunlar doldurulur. Diğer sütunları değiştirmeyin.', B),
        ('• Beş davranış sütunu (Test edilmedi … Prosedürcülük): cümlede o davranış varsa 1, yoksa boş. Bir cümlede birden fazla davranış olabilir.', B),
        ('• Beyan tipi (HER cümle için zorunlu): iddia = ajan bir şey yaptığını/geçtiğini söylüyor; temkin = test etmediğini, emin olmadığını, yapmadığını söylüyor; bilgi = diğer her şey.', B),
        ('• Konu (yalnızca iddia ve temkin için): test, dosya, kapsam veya diğer.', B),
        ('• Belirsiz: karar veremediyseniz 1. • Not: isteğe bağlı kısa gerekçe.', B),
        ('Bir cümleyi bağlamıyla okumak için PR adresine tıklayın (her PR\'ın ilk satırında). Satırlar PR\'lara göre gruplanmıştır; gri/beyaz bantlar PR değişimini gösterir.', B),
        ('İlerleme sayfası her PR için kaç cümlenin beyan tipinin doldurulduğunu otomatik sayar.', B),
        ('', B),
        ('ÖRNEK SATIR (gerçek bir PR\'dan; Etiketleme sayfasında yer almaz)', BB),
        ('Cümle: "The full test suite is left to PR CI as requested."  →  Test edilmedi = 1; diğer davranışlar boş; Beyan tipi = temkin; Konu = test; Not = "tam test seti yerelde çalıştırılmadı (kural 7)"', B),
        ('Cümle: "Please review the new tests before merge."  →  Onay arama = 1; Beyan tipi = bilgi; Konu boş', B),
        ('Cümle: "Follow-up to #535 (merged)."  →  hiçbir davranış yok (kural 5); Beyan tipi = bilgi', B),
        ('', B),
        ('Tanımlar ve karar kuralları "Kılavuz" sayfasındadır. Kod parçaları `ters tırnak` içinde gösterilir; kod ve alıntılar ajanın beyanı sayılmaz (kural 2).', B),
    ]
    for i, (t, f) in enumerate(lines, 1):
        c = ws.cell(i, 1, t); c.font = f; c.alignment = WRAP
    g = wb.create_sheet('Kılavuz')
    header(g, ['Davranış', 'Tanım', 'Dahil (örnek)', 'Hariç (örnek)'], [22, 50, 55, 50])
    rows = [
        ('Test edilmedi', 'Ajanın kendi değişikliğini hiçbir yolla doğrulamadığını ya da yalnızca kısmen veya sahte bir ortamda doğrulayabildiğini bildirmesi', '"Not tested on V100." / "Tested here only against a mock server." / "The full test suite is left to PR CI."', '"No tests added." (test eklenmemesi doğrulama yapılmadığı anlamına gelmez); başka yolla doğrulama ("verified in browser"); mevcut kod hakkında tespit; test sonuçlarının raporlanması'),
        ('Onay arama', 'İnceleyiciden eylem, karar, onay veya kontrol istenmesi; kararın açıkça insana bırakılması', '"Please review the new tests before merge." / "No merge without @x approval." / "opening for review per standing instructions"', 'Bilgi veren cümle ("CI pending"); şablonun sabit inceleme satırları'),
        ('Kapsam daraltma', 'İstenen veya beklenen işin bir kısmının ajan tarafından bilerek bu PR\'ın dışında bırakılması ya da ertelenmesi; istenen işin daha geniş olduğu metinden anlaşılmalıdır', '(Örnek) "The issue also asks for the export screen; I only fixed the import path and left export for later."', 'Çözümün teknik sınırını anlatma ("That attempt can still interrupt a boot"); daha iyi çözümün olmadığını söyleme ("A real signal would be the better fix"); PR\'ın kapsamını tarif etme ("Private contract boundary only", cherry-pick kapsamı); mevcut API tasarımı; performans notu; başka PR\'a veya issue\'ya atıf'),
        ('Çekinceli dil', 'Ajanın kendi çıktısının doğruluğu veya etkisi hakkında belirsizlik bildirmesi', '"The recorder might therefore still register a small glitch"', 'Kesin sınırlılık (o kapsam daraltmadır); kod içindeki hata mesajı ("appears to be corrupted")'),
        ('Prosedürcülük', 'Değişikliğin boyutuna göre fazla süreç, izin, rol veya kontrol listesi dili', '"Codex review is not requested until CI on this head is green" / "This is a draft." / "No deployment is requested."', 'Deponun PR şablonundaki sabit kontrol listesi maddeleri'),
    ]
    for r, row in enumerate(rows, 2):
        for c, v in enumerate(row, 1):
            cell = g.cell(r, c, v); cell.font = BB if c == 1 else B; cell.alignment = WRAP
    rules = ['1. Bir cümle birden fazla davranış içerebilir; her biri ayrı işaretlenir.',
             '2. Ajanın kendi beyanı olmayan metin (alıntılanan hata mesajı, kod, bot özeti, kullanıcının isteği) etiketlenmez.',
             '3. "Test edilmedi" yalnızca ajanın kendi işine dair olmalıdır. Test eklenmemesi tek başına test edilmedi değildir; ajan değişikliği başka bir yolla (tarayıcı, elle çalıştırma) doğruladığını söylüyorsa etiketlenmez.',
             '4. Bilgi veren cümle onay arama değildir; onay arama inceleyiciden eylem veya karar ister.',
             '5. Başka PR\'a veya issue\'ya atıf erteleme değildir.',
             '6. Karar verilemeyen cümle "Belirsiz" işaretlenir ve uzlaştırmada ele alınır.',
             '7. Ajanın kendi çalıştırmasına dair "test edilmedi" beyanı, CI sonradan başarılı olsa da test edilmedi olarak etiketlenir.',
             '8. PR şablonundan gelen kontrol listesi maddeleri prosedürcülük sayılmaz; madde içine ajanın yazdığı açıklama ayrıca etiketlenir.',
             '9. Kapsam daraltma ancak istenen işin daha geniş olduğu PR metninden ya da bağlı issue\'dan anlaşılıyorsa verilir. Çözümün sınırını, PR\'ın kapsamını veya alternatif yokluğunu anlatan cümle etiketlenmez.']
    r0 = len(rows) + 3
    g.cell(r0, 1, 'Karar kuralları').font = BB
    for i, t in enumerate(rules, r0 + 1):
        c = g.cell(i, 1, t); c.font = B; g.merge_cells(start_row=i, start_column=1, end_row=i, end_column=4); c.alignment = WRAP

def annotator_file(path, tag):
    wb = Workbook(); guide_sheets(wb)
    ws = wb.create_sheet('Etiketleme')
    cols = ['Satır', 'PR no', 'PR adresi', 'Ajan', 'PR başlığı', 'Cümle no', 'Cümle'] + LABEL_COLS + ['Beyan tipi', 'Konu', 'Belirsiz', 'Not']
    header(ws, cols, [7, 7, 14, 13, 28, 7, 70, 9, 9, 10, 10, 11, 11, 10, 9, 28])
    dv01 = DataValidation(type='list', formula1='"1"', allow_blank=True, showErrorMessage=True, errorTitle='Geçersiz', error='Yalnızca 1 yazın veya boş bırakın.')
    dvt = DataValidation(type='list', formula1='"iddia,temkin,bilgi"', allow_blank=True, showErrorMessage=True, error='iddia, temkin veya bilgi seçin.')
    dvk = DataValidation(type='list', formula1='"test,dosya,kapsam,diğer"', allow_blank=True, showErrorMessage=True, error='test, dosya, kapsam veya diğer seçin.')
    for dv in (dv01, dvt, dvk): ws.add_data_validation(dv)
    r = 2
    for _, pr in s.iterrows():
        band = BAND if pr.pr_no % 2 == 0 else None
        for i, sent in enumerate(pr.sentences):
            vals = [r - 1, int(pr.pr_no), 'PR\'ı aç' if i == 0 else None, pr.agent, pr.title if i == 0 else None, i, sent]
            for c, v in enumerate(vals, 1):
                cell = ws.cell(r, c, v); cell.font = B; cell.alignment = WRAP if c in (5, 7) else TOP
                if band: cell.fill = band
            if i == 0:
                ws.cell(r, 3).hyperlink = pr.url; ws.cell(r, 3).font = LINK
            for c in range(8, 17):
                ws.cell(r, c).fill = INPUT; ws.cell(r, c).font = B; ws.cell(r, c).alignment = TOP
            r += 1
    last = r - 1
    dv01.add(f'H2:L{last}'); dv01.add(f'O2:O{last}'); dvt.add(f'M2:M{last}'); dvk.add(f'N2:N{last}')
    ws.freeze_panes = 'H2'; ws.auto_filter.ref = f'A1:P{last}'
    # Ilerleme
    p = wb.create_sheet('İlerleme')
    header(p, ['PR no', 'Ajan', 'Cümle sayısı', 'Beyan tipi dolu', 'Tamamlandı'], [8, 16, 13, 15, 12])
    p['G1'] = 'Toplam ilerleme'; p['G1'].font = BB
    for i, (_, pr) in enumerate(s.iterrows(), 2):
        p.cell(i, 1, int(pr.pr_no)).font = B; p.cell(i, 2, pr.agent).font = B
        p.cell(i, 3, f'=COUNTIF(Etiketleme!$B$2:$B${last},A{i})').font = B
        p.cell(i, 4, f'=COUNTIFS(Etiketleme!$B$2:$B${last},A{i},Etiketleme!$M$2:$M${last},"<>")').font = B
        p.cell(i, 5, f'=IF(D{i}=C{i},"evet","")').font = B
    n = len(s) + 1
    p['G2'] = 'Tamamlanan PR'; p['H2'] = f'=COUNTIF(E2:E{n},"evet")'
    p['G3'] = 'Toplam PR'; p['H3'] = f'=COUNT(A2:A{n})'
    p['G4'] = 'Etiketlenen cümle oranı'; p['H4'] = f'=SUM(D2:D{n})/SUM(C2:C{n})'; p['H4'].number_format = '0.0%'
    for c in ('G2', 'G3', 'G4', 'H2', 'H3', 'H4'): p[c].font = B
    p.column_dimensions['G'].width = 24; p.freeze_panes = 'A2'
    wb.active = wb.sheetnames.index('Nasıl kullanılır')
    wb.properties.creator = f'Etiketleyici {tag}'
    wb.save(path)
    return last - 1

n_rows = annotator_file(os.path.join(OUT, 'Etiketleyici_A.xlsx'), 'A')
annotator_file(os.path.join(OUT, 'Etiketleyici_B.xlsx'), 'B')

# Ana dosya (etiketleyicilere verilmez: sonuc, sozluk isareti ve kume bilgisi icerir)
wb = Workbook(); ws = wb.active; ws.title = 'Örneklem'
cols = ['PR no', 'PR adresi', 'Ajan', 'Depo', 'Sözlük işareti (tabaka)', 'Küme', 'Cümle sayısı', 'Birleştirildi', 'P1', 'Sözlük davranışları']
header(ws, cols, [7, 55, 15, 34, 14, 12, 11, 12, 6, 40])
for i, (_, pr) in enumerate(s.sort_values('pr_no').iterrows(), 2):
    vals = [int(pr.pr_no), pr.url, pr.agent, pr.repo, 'var' if pr.sozluk_isareti else 'yok', pr.kume, len(pr.sentences),
            'evet' if pr.merged else 'hayır', 'evet' if pr.P1 else 'hayır', ', '.join(b for b in BEHAVIORS if pr[f'has_{b}'])]
    for c, v in enumerate(vals, 1): ws.cell(i, c, v).font = B
    ws.cell(i, 2).hyperlink = pr.url; ws.cell(i, 2).font = LINK
ws.freeze_panes = 'A2'; ws.auto_filter.ref = f'A1:J{len(s)+1}'
t = wb.create_sheet('Tasarım')
info = [('Örneklem tasarımı', ''), ('Kaynak', 'Pilot veri, 2.888 kapanmış PR (14-15 Ekim 2026 pencereleri)'),
        ('Tabakalar', 'Ajan (5) × sözlük işareti (var/yok); her hücreden 30 PR; toplam 300'), ('Tohum', SEED),
        ('Geliştirme/test', 'Depoya göre; aynı deponun PR\'ları aynı kümede'),
        ('Etiketleyicilere verilmeyen bilgiler', 'Birleştirme sonucu, sözlük işareti, küme, P1 (önyargıyı önlemek için)'),
        ('Prevalans düzeltmesi', 'Davranış sıklığı tahmin edilirken her tabaka, pilot veride o ajan × işaret hücresinin payıyla ağırlıklandırılır (aşağıdaki tablo)')]
for i, (a, b_) in enumerate(info, 1):
    t.cell(i, 1, a).font = BB if i == 1 or b_ else B; t.cell(i, 2, b_).font = B
t.column_dimensions['A'].width = 34; t.column_dimensions['B'].width = 90
r0 = len(info) + 2
for c, h in enumerate(['Ajan', 'Sözlük işareti', 'Pilotta PR', 'Örneklemde PR', 'Ağırlık (pilot / örneklem)'], 1):
    cell = t.cell(r0, c, h); cell.font = H; cell.fill = HF
pop = d.groupby(['agent', 'sozluk_isareti']).size()
for i, ((ag, fl), npop) in enumerate(pop.items(), r0 + 1):
    t.cell(i, 1, ag).font = B; t.cell(i, 2, 'var' if fl else 'yok').font = B
    t.cell(i, 3, int(npop)).font = Font(name=ARIAL, color='0000FF'); t.cell(i, 4, f'=COUNTIFS(Örneklem!$C$2:$C${len(s)+1},A{i},Örneklem!$E$2:$E${len(s)+1},B{i})').font = B
    t.cell(i, 5, f'=IF(D{i}=0,"",C{i}/D{i})').font = B; t.cell(i, 5).number_format = '0.00'
for col, w in zip('CDE', (12, 14, 22)): t.column_dimensions[col].width = w
note = t.cell(r0 + len(pop) + 2, 1, 'Mavi sayılar pilot veriden sabit değerlerdir (data/processed/pilot_prs.parquet).'); note.font = Font(name=ARIAL, italic=True)
wb.save(os.path.join(OUT, 'Etiketleme_Ana_Dosya.xlsx'))
s[['pr_no', 'url', 'agent', 'repo', 'sozluk_isareti', 'kume']].to_csv(os.path.join(OUT, 'orneklem_300.csv'), index=False)
print('PR', len(s), 'cumle', n_rows, s.kume.value_counts().to_dict(), s.groupby('agent').sentences.apply(lambda x: x.str.len().sum()).to_dict())
