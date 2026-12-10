"""AS3 denetimi: 'celisiyor' cikan rastgele 50 PR'in degisen dosya adlarini yazar (tohum 2026).
Cikti: AS3_denetim_dosyalar.csv (yuklenecek dosya)"""
import glob, os, duckdb
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
p = glob.glob(os.path.join(ROOT, 'data', 'aidev', '**', 'pr_commit_details*.parquet'), recursive=True)[0]
IDS = [3702353412,4080643949,4174609821,3987615841,3908963713,4035044934,3782179367,4005824991,3745014475,3633271067,3763813043,4171944007,4052210318,3959726590,3542963887,3158753983,2956281115,3419437573,4148884227,3568726506,3088472678,3929009084,3690394955,3476724357,3960911539,3311425018,3683254961,3236442195,4075077569,4141502260,3951784769,4039015613,3513218862,4114378873,3848846396,4005808971,4002917931,3662899555,3825309296,3973890508,3126087416,3902885574,4010978571,3949000442,4058483734,4096585202,4128555625,4156140740,4034742201,3977281748]
con = duckdb.connect()
df = con.execute(f"SELECT pr_id, string_agg(DISTINCT filename, ' ; ') AS dosyalar, count(DISTINCT filename) AS n FROM '{p}' WHERE pr_id IN ({','.join(map(str, IDS))}) GROUP BY pr_id").df()
df.to_csv(os.path.join(ROOT, 'AS3_denetim_dosyalar.csv'), index=False)
print('PR:', len(df), 'dosya:', os.path.join(ROOT, 'AS3_denetim_dosyalar.csv'))
