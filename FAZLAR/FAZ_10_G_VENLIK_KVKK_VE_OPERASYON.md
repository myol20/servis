# Faz 10 — Güvenlik, KVKK ve Operasyon
**Takvim:** Hafta 4 · Gün 2–3 · **Bağımlılık:** Faz 1–9 · Hukuki/pentest onayı dış uzman işidir, "bekliyor" kalır

## Teslimatlar
- `docs/THREAT_MODEL.md` (STRIDE), `docs/OWASP_CHECKLIST.md` (madde×kontrol×kanıt).
- Teknik kontroller: rate limit (giriş/kayıt/sıfırlama/mesaj), MFA (yönetici/usta zorunlu), yükleme taraması (ClamAV), güvenlik başlıkları (CSP/HSTS), sır yönetimi (gitleaks CI), bağımlılık taraması (pip-audit/npm audit), değiştirilemez audit log.
- Yedekleme: şifreli `pg_dump` + **geri yükleme tatbikatı** (gerçekten çalıştırılır, süre kaydedilir), `docs/INCIDENT_RESPONSE.md`, `docs/OPERATIONS_RUNBOOK.md`.
- KVKK taslakları (hukuk onayı bekliyor): aydınlatma metni, gizlilik politikası, açık rıza metinleri; veri erişim/silme akışı ("verilerimi indir/hesabı sil").
- `docs/GO_LIVE_CHECKLIST.md` — her madde Sahibi/Kanıt/Durum (Açık/Kanıtlı/Hukuk bekliyor) alanlı.

## Test planı
Brute-force→rate limit · toplu IDOR matrisi (tüm kaynaklar) → 404/403 · XSS/CSRF/SSRF denemeleri engellenir · zararlı dosya (EICAR) reddedilir · yedekten geri yükleme bütünlüğü doğrulanır · log'da parola/token/tam VIN yok.

## Kabul kriterleri
- [ ] Rate limit/yükleme kontrolleri var; injection/XSS/CSRF/IDOR testleri yapıldı; yedekten geri yükleme denendi; hukuk/KVKK incelemesi tamamlanmadan canlıya çıkılmıyor.

**Çıkış kriteri:** Canlıya çıkış kontrol listesi imzalı (teknik maddeler kanıtlı; hukuk/pentest dış onay bekler).

## Cursor talimatı
SECURITY_KVKK ve ACCEPTANCE_TESTS dosyalarını uygula. OWASP riskleri, rate limit, upload doğrulama, audit log, backup/restore prosedürü, gözlemlenebilirlik ve canlıya çıkış kontrol listesi ekle. Hukuki onay gerektiren maddeleri tamamlandı gibi işaretleme.
