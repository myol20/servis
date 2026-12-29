# ADR-005 — Harita, SMS, E-posta ve AI Sağlayıcı Karşılaştırması

## Bağlam

Platformun harita/geocoding, SMS, e-posta ve ileride AI hizmetlerine ihtiyacı olabilir. `docs/REFERENCES.md` harita için aday seçenekleri listeler ve fiyat, kota, ticari kullanım, geocoding ve saklama koşulları karşılaştırılmadan seçim yapılmamasını ister. Depoda bütçe, beklenen kullanım hacmi veya sağlayıcı teklifi yoktur.

Bu belgedeki karşılaştırma nitel bir ön incelemedir. Fiyat, kota ve sözleşme koşulları doğrulanmamıştır; seçim öncesinde sağlayıcıların güncel resmi belgeleri ve teklifleri üzerinden kontrol edilmelidir.

## Karar

Bu fazda sağlayıcı seçilmez. Harita, SMS, e-posta ve AI entegrasyonları **Faz 1 ve sonrasında adapter arkasında geliştirilecektir.**

### Adapter yaklaşımı

- İş mantığı yalnızca platformun kendi tanımladığı arayüzlere bağımlı olur.
- Geliştirme ve test ortamında sahte (fake/fixture) adapter kullanılır; gerçek mesaj gönderilmez ve dış servise veri aktarılmaz.
- Gerçek sağlayıcı, karar verildikten sonra yapılandırma ile devreye alınır.
- Sağlayıcı anahtarları yalnızca ortam değişkeni veya secret manager içinde tutulur.
- Her adapter zaman aşımı, hata yönetimi ve log redaksiyonu uygular.
- Dış sağlayıcıya yalnızca amaç için gerekli en az veri gönderilir.

| Hizmet | Adapter sorumluluğu | Geliştirme varsayılanı | İhtiyaç duyulan faz |
|---|---|---|---|
| E-posta | Şifre sıfırlama ve bildirim gönderimi | Gönderimi yerelde tutan sahte adapter | Faz 2 |
| VIN çözümleme | Opsiyonel varyant eşleştirme | `NullVinDecoder` | Faz 3 |
| Dosya depolama | Ek ve belgelerin özel saklanması | Yerel geliştirme depolaması | Faz 4 |
| Harita/geocoding | Adres → koordinat, harita gösterimi | Fixture koordinat | Faz 7 |
| SMS | Telefon doğrulama | Sahte adapter | Faz 7 |
| AI | İleride yardımcı dil işleme veya ML | Harici AI yok; kural tabanlı motor | Faz 6 sonrası, ihtiyaç doğarsa |

### Ortak seçim kriterleri

1. KVKK uyumu: veri işleme sözleşmesi, veri konumu ve yurt dışına aktarım durumu
2. Ticari kullanım ve lisans koşulları
3. Türkiye kapsamı ve Türkçe desteği
4. Toplam maliyet: birim fiyat, sabit ücret, kota ve aşım ücreti
5. Güvenilirlik, destek ve hizmet seviyesi
6. Entegrasyon kolaylığı ve sağlayıcı değiştirme maliyeti
7. Veri saklama, silme ve alt işleyen politikası

### Harita ve geocoding

Yakın servis araması PostGIS üzerinde yapılır. Dış sağlayıcı ihtiyacı esas olarak geocoding ve harita gösterimiyle sınırlıdır.

| Aday | Güçlü yön | Dikkat edilecek nokta | Doğrulanacaklar |
|---|---|---|---|
| Google Maps Platform | Yaygın kullanım ve geniş API seti | Sonuç saklama ve başka haritalarla birlikte kullanım kısıtları olabilir | Fiyat, kota, saklama koşulları, veri aktarımı |
| HERE | Konum ve geocoding odaklı kurumsal hizmet | Sözleşme ve plan yapısı incelenmeli | Fiyat, Türkiye adres kalitesi, saklama koşulları |
| Mapbox | Özelleştirilebilir harita görünümü | Geocoding sonuçlarının kalıcı saklanması ayrı koşullara bağlı olabilir | Fiyat, kota, Türkiye adres kalitesi |
| OpenStreetMap tabanlı sağlayıcı | Açık veri ve kendi barındırma seçeneği | Atıf ve lisans yükümlülükleri; kamuya açık ortak servisler ticari yük için uygun olmayabilir | Barındırma sağlayıcısı, lisans, adres kalitesi |
| Haritasız başlangıç (yalnızca liste) | En düşük maliyet ve en az veri paylaşımı | Kullanıcı deneyimi sınırlı kalır; şube koordinatı yine gerekir | Şube koordinatının nasıl alınacağı |

Servis listesi harita sağlayıcılarından izinsiz kazınmaz. İşletme kayıtları doğrulanmış iş ortaklarından veya lisanslı kaynaklardan alınır.

### SMS

