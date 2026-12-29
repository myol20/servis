# ADR-001 — MVP Kapsamı

## Bağlam

Platform, araç bazlı arıza ön değerlendirmesini doğrulanmış servis ağı ve gerçek usta desteğiyle birleştirmeyi hedefler. `README.md` ilk sürümde sınırlı araç varyantı ve pilot servislerle uçtan uca çalışan bir akış kurulmasını ister. `docs/PRODUCT_REQUIREMENTS.md` (PRD) MVP içi ve MVP dışı listeleri tanımlar.

4 haftalık geliştirme planı, tek geliştirici ve sentetik veriyle yürütülen sıkıştırılmış bir prototip takvimidir. Gerçek servis ortakları, gerçek kronik arıza verisi, usta onayı ve KVKK/hukuk incelemesi bu takvimin dışındaki bağımlılıklardır.

## Karar

MVP kapsamı PRD'deki listeyi esas alır. Aşağıdaki maddeler bu listeyi faz planıyla eşleştirir.

### MVP içi

| Madde | Faz | Gerekçe |
|---|---|---|
| Responsive web uygulaması, Türkçe ve erişilebilir arayüz | 1 | Tek kod tabanıyla masaüstü ve mobil kullanımı karşılar. |
| Kayıt/giriş, oturum güvenliği ve rol bazlı yetki | 2 | Araç, vaka ve randevu verisinin sahipliğini korur. |
| Araç profili CRUD ve varyant eşleştirme | 3 | Ön değerlendirme doğru marka, model, yıl, kasa, motor, yakıt ve şanzıman bilgisine dayanır. |
| Bilinmeyen varyant için doğrulama kuyruğu | 3 | Katalog dışı araçlarda tahmin üretilmesini önler. |
| Belirti/arıza vakası oluşturma | 4 | Akışın temel girdisidir. |
| Güvenlik triyajı | 4 | Kritik belirtilerde kullanıcı güvenliği önceliklidir. |
| Kaynaklı, uzman onaylı ve sürümlü bilgi tabanı | 5 | Önerilerin dayanağını ve izlenebilirliğini sağlar. |
| Kaynaklı kural tabanlı öneri motoru | 6 | Açıklanabilir ve test edilebilir ilk sürümdür. |
| Servis/şube dizini, başvuru, doğrulama ve filtreleme | 7 | Yalnızca doğrulanmış ve aktif şubelerin listelenmesini sağlar. |
| İzinli konum araması ve il/ilçe alternatifi | 7 | Konum verisini en aza indirir. |
| Servis detay sayfası ve randevu talebi | 7 | Ön değerlendirmeyi somut bir servis adımına bağlar. |
| Usta paneli, vaka devri, paylaşım onayı ve mesajlaşma | 8 | Çözülemeyen vakayı doğrulanmış ustaya aktarır. |
| Onarım sonucu ve kullanıcı teyidi | 8 | Vakayı kapatır ve kalite ölçümüne girdi sağlar. |
| Geri bildirim ve ML için veri hazırlığı | 9 | İlerideki model çalışmaları için izinli ve kaliteli veri biriktirir. |
| Yönetici paneli: servis/usta onayı ve bilgi tabanı yönetimi | 5, 7, 8 | Platform güveninin temelidir. |
| Denetim kayıtları ve temel raporlar | 2, 10, 11 | Kritik işlemleri izler ve pilot ölçümünü mümkün kılar. |
| Güvenlik ve KVKK teknik kontrolleri | 10 | Canlıya çıkış öncesi zorunlu hazırlıktır. |

### Kapsam sınırları

- VIN ve plaka isteğe bağlıdır; toplanırsa şifreli saklanır ve maskeli gösterilir.
- VIN çözümleme, `NullVinDecoder` varsayılanıyla adapter arkasında opsiyonel kalır.
- Öneri motoru kesin teşhis koymaz. Güven `low | medium | high` bandıyla gösterilir; kalibre edilmemiş yüzde üretilmez.
- `urgent` ve `emergency` seviyelerinde olası neden ve evde müdahale önerisi gösterilmez.
- Vaka ve iletişim bilgisi servise veya ustaya yalnızca kullanıcının açık onayıyla aktarılır.
- Randevu, talep olarak oluşturulur. Servis yöneticisi veya atanan usta talebi onaylar ya da reddeder.
- Geliştirme ve test sentetik veriyle yapılır. Sentetik kayıtlar gerçek bilgi gibi yayımlanmaz.

