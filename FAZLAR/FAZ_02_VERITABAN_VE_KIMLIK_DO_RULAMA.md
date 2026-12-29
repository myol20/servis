# Faz 2 ✅ Tamamlandı — Veritabanı ve Kimlik Doğrulama
**Takvim:** Hafta 1 · Gün 4–5 · **Bağımlılık:** Faz 1

## Teslimatlar
- Alembic migration: `users, roles, user_roles, vehicle_makes/models/variants, vehicles, service_companies/branches, mechanics, branch_mechanics, consents, audit_logs, password_reset_tokens`.
- `/api/v1/auth`: register, login, logout, forgot-password (+ onay endpoint'i).
- Parola: Argon2id + politika; brute-force rate limit; oturum (HttpOnly+Secure+SameSite çerez veya kısa ömürlü JWT, planda gerekçeli seçim).
- Yetki yardımcıları: `require_role(...)`, `get_owned_or_404(...)`; audit log yardımcısı.
- `docs/KVKK_VERI_ENVANTERI.md` taslağı (veri türü/amaç/hukuki dayanak adayı/saklama süresi → "karar bekliyor").

## Teknik kararlar
Başkasının kaynağına erişimde **404** (varlık sızdırılmaz), rol yetersizse **403**. UUID birincil anahtar. Migration olmadan şema değişmez.

## Test planı (negatif/IDOR ağırlıklı)
Kullanıcı A↛B'nin aracı · usta atanmamış vakaya erişemez · servis yöneticisi başka şirketin şubesini yönetemez · kendi rolünü yükseltemez · aynı e-posta ile ikinci kayıt enumeration vermez · rate limit · süresi geçmiş reset token reddedilir · audit log kritik işlemde oluşur · log'da sır yok.

## Kabul kriterleri
- [x] Kullanıcı başka kullanıcının araç/vaka verisini okuyamıyor.
- [x] Servis yöneticisi başka şirketin şubesini yönetemiyor; yönetici işlemleri audit log'da.

**Çıkış kriteri:** Yetkisiz kullanıcı başka kullanıcının aracını/vakasını göremez.

## Cursor talimatı
ROADMAP Faz 2 ve DATA_MODEL dokümanını oku. Tabloları SQLAlchemy+Alembic ile kur. Güvenli kayıt/giriş, parola hash, rol ve kaynak sahipliği kontrollerini ekle. Başka kullanıcıya ait kayda erişim için negatif test yaz. Sadece bu fazı uygula.
