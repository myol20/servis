# Kurulum Rehberi

Bu belge, Akıllı Oto Servis Platformu geliştirme ortamını temiz bir makinede sıfırdan kurmayı anlatır. Kapsam `docs/ROADMAP.md` Faz 1–3 ile sınırlıdır. Arayüz [ADR-001](decisions/ADR-001-mvp-kapsami.md) uyarınca Türkçe ve erişilebilirdir; [ADR-005](decisions/ADR-005-saglayicilar.md) uyarınca bu aşamada hiçbir harici sağlayıcı anahtarı gerekmez.

## 1. Ön koşullar

| Araç | Sürüm | Kullanım |
|---|---|---|
| Git | güncel | Depoyu klonlama |
| Docker + Docker Compose v2 | güncel | PostgreSQL/PostGIS, API ve web servisleri |
| GNU Make | 4.x | `make` komutları |
| Node.js | 22.22.2 veya üzeri | Web geliştirme ve test |
| uv | 0.14.0 | Python 3.12 ve API bağımlılıkları |

Python'u ayrıca kurmanız gerekmez; `uv` gerekli sürümü indirir.

**Windows:** Docker Desktop için WSL 2 gerekir. Araçları PowerShell'de kurabilirsiniz:

```powershell
winget install -e --id Git.Git
winget install -e --id Docker.DockerDesktop
winget install -e --id ezwinports.make
winget install -e --id OpenJS.NodeJS.22
winget install -e --id astral-sh.uv
```

Kurulumdan sonra terminali yeniden açın ve Docker Desktop'ı başlatın.

**macOS:**

```bash
brew install git node@22 uv
brew install --cask docker
```

**Linux:** Dağıtımınızın paket yöneticisiyle Git, Make ve Docker Engine'i; Node.js 22 ve uv'yi resmi kurulum yönergeleriyle kurun.

## 2. Depoyu klonlayın

```bash
git clone https://github.com/myol20/servis.git
cd servis
```

## 3. Ortam değişkenlerini hazırlayın

```bash
cp .env.example .env
```

Windows PowerShell'de `Copy-Item .env.example .env` kullanın.

`.env` dosyasını açın ve `POSTGRES_PASSWORD` alanına yalnızca yerel geliştirmede kullanacağınız bir parola yazın. `.env` Git tarafından yok sayılır. Sağlayıcı API anahtarları yalnızca ortam değişkenlerinde veya secret manager'da tutulur.

VIN ve plaka kaydedebilmek için `VEHICLE_DATA_ENCRYPTION_KEY` alanına base64 kodlu 32 baytlık bir anahtar yazın:

```bash
openssl rand -base64 32
```

PowerShell'de:

```powershell
$b = New-Object byte[] 32; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b); [Convert]::ToBase64String($b)
```

Anahtar değişirse daha önce kaydedilmiş VIN ve plaka değerleri okunamaz. `VIN_DECODER_PROVIDER` varsayılan olarak `none` değerindedir.

## 4. Ortamı ayağa kaldırın

```bash
make up
```

Komut imajları derler, `migrate` servisiyle Alembic migration'larını uygular ve üç servisin sağlık kontrolü geçene kadar bekler. Migration'ları ayrıca çalıştırmak için `make migrate` kullanın.

| Servis | Adres |
|---|---|
| Web | http://localhost:3000 |
| API sağlık kontrolü | http://localhost:8000/api/v1/health |
| API dokümantasyonu | http://localhost:8000/docs |
| PostgreSQL + PostGIS | `localhost:5432` |

Sağlık kontrolünün beklenen yanıtı:

```json
{"status":"ok","version":"0.1.0","db":"ok"}
```

Veritabanına ulaşılamazsa API `503` ve `{"status":"degraded","version":"0.1.0","db":"unavailable"}` döner.

Logları izlemek için `make logs`, ortamı durdurmak için `make down` kullanın. Veritabanı verisi `db-data` biriminde kalır.

## 5. Geliştirme bağımlılıklarını kurun

```bash
make install
```

Bu komut `apps/api/uv.lock` ve `apps/web/package-lock.json` dosyalarındaki kilitli sürümleri ve Playwright için Chromium'u kurar.

## 6. Kalite kontrolleri

