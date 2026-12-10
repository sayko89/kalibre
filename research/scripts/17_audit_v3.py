"""AS3 v3 denetimi: rastgele 50 'celisiyor' ve 30 'zayif kanit' PR (tohum 2027).
'celisiyor' icin degisen dosya adlari; 'zayif kanit' icin test dosyalarinin yamalarinin ilk 800 karakteri.
Cikti: AS3v3_denetim.csv (yuklenecek dosya)"""
import glob, os, duckdb
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
p = glob.glob(os.path.join(ROOT, 'data', 'aidev', '**', 'pr_commit_details*.parquet'), recursive=True)[0]
C = [3222513822,3253843618,3819415430,3449436033,3702169430,3249647577,4045435409,3376881170,3206307774,4001585677,3411560345,4131970510,4017568884,3879996371,3288953196,3817703556,3860232851,4097993509,3934548942,3635598124,3693808185,4148884227,3198355312,3733846989,3765412529,4041691835,3806832070,3787818974,4156103946,3522757840,3134892391,4035894001,4148042576,3643612474,4068402730,3943464004,4086546500,3488369056,3857511420,3555422259,3772939985,3949000442,4163255644,4179473170,3287356341,3847709780,3348814382,3649658976,3545268455,3691478803]
W = [3701160540,3200850290,4165191760,4046815881,3246412676,3307517100,3150801243,4041176026,4122990305,3923073776,3775306242,3862147685,3162708074,4006465725,3172847327,3721064237,3676027684,3359592685,3935041885,4170458253,3158822430,4002803512,4018511178,3784194093,3206641212,3631270856,3172849879,3833435816,3703984133,3122468003]
con = duckdb.connect()
a = con.execute(f"SELECT pr_id, 'celisiyor' AS grup, string_agg(DISTINCT filename, ' ; ') AS icerik FROM '{p}' WHERE pr_id IN ({','.join(map(str, C))}) GROUP BY pr_id").df()
b = con.execute(f"SELECT pr_id, 'zayif' AS grup, string_agg(filename || ' >>> ' || substr(coalesce(patch, ''), 1, 800), ' ||| ') AS icerik FROM '{p}' WHERE pr_id IN ({','.join(map(str, W))}) AND regexp_matches(lower(filename), '(test|spec)') GROUP BY pr_id").df()
import pandas as pd
out = pd.concat([a, b]); out.to_csv(os.path.join(ROOT, 'AS3v3_denetim.csv'), index=False)
print('satir:', len(out), 'dosya:', os.path.join(ROOT, 'AS3v3_denetim.csv'))
