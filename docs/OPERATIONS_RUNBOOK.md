# Operasyon Runbook'u

Sürüm: 1.0 · Barındırma sağlayıcısı: **bekliyor** (OD-26)

## Servisler ve sağlık kontrolleri

| Bileşen | Kontrol | Beklenen |
|---|---|---|
| API | `GET /api/v1/health` | `200 {"status":"ok","db":"ok"}`; veritabanı yoksa `503` |
| Web | `GET /healthz` | `200` |
| PostgreSQL | `pg_isready` | bağlantı kabul ediyor |
| ClamAV | `clamd` TCP 3310 | `zPING` → `PONG` |

## Dağıtım

1. CI'ın tüm işleri yeşil olmalı.
2. Dağıtımdan önce şifreli yedek alın.
3. `alembic upgrade head` çalıştırın.
4. API ve web'i başlatın, sağlık kontrollerini doğrulayın.

Üretimde zorunlu ayarlar: `ENVIRONMENT=production`, `SESSION_COOKIE_SECURE=true`, `VEHICLE_DATA_ENCRYPTION_KEY`, `ATTACHMENT_SIGNING_KEY`, `CLAMAV_HOST`, `MFA_ENFORCED=true`, HTTPS `CORS_ORIGINS`. Bu ayarlar eksik veya güvensizse API başlamaz.

Ters vekil kullanılıyorsa uvicorn'a `--proxy-headers --forwarded-allow-ips=<vekil adresi>` verilmelidir; aksi halde IP bazlı rate limit tüm kullanıcıları vekilin adresinden sayar.

## Yedekleme

Araç: `apps/api/app/ops/backup.py`. `pg_dump --format=custom` çıktısı akış sırasında AES-256-GCM ile 1 MiB parçalar halinde şifrelenir. Düz metin diske yazılmaz.

Hazırlık:
- `BACKUP_ENCRYPTION_KEY`: base64 kodlu 32 bayt (`openssl rand -base64 32`). Yedeklerden ayrı bir secret manager'da tutulur.
- `PG_BIN_DIR`: sunucuyla aynı ana sürümdeki `pg_dump` ve `pg_restore` klasörü.

```bash
cd apps/api
uv run --locked --env-file ../../.env python -m app.ops.backup create --output backups/oto.otobkp
uv run --locked --env-file ../../.env python -m app.ops.backup verify --input backups/oto.otobkp
```

Önerilen politika (onay bekliyor): günlük tam yedek, 30 gün saklama, farklı konumda ikinci kopya. Zamanlama ve uzak depolama henüz kurulmadı. Dosya deposu (`uploads/`) bu yedeğe dahil değildir ve ayrıca yedeklenmelidir.

## Geri yükleme

1. Boş bir hedef veritabanı oluşturun: `createdb oto_restore`.
2. Geri yükleyin:

```bash
uv run --locked --env-file ../../.env python -m app.ops.backup restore --input backups/oto.otobkp --target-db oto_restore
```

Dosyanın tamamı önce doğrulanır; geri yükleme tek işlemde yapılır. Hedef sunucuda PostGIS eklentisi bulunmalıdır.

3. `alembic_version` ve örnek kayıtları kontrol edin.
4. Uygulamayı yeni veritabanına yönlendirin.
5. Yedekten sonra silinen hesapları yeniden silin (`audit_logs` içindeki `privacy.account_deleted` kayıtları).

## Geri yükleme tatbikatı

```bash
uv run --locked --env-file ../../.env python -m app.ops.backup drill \
  --output backups/tatbikat.otobkp --report backups/tatbikat.json
```

Tatbikat yedek alır, geçici bir veritabanına geri yükler, her tablonun satır sayısını ve içerik özetini karşılaştırır ve geçici veritabanını siler. Veritabanı kullanıcısının `CREATEDB` yetkisi olmalıdır. Tatbikat sırasında kaynak veritabanına yazılmamalıdır; aksi halde karşılaştırma fark gösterebilir. Üç ayda bir tekrarlanması önerilir.

### Tatbikat kaydı

| Alan | Değer |
|---|---|
| Tarih | 2026-12-29 16:22 UTC |
| Ortam | Yerel PostgreSQL 16.16 + PostGIS 3.7, Windows |
| Veri | Sentetik katalog, bilgi tabanı, servisler ve 500 sentetik kullanıcı |
| Kapsam | 44 tablo, 2.625 satır |
| Şifreli yedek boyutu | 287.989 bayt |
| Yedekleme süresi | 1,163 sn |
| Geri yükleme süresi | 3,248 sn |
| Doğrulama süresi | 0,455 sn |
| Bütünlük | Başarılı, uyuşmayan tablo yok |