### Ertelenebilir maddeler

`README.md` içindeki geride kalma kuralına göre takvim kayarsa şunlar backlog'a alınabilir:

- Şifre sıfırlama (Faz 2)
- Fotoğraf ve ses ekleri (Faz 4)
- Usta cevap süresi panosu (Faz 8)
- Uzman etiketleme arayüzü (Faz 9)

Güvenlik triyajı, yetki/sahiplik kontrolleri ve bilgi tabanı yayın kapısı ertelenemez.

### MVP dışı

| Madde | Gerekçe |
|---|---|
| Canlı görüntülü görüşme | Ek altyapı, maliyet ve gizlilik yükü getirir; mesajlaşma ilk ihtiyacı karşılar. |
| Gerçek zamanlı OBD-II Bluetooth bağlantısı | Donanım ve cihaz uyumluluğu gerektirir. Kullanıcının girdiği arıza kodu MVP'de değerlendirilebilir. |
| Otomatik plaka tanıma | Kişisel veri riskini artırır ve temel akış için gerekli değildir. |
| Sigorta/ekspertiz entegrasyonu | Dış sözleşme ve entegrasyon bağımlılığı oluşturur. |
| Ödeme ve parça pazaryeri | Finansal, hukuki ve operasyonel kapsamı büyütür. |
| Native iOS/Android | Responsive web ilk sürüm için yeterlidir. |
| Her marka/model için eksiksiz kronik arıza kataloğu | Veri lisansı ve uzman kapasitesi sınırlıdır; kapsam kademeli büyütülür. |
| Canlı ML modeli | Yeterli, temsil edici ve izinli veri ile uzman onayı henüz yoktur. |
| Türkiye genelinde servis ağı | Önce tek pilot bölgede doğrulama yapılır. |

### Netleştirilen kapsam noktaları

| Konu | Karar |
|---|---|
| Ziyaretçi içeriği | Ürün tanıtımı, nasıl çalışır ve gizlilik bilgisi. |
| Vaka ekleri | Yalnızca fotoğraf ve ses. Video eki MVP dışındadır. |
| Randevu onayı | Servis yöneticisi veya atanan usta onaylar ya da reddeder. |
| Servis puanı | MVP'de gösterilmez; pilottan sonra değerlendirilir. |
| Sponsorlu listeleme | MVP'de kapalıdır. |
| Şikâyet ve raporlar | Basit şikâyet bildirimi ve yönetici incelemesi. Raporlarda vaka, randevu ve onay bekleyen kayıt sayıları. |
| Vaka ataması | Servis yöneticisi atar; usta kabul eder veya reddeder. |
| İletişim | Uygulama içi mesajlaşma. Telefon numarası yalnızca kullanıcının ayrı onayıyla paylaşılır. |
| Harici AI | MVP'de kullanılmaz; yalnızca kural tabanlı motor. |
| VIN çözümleme | MVP'de kullanılmaz; VIN isteğe bağlı saklanır. |
| Bilgi tabanı onayı | Ayrı bir teknik editör rolü tanımlanır. |

## Alternatifler

1. **Geniş kapsamlı ilk sürüm:** Çok sayıda araç ve bölgeyi kapsar. Veri kalitesi, lisans ve uzman onayı yükü nedeniyle reddedildi.
2. **Yalnızca ön değerlendirme aracı:** Servis ve usta tarafı olmadan daha hızlı geliştirilir. Ürünün temel değer önerisini doğrulamadığı için reddedildi.
3. **Yalnızca servis dizini:** Daha düşük güvenlik riski taşır. Araç bazlı ön değerlendirme farklılaşmasını kaybettirdiği için reddedildi.

## Sonuçlar

- Olumlu: Uçtan uca akış erken doğrulanır ve güvenlik-kritik parçalar korunur.
- Olumlu: Sentetik veriyle geliştirme, dış bağımlılıkları beklemeden ilerleyebilir.
- Olumsuz: Prototipin tamamlanması ticari kullanıma hazır olmak anlamına gelmez.
- Olumsuz: Gerçek veri, servis ortağı ve hukuk onayı gelene kadar pilot başlatılamaz.
- Takip: Kapsama yeni madde eklenmesi proje sahibinin onayına ve bu ADR'nin güncellenmesine bağlıdır.

## Durum

**Kabul** — Proje sahibi tarafından onaylandı.
