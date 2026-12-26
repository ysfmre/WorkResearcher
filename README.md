# İş arama paneli

İş ilanlarını günde iki kez toplayan, kurallarla eleyen, her ilana **nedeni görünen** bir uyum puanı veren ve başvuruları takip eden kişisel panel.

## Nasıl çalışıyor?

```
GitHub Actions (08.10 ve 16.10)
   → collector: freehire API'sinden ilanları okur
   → rules: eler, puanlar, risk işaretlerini bulur
   → crypto: sonucu parolanla şifreler
   → GitHub Pages: site açılır, veri yalnız parolayla okunur
```

- **Puan (100):** bölüm 25, beceri 30, deneyim 25, şehir 10, dil 10. Her puanın gerekçesi ilan detayında yazar.
- **Eleme:** 4 yıl ve üstü deneyim, alan dışı unvanlar, Türkiye'den çalışılamayan uzaktan işler, vize desteği metinde yazmayan yurt dışı ilanları.
- **Risk işaretleri:** para isteme, yalnız Telegram üzerinden görüşme, kişisel e-posta, eski ilanı yeni gösterme. İşaret çıkmaması ilanın gerçek olduğunu kanıtlamaz.
- **Gizlilik:** Kod herkese açık olabilir. İlan verisi AES-256-GCM ile şifrelidir, profil GitHub secret olarak durur, durum ve notlar yalnız kendi tarayıcındadır.

## Kurulum

1. **Settings > Secrets and variables > Actions** altında iki secret ekle:
   - `PANEL_PASSWORD`: en az 12 karakter, başka yerde kullanmadığın bir parola. Şifreli dosya herkese açık olacağı için uzun seç.
   - `PROFILE_JSON`: `config/profile.example.json` biçiminde kendi profilin.
2. **Settings > Pages > Source** olarak **GitHub Actions** seç.
3. **Actions** sekmesinden iş akışını bir kez elle çalıştır.

Parolayı değiştirirsen `site/data/panel.enc.json` dosyasını sil, yoksa eski veri açılamaz.

## Yerelde

```bash
pip install -r requirements.txt
python -m pytest -q
python make_demo.py
python -m http.server -d site
```

## Veri kaynağı

İlanlar [freehire](https://freehire.me/docs/api) herkese açık API'sinden gelir. Anahtarsız kullanım kişisel ve ticari olmayan işler içindir. Bu yüzden gerçek ilanlar herkese açık gösterilmez, açık demo yalnız kurgu veri içerir. LinkedIn veya Kariyer.net sayfaları kazınmaz.

## Sınırlar

Kurallar metin eşleştirmesine dayanır, yanılabilir. Başvurmadan önce asıl ilanı oku.
