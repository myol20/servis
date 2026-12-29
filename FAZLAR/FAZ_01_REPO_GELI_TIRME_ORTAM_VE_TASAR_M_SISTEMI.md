# Faz 1 ✅ Tamamlandı — Repo, Geliştirme Ortamı ve Tasarım Sistemi
**Takvim:** Hafta 1 · Gün 2–3 · **Bağımlılık:** Faz 0

## Klasör yapısı
`apps/web` (Next.js+TS+Tailwind), `apps/api` (FastAPI: core/api/services/repositories/models/schemas + alembic), `infra` (docker-compose, Dockerfile), `docs`, `.github/workflows`.

## Teslimatlar
- Docker Compose: PostgreSQL+PostGIS, api, web (healthcheck'li).
- `GET /api/v1/health` → `{status, version, db}`.
- Merkezi hata formatı `{code, message, request_id}`; yapılandırılmış log + VIN/plaka/telefon/koordinat redaksiyonu.
- `Makefile`: up/down/lint/format/typecheck/test; CI (lint+typecheck+test); pre-commit (format + secret taraması).
- Tasarım token'ları (renk/tipografi/spacing) + bileşenler: Button, Input, Select, Textarea, Card, Modal, Alert, Spinner, EmptyState — her biri loading/error/empty/success durumlu, erişilebilir, Türkçe.
- `docs/SETUP.md`.

## Teknik notlar
İş mantığı router'a yığılmaz (router→service→repository). Sağlayıcı anahtarı repoya konmaz. Bağımlılıklar kilitli (lock dosyaları).

## Test planı
Health endpoint, hata formatı, log redaksiyonu (Pytest) · bileşen render/klavye/hata (Vitest) · ana sayfa smoke (Playwright).

## Kabul kriterleri
- [x] Temiz kurulum `SETUP.md`'ye göre çalışıyor; `.env.example` var, gerçek sır yok.
- [x] `make lint/typecheck/test` ve CI yeşil; health endpoint doğru cevap veriyor.

**Çıkış kriteri:** Tek komutla yerel ortam ayağa kalkar; sağlık kontrol endpoint'i çalışır.

## Cursor talimatı
Sadece Faz 1'i uygula: yukarıdaki iskelet, health endpoint, Compose, lint/format/test altyapısı, ortak bileşenler. Önce plan ve dosya listesi yaz, sonra uygula; kurulum komutlarını çalıştır, testleri doğrula. Gerçek anahtar/veri uydurma. Faz 2'ye geçme.
