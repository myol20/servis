# Faz 5 — Kronik Arıza Bilgi Tabanı
**Takvim:** Hafta 2 · Gün 5 · **Bağımlılık:** Faz 3, 4

## Teslimatlar
- `fault_knowledge` (severity, verification_steps, safe_user_actions, professional_actions, review_status, evidence_level), `fault_variant_scopes`, `fault_symptom_links`, `knowledge_sources` (**lisans notu zorunlu**), `knowledge_reviews`, `knowledge_versions` (yayımlanan sürüm değiştirilemez), `kb_releases` (`kb_version`).
- Durum makinesi: `draft→in_review→approved→published→deprecated`.
- **Yayın kapısı** (sunucuda zorunlu): kaynak+lisans notu var · varyant kapsamı tanımlı · ≥1 belirti bağlantısı · onaylayan ≠ oluşturan ve yetkili rol · kanıt düzeyi atanmış. `forum_or_social` tek başına yayımlanamaz.
- Yönetici/editör uçları: CRUD, submit-review, review, publish, deprecate.
- `docs/KNOWLEDGE_BASE_GUIDE.md` + sentetik fixture (≥5 kayıt, "SENTETİK" ön ekli).

## Test planı
Kaynaksız/lisanssız/forum-tek-kaynaklı kayıt yayımlanamaz · kendi kaydını onaylayamaz · kapsamsız kayıt yayımlanamaz · yayımlanmış sürüm değişmez, yeni taslak açılır · `deprecated` kayıt motor tarafından kullanılmaz.

## Kabul kriterleri
- [x] Kaynaksız kronik arıza bilgisi yayınlanamıyor; her kayıt kaynak/tarih/kapsam/onay/sürüm içeriyor.

**Çıkış kriteri:** Örnek araç grubu için uzman onaylı, kaynaklı kayıtlar var (bu planda sentetik).

## Cursor talimatı
ROADMAP Faz 5-6'yı oku. Kaynak, tarih, varyant kapsamı, uzman onayı ve sürüm bilgisi olan kronik arıza bilgi tabanı geliştir. Kural motoru açıklanabilir olsun. Yüzde olasılık uydurma. Veri yoksa bunu kullanıcıya söyle. Yalnızca sentetik fixture ile test et; gerçek araç arızası içeriği uydurma.
