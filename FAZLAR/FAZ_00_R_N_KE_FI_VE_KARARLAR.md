# Faz 0 ✅ Tamamlandı — Ürün Keşfi ve Kararlar
**Takvim:** Hafta 1 · Gün 1 · **Bağımlılık:** Yok · **Çıktı türü:** Karar belgesi, kod yok

## Teslimatlar
- `docs/decisions/ADR-001-mvp-kapsami.md` — MVP içi/dışı liste, gerekçe
- `docs/decisions/ADR-002-pilot-bolge.md` — Pilot il/ilçe seçim kriterleri
- `docs/decisions/ADR-003-arac-kapsami.md` — İlk marka/model/varyant seçim kriterleri
- `docs/decisions/ADR-004-veri-kaynak-lisans.md` — Kronik arıza veri kaynağı/lisans politikası
- `docs/decisions/ADR-005-saglayicilar.md` — Harita/SMS/e-posta/AI sağlayıcı karşılaştırması
- `docs/PERSONAS_AND_FLOWS.md`, `docs/RISK_REGISTER.md`, `docs/OPEN_DECISIONS.md`

## Görevler
- 5 rol (ziyaretçi, araç sahibi, usta, servis yöneticisi, platform yöneticisi) için persona + uçtan uca akış (Mermaid).
- ADR'ler: her biri Bağlam/Karar/Alternatif/Durum formatında; somut bölge/marka seçimi proje sahibine bırakılır → `OPEN_DECISIONS.md`'ye yazılır, uydurulmaz.
- Sağlayıcı seçimi burada yapılmaz; Faz 1+'da adapter arkasında geliştirilir.
- Risk kaydı: güvenlik triyajı hatası, veri lisansı, KVKK, servis ortağı bulunamaması, kapsam şişmesi.

## Kabul kriterleri
- [x] Teslimatlar birbiriyle tutarlı; MVP kapsamı PRD ile çelişmiyor.
- [x] Doğrulanamayan her bilgi `OPEN_DECISIONS.md`'de sahibiyle listeli.

**Çıkış kriteri:** MVP kapsamı, risk listesi ve veri kaynakları onaylı.

## Cursor talimatı
Bu depodaki README ve docs dosyalarını oku. Sadece Faz 0'ı uygula: kod yazma, yalnızca yukarıdaki karar belgelerini üret. Bilmediğin bilgiyi "Karar bekliyor" işaretle. Faz 1'e geçme.
