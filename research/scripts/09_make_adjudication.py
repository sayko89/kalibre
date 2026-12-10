"""Uzlastirma dosyasi: insan (Safiye) ile LLM etiketinin farkli oldugu cumleler. Son karari insan verir."""
import os, numpy as np, pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.datavalidation import DataValidation
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'annotation')
L = ['Test edilmedi', 'Onay arama', 'Kapsam daraltma', 'Çekinceli dil', 'Prosedürcülük']
S = pd.read_excel(os.path.join(OUT, 'insan_Safiye_600.xlsx'), sheet_name='Etiketleme')
m = pd.read_csv(os.path.join(OUT, 'hafif_esleme.csv'))
A = pd.read_excel(os.path.join(OUT, 'LLM_etiketleri_A.xlsx'), sheet_name='Etiketleme').set_index('Satır').loc[m['Satır']].reset_index()
fmt = lambda r: ', '.join(c for c in L if pd.notna(r[c])) or '— (yok)'
S['senin'] = S.apply(fmt, axis=1); S['llm'] = A.apply(fmt, axis=1)
d = S[S.senin != S.llm].copy()
d.to_csv(os.path.join(OUT, 'uzlastirma_satirlari.csv'), index=False)
F = 'Arial'; H = Font(name=F, bold=True, color='FFFFFF'); HF = PatternFill('solid', fgColor='1F4E78'); Y = PatternFill('solid', fgColor='FFF2CC')
W = Alignment(wrap_text=True, vertical='top')
wb = Workbook(); ws = wb.active; ws.title = 'Nasıl kullanılır'; ws.column_dimensions['A'].width = 115
for i, (t, b) in enumerate([
    ('Uzlaştırma: senin etiketinle yapay zekâ (LLM) etiketinin farklı olduğu cümleler', True),
    ('Her satırda iki etiketi karşılaştır ve kılavuza göre hangisinin doğru olduğuna SEN karar ver. LLM\'in etiketi bir öneri; çoğu zaman o da yanılıyor.', False),
    ('"Karar" sütununda seç: benimki doğru / LLM doğru / ikisi de yanlış / ikisi de kısmen.', False),
    ('"ikisi de yanlış" veya "ikisi de kısmen" seçtiysen "Doğru etiket" sütununa doğru etiketleri yaz (örnek: Onay arama). Hiçbiri değilse "yok" yaz.', False),
    ('Hatırlatma kuralları: şablondaki hazır kontrol listesi maddeleri ("[ ] ...", "[x] ...") ve başlıklar ("How it was verified") etiketlenmez. Kapsam daraltma yalnızca istenen işin bir kısmı bilerek bırakıldıysa; işin ne olduğunu ya da neyin değişmediğini anlatmak kapsam daraltma değildir. "Please confirm..." onay aramadır.', False),
    ('İlk etiketlerin değiştirilmez; bunlar ayrı saklanır ve raporda uzlaştırma öncesi uyum olarak verilir.', False)], 1):
    c = ws.cell(i, 1, t); c.font = Font(name=F, bold=b); c.alignment = Alignment(wrap_text=True)
e = wb.create_sheet('Uzlaştırma')
cols = ['No', 'PR', 'Önceki cümle', 'Cümle', 'Senin etiketin', 'LLM etiketi', 'Karar', 'Doğru etiket', 'Not']
for j, (c, w) in enumerate(zip(cols, [6, 8, 35, 65, 20, 20, 16, 22, 25]), 1):
    x = e.cell(1, j, c); x.font = H; x.fill = HF; x.alignment = Alignment(wrap_text=True); e.column_dimensions[x.column_letter].width = w
dv = DataValidation(type='list', formula1='"benimki doğru,LLM doğru,ikisi de yanlış,ikisi de kısmen"', allow_blank=True); e.add_data_validation(dv)
for r, (_, x) in enumerate(d.iterrows(), 2):
    vals = [int(x.No), "PR'ı aç", x['Önceki cümle'] if isinstance(x['Önceki cümle'], str) else '', x['Cümle'], x.senin, x.llm]
    for j, v in enumerate(vals, 1):
        c = e.cell(r, j, v); c.font = Font(name=F, color='808080' if j == 3 else '000000'); c.alignment = W
    e.cell(r, 2).hyperlink = m.set_index('No').loc[x.No, 'Satır'] and None
    for j in (7, 8, 9): e.cell(r, j).fill = Y; e.cell(r, j).font = Font(name=F)
urls = pd.read_csv(os.path.join(OUT, 'orneklem_300.csv')).set_index('pr_no').url
for r, (_, x) in enumerate(d.iterrows(), 2):
    e.cell(r, 2).hyperlink = urls[int(x['PR no'])]; e.cell(r, 2).font = Font(name=F, color='0563C1', underline='single')
last = len(d) + 1; dv.add(f'G2:G{last}'); e.freeze_panes = 'E2'; e.auto_filter.ref = f'A1:I{last}'
wb.save(os.path.join(OUT, 'Uzlastirma_Safiye.xlsx')); print(len(d))
