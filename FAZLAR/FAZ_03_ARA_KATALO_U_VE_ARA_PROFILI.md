# Faz 3 ✅ Tamamlandı — Araç Kataloğu ve Araç Profili
**Takvim:** Hafta 2 · Gün 1–2 · **Bağımlılık:** Faz 2

## Teslimatlar
- `vehicle_variants`: model_year, generation, body_type, engine_code, engine_displacement, fuel_type, transmission, market.
- Sentetik fixture (açıkça sahte adlı: "Sentetik Marka A / Model 1"); katalog **içe aktarma arayüzü** (dry-run, satır bazlı hata raporu, yinelenen kayıt tespiti).
- `vehicles` CRUD (sahiplik denetimli), km geçmişi (azalan km uyarısı), `maintenance_records`.
- VIN/plaka: opsiyonel, **şifreli saklanır**, arayüzde maskeli (`••••1234`), loglanmaz. `VinDecoder` arayüzü + varsayılan `NullVinDecoder`; harici sağlayıcı adapter arkasında opsiyonel.
- Bilinmeyen varyant → `variant_verification_requests` kuyruğu; araç `variant_status=pending` ile oluşur; yönetici onay/ret akışı.
- Adım adım araç ekleme sihirbazı, her adımda "Bilmiyorum" seçeneği.

## Test planı
Farklı motor/şanzıman varyantları karışmıyor · başkasının aracına erişim 404 · km düşürme onay ister · VIN DB'de şifreli/API'de maskeli/logda yok · bilinmeyen varyant kuyruğa düşer · import dry-run DB'yi değiştirmez.

## Kabul kriterleri
- [x] Model yılı/motor/şanzıman varyantları karışmıyor; bilinmeyen varyantta tahmin üretilmiyor, ek bilgi isteniyor.

**Çıkış kriteri:** Araç profili doğru varyanta bağlanır; belirsizlik kullanıcıya sorulur.

## Cursor talimatı
ROADMAP Faz 3'ü uygula. Marka-model-yıl-varyant hiyerarşisini oluştur. Motor kodu, yakıt, şanzıman ve kasa ayrımını koru. Katalog verisi yoksa sahte kapsamlı katalog üretme; küçük sentetik test fixture'ı kullan ve veri içe aktarma arayüzünü hazırla. VIN çözümleme entegrasyonunu adapter arkasında opsiyonel bırak.
