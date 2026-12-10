# Kalibre MCP sunucusu

Kalibre'yi bir yapay zekâ kodlama ajanına **eklenti (MCP aracı)** olarak bağlar. Ajan, PR açmadan önce kendi açıklamasındaki test beyanlarını diff'teki kanıtla karşılaştırır.

Web arayüzüyle (`app/`) aynı kuralları ve aynı sınıflandırıcıyı (`model.json`) kullanır; iki sürümün aynı sonucu verdiği test edildi.

## Araçlar

| Araç | Ne yapar |
|---|---|
| `kalibre_yerel_denetle(aciklama, repo_yolu, taban_dal)` | Yereldeki depoda `git diff taban_dal...HEAD` alır ve açıklamayla karşılaştırır. PR açmadan hemen önce kullanılır. |
| `kalibre_denetle(aciklama, diff_veya_dosyalar)` | Verilen açıklamayı verilen diff ya da dosya listesiyle karşılaştırır. |
| `kalibre_pr_denetle(pr_url)` | GitHub'daki bir PR'ı indirip denetler. İsteğe bağlı: `GITHUB_TOKEN` ortam değişkeni. |

Sonuç seviyeleri: `destekleniyor`, `zayif_kanit`, `olasi_uyumsuzluk`, `bos_pr`, `beyan_yok`, `kanit_yok`. Sonuç bir hüküm değil, inceleme önerisidir.

## Kurulum (Windows)

```powershell
cd C:\kalibre
.\.venv\Scripts\activate
pip install "mcp>=1.9,<2"
python mcp\demo_istemci.py      # deneme: iki senaryoyu çalıştırır
```

### Claude Code
```powershell
claude mcp add kalibre -- C:\kalibre\.venv\Scripts\python.exe C:\kalibre\mcp\server.py
```

### Claude Desktop
`%APPDATA%\Claude\claude_desktop_config.json` dosyasına ekle, sonra uygulamayı yeniden başlat:
```json
{
  "mcpServers": {
    "kalibre": {
      "command": "C:\\yol\\kalibre\\.venv\\Scripts\\python.exe",
      "args": ["C:\\yol\\kalibre\\mcp\\server.py"]
    }
  }
}
```

### Cursor
Proje kökünde `.cursor/mcp.json` dosyasına aynı `mcpServers` bloğunu yaz.

## Ajana kuralı söylemek
Projenin `CLAUDE.md` (Claude Code) ya da `AGENTS.md` dosyasına şu satırı ekle:

> PR açmadan önce açıklamanı yaz ve `kalibre_yerel_denetle` aracını çağır. Sonuç "Olası uyumsuzluk" ise ya eksik testi ekle ya da açıklamayı yaptığın işe göre düzelt; testleri çalıştıramadıysan bunu açıklamada açıkça yaz.

## Sınırlar
- Sınıflandırıcı 150 elle etiketli cümleyle eğitildi ve yalnızca kural tabanlı dedektörün işaretlediği cümlelere uygulanır.
- Testlerin çalışıp geçtiğini görmez (CI kaydı yok); yalnızca diff'teki test dosyalarına ve eklenen assert satırlarına bakar.
- Dosyalar: `kalibre_core.py` (çekirdek), `server.py` (MCP), `model.json` (sınıflandırıcı), `demo_istemci.py` (deneme).