| Komut | Açıklama |
|---|---|
| `make lint` | Ruff, ESLint ve Prettier kontrolleri |
| `make format` | Kodu otomatik biçimlendirir |
| `make typecheck` | mypy ve TypeScript tip denetimi |
| `make test` | Pytest, Vitest ve Playwright testleri |
| `make test-api` | Yalnızca API testleri |
| `make test-web` | Yalnızca bileşen testleri |
| `make test-e2e` | Yalnızca Playwright testleri |

API testleri varsayılan olarak bellek içi SQLite kullanır. Gerçek PostgreSQL'e karşı çalıştırmak için `TEST_DATABASE_URL` tanımlayın:

```bash
TEST_DATABASE_URL=postgresql+psycopg://oto_servis:<parola>@localhost:5432/oto_servis_test make test-api
```

Test için uygulama tabloları bulunmayan ayrı bir veritabanı kullanın. Her test kendi geçici PostgreSQL şemasında çalışır ve sonunda bu şema silinir. CI bu testleri PostgreSQL + PostGIS üzerinde çalıştırır.

## 7. Pre-commit kancaları

```bash
uv tool install pre-commit
pre-commit install
pre-commit run --all-files
```

Kancalar her commit öncesinde kodu biçimlendirir ve detect-secrets ile sır taraması yapar.

## 8. Docker dışında geliştirme

Yalnızca veritabanını Docker'da çalıştırın:

```bash
docker compose --env-file .env -f infra/docker-compose.yml up -d db
```

API:

```bash
cd apps/api
uv run --env-file ../../.env alembic upgrade head
uv run --env-file ../../.env uvicorn app.main:app --reload --port 8000
```

Web (ayrı bir terminalde):

```bash
cd apps/web
npm run dev
```

## 9. Proje yapısı

```text
apps/api/app/core          Yapılandırma, hata yönetimi, request_id, log ve redaksiyon
apps/api/app/api/v1        HTTP router'ları
apps/api/app/services      İş mantığı
apps/api/app/repositories  Veri erişimi
apps/api/app/models        SQLAlchemy modelleri
apps/api/app/schemas       Pydantic şemaları
apps/api/app/triage        Güvenlik triyajı motoru
apps/api/app/knowledge     Bilgi tabanı yayın kapısı ve aday eşleştirme
apps/api/app/ml            ML veri hazırlığı, anonim aktarım ve offline değerlendirme
apps/api/app/ops           Şifreli yedekleme ve geri yükleme tatbikatı
apps/api/rules             Sürümlü güvenlik triyajı kuralları
apps/api/alembic           Veritabanı migration'ları
apps/web/tailwind.config.ts  Renk, tipografi ve boşluk token'ları
apps/web/src/components/ui   Ortak arayüz bileşenleri
infra/                     Docker Compose ve Dockerfile'lar
.github/workflows/ci.yml   Sürekli entegrasyon
```

Hata yanıtları `{code, message, request_id}` biçimindedir. Her yanıtta `X-Request-ID` başlığı bulunur. Loglar JSON biçimindedir ve VIN, plaka, telefon, e-posta, parola, token ile koordinat değerleri maskelenir.

Kimlik doğrulama uçları [API_CONTRACTS.md](API_CONTRACTS.md) içinde listelenir. Oturum çerezi `Secure` olduğundan tarayıcı dışı istemcilerde HTTPS kullanın veya yalnızca yerel geliştirmede `SESSION_COOKIE_SECURE=false` ayarlayın. E-postalar geliştirme ortamında bellekteki sahte adapter'da tutulur ve dışarı gönderilmez.

## 10. Araç kataloğu ve araç profili

Katalog başlangıçta boştur. Geliştirme ortamında sentetik örnek kataloğu yüklemek için:

```bash
docker compose --env-file .env -f infra/docker-compose.yml exec api python -m app.fixtures.seed
```

Docker dışında `apps/api` içinde `uv run --env-file ../../.env python -m app.fixtures.seed` çalıştırın. Bu komut yalnızca `development` ve `test` ortamlarında çalışır.

Gerçek marka ve modelleri içeren demo kataloğu yüklemek için:

```bash
docker compose --env-file .env -f infra/docker-compose.yml exec api python -m app.fixtures.seed_demo --owner-email siz@example.com
```

Docker dışında `apps/api` içinde `uv run --env-file ../../.env python -m app.fixtures.seed_demo --owner-email siz@example.com` çalıştırın. `--owner-email` isteğe bağlıdır; verilirse kayıtlı ve etkin hesaba örnek araç, bakım ve vaka geçmişi eklenir. Komut tekrar çalıştırıldığında kayıtlar çoğalmaz ve yalnızca `development` ile `test` ortamlarında çalışır.

