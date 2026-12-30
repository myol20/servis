# Servis Ağı ve Randevu

Faz 7 kapsamında servis başvurusu, yakın servis araması ve onaylı randevu talebi uygulanır.

## Arama ve sıralama

1. Yalnızca şirketi ve kendisi `verified` olan, `active` şubeler aday olur.
2. `specialty` verilirse şubenin bu uzmanlığa sahip olması gerekir.
3. Yakın aramada PostGIS `ST_DWithin` yarıçapı, `ST_Distance` sıralamayı belirler. Eşitlikte ad ve kimlik kullanılır.
4. İl/ilçe araması koordinat kullanmaz ve sonuçları ada göre sıralar.
5. Sponsorlu kayıtlar ayrı `sponsored` bölümünde `Sponsorlu` etiketiyle döner. Organik liste sponsorluk bilgisinden bağımsız hesaplanır; sponsorlu bir şube organik listede kendi doğal sırasında kalır.

[OD-16](OPEN_DECISIONS.md) gereği sponsorlu bölüm canlı ortamda varsayılan olarak kapalıdır. Geliştirme ve test ortamında açıktır; `SPONSORED_LISTINGS_ENABLED` ile değiştirilebilir.

## Türkiye haritası

Servis ekranı `GET /services/map` ile beslenen il haritasıyla açılır. Harita kullanıcının konumunu istemez; istekte `lat` veya `lon` bulunursa `422` döner. Yalnızca doğrulanmış ve aktif şubeler, kendi kayıtlı konumlarıyla gösterilir. Harita konumu olmayan şube listede kalır.

Sponsorlu şube ayrı şekil ve `Sponsorlu` etiketiyle gösterilir; liste ada göre sıralanır ve sponsorluktan etkilenmez. Sponsorluk kapalıysa etiket dönmez. Birbirine yakın şubeler sayı ile gruplanır, yakınlaştırınca ayrılır.

İl sınırları Natural Earth 1:10m verisinden (kamu malı, v5.1.2) sadeleştirilmiştir ve `apps/web/src/lib/turkiyeMap.ts` içinde gömülüdür. Çizim yalnızca gösterim içindir, resmî sınır kaynağı değildir. Yeniden üretme adımları `apps/web/scripts/build-turkiye-map.mjs` başındadır.

## Konum gizliliği

- Konum izni `consents` tablosunda `location_search` amacıyla tutulur.
- İzin yoksa `GET /services/nearby` koordinatları işlemeden reddedilir.
- Arayüz tarayıcı konumunu yalnızca kullanıcı düğmeye bastıktan sonra ister.
- Kullanıcı koordinatı veritabanına, denetim kaydına ve loglara yazılmaz. İstek logları sorgu dizesini içermez.

## Randevu ve paylaşım onayı

Kullanıcı önce paylaşılacak verinin önizlemesini görür. Randevu, açık onay ve önizleme özeti eşleştiğinde oluşturulur. Servis yöneticisi yalnızca onaylanan alanların kopyasını görür. Kullanıcı talebi iptal ettiğinde onay geri alınır ve kopya silinir.

Ad soyad her talepte paylaşılır. Araç, belirti, açıklama ve telefon seçilebilir; telefon [OD-19](OPEN_DECISIONS.md) gereği varsayılan olarak kapalıdır. VIN, plaka ve ek dosyalar paylaşılmaz.

Randevu zamanı şubenin çalışma saatleri ve günlük kapasitesiyle sınırlıdır. Saatler varsayılan olarak UTC+3 kabul edilir.

## Başvuru ve doğrulama

`submitted → in_review → approved | rejected`, `approved → suspended`, `suspended → approved`.

Onay için en az bir belge ve doğrulanmış şube telefonu gerekir. Doğrulanmış bir şubenin adresi veya telefonu değişirse şube yeniden doğrulama bekler ve pasife alınır.

Telefon doğrulama kodu 6 hanelidir, 10 dakika geçerlidir ve en fazla 5 deneme yapılabilir. Gönderim kullanıcı, telefon ve toplam bazında sınırlıdır.

## Adapter'lar

[ADR-005](decisions/ADR-005-saglayicilar.md) uyarınca sağlayıcı seçilmemiştir.

| Hizmet | Arayüz | Geliştirme | Diğer ortamlar |
|---|---|---|---|
| Geocoding | `Geocoder` | `FixtureGeocoder` | `NullGeocoder` |
| SMS | `SmsSender` | `InMemorySmsSender` | `UnconfiguredSmsSender` (503) |
| Belgeler | `AttachmentStorage` | Yerel özel dizin | Yerel özel dizin |

Türkiye haritası gömülü sınır verisiyle, yakın arama haritası şematik olarak çizilir. İkisi de dış servise bağlanmaz.

## Sentetik veri

`apps/api/app/fixtures/synthetic_services.json` yalnızca `SENTETİK` adlı kayıtlar ve `0000` ile başlayan geçersiz telefonlar içerir. Sentetik şirketler geliştirme ve test dışında aramada ve haritada gösterilmez.

`demo_stations.json` haritayı denemek için illere yayılmış sentetik şubeler içerir. İl ve ilçe adları gerçektir, konumlar yaklaşık merkez noktalarıdır; şube adı, adres ve telefon uydurmadır.

## Açık noktalar

- Gerçek harita, geocoding ve SMS sağlayıcıları (OD-21, OD-22).
- Servis yöneticisi ve başvuru inceleme ekranları; bu işlevler şimdilik yalnızca API üzerinden kullanılabilir.
- Doğrulama belgeleri listesi (OD-31) ve onay metinleri (OD-30).
- Atanan ustanın randevu onayı [MECHANIC_PANEL.md](MECHANIC_PANEL.md) içinde anlatılır.