| Seçenek | Güçlü yön | Dikkat edilecek nokta | Doğrulanacaklar |
|---|---|---|---|
| Türkiye merkezli SMS sağlayıcısı | Yerel operatör ve gönderici başlığı süreçlerine yakınlık | Başlık onayı ve kurumsal evrak gerekebilir | Fiyat, teslim oranı, API, veri işleme sözleşmesi |
| Uluslararası SMS/doğrulama sağlayıcısı | Hazır doğrulama akışları ve geniş dokümantasyon | Yurt dışına veri aktarımı ve döviz bazlı maliyet | Türkiye teslimi, fiyat, aktarım koşulları |
| SMS yerine manuel telefon doğrulaması | Entegrasyon maliyeti yok | Ölçeklenmez ve insan hatasına açıktır | Operasyon kapasitesi |

SMS doğrulaması için hız sınırı, deneme sınırı ve maliyet tavanı zorunlu olmalıdır.

### E-posta

| Seçenek | Güçlü yön | Dikkat edilecek nokta | Doğrulanacaklar |
|---|---|---|---|
| Yönetilen işlemsel e-posta servisi | Teslim edilebilirlik ve izleme araçları | Veri konumu ve aktarım koşulları | Fiyat, kota, veri bölgesi, sözleşme |
| Bulut sağlayıcısının e-posta hizmeti | Mevcut bulut altyapısıyla bütünleşir | Barındırma kararına bağımlıdır | Bölge, fiyat, gönderim limitleri |
| Kendi barındırılan e-posta sunucusu | Veri üzerinde kontrol | Teslim edilebilirlik ve bakım yükü yüksektir | Operasyon kapasitesi |

Hangi seçenek olursa olsun alan adı doğrulaması (SPF, DKIM, DMARC) gerekir.

### AI

MVP'de ön değerlendirme, açıklanabilir kural tabanlı motorla yapılır. Harici bir AI sağlayıcısı MVP için gerekli değildir.

| Seçenek | Güçlü yön | Dikkat edilecek nokta | MVP'deki yeri |
|---|---|---|---|
| Kural tabanlı motor (harici sağlayıcı yok) | Açıklanabilir, deterministik, veri dışarı çıkmaz | Kural ve içerik bakımı uzman emeği ister | Temel yaklaşım |
| Harici büyük dil modeli API'si | Serbest metin anlama ve özetleme | Uydurma içerik, veri aktarımı, maliyet | Kullanılmaz; ileride yalnızca sınırlı yardımcı rolde değerlendirilebilir |
| Kendi barındırılan açık model | Veri kontrolü | Donanım ve operasyon yükü | Kullanılmaz |
| Kendi eğitilen sınıflandırma/sıralama modeli | Platform verisine uyarlanabilir | Yeterli, izinli ve etiketli veri gerekir | Faz 9'da yalnızca veri hazırlığı |

İleride harici bir AI kullanılırsa güvenlik triyajını geçersiz kılamaz, kaynaksız arıza bilgisi üretemez ve kullanıcı verisinin sağlayıcı tarafından eğitimde kullanılmadığı sözleşmeyle güvence altına alınmalıdır.

### Diğer bağımlı hizmetler

Telefonla iletişim, VIN çözümleme, bulut barındırma ve dosya depolama da aynı adapter ve seçim ilkelerine tabidir.

## Alternatifler

1. **Sağlayıcıları şimdi seçmek:** Entegrasyon erken başlar; bütçe ve hacim bilgisi olmadan yanlış seçim ve bağımlılık riski taşır. Reddedildi.
2. **Sağlayıcı SDK'larını doğrudan iş mantığında kullanmak:** İlk kurulum hızlıdır; değişiklik ve test maliyetini artırır. Reddedildi.
3. **Tüm hizmetleri tek bir bulut sağlayıcısından almak:** Sözleşme sayısını azaltır; tek sağlayıcıya bağımlılık yaratır. Barındırma kararıyla birlikte değerlendirilebilir.

## Sonuçlar

- Olumlu: Geliştirme, sağlayıcı kararını beklemeden ilerler.
- Olumlu: Testler dış servise ve gerçek kişisel veriye ihtiyaç duymaz.
- Olumsuz: Adapter katmanı ek geliştirme işi getirir.
- Olumsuz: Gerçek sağlayıcı entegrasyonu ve maliyet doğrulaması pilot öncesinde ayrıca yapılmalıdır.
- Takip: [OD-20](../OPEN_DECISIONS.md) – [OD-23](../OPEN_DECISIONS.md) ve [OD-26](../OPEN_DECISIONS.md).

## Durum

**Karar bekliyor** — Adapter yaklaşımı kabul edildi. MVP'de harici AI ve VIN çözümleme kullanılmaz. Harita, SMS, e-posta ve barındırma sağlayıcıları pilot öncesinde seçilecektir.