Bu ölçüm küçük bir sentetik veri kümesine aittir. Üretim RTO/RPO hedefleri gerçek veri hacmiyle yeniden ölçülmelidir.

## İzleme ve alarmlar

Loglar JSON biçimindedir ve `request_id` taşır. Aşağıdaki eşikler öneridir; merkezi log ve alarm altyapısı henüz kurulmadı.

| Sinyal | Kaynak | Önerilen alarm |
|---|---|---|
| 5xx oranı | `http_request.status_code` | 5 dakikada %5 üzeri |
| Gecikme | `http_request.duration_ms` | p95 > 2 sn |
| Sağlık | `/api/v1/health` | 2 ardışık başarısızlık |
| Kaba kuvvet | `login_failed`, `429` yanıtları | 5 dakikada 100 üzeri |
| MFA hatası | `mfa_failed` | 15 dakikada 20 üzeri |
| Kurtarma kodu kullanımı | `auth.mfa_recovery_used` | Her kullanımda bildirim |
| Zararlı dosya | `malware_detected` | Her olayda bildirim |
| Tarayıcı arızası | `malware_scanner_failed` | Her olayda bildirim |
| Rol değişikliği | `role.granted` | Her olayda bildirim |
| Yedekleme | `app.ops.backup` çıkış kodu | Sıfırdan farklıysa |
| Disk | İşletim sistemi | %80 doluluk |

## Anahtar rotasyonu

| Sır | Etki | Yöntem |
|---|---|---|
| `POSTGRES_PASSWORD` | API yeniden başlatılır | `ALTER ROLE ... PASSWORD` ve ortam değişkenini güncelleyin |
| `ATTACHMENT_SIGNING_KEY` | Açık indirme bağlantıları geçersiz olur | Yeni değerle yeniden başlatın |
| `VEHICLE_DATA_ENCRYPTION_KEY` | VIN, plaka ve MFA sırları bu anahtara bağlı | Yeniden şifreleme aracı henüz yok; anahtar doğrudan değiştirilmemeli |
| `BACKUP_ENCRYPTION_KEY` | Eski yedekler eski anahtarı ister | Yeni anahtarla yeni yedek alın; eski anahtarı saklama süresi boyunca tutun |
| `ML_EXPORT_SALT` | Takma kimlikler değişir | Eski dışa aktarımları imha edin |
| Oturumlar | Tüm kullanıcılar çıkış yapar | `UPDATE auth_sessions SET revoked_at = now() WHERE revoked_at IS NULL` |

## MFA sıfırlama

Kullanıcı hem kimlik doğrulayıcısını hem kurtarma kodlarını kaybettiyse, kimliği bant dışı doğrulandıktan sonra:

```sql
DELETE FROM mfa_credentials WHERE user_id = '<uuid>';
UPDATE auth_sessions SET revoked_at = now() WHERE user_id = '<uuid>' AND revoked_at IS NULL;
```

Kullanıcı bir sonraki girişte yeniden kurulum yapar. İşlemi olay kaydına yazın.

## Audit log

`audit_logs` güncelleme, silme ve `TRUNCATE` işlemlerini veritabanı tetikleyicisiyle reddeder. Üretimde uygulama kullanıcısı tablo sahibi olmamalı ve kayıtlar ayrıca dış bir log deposuna kopyalanmalıdır. Saklama süresi dolan kayıtların imhası için hukuk onayından sonra ayrı bir prosedür tanımlanacaktır.

## KVKK talepleri

- Kullanıcı `/hesap` sayfasından verilerini indirebilir ve hesabını silebilir.
- Düzeltme, itiraz ve diğer başvurular için kanal ve yanıt süresi hukuk onayı bekliyor.
- Hesap silme: araçlar, vakalar, ekler, randevular, onaylar, oturumlar ve MFA kaydı silinir; kullanıcı satırı anonimleştirilir. Usta hesabında müşterinin onarım geçmişi korunur, usta mesajları maskelenir. Servis yöneticisi hesabında şirket ve şubeler askıya alınır.

## Müşteri destek prosedürü (taslak)

1. Talep tek bir destek kanalından alınır ve kayıt numarası verilir. Kanal: **belirlenecek**.
2. Kategori atanır: hesap/erişim, güvenlik triyajı, servis şikâyeti, KVKK, teknik hata.
3. Güvenlik triyajı ile ilgili bildirimler SEV-1 olarak olay müdahale planına aktarılır.
4. Kimlik doğrulanmadan hesap bilgisi paylaşılmaz; parola veya MFA kodu asla istenmez.
5. Teknik hatalarda kullanıcıdan hata yanıtındaki `request_id` istenir.
6. KVKK başvuruları hukuk danışmanına iletilir.
7. Çözüm ve kapanış kayda geçirilir.
