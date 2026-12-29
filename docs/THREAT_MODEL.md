# Tehdit Modeli (STRIDE)

Sürüm: 1.0 · Faz 10 · Bağımsız güvenlik incelemesi: **bekliyor**

## Kapsam ve varlıklar

| Varlık | Konum | Önem |
|---|---|---|
| Hesap kimlik bilgileri, oturumlar, MFA sırları | `users`, `auth_sessions`, `mfa_credentials` | Kritik |
| VIN ve plaka | `vehicles` (AES-256-GCM) | Yüksek |
| Arıza vakaları, ekler, mesajlar | `diagnostic_cases`, `case_attachments`, `case_messages`, özel depo | Yüksek |
| Servis ve usta doğrulama belgeleri | `service_documents`, `mechanic_documents`, özel depo | Yüksek |
| Onay kayıtları | `consents`, `case_shares` | Yüksek |
| Bilgi tabanı ve güvenlik triyajı kuralları | `knowledge_versions`, `rules/safety_rules.yaml` | Kritik (can güvenliği) |
| Denetim kayıtları | `audit_logs` | Yüksek |
| Yedekler ve şifreleme anahtarları | `.otobkp` dosyaları, ortam değişkenleri | Kritik |

## Güven sınırları

1. Tarayıcı ↔ Next.js web uygulaması
2. Tarayıcı ↔ FastAPI (`/api/v1`, çerez tabanlı oturum)
3. API ↔ PostgreSQL/PostGIS
4. API ↔ özel dosya deposu ve ClamAV
5. API ↔ isteğe bağlı dış sağlayıcılar (VIN çözümleyici, e-posta, SMS)
6. Geliştirici ↔ Git deposu ve CI

## STRIDE analizi

| ID | Kategori | Tehdit | Kontrol | Kanıt | Kalan risk |
|---|---|---|---|---|---|
| S-1 | Spoofing | Parola tahmini / credential stuffing | Argon2id, IP+hesap rate limit, genel hata mesajı | `test_login_brute_force_is_rate_limited`, `test_distributed_login_brute_force_hits_account_limit` | Rate limit süreç içi bellekte; çoklu örnekte paylaşılmıyor |
| S-2 | Spoofing | Yönetici veya usta hesabının ele geçirilmesi | Zorunlu TOTP MFA, tekrar kullanım engeli, tek kullanımlık kurtarma kodları | `test_staff_roles_require_mfa`, `test_mfa_codes_cannot_be_replayed_and_recovery_works_once` | İlk kurulum yalnızca parolaya dayanır; rol verilmeden önce kimlik doğrulanmalı |
| S-3 | Spoofing | Oturum çalınması | HttpOnly, Secure, SameSite çerez; token özeti; boşta kalma süresi | `tests/test_auth.py` | Ters vekil arkasında TLS sonlandırma yapılandırılmalı |
| S-4 | Spoofing | Sahte servis veya usta | Yönetici doğrulaması, belge incelemesi, telefon doğrulaması | `tests/test_services.py`, `tests/test_mechanic.py` | Belge listesi OD-31'e bağlı |
| T-1 | Tampering | SQL injection | SQLAlchemy ifadeleri, ham SQL yasağı testi | `test_application_queries_use_sqlalchemy_expressions`, `test_sql_injection_payloads_are_inert` | Düşük |
| T-2 | Tampering | Zararlı dosya yükleme | Tür/uzantı/imza kontrolü, boyut sınırı, ClamAV taraması (fail-closed) | `test_eicar_upload_is_rejected_by_clamav`, `test_clamav_fails_closed` | İmza tabanlı tarama bilinmeyen tehditleri kaçırabilir |
| T-3 | Tampering | Bilgi tabanının değiştirilmesi | Yayın kapısı, bağımsız inceleme, değiştirilemez sürümler | `tests/test_knowledge.py` | Düşük |
| T-4 | Tampering | CSRF | Origin/Referer/Sec-Fetch-Site kontrolü, SameSite çerez | `test_csrf_is_rejected` | Düşük |
| T-5 | Tampering | Yedeğin değiştirilmesi | Parçalı AES-256-GCM kimlik doğrulaması | `test_tampered_or_truncated_backups_are_rejected` | Anahtar yönetimi operasyona bağlı |
| R-1 | Repudiation | Kritik işlemin inkârı | Değiştirilemez `audit_logs` (ORM + veritabanı tetikleyicisi) | `test_audit_log_is_immutable` | Tablo sahibi tetikleyiciyi kaldırabilir; ayrı DB rolü ve dış log kopyası gerekli |
| I-1 | Information disclosure | IDOR ile başka kullanıcının verisi | `require_role`, `owned_resource`, vaka erişim politikası | `test_idor_matrix_covers_every_resource_route` | Yeni uçlar matrise otomatik girer |
| I-2 | Information disclosure | Loglarda parola, token, VIN | JSON log maskeleme, sorgu dizesi loglanmaz | `test_logs_contain_no_password_token_or_full_vin` | Serbest metindeki beklenmedik biçimler |
| I-3 | Information disclosure | XSS ile veri sızdırma | React kaçışlama, mesajlarda HTML kaçışlama, nonce tabanlı CSP | `test_xss_payloads_are_neutralized`, `e2e/security.spec.ts` | `style-src-attr 'unsafe-inline'` açık |
| I-4 | Information disclosure | Sırların depoya girmesi | `.gitignore`, detect-secrets, gitleaks CI | `.github/workflows/ci.yml` | Düşük |
| I-5 | Information disclosure | Fotoğraf EXIF üst verisi | Yok | — | Açık |
| I-6 | Information disclosure | Onaysız veri paylaşımı | Amaç bazlı onay kayıtları | `tests/test_mechanic.py`, `tests/test_feedback.py` | Düşük |
| D-1 | Denial of service | İstek seli, mesaj spam'i | Kullanıcı ve IP bazlı rate limit, sayfalama sınırı | `test_messages_are_rate_limited` | Ağ düzeyinde DDoS koruması barındırma sağlayıcısına bağlı |
| D-2 | Denial of service | Büyük yüklemeler | Akış sırasında boyut sınırı | `tests/test_attachments.py` | Düşük |
| D-3 | Denial of service | Veri kaybı | Şifreli yedek ve geri yükleme tatbikatı | `test_restore_drill_preserves_integrity`, [OPERATIONS_RUNBOOK](OPERATIONS_RUNBOOK.md) | Dosya deposu yedeği ve zamanlanmış yedekleme henüz yok |
| E-1 | Elevation of privilege | Rol yükseltme | Rol ataması yalnızca `platform_admin`, isteklerde fazladan alan reddi | `test_user_cannot_make_themselves_platform_admin` | Düşük |
| E-2 | Elevation of privilege | SSRF ile iç ağa erişim | Şema ve adres kontrolü, DNS sonucunun doğrulanıp sabitlenmesi, yönlendirme yasağı | `test_ssrf_destinations_are_rejected`, `test_ssrf_blocks_hosts_resolving_to_internal_addresses` | Yeni dış entegrasyonlar aynı korumayı kullanmalı |
| E-3 | Elevation of privilege | Bilinen açıklı bağımlılık | pip-audit, npm audit, Dependabot | `.github/workflows/ci.yml` | Güncellemelerin zamanında uygulanması |

## Gözden geçirme

Yeni bir dış sağlayıcı, yeni bir rol veya yeni bir kişisel veri türü eklendiğinde bu belge güncellenir. Penetrasyon testi bulguları ilgili satırlara işlenir.
