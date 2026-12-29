# Faz 11 — Pilot ve Türkiye Geneline Ölçekleme (Hazırlık)
**Takvim:** Hafta 4 · Gün 5 · **Bağımlılık:** Faz 0–10B · Bu 4 haftalık planda yalnızca pilot HAZIRLIĞI yapılır

## Teslimatlar
- `docs/pilot/PILOT_PLAN.md`: kapsam (bölge/servis/kullanıcı sayısı, varyantlar → karar bekliyor), roller, giriş koşulları, **durdurma kriterleri** (güvenlik triyajı kaçırma, yetki ihlali, veri sızıntısı şüphesi → pilot derhal durur).
- `docs/pilot/KPI_DEFINITIONS.md`: yanlış yönlendirme oranı, güvenlik triyajı kaçırma (hedef 0), servis dönüş süresi, randevu dönüşümü, çözüm oranı, kullanıcı memnuniyeti, Top-3 isabet — her biri tanım+formül+kaynak; hedef değerler "Karar bekliyor".
- Olay şeması + `analytics_events` (kişisel veri yok, takma kimlik), minimal pilot panosu, haftalık rapor şablonu.
- `docs/pilot/SCALING_PLAN.md`: genişleme kapıları (KPI eşiği, servis ağı yeterliliği, destek kapasitesi → karar bekliyor), kademeli büyüme planı.

## Test planı
Olay kaydında kişisel veri/VIN/koordinat yok · KPI sorguları sentetik veriyle elle doğrulanır · analitik izni kapalı kullanıcıdan olay toplanmaz.

## Kabul kriterleri
- [ ] Pilot planı, KPI'lar, durdurma kriterleri ve ölçekleme kapıları yazılı; hedef değerler uydurulmadı.

**Çıkış kriteri:** Pilot KPI'ları hedefleri karşılar; ölçekleme planı onaylanır (KPI karşılama ve onay pilot sonrasıdır).

## Cursor talimatı
ROADMAP Faz 11'i uygula. KPI hedef değerlerini ve tarihleri uydurma; onay bekleyen alan olarak işaretle.
