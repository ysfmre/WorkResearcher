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
- **Gizlilik:** Kod herkese açık olabilir. İlan verisi AES-256-GCM ile şifrelidir, profil GitHub secret olarak durur, durum ve notlar kendi tarayıcında, Google ile girersen kendi Firestore kaydındadır.

## Kurulum

1. **Settings > Secrets and variables > Actions** altında iki secret ekle:
   - `PANEL_PASSWORD`: en az 12 karakter, başka yerde kullanmadığın bir parola. Şifreli dosya herkese açık olacağı için uzun seç.
   - `PROFILE_JSON`: `config/profile.example.json` biçiminde kendi profilin.
2. **Settings > Pages > Source** olarak **GitHub Actions** seç.
3. **Actions** sekmesinden iş akışını bir kez elle çalıştır.

Parolayı değiştirirsen sonraki tarama veriyi yeni parolayla baştan toplar.

### İkinci profil

Giriş ekranında iki profil vardır. İkincisi için `PANEL_PASSWORD_2` ve `PROFILE_JSON_2` secret'larını ekle, aramaları `config/searches-2.json` dosyasından gelir. Birinci profil önce ve yapay zekâ payının yüzde 60'ıyla çalışır, ikincisi kalan yüzde 40'la ardından. Her profilin verisi kendi parolasıyla ayrı şifrelenir.

## Yerelde

```bash
pip install -r requirements.txt
python -m pytest -q
```

## Veri kaynakları

- [freehire](https://freehire.me/docs/api): anahtarsız kullanım kişisel ve ticari olmayan işler içindir. Bu yüzden gerçek ilanlar şifreli durur.
- Techcareer ve Youthall: liste sayfaları ve ilanların schema.org kaydı, saniyede en fazla bir istekle.
- Kariyer Kapısı RSS: kamu ilanları, puansız listelenir. Bilişim alımları ve kariyer meslekleri öne alınır, akıştan düşen ilan gizlenir. `config/kamu.json` dosyasına yazılan ilanların şartları da gösterilir (yalnız herkese açık ilan bilgisi, kişisel bilgi yazılmaz).

LinkedIn ve Kariyer.net sayfaları kazınmaz, robot doğrulaması aşılmaz.

## Bildirim ve eşitleme

- 70 puan üstü yeni ilan çıkınca depodaki "Yeni ilan bildirimleri" kaydına yorum düşer, GitHub sana mail atar. Yorumda yalnız sayı ve en yüksek puan yazar.
- Cihazlar arası eşitleme Google girişiyle çalışır (Firebase Authentication ve Firestore). Kurulum:
  1. Firebase'de proje aç, Authentication bölümünde Google girişini etkinleştir, izinli alan adlarına `ysfmre.github.io` ekle.
  2. Firestore veritabanı oluştur, Rules sekmesine `firestore.rules` dosyasının içeriğini yapıştırıp yayınla.
  3. Proje ayarlarından web uygulaması ekle, verilen `firebaseConfig` parçasını `site/firebase/ayar.txt` dosyasına yapıştır.
- Durumlar, notlar ve panel parolası her kullanıcının kendi Firestore kaydında durur. Kaydı kurallar gereği yalnız o Google hesabı okuyabilir. İlan verisi şifreli dosyada kalır.

## Yapay zekâ (isteğe bağlı)

`GEMINI_API_KEY` secret'ı eklenirse en iyi 120 yeni ilanı Gemini okuyup puanlar; kurallar puanı doğrulanabilir sınırlarda tutar. 70 üstüne ön yazı ve mülakat notu hazırlanır, öğrenci gibi gösteren veya kaynakta olmayan sayı içeren yazı atılır. Ücretsiz katmanda gönderilen metin Google tarafından kullanılabilir; ad, telefon ve e-posta gönderilmez. Anahtar yoksa sistem kurallarla çalışır.

Yazı tipleri: Jersey 10 ve Rubik (SIL Open Font License, `site/font`).

## Sınırlar

Kurallar metin eşleştirmesine dayanır, yanılabilir. Başvurmadan önce asıl ilanı oku.
