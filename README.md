# Akıllı Oto Servis Platformu — Cursor Proje Başlangıç Paketi

Bu depo, Türkiye genelinde çok şubeli oto servis ağı + araç bazlı arıza ön değerlendirme + gerçek usta desteği sunan bir platformun kontrollü geliştirilmesi için hazırlanmıştır.

> Bu paket çalışan bir ticari ürün değildir. Mimari, gereksinimler, veri modeli, geliştirme sırası, güvenlik kuralları ve Cursor talimatlarını içerir. Gerçek marka/model kronik arıza verileri, servis sözleşmeleri, harita/SMS sağlayıcıları ve uzman onayı ayrıca sağlanmalıdır.

## Ürün hedefi

Kullanıcı araç bilgilerini (marka, model, yıl, motor, yakıt, şanzıman, kilometre; mümkünse VIN/OBD verisi) ve şikâyetini girer. Sistem:
1. Araç varyantını mümkün olduğunca doğru eşleştirir.
2. Güvenlik açısından kritik belirtileri önce tarar.
3. Kaynağı ve güven düzeyi belirtilmiş olası nedenleri sıralar.
4. Güvenli kullanıcı kontrollerini, profesyonel servis gerektiren işleri ayırır.
5. Kullanıcı onayıyla uygun servisleri mesafe, uzmanlık, çalışma saati ve müsaitliğe göre listeler.
6. Çözülemeyen durumda doğrulanmış gerçek ustaya aktarır.
7. Kullanıcı onayıyla teşhis, servis ve onarım geri bildirimini kayıt altına alır.

## Teknoloji önerisi

- Web: Next.js + TypeScript + Tailwind CSS
- API: Python + FastAPI + Pydantic
- Veri: PostgreSQL; konum sorguları için PostGIS
- ORM/migration: SQLAlchemy + Alembic
- Kimlik doğrulama: güvenli oturum/JWT, rol tabanlı yetki
- AI: ilk sürümde açıklanabilir kural motoru; veri yeterli oldukça ML
- Test: Pytest, API integration tests, Playwright
- Geliştirme: Cursor, Git, GitHub, Docker Compose

## İlk geliştirme kuralı

Önce MVP. Türkiye'nin bütün marka/modellerini ve bütün servislerini ilk sürümde tamamlamaya çalışma. Önce sınırlı araç varyantı ve pilot servislerle uçtan uca çalışan akış kur; veri kalitesi ve güvenlik doğrulandıktan sonra genişlet.

## Başlangıç

1. Cursor'da bu klasörü aç.
2. `cursor/PROJECT_RULES.md` dosyasını Cursor Project Rules olarak ekle veya her görevde referans ver.
3. `FAZLAR/INDEX.md` sırasını takip et; her faz dosyası kendi Cursor talimatını içerir (`cursor/CURSOR_PROMPTS.md` ile aynı).
4. Her fazın sonunda `docs/ACCEPTANCE_TESTS.md` kontrollerini çalıştır, commit at.
5. Cursor'a tek prompt ile tüm sistemi yazdırma; bir fazın çıkış kriteri geçmeden sonrakine geçme.

## 4 Haftalık Geliştirme Planı

12 faz + uçtan uca test, 4 haftaya (hafta başına 5 gün) yayılmıştır. **Sıkıştırılmış MVP/prototip takvimidir**: tek geliştirici + Cursor, sentetik veri, uçtan uca çalışan akış hedeflenir. Gerçek servis ortakları, gerçek kronik arıza verisi, usta onayı ve KVKK/hukuk incelemesi bu takvimin dışındaki bağımlılıklardır, gecikebilir.

| Hafta | Fazlar | Hafta sonu çıkışı |
|---|---|---|
| 1 | 0, 1, 2 | Kararlar onaylı; ortam ayakta; kayıt/giriş çalışıyor; yetkisiz erişim engelleniyor |
| 2 | 3, 4, 5 | Araç profili doğru varyanta bağlı; kritik triyaj çalışıyor; bilgi tabanı yapısı hazır |
| 3 | 6, 7, 8 | Teşhis motoru; yakın servis araması; usta paneli ve vaka devri |
| 4 | 9, 10, 10B, 11 | Veri hazırlığı; güvenlik/KVKK; uçtan uca test; pilot hazırlığı |

**Günlük dağılım ve ayrıntılı teslimatlar:** `FAZLAR/INDEX.md` ve her fazın kendi dosyası.

### Geride kalma kuralı
Takvim kayarsa şunları backlog'a ertele (README'de not düş): şifre sıfırlama/fotoğraf-ses ekleri (Faz 2,4), usta cevap süresi panosu (Faz 8), uzman etiketleme arayüzü (Faz 9). **Güvenlik triyajı, yetki/sahiplik kontrolleri ve bilgi tabanı yayın kapısı ertelenmez.**

## Önemli sınırlar

- AI kesin arıza teşhisi veya güvenli sürüş garantisi vermez.
- Fren, direksiyon, lastik, yakıt kaçağı, duman/yangın, hararet, yağ basıncı ve yüksek voltaj batarya uyarılarında güvenli duruş/çekici/profesyonel servis akışı önceliklidir.
- Kullanıcıya fren, hava yastığı, yüksek voltaj, yakıt hattı gibi tehlikeli sistemlerde evde müdahale tarifi verilmez.
- Kronik arıza iddiası kaynak, tarih, araç varyantı ve kanıt seviyesiyle saklanır. Doğrulanmamış forum içeriği gerçek gibi sunulmaz.
- Konum, plaka, VIN, telefon ve servis kayıtları kişisel veri/gizlilik açısından ele alınır. KVKK uyumu hukuk danışmanı ile doğrulanmalıdır.