Komut, Türkiye haritasını denemek için illere yayılmış 18 `SENTETİK` şube de ekler.

Örnek geçmişe `SENTETİK` etiketli kronik arıza kayıtları da eklenir. Usta kutusunda görmek için `--mechanic-email usta@example.com` ekleyin. Bu hesap etkin olmalı, `mechanic` rolü taşımalı ve araç sahibinden farklı olmalıdır. `MFA_ENFORCED=true` ise usta hesabında MFA kurulmadan panel açılmaz.

Demo katalog genel model bilgisinden hazırlanmıştır, lisanslı bir kaynaktan doğrulanmamıştır ([OD-06](OPEN_DECISIONS.md)). Yıl aralıklarında ve motor seçeneklerinde hata olabilir; motor kodu içermez.

| Sayfa | Adres |
|---|---|
| Araçlarım | http://localhost:3000/araclar |
| Araç ekleme sihirbazı | http://localhost:3000/araclar/yeni |
| Katalog yönetimi (`platform_admin`) | http://localhost:3000/yonetim/katalog |

## 11. Arıza bildirimi ve güvenlik triyajı

| Sayfa | Adres |
|---|---|
| Vakalarım | http://localhost:3000/vakalar |
| Arıza bildir | http://localhost:3000/vakalar/yeni |

Triyaj kuralları, belirti kataloğu ve mesajlar `apps/api/rules/safety_rules.yaml` dosyasındadır. Kuralları değiştirdiğinizde `version` alanını artırın ve altın güvenlik setini çalıştırın:

```bash
cd apps/api
uv run --locked pytest tests/test_triage.py
```

Ek dosyalar Docker Compose'da `case-uploads` biriminde, Docker dışında `ATTACHMENT_STORAGE_DIR` klasöründe saklanır. `ATTACHMENT_SIGNING_KEY` boşsa geliştirme ortamında her açılışta geçici bir anahtar üretilir; canlı ortamda en az 32 karakterlik bir anahtar zorunludur.

## 12. Bilgi tabanı

Geliştirme ortamında sentetik bilgi tabanını yüklemek için:

```bash
docker compose --env-file .env -f infra/docker-compose.yml exec api python -m app.fixtures.seed_knowledge
```

Docker dışında `apps/api` içinde `uv run --env-file ../../.env python -m app.fixtures.seed_knowledge` çalıştırın. Komut sentetik kataloğu da yükler ve yalnızca `development` ve `test` ortamlarında çalışır. Ayrıntılar [KNOWLEDGE_BASE_GUIDE.md](KNOWLEDGE_BASE_GUIDE.md) içindedir.

## 13. Teşhis motoru

Vaka ayrıntı sayfasındaki **Olası nedenleri değerlendir** düğmesi motoru çalıştırır. Ağırlık ve eşikler `apps/api/config/engine.yaml` dosyasındadır. Farklı bir dosya kullanmak için `DIAGNOSIS_CONFIG_PATH` ortam değişkenini verin. Değişiklikler API yeniden başlatıldığında uygulanır.

```bash
cd apps/api
uv run --locked pytest tests/test_diagnosis.py
```

Ayrıntılar [DIAGNOSIS_ENGINE.md](DIAGNOSIS_ENGINE.md) içindedir.

## 14. Servis ağı

Geliştirme ortamında sentetik servisleri yüklemek için:

```bash
docker compose --env-file .env -f infra/docker-compose.yml exec api python -m app.fixtures.seed_services
```

Docker dışında `apps/api` içinde `uv run --env-file ../../.env python -m app.fixtures.seed_services` çalıştırın. Sentetik şubeler `39.0, 35.0` çevresindedir; yakın aramayı denemek için tarayıcı geliştirici araçlarından bu konumu verebilirsiniz.

| Sayfa | Adres |
|---|---|
| Servis bul | http://localhost:3000/servisler |

Ayrıntılar [SERVICE_NETWORK.md](SERVICE_NETWORK.md) içindedir.

## 15. Usta paneli

Usta olacak kullanıcıya platform yöneticisi `POST /api/v1/admin/users/{user_id}/roles` ile `mechanic` rolünü verir.

