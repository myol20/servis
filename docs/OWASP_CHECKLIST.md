# OWASP Kontrol Listesi

OWASP Top 10 (2021) maddelerine göre uygulama kontrolleri. Test adları aksi belirtilmedikçe `apps/api/tests/test_security.py` içindedir. Bağımsız doğrulama (pentest): **bekliyor**.

| Madde | Kontrol | Kanıt | Durum |
|---|---|---|---|
| A01 Bozuk erişim kontrolü | Her uçta `require_role`; kaynak sahipliği `owned_resource` / `get_owned_or_404`; usta erişimi atama + şube + onay koşullu | `tests/test_authorization.py::test_every_non_public_endpoint_uses_require_role`, `test_idor_matrix_covers_every_resource_route` | Kanıtlı |
| A01 CSRF | Origin, Referer ve Sec-Fetch-Site doğrulaması; SameSite çerez | `test_csrf_is_rejected` | Kanıtlı |
| A02 Kriptografik hatalar | Argon2id; VIN/plaka ve MFA sırrı AES-256-GCM; token özetleri; şifreli yedek; HSTS | `tests/test_vehicles.py`, `tests/test_backup.py`, `test_security_headers_are_present` | Kanıtlı |
| A03 Enjeksiyon (SQL) | Parametreli SQLAlchemy ifadeleri | `tests/test_migrations.py::test_application_queries_use_sqlalchemy_expressions`, `test_sql_injection_payloads_are_inert` | Kanıtlı |
| A03 Enjeksiyon (XSS) | React kaçışlama, mesajlarda HTML kaçışlama, nonce tabanlı CSP, eklerde `sandbox` CSP | `test_xss_payloads_are_neutralized`, `apps/web/e2e/security.spec.ts` | Kanıtlı |
| A04 Güvensiz tasarım | STRIDE tehdit modeli; amaç bazlı onaylar; güvenlik triyajı önceliği | [THREAT_MODEL.md](THREAT_MODEL.md), `tests/test_triage.py` | Kanıtlı |
| A04 Dosya yükleme | Tür, uzantı, içerik imzası ve boyut kontrolü; ClamAV; özel depo | `test_eicar_upload_is_rejected_by_clamav`, `test_clamav_fails_closed`, `tests/test_attachments.py` | Kanıtlı |
| A05 Güvenlik yanlış yapılandırması | Üretim ayar doğrulaması; güvenlik başlıkları; üretimde API dokümanı kapalı; sınırlı CORS | `test_production_rejects_disabled_controls`, `test_security_headers_are_present` | Kanıtlı |
| A06 Savunmasız bileşenler | Kilitli bağımlılıklar; pip-audit ve npm audit CI; Dependabot | `.github/workflows/ci.yml`, `.github/dependabot.yml` | Kanıtlı |
| A07 Kimlik doğrulama hataları | Rate limit; parola politikası; personel için zorunlu MFA; oturum süresi ve iptali | `test_login_brute_force_is_rate_limited`, `test_staff_roles_require_mfa`, `test_mfa_brute_force_is_rate_limited` | Kanıtlı |
| A08 Yazılım ve veri bütünlüğü | Değiştirilemez bilgi tabanı sürümleri; kimliği doğrulanan yedekler; CI izinleri `contents: read` | `tests/test_knowledge.py`, `tests/test_backup.py` | Kanıtlı |
| A08 Sır sızıntısı | gitleaks CI, detect-secrets pre-commit | `.github/workflows/ci.yml`, `.pre-commit-config.yaml` | Kanıtlı |
| A09 Loglama ve izleme hataları | Değiştirilemez audit log; maskelenmiş JSON loglar; `request_id` | `test_audit_log_is_immutable`, `test_logs_contain_no_password_token_or_full_vin` | Kanıtlı |
| A09 Merkezi izleme ve alarm | Alarm eşikleri tanımlandı; izleme altyapısı kurulmadı | [OPERATIONS_RUNBOOK.md](OPERATIONS_RUNBOOK.md) | Açık |
| A10 SSRF | Dış isteklerde şema/adres doğrulaması, DNS sabitleme, yönlendirme yok | `test_ssrf_destinations_are_rejected`, `test_ssrf_blocks_hosts_resolving_to_internal_addresses` | Kanıtlı |
