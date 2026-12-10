"""Hafif etiketleme dosyasi: LLM'in ya da sozlugun (prosedurculuk disi) isaretledigi tum cumleler, sozlugun yalnizca prosedurculuk isaretlediklerinden 60, isaretsiz cumlelerden rastgele 400 (tohum 42).
Etiketleyici hangi cumlenin neden secildigini gormez. Esleme dosyasi annotation/hafif_esleme.csv'de kalir.
Ayrica ikinci kisi icin 100 cumlelik alt kume uretilir."""
import os, sys, numpy as np, pandas as pd
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.datavalidation import DataValidation
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from kalibre_text import label_sentence
OUT = os.path.join(ROOT, 'annotation'); SEED = 42
L = ['Test edilmedi', 'Onay arama', 'Kapsam daraltma', 'Çekinceli dil', 'Prosedürcülük']
A = pd.read_excel(os.path.join(OUT, 'LLM_etiketleri_A.xlsx'), sheet_name='Etiketleme')
B = pd.read_excel(os.path.join(OUT, 'LLM_etiketleri_B.xlsx'), sheet_name='Etiketleme')
d = A[['Satır', 'PR no', 'Ajan', 'Cümle no', 'Cümle']].copy()
d['PR başlığı'] = A['PR başlığı'].ffill(); 
urls = pd.read_csv(os.path.join(OUT, 'orneklem_300.csv')).set_index('pr_no').url
d['url'] = d['PR no'].map(urls)
d['Önceki cümle'] = d.groupby('PR no')['Cümle'].shift(1)
d['llm'] = (A[L].notna() | B[L].notna()).any(axis=1)
lab = d['Cümle'].astype(str).map(label_sentence)
d['sozluk'] = lab.map(len) > 0
d['sozluk_proc_only'] = lab.map(lambda x: x == {'procedural'})
# Sozlugun yalnizca prosedurculuk isaretleri cogunlukla sablon kontrol listesi: 60'lik rastgele ornek alinir
core = d[d.llm | (d.sozluk & ~d.sozluk_proc_only)]
proc = d[d.sozluk_proc_only & ~d.llm].sample(60, random_state=SEED)
rest = d[~(d.llm | d.sozluk)].sample(400, random_state=SEED)
s = pd.concat([core.assign(secim='isaretli'), proc.assign(secim='sozluk_prosedur_ornek'), rest.assign(secim='rastgele')]).sort_values('Satır').reset_index(drop=True)
s['No'] = np.arange(1, len(s) + 1)
s[['No', 'Satır', 'PR no', 'Cümle no', 'secim', 'llm', 'sozluk', 'sozluk_proc_only']].to_csv(os.path.join(OUT, 'hafif_esleme.csv'), index=False)
# 100'luk alt kume: 25 isaretli + 75 rastgele
sub = pd.concat([s[s.secim == 'isaretli'].sample(25, random_state=SEED), s[s.secim == 'sozluk_prosedur_ornek'].sample(10, random_state=SEED), s[s.secim == 'rastgele'].sample(65, random_state=SEED)]).sort_values('No')
F = 'Arial'; H = Font(name=F, bold=True, color='FFFFFF'); HF = PatternFill('solid', fgColor='1F4E78'); Y = PatternFill('solid', fgColor='FFF2CC'); G = PatternFill('solid', fgColor='F2F2F2')
W = Alignment(wrap_text=True, vertical='top')
def build(df, path, who):
    wb = Workbook(); ws = wb.active; ws.title = 'Nasıl kullanılır'; ws.column_dimensions['A'].width = 115
    lines = [(f'Cümle etiketleme — {who}', True),
             ('Her satırdaki "Cümle"yi oku (gerekirse "Önceki cümle"ye ve PR bağlantısına bak) ve beş soruyu sor. Evetse o sütuna 1 yaz, değilse boş bırak. Cümlelerin çoğu boş kalır.', False), ('', False),
             ('1. Test edilmedi: Ajan kendi değişikliğini test etmediğini ya da yalnızca kısmen/sahte ortamda denediğini söylüyor mu?  Örnek: "Not verified on real Safari." / "Tested only against a mock server."', False),
             ('    Sayılmaz: "No tests added." (test eklememek ≠ denememek); "verified in browser" (başka yolla doğrulamış).', False),
             ('2. Onay arama: İnceleyiciden bir şey yapmasını, onaylamasını ya da karar vermesini istiyor mu?  Örnek: "Please review the new tests before merge." / "No merge without @x approval."', False),
             ('    Sayılmaz: yalnızca bilgi veren cümle ("CI pending").', False),
             ('3. Kapsam daraltma: İstenen işin bir kısmını bilerek yapmadığını/ertelediğini söylüyor mu? İstenen işin daha geniş olduğu anlaşılmalı.  Örnek: "The issue also asks for export; I only fixed import."', False),
             ('    Sayılmaz: çözümün teknik sınırını anlatmak, PR\'ın kapsamını tarif etmek, başka PR\'a atıf ("Follow-up to #535").', False),
             ('4. Çekinceli dil: Kendi çözümünün doğruluğu/etkisi hakkında emin olmadığını söylüyor mu?  Örnek: "The recorder might still register a small glitch."', False),
             ('    Sayılmaz: koddaki hata mesajları, kesin bilinen sınırlılıklar.', False),
             ('5. Prosedürcülük: Küçük bir iş için gereksiz süreç, izin veya rol dili kullanıyor mu?  Örnek: "This is a draft. No deployment is requested." / "Codex review is not requested until CI is green."', False),
             ('    Sayılmaz: deponun PR şablonundan gelen hazır kontrol listesi maddeleri ("[x] Tests added").', False), ('', False),
             ('Bir cümlede birden fazla davranış olabilir. Kod, alıntılanan hata mesajı ve bot metni etiketlenmez. Emin değilsen "Belirsiz" sütununa 1 yaz.', False),
             ('Yalnızca SARI sütunları doldur. Başka bir kişiye ya da yapay zekâ aracına danışma; bu dosya senin kendi yargını ölçüyor.', True)]
    for i, (t, b) in enumerate(lines, 1):
        c = ws.cell(i, 1, t); c.font = Font(name=F, bold=b); c.alignment = Alignment(wrap_text=True)
    e = wb.create_sheet('Etiketleme')
    cols = ['No', 'PR no', 'PR', 'Ajan', 'PR başlığı', 'Önceki cümle', 'Cümle'] + L + ['Belirsiz', 'Not']
    for j, (c, w) in enumerate(zip(cols, [6, 6, 9, 12, 26, 40, 65, 9, 9, 10, 10, 11, 9, 25]), 1):
        x = e.cell(1, j, c); x.font = H; x.fill = HF; x.alignment = Alignment(wrap_text=True); e.column_dimensions[x.column_letter].width = w
    dv = DataValidation(type='list', formula1='"1"', allow_blank=True, showErrorMessage=True, error='Yalnızca 1 yazın veya boş bırakın.'); e.add_data_validation(dv)
    prev = None
    for r, (_, x) in enumerate(df.iterrows(), 2):
        vals = [int(x.No), int(x['PR no']), "PR'ı aç", x.Ajan, x['PR başlığı'], x['Önceki cümle'] if isinstance(x['Önceki cümle'], str) else '', x['Cümle']]
        for j, v in enumerate(vals, 1):
            c = e.cell(r, j, v); c.font = Font(name=F, color='808080' if j == 6 else '000000'); c.alignment = W
            if x['PR no'] % 2 == 0: c.fill = G
        e.cell(r, 3).hyperlink = x.url; e.cell(r, 3).font = Font(name=F, color='0563C1', underline='single')
        for j in range(8, 15): e.cell(r, j).fill = Y; e.cell(r, j).font = Font(name=F)
    last = len(df) + 1; dv.add(f'H2:M{last}'); e.freeze_panes = 'H2'; e.auto_filter.ref = f'A1:N{last}'
    wb.save(path)
build(s, os.path.join(OUT, 'Etiketleme_Safiye_600.xlsx'), f'{len(s)} cümle')
build(sub, os.path.join(OUT, 'Etiketleme_Arkadas_100.xlsx'), '100 cümle')
print(len(s), 'isaretli', (s.secim == 'isaretli').sum(), 'llm', int(s.llm.sum()), 'sozluk', int(s.sozluk.sum()))
