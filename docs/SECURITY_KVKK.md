# Güvenlik, Gizlilik ve KVKK Kontrol Listesi

Bu doküman hukuki görüş değildir. Canlıya çıkmadan önce Türkiye'de KVKK ve ilgili tüketici/elektronik ticaret mevzuatını bilen hukuk danışmanı incelemesi gerekir.

Faz 10 çıktıları: [THREAT_MODEL](THREAT_MODEL.md), [OWASP_CHECKLIST](OWASP_CHECKLIST.md), [INCIDENT_RESPONSE](INCIDENT_RESPONSE.md), [OPERATIONS_RUNBOOK](OPERATIONS_RUNBOOK.md), [GO_LIVE_CHECKLIST](GO_LIVE_CHECKLIST.md), [Aydınlatma metni](kvkk/AYDINLATMA_METNI.md), [Gizlilik politikası](kvkk/GIZLILIK_POLITIKASI.md), [Açık rıza metinleri](kvkk/ACIK_RIZA_METINLERI.md).

## Tasarım ilkeleri
- Amaçla sınırlı ve gerekli kadar veri topla.
- Konum iznini açıkça iste; izin reddedilirse il/ilçe ile arama sun.
- VIN/plaka/telefon/konum verilerine rol ve amaç bazlı erişim uygula.
- İletişim ve servis paylaşımı öncesinde kullanıcıya neyin kiminle paylaşılacağını açıkla.
- Veri saklama ve silme sürelerini belirle; yasal zorunlulukları hukuk danışmanıyla netleştir.
- Üçüncü taraf harita, SMS, bulut ve AI sağlayıcılarının veri işleme koşullarını incele.
- Kullanıcıya hesap/veri talepleri için süreç sun.

## Teknik kontroller
- Parola hash: Argon2id veya güvenli güncel alternatif.
- TLS zorunlu; sırlar `.env`/secret manager içinde.
- Üretim verisi Git'e konmaz; `.env` ignore edilir.
- SQL injection, XSS, CSRF, SSRF ve IDOR kontrolleri.
- Rate limit, brute-force koruması, MFA (özellikle yönetici/usta).
- Dosya yüklemelerinde tür/boyut kontrolü, malware tarama, özel bucket.
- Audit log; loglarda parola, token, tam VIN/plaka veya hassas içerik yok.
- Şifreli yedek, geri yükleme testi, erişim anahtarı rotasyonu.
- Bağımlılık taraması ve güvenlik güncellemeleri.
- Yönetici işlemlerinde ek doğrulama ve kayıt.

## Servis/usta güveni
- İşletme ve usta doğrulama süreci.
- Belge ve uzmanlık incelemesi; belge saklama için erişim kısıtı.
- Sahte yorum/puan manipülasyonu önleme.
- Şikâyet, itiraz, askıya alma ve denetim akışı.
- Reklamlı listelemeyi açıkça işaretleme.

## Canlıya çıkış öncesi
- Aydınlatma metni, gizlilik politikası, çerez yönetimi ve gerekli açık rıza metinleri.
- Veri işleyenlerle sözleşmeler ve yurt dışına veri aktarımı değerlendirmesi.
- Veri envanteri ([taslak](KVKK_VERI_ENVANTERI.md)), saklama-imha politikası ve ilgili kişi başvuru süreci.
- Güvenlik testi ve olay müdahale planı.
