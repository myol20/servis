# Canlıya Çıkış Kontrol Listesi

Durum değerleri: **Açık**, **Kanıtlı**, **Hukuk bekliyor**. Sahipler rol olarak yazılmıştır; kişi ataması OD-28'e bağlıdır.

**Genel durum: Canlıya çıkışa hazır değil.** Açık ve hukuk bekleyen maddeler kapanmadan ve liste imzalanmadan canlıya çıkılmaz.

## Güvenlik

| # | Madde | Sahibi | Kanıt | Durum |
|---|---|---|---|---|
| G-01 | STRIDE tehdit modeli | Teknik sorumlu | [THREAT_MODEL.md](THREAT_MODEL.md) | Kanıtlı |
| G-02 | OWASP kontrolleri | Teknik sorumlu | [OWASP_CHECKLIST.md](OWASP_CHECKLIST.md) | Kanıtlı |
| G-03 | Rate limit (giriş, kayıt, sıfırlama, mesaj) | Teknik sorumlu | `apps/api/tests/test_security.py` | Kanıtlı |
| G-04 | Yönetici ve usta için zorunlu MFA | Teknik sorumlu | `test_staff_roles_require_mfa` | Kanıtlı |
| G-05 | Yüklemelerde ClamAV taraması | Teknik sorumlu | `test_eicar_upload_is_rejected_by_clamav`; gerçek clamd 1.5.5 ile `test_eicar_upload_is_rejected_by_real_clamd` | Kanıtlı |
| G-06 | CSP ve HSTS başlıkları | Teknik sorumlu | `test_security_headers_are_present`, `apps/web/e2e/security.spec.ts` | Kanıtlı |
| G-07 | IDOR, XSS, CSRF, SSRF, SQL injection testleri | Teknik sorumlu | `apps/api/tests/test_security.py` | Kanıtlı |
| G-08 | Değiştirilemez audit log | Teknik sorumlu | `test_audit_log_is_immutable`, migration `0009_faz10` | Kanıtlı |
| G-09 | Loglarda parola, token ve tam VIN yok | Teknik sorumlu | `test_logs_contain_no_password_token_or_full_vin` | Kanıtlı |
| G-10 | Sır taraması (gitleaks) | Teknik sorumlu | `.github/workflows/ci.yml` security işi | Kanıtlı |
| G-11 | Bağımlılık taraması (pip-audit, npm audit) | Teknik sorumlu | `.github/workflows/ci.yml`; 2026-12-29 yerel çalıştırmada bulgu yok | Kanıtlı |
| G-12 | Bağımsız penetrasyon testi | Güvenlik uzmanı | Bekliyor | Açık |
| G-13 | Çoklu API örneği için paylaşılan rate limit | Teknik sorumlu | Süreç içi bellek kullanılıyor | Açık |
| G-14 | Fotoğraflardan EXIF temizleme | Teknik sorumlu | Uygulanmadı | Açık |
| G-15 | Şifreleme anahtarı rotasyon aracı | Teknik sorumlu | Uygulanmadı | Açık |
| G-16 | Uygulama için ayrı, kısıtlı veritabanı rolü | Teknik sorumlu | Barındırma kurulumunda yapılacak | Açık |

## Operasyon

| # | Madde | Sahibi | Kanıt | Durum |
|---|---|---|---|---|
| O-01 | Şifreli veritabanı yedeği ve geri yükleme tatbikatı | Teknik sorumlu | [OPERATIONS_RUNBOOK.md](OPERATIONS_RUNBOOK.md) tatbikat kaydı (geri yükleme 3,248 sn), `tests/test_backup.py` | Kanıtlı |
| O-02 | Olay müdahale planı | Teknik sorumlu | [INCIDENT_RESPONSE.md](INCIDENT_RESPONSE.md) | Kanıtlı |
| O-03 | Zamanlanmış yedekleme, uzak kopya ve dosya deposu yedeği | Teknik sorumlu | Kurulmadı | Açık |
| O-04 | Merkezi log, izleme ve alarm altyapısı | Teknik sorumlu | Eşikler tanımlı; altyapı kurulmadı | Açık |
| O-05 | Üretim barındırma, TLS ve secret manager | Teknik sorumlu | OD-26 bekliyor | Açık |
| O-06 | E-posta ve SMS sağlayıcıları | Proje sahibi | OD-22, OD-23 bekliyor | Açık |
| O-07 | Olay ve destek sorumlularının atanması | Proje sahibi | OD-28 bekliyor | Açık |
| O-08 | Müşteri destek kanalı | Proje sahibi | Runbook'ta taslak prosedür; kanal belirlenmedi | Açık |
| O-09 | Süresi dolan oturum ve token kayıtlarının temizlenmesi | Teknik sorumlu | Uygulanmadı | Açık |
| O-10 | Güvenlik triyajı kurallarının uzman onayı | Araç mekaniği uzmanı | OD-29 bekliyor | Açık |

## KVKK ve hukuk

| # | Madde | Sahibi | Kanıt | Durum |
|---|---|---|---|---|
| K-01 | Veri dışa aktarma ve hesap silme akışı | Teknik sorumlu | `apps/api/tests/test_privacy.py`, `/hesap` sayfası | Kanıtlı |
| K-02 | Aydınlatma metni | Hukuk danışmanı | [Taslak](kvkk/AYDINLATMA_METNI.md) | Hukuk bekliyor |
| K-03 | Gizlilik politikası | Hukuk danışmanı | [Taslak](kvkk/GIZLILIK_POLITIKASI.md) | Hukuk bekliyor |
| K-04 | Açık rıza metinleri | Hukuk danışmanı | [Taslak](kvkk/ACIK_RIZA_METINLERI.md) | Hukuk bekliyor |
| K-05 | Hukuki dayanaklar ve saklama-imha süreleri | Hukuk danışmanı | [KVKK_VERI_ENVANTERI.md](KVKK_VERI_ENVANTERI.md), OD-30 | Hukuk bekliyor |
| K-06 | İlgili kişi başvuru süreci | Hukuk danışmanı | Teknik akış var; hukuki süreç bekliyor | Hukuk bekliyor |
| K-07 | Veri işleyen sözleşmeleri ve yurt dışı aktarım | Hukuk danışmanı | OD-26 bekliyor | Hukuk bekliyor |
| K-08 | Veri ihlali bildirim yükümlülükleri | Hukuk danışmanı | [INCIDENT_RESPONSE.md](INCIDENT_RESPONSE.md) | Hukuk bekliyor |
| K-09 | Çerez metni | Hukuk danışmanı | Gizlilik politikası taslağı bölüm 7 | Hukuk bekliyor |
| K-10 | Servis ve usta ortaklık sözleşmeleri | Hukuk danışmanı | OD-31 bekliyor | Hukuk bekliyor |
| K-11 | Kullanıcı sözleşmesi ve sorumluluk sınırı | Hukuk danışmanı | OD-32 bekliyor | Hukuk bekliyor |

## İmza

| Rol | Ad | Tarih | İmza |
|---|---|---|---|
| Proje sahibi | | | |
| Teknik sorumlu | | | |
| Güvenlik uzmanı | | | |
| Hukuk danışmanı | | | |
| Araç mekaniği uzmanı | | | |
