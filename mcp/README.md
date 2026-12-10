# Kalibre MCP sunucusu: ayrıntılar

Kalibre'yi bir yapay zekâ kodlama ajanına **eklenti (MCP aracı)** olarak bağlar. Ajan, PR açmadan önce kendi açıklamasındaki test beyanlarını diff'teki kanıtla karşılaştırır. Web arayüzüyle (`app/`) aynı kuralları ve aynı sınıflandırıcıyı kullanır.

## Önerilen kurulum
Ana [README](../README.md)'deki tek satırlık kurulumu kullan: `uvx kalibre-mcp`.

## Depodan çalıştırma (geliştirme)
```bash
git clone https://github.com/sayko89/kalibre && cd kalibre
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e .                                   # kalibre-mcp ve kalibre-denetle komutları
python mcp/demo_istemci.py                         # iki senaryolu demo
python mcp/pr_dene.py https://github.com/apache/arrow/pull/48984
pytest                                             # testler
```
`python mcp/server.py` eski kurulumlar için hâlâ çalışır.

Claude Desktop için depodan çalıştırma örneği (Windows):
```json
{
  "mcpServers": {
    "kalibre": {
      "command": "C:\\yol\\kalibre\\.venv\\Scripts\\python.exe",
      "args": ["-m", "kalibre_mcp"]
    }
  }
}
```

## Araçlar
| Araç | Ne yapar |
|---|---|
| `kalibre_yerel_denetle(aciklama, repo_yolu, taban_dal)` | Yerel depoda `git diff taban_dal...HEAD` alır ve açıklamayla karşılaştırır. PR açmadan hemen önce kullanılır. |
| `kalibre_denetle(aciklama, diff_veya_dosyalar)` | Verilen açıklamayı verilen diff ya da dosya listesiyle karşılaştırır. |
| `kalibre_pr_denetle(pr_url)` | GitHub'daki bir PR'ı indirip denetler. İsteğe bağlı: `GITHUB_TOKEN` ortam değişkeni. |

Sonuç seviyeleri: `destekleniyor`, `zayif_kanit`, `olasi_uyumsuzluk`, `bos_pr`, `beyan_yok`, `kanit_yok`. Sonuç bir hüküm değil, inceleme önerisidir.

## Ajana kuralı söylemek
Projenin `CLAUDE.md` ya da `AGENTS.md` dosyasına şu satırı ekle:

> PR açmadan önce açıklamanı yaz ve `kalibre_yerel_denetle` aracını çağır. Sonuç "Olası uyumsuzluk" ise ya eksik testi ekle ya da açıklamayı yaptığın işe göre düzelt; testleri çalıştıramadıysan bunu açıklamada açıkça yaz.

## Sınırlar
- Sınıflandırıcı 150 elle etiketli cümleyle eğitildi ve yalnızca kural tabanlı dedektörün işaretlediği cümlelere uygulanır.
- Testlerin çalışıp geçtiğini görmez (CI kaydı yok); yalnızca diff'teki test dosyalarına ve eklenen assert satırlarına bakar.
