# Cursor için Faz Faz Promptlar

Her promptu ayrı görev olarak kullan. Bir faz bitmeden diğerine geçme.

## Prompt 1 — Proje iskeleti
Bu depodaki README ve docs dosyalarını oku. Sadece Faz 1'i uygula: Next.js + TypeScript web, FastAPI API, PostgreSQL/PostGIS Docker Compose, health endpoint, env örneği, lint/format/test altyapısı. Önce planını ve dosya listesini yaz. Sonra uygula. Kurulum komutlarını çalıştır, testleri doğrula. Gerçek API anahtarı veya veri uydurma. Faz 2'ye geçme.

## Prompt 2 — Veritabanı ve auth
ROADMAP Faz 2 ve DATA_MODEL dokümanını oku. Kullanıcı/rol/araç/servis temel tablolarını SQLAlchemy modelleri ve Alembic migration ile kur. Güvenli kayıt/giriş, parola hash, rol ve kaynak sahipliği kontrollerini ekle. Başka kullanıcıya ait kayda erişim için negatif test yaz. Sadece bu fazı uygula.

## Prompt 3 — Araç kataloğu
ROADMAP Faz 3'ü uygula. Marka-model-yıl-varyant hiyerarşisini oluştur. Motor kodu, yakıt, şanzıman ve kasa ayrımını koru. Katalog verisi yoksa sahte kapsamlı katalog üretme; küçük sentetik test fixture'ı kullan ve veri içe aktarma arayüzünü hazırla. VIN çözümleme entegrasyonunu adapter arkasında opsiyonel bırak.

## Prompt 4 — Arıza bildirimi ve triyaj
ROADMAP Faz 4 ve AI_AND_DATA_POLICY dosyalarını uygula. Belirti formu, vaka API'si ve güvenlik triyajı geliştir. Kritik güvenlik belirtileri teşhis önerilerinden önce çalışmalı. Fren/direksiyon/yakıt/yangın/hararet/yağ basıncı/yüksek voltaj senaryolarına test ekle. Tehlikeli DIY talimatı üretme.

## Prompt 5 — Bilgi tabanı ve kural motoru
ROADMAP Faz 5-6'yı oku. Kaynak, tarih, varyant kapsamı, uzman onayı ve sürüm bilgisi olan kronik arıza bilgi tabanı geliştir. Kural motoru açıklanabilir olsun. Yüzde olasılık uydurma. Veri yoksa bunu kullanıcıya söyle. Yalnızca sentetik fixture ile test et; gerçek araç arızası içeriği uydurma.

## Prompt 6 — Servis ağı
ROADMAP Faz 7'yi uygula. Servis şirketi/şube/uzmanlık/çalışma saati ve konum modelini kur. PostGIS yakın servis aramasını ekle. Konum izni yoksa il/ilçe alternatifi sun. Yalnızca açıkça sentetik servis fixture'ı kullan; gerçek işletme adı/telefonu oluşturma.

## Prompt 7 — Usta paneli
ROADMAP Faz 8'i uygula. Usta doğrulama durumu, vaka atama, mesajlaşma, randevu ve onarım sonucu akışını kur. Usta sadece yetkili olduğu vakaları görebilsin. Kullanıcı onayı olmadan kişisel veri paylaşılmasın.

## Prompt 8 — ML veri hazırlığı
ROADMAP Faz 9'u uygula. Geri bildirim/onarım sonucu veri şemasını ve veri kalite kontrollerini oluştur. Eğitim verisi dışa aktarımında kişisel verileri çıkar/anonimleştir. Train/test ayrımında aynı araç/vaka kaynaklı sızıntıyı önle. Yeterli veri yoksa model eğitimi yapma; veri hazırlık raporu üret.

## Prompt 9 — Güvenlik ve canlıya hazırlık
SECURITY_KVKK ve ACCEPTANCE_TESTS dosyalarını uygula. OWASP riskleri, rate limit, upload doğrulama, audit log, backup/restore prosedürü, gözlemlenebilirlik ve canlıya çıkış kontrol listesi ekle. Hukuki onay gerektiren maddeleri tamamlandı gibi işaretleme.

## Prompt 10 — Uçtan uca test
Kullanıcı kayıt olur → araç ekler → arıza bildirir → güvenlik triyajı → olası nedenler → servis arar → randevu ister → usta yanıtlar → onarım sonucu girilir akışını Playwright ve API integration testleriyle test et. Eksikleri düzelt; test sonuçlarını raporla.
