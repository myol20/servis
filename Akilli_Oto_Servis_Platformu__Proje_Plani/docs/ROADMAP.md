# Aşamalı Yol Haritası

Her faz tamamlanmadan sonraki faza geçme. Her faz için çalışan kod, test, kısa dokümantasyon ve Git commit'i üret.

## Faz 0 — Ürün keşfi ve kararlar
- Kullanıcı/persona ve uçtan uca akışları kesinleştir.
- Pilot şehir/ilçeler ve ilk servis ortaklarını belirle.
- İlk desteklenecek araç markaları, modelleri ve varyantlarını seç.
- Kronik arıza verisinin lisans/kaynak politikasını belirle.
- Harita, SMS, e-posta, telefon ve AI sağlayıcıları için maliyet/şart analizi yap.
**Çıkış kriteri:** MVP kapsamı, risk listesi ve veri kaynakları onaylı.

## Faz 1 — Repo, geliştirme ortamı ve tasarım sistemi
- Monorepo: `apps/web`, `apps/api`, `docs`, `infra`.
- Docker Compose: PostgreSQL + PostGIS, API, web.
- `.env.example`, lint, format, type-check, test komutları.
- Ortak renk, tipografi, buton, form, kart, modal bileşenleri.
**Çıkış kriteri:** Tek komutla yerel ortam ayağa kalkar; sağlık kontrol endpoint'i çalışır.

## Faz 2 — Veritabanı ve kimlik doğrulama
- Kullanıcı, rol, araç, marka/model/varyant, servis/şube, usta tabloları.
- Kayıt, giriş, şifre sıfırlama, oturum güvenliği.
- Rol ve kaynak sahipliği kontrolü.
- Audit log ve KVKK veri envanteri taslağı.
**Çıkış kriteri:** Yetkisiz kullanıcı başka kullanıcının aracını/vakasını göremez.

## Faz 3 — Araç kataloğu ve araç profili
- Marka → model → yıl → kasa → motor → yakıt → şanzıman seçimi.
- VIN opsiyonel alan; VIN çözümleme sağlayıcısı ayrı adaptör.
- Kilometre ve bakım geçmişi.
- Bilinmeyen varyant için manuel doğrulama kuyruğu.
**Çıkış kriteri:** Araç profili doğru varyanta bağlanır; belirsizlik kullanıcıya sorulur.

## Faz 4 — Arıza bildirimi ve güvenlik triyajı
- Belirti seçimi, serbest metin, fotoğraf ve ses ekleri.
- Kritik risk kuralları: fren, direksiyon, lastik, yakıt kokusu/kaçağı, duman/yangın, hararet, yağ basıncı, HV batarya.
- Güvenli duruş, aracı kullanmama ve profesyonel destek mesajları.
**Çıkış kriteri:** Kritik vakalar normal DIY önerilerinden önce engellenir.

## Faz 5 — Kronik arıza bilgi tabanı
- Arıza kaydı: marka/model/yıl/motor/şanzıman kapsamı.
- Belirti, olası neden, doğrulama yöntemi, önem, kaynak, yayın tarihi, güven düzeyi.
- Usta/teknik editör onayı ve sürüm geçmişi.
- Kaynaksız iddialar yayımlanamaz.
**Çıkış kriteri:** Örnek araç grubu için uzman onaylı, kaynaklı kayıtlar var.

## Faz 6 — İlk teşhis motoru
- Önce açıklanabilir kural tabanlı eşleştirme.
- Araç varyantı + kilometre + belirtiler + koşullar + arıza kodu varsa birlikte değerlendirilir.
- Olası nedenler sıralanır; olasılık yüzdesi ancak kalibre edilmiş veri varsa gösterilir.
- Belirsiz durumda ek soru sorar; yeterli veri yoksa tahmin üretmez.
**Çıkış kriteri:** Altın test senaryolarında güvenlik kuralları ve beklenen sıralama geçer.

## Faz 7 — Servis ağı ve harita
- Servis/şube başvurusu, evrak ve telefon doğrulaması.
- Uzmanlık, hizmet alanı, çalışma saati, kapasite, randevu takvimi.
- PostGIS ile yakın servis araması.
- Konum izni yoksa il/ilçe ile arama.
- Mesafe + uzmanlık + doğrulanmış olma + uygunluk filtreleri.
**Çıkış kriteri:** Kullanıcı onayıyla en yakın uygun servisler doğru sıralanır.

## Faz 8 — Usta paneli ve vaka devri
- Usta kimlik/uzmanlık doğrulama süreci.
- Atanan vakalar, kullanıcıyla yazışma, ek soru, teklif/randevu.
- Usta teşhisi ve onarım sonucu; kullanıcı onayıyla kayıt.
- Usta cevap süresi ve hizmet kalitesi ölçümü.
**Çıkış kriteri:** Çözülemeyen vaka gerçek ve doğrulanmış ustaya aktarılır.

## Faz 9 — Geri bildirim ve ML hazırlığı
- Kullanıcı ve usta sonuçları yapılandırılmış biçimde toplanır.
- Veri kalite kontrolü, uzman etiketleme, hatalı/çelişkili kayıt yönetimi.
- Eğitim/test ayrımı araç bazında veri sızıntısını önleyecek şekilde yapılır.
- Yeterli, temsil edici ve izinli veri oluşmadan ML modeli canlıya alınmaz.
**Çıkış kriteri:** Veri sözlüğü, etiket kılavuzu ve offline değerlendirme raporu hazır.

## Faz 10 — Güvenlik, KVKK ve operasyon
- Tehdit modellemesi, OWASP kontrolleri, penetrasyon testi.
- Veri saklama/silme, erişim talepleri, aydınlatma metni ve gerekli hukuki dayanaklar.
- Yedekleme/geri yükleme, izleme, alarm, incident planı.
- Servis sözleşmeleri, müşteri destek prosedürü.
**Çıkış kriteri:** Canlıya çıkış kontrol listesi imzalı.

## Faz 11 — Pilot ve Türkiye geneline ölçekleme
- Önce tek bölgede sınırlı kullanıcı ve servisle pilot.
- Yanlış yönlendirme, servis dönüş süresi, kullanıcı memnuniyeti ölçülür.
- Sonuçlara göre düzeltme; sonra il/ilçe bazında genişleme.
- Marka/model kapsaması ve servis ağı kademeli büyütülür.
**Çıkış kriteri:** Pilot KPI'ları hedefleri karşılar; ölçekleme planı onaylanır.

## Önerilen ekip ve gerçekçilik

Tek geliştiriciyle de prototip yapılabilir; fakat ticari ve güvenlik-kritik sürüm için backend, frontend, araç mekaniği/usta uzmanı, veri/ML, güvenlik ve hukuk katkısı gerekir. Takvim; ekip, veri lisansı, servis ortakları ve entegrasyonlara bağlıdır. Bu nedenle doğrulanmamış kesin bitiş tarihi verilmemelidir.
