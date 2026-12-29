# Faz 6 — İlk Teşhis Motoru
**Takvim:** Hafta 3 · Gün 1–2 · **Bağımlılık:** Faz 3, 4, 5

## Akış
Güvenlik kapısı (emergency/urgent ise olası neden **yok**) → normalizasyon → yalnızca `published` + kapsamı uyan adaylar → skorlama (varyant eşleşmesi, belirti eşleşmesi, koşul uyumu, arıza kodu, kanıt kalitesi, çelişki cezası) → çelişki/yeterlilik kontrolü → sıralama + açıklama + kaynak + sürüm.

## Teslimatlar
- `services/diagnosis/` (normalizer, candidate_selector, scorer, contradiction_checker, question_generator, explainer).
- Güven bandı `low|medium|high` — **yüzde olasılık yok**; `high` yalnızca kesin kapsam+kod eşleşmesi+yüksek kanıt varsa.
- Eksik bilgide ≤3 ayırt edici soru üretimi; aday yoksa "doğrulanmış bilgi bulunamadı" + usta/servis yönlendirmesi.
- `POST /diagnostic-cases/{id}/evaluate`; `diagnostic_suggestions` kaydında `engine_version, kb_version`.
- `config/engine.yaml` (ağırlık/eşik, kod değişmeden ayarlanır).
- Öneri kartı arayüzü (neden eşleşti, güven bandı, kaynak, sonraki adım, "ustaya aktar").

## Test planı — Altın senaryolar
Emergency+uygun kayıt→neden listesi boş · kapsam dışı kayıt elenir · doğru varyant üstte sıralanır · çelişkili kaynakta düşük güven/sonuçsuz · yetersiz belirtide ek soru · boş bilgi tabanında "bilgi yok" mesajı · aynı girdi→aynı çıktı (deterministik) · yanıtta yüzde alanı yok.

## Kabul kriterleri
- [ ] Her öneride açıklama/güven bandı/kaynak var; yetersiz veride sonuç üretilmiyor; altın testler yeşil.

**Çıkış kriteri:** Altın test senaryolarında güvenlik kuralları ve beklenen sıralama geçer.

## Cursor talimatı
ROADMAP Faz 5-6'yı oku. Kural motoru açıklanabilir olsun. Yüzde olasılık uydurma. Veri yoksa bunu kullanıcıya söyle. Yalnızca sentetik fixture ile test et; gerçek araç arızası içeriği uydurma.
