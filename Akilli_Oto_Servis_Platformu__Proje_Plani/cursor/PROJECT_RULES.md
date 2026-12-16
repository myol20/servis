# Cursor Project Rules — Akıllı Oto Servis Platformu

Bu kurallara tüm kod üretiminde uy.

## Çalışma biçimi
1. Önce mevcut dosyaları oku; var olan çalışan kodu sebepsiz silme.
2. İstenen faz dışına çıkma. Tüm projeyi tek seferde üretme.
3. Kod yazmadan önce kısa plan ve etkilenecek dosyaları belirt.
4. Küçük, test edilebilir değişiklikler yap.
5. Her değişiklikte test ekle/güncelle; testleri çalıştır ve gerçek sonucu bildir.
6. Varsayım gerekiyorsa açıkça belirt; marka/model arıza verisi, API anahtarı, servis telefonu veya gerçek işletme uydurma.
7. İş bitince değişen dosyaları, komutları, test sonuçlarını ve kalan işleri özetle.

## Mimari
- Web: Next.js + TypeScript + Tailwind.
- API: FastAPI + Pydantic.
- DB: PostgreSQL + PostGIS; SQLAlchemy + Alembic.
- API sürümü `/api/v1`.
- İş mantığı route/controller içine yığılmaz; service/repository katmanları kullan.
- Tipli veri modelleri, merkezi hata yönetimi, yapılandırılmış log.
- Secret yalnızca environment/secret manager üzerinden.

## Güvenlik ve gizlilik
- Her endpoint'te kimlik doğrulama ve kaynak sahipliği/rol kontrolü uygula.
- Kullanıcı A, kullanıcı B'nin araç/vaka/randevu kaydına erişememeli.
- VIN, plaka, telefon ve koordinatları gereksiz yere loglama.
- Konum için izin ve il/ilçe alternatifi sun.
- Dosya yüklemesini doğrula ve özel depoda tut.
- Demo verileri sentetik olsun; gerçek kişisel veri kullanma.
- SQL parametreleştirme, input validation, rate limiting ve audit log uygula.

## Araç arıza güvenliği
- AI kesin teşhis koyduğunu iddia etmesin.
- Kaynak, tarih, araç varyantı ve uzman onayı olmayan kronik arızayı gerçek bilgi gibi sunma.
- Fren, direksiyon, lastik, yakıt kaçağı, duman/yangın, hararet, yağ basıncı ve yüksek voltaj risklerinde güvenlik triyajı öncelikli olsun.
- Kritik durumda evde tamir talimatı verme; güvenli duruş ve profesyonel destek öner.
- Güven yüzdesi uydurma; kalibre edilmemişse low/medium/high bandı kullan.
- Yetersiz veri varsa ek soru sor veya sonuç verme.

## Kod kalitesi
- Fonksiyonlar tek sorumluluk taşısın.
- API ve UI için loading, empty, error, success durumları oluştur.
- Erişilebilir label, klavye kullanımı ve mobil tasarım uygula.
- Migration olmadan DB şemasını değiştirme.
- Her iş için unit/integration test ekle.
- `.env`, veritabanı dump'ı, kullanıcı yüklemesi ve sırları Git'e ekleme.

## Cursor'un tamamlamadan önce yapacağı kontrol
- Test, lint ve type-check komutlarını çalıştır.
- Başarısız test varsa gizleme veya testleri silerek geçirme.
- Kurulum ve kullanım dokümanını güncelle.
- Tamamlanmayan noktaları açıkça listele.