| Sayfa | Adres |
|---|---|
| Usta paneli | http://localhost:3000/usta |
| Servis yönetimi (atama) | http://localhost:3000/servis-yonetimi |
| Usta doğrulama | http://localhost:3000/yonetim/ustalar |
| Kullanıcı paylaşım ve teyit | http://localhost:3000/vakalar/{id}/usta |

Ayrıntılar [MECHANIC_PANEL.md](MECHANIC_PANEL.md) içindedir.

## 16. ML veri hazırlığı

`.env` içinde `ML_EXPORT_SALT` alanına en az 32 karakterlik bir değer yazın (`openssl rand -hex 32`). Veritabanı çalışırken `apps/api` içinde:

```bash
uv run --locked --env-file ../../.env python -m app.ml.cli export --output ml-exports/deneme
uv run --locked python -m app.ml.cli evaluate --dataset ml-exports/deneme/dataset.jsonl --report ml-exports/deneme/yeniden.json
```

`make ml-export OUT=ml-exports/deneme` aynı dışa aktarımı çalıştırır. `ml-exports/` Git tarafından yok sayılır. Eşikler `apps/api/config/ml_readiness.yaml` dosyasındadır ve `ML_READINESS_CONFIG_PATH` veya `--config` ile değiştirilebilir. Bu komutlar model eğitmez. Ayrıntılar [ML_LABEL_GUIDE.md](ML_LABEL_GUIDE.md) ve [DATA_DICTIONARY.md](DATA_DICTIONARY.md) içindedir.

## 17. Güvenlik, gizlilik ve yedekleme

`platform_admin`, `service_manager`, `technical_editor` ve `mechanic` rolleri girişten sonra iki adımlı doğrulama kurmak zorundadır. Kurulum `VEHICLE_DATA_ENCRYPTION_KEY` gerektirir. Yalnızca yerel geliştirmede `MFA_ENFORCED=false` ile kapatılabilir.

Yükleme taraması için ClamAV:

```bash
# .env içinde CLAMAV_HOST=clamav ayarlayın
docker compose --env-file .env -f infra/docker-compose.yml --profile clamav up --build --detach --wait
```

`CLAMAV_HOST` boşsa geliştirme ortamında yalnızca EICAR test imzasını tanıyan tarayıcı kullanılır. Canlı ortamda ClamAV zorunludur. Testleri gerçek bir clamd ile çalıştırmak için `TEST_CLAMAV_PORT=3310` verin.

| Sayfa | Adres |
|---|---|
| Hesabım (verilerimi indir, hesabı sil) | http://localhost:3000/hesap |

Şifreli yedek ve geri yükleme tatbikatı için `BACKUP_ENCRYPTION_KEY` ve gerekirse `PG_BIN_DIR` tanımlayın:

```bash
make backup OUT=backups/oto.otobkp
make restore-drill OUT=backups/tatbikat.otobkp
make audit
```

Ayrıntılar [OPERATIONS_RUNBOOK.md](OPERATIONS_RUNBOOK.md) ve [GO_LIVE_CHECKLIST.md](GO_LIVE_CHECKLIST.md) içindedir.

## 18. Pilot panosu

`0010_faz11` migration'ı uygulandıktan sonra platform yöneticisi `/yonetim/pilot` sayfasından KPI'ları izler ve vaka incelemesi kaydeder. Kullanıcılar analitik iznini `/hesap` sayfasından yönetir. Ayrıntılar [pilot/PILOT_PLAN.md](pilot/PILOT_PLAN.md) ve [pilot/KPI_DEFINITIONS.md](pilot/KPI_DEFINITIONS.md) içindedir.

## 19. Sorun giderme

- **`POSTGRES_PASSWORD .env dosyasında tanımlanmalı`:** `.env` içinde bu alanı doldurun.
- **Port kullanımda:** `.env` içinde `WEB_PORT`, `API_PORT` veya `POSTGRES_PORT` değerini değiştirin. `API_PORT` değişirse `NEXT_PUBLIC_API_URL` değerini de güncelleyip `make up` çalıştırın.
- **Parola değişikliğinden sonra veritabanı hatası:** PostgreSQL parolayı ilk kurulumda saklar. Eski parolayı kullanın ya da yerel veriyi silmeyi kabul ediyorsanız `docker compose --env-file .env -f infra/docker-compose.yml down -v` çalıştırın.
- **Apple Silicon:** PostGIS imajı `linux/amd64` olarak çalışır; Docker Desktop'ta emülasyon açık olmalıdır.
