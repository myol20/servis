# Faz 7 — Servis Ağı ve Harita
**Takvim:** Hafta 3 · Gün 3–4 · **Bağımlılık:** Faz 2, 4

## Teslimatlar
- `service_branches.location_geography geography(Point,4326)` + GiST indeks, `hours_json, active, capacity_per_day, is_sponsored`.
- `service_specialties, service_applications (submitted|in_review|approved|rejected|suspended), service_documents (özel depo), phone_verifications`.
- `Geocoder` adapter arayüzü (sağlayıcı Faz 0 ADR-005'e bağlı; geliştirmede fixture koordinat).
- Arama: `GET /services/nearby?lat&lon&radius_km&specialty` (yalnızca izinle, koordinat kaydedilmez) + il/ilçe alternatifi.
- Sıralama: filtre (verified+active+uzmanlık) → mesafe öncelikli sıralama → sponsorlu kayıtlar ayrı/etiketli bölümde, organik sırayı etkilemez.
- Randevu talebi: paylaşılacak bilgi kullanıcıya gösterilir, açık onay (`consents`) öncesi hiçbir veri servise gitmez.

## Test planı
Fixture koordinatlarla mesafe sırası doğru · doğrulanmamış/pasif şube listelenmez · izin yoksa il/ilçe çalışır, koordinat istenmez · izin verilse de koordinat loglanmaz · sponsorlu etiketli ve organik sırayı değiştirmez · onaysız randevu verisi aktarılmaz · servis yöneticisi başka şirketin şubesini düzenleyemez.

## Kabul kriterleri
- [ ] Konum izni verilmeden koordinat toplanmıyor; izinsizde il/ilçe araması var; yalnızca doğrulanmış/aktif servis listeleniyor.

**Çıkış kriteri:** Kullanıcı onayıyla en yakın uygun servisler doğru sıralanır.

## Cursor talimatı
ROADMAP Faz 7'yi uygula. Servis şirketi/şube/uzmanlık/çalışma saati ve konum modelini kur. PostGIS yakın servis aramasını ekle. Konum izni yoksa il/ilçe alternatifi sun. Yalnızca açıkça sentetik servis fixture'ı kullan; gerçek işletme adı/telefonu oluşturma.
