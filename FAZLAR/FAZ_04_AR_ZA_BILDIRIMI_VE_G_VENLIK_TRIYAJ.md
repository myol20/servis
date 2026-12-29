# Faz 4 ✅ Tamamlandı — Arıza Bildirimi ve Güvenlik Triyajı
**Takvim:** Hafta 2 · Gün 3–4 · **Bağımlılık:** Faz 3 · **En kritik faz — kapsamı küçültülemez**

## Teslimatlar
- `diagnostic_cases, case_symptoms, case_attachments (consent_status), triage_results (level, matched_rule_ids, rules_version)`.
- Triyaj kuralları **veri olarak** `rules/safety_rules.yaml`'da, sürümlü; saf fonksiyon `triage(input) -> TriageResult` (DB/AI bağımsız, deterministik).
- Seviyeler: `normal|caution|urgent|emergency`. Kritik kategoriler: fren, direksiyon, lastik, yakıt kokusu/kaçağı, duman/yangın, hararet, yağ basıncı, yüksek voltaj batarya. Belirsizlikte **daha güvenli seviye** seçilir.
- Sabit Türkçe mesaj şablonları (seviye başına); `emergency/urgent` yanıtında DIY talimatı **hiç yok**, yalnızca güvenli duruş + profesyonel destek/112 (can güvenliği durumunda).
- Ek yükleme: tür/boyut/magic-byte doğrulama, özel depolama, imzalı süreli erişim.
- Vaka formu + triyaj sonuç ekranı (kritik seviyede diğer eylemlerin önüne geçen tam ekran uyarı).

## Test planı — Altın güvenlik seti (zorunlu, recall hedefi %100)
Her kritik kategori için ≥5 sentetik girdi (seçim + serbest metin + Türkçe yazım varyantı) → beklenen seviyeye ulaşıyor mu. Ayrıca: öncelik sıralaması (kritik+hafif birlikte→kritikte kalır), yetersiz bilgide ek soru/daha güvenli seviye, DIY engeli, yetki (404), ek dosya güvenliği, log'da serbest metin/koordinat yok.

## Kabul kriterleri
- [x] Kritik vakalar DIY önerisi gösterilmeden güvenli akışa yönleniyor; tüm altın testler geçiyor.

**Çıkış kriteri:** Kritik vakalar normal DIY önerilerinden önce engellenir.

## Cursor talimatı
ROADMAP Faz 4 ve AI_AND_DATA_POLICY dosyalarını uygula. Belirti formu, vaka API'si ve güvenlik triyajı geliştir. Kritik güvenlik belirtileri teşhis önerilerinden önce çalışmalı. Fren/direksiyon/yakıt/yangın/hararet/yağ basıncı/yüksek voltaj senaryolarına test ekle. Tehlikeli DIY talimatı üretme.
