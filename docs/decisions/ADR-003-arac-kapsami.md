# ADR-003 — İlk Araç Kapsamı Seçim Kriterleri

## Bağlam

Ürün, araç varyantına bağlı ön değerlendirme yapar. PRD, her marka/model için eksiksiz kronik arıza kataloğunu MVP dışında bırakır. Depoda ilk desteklenecek marka, model veya varyant hakkında doğrulanmış bilgi yoktur.

## Karar

İlk marka, model ve varyantlar bu fazda seçilmez. Seçim aşağıdaki kriterlere göre proje sahibi ve araç mekaniği uzmanı tarafından yapılır.

### Kapsam birimi

Kapsamın en küçük birimi araç varyantıdır. Her varyant şu alanlarla tanımlanır:

- Marka ve model
- Model yılı
- Kasa/nesil
- Motor kodu veya motor hacmi
- Yakıt tipi
- Şanzıman
- Pazar (Türkiye)

Aynı modelin farklı motor, şanzıman veya kasa seçenekleri ayrı varyant olarak ele alınır.

### Zorunlu kriterler

1. **Türkiye pazarı:** Varyant Türkiye'de satılmış veya yaygın kullanılan bir varyant olmalıdır.
2. **Katalog doğruluğu:** Varyant bilgisi lisanslı veya izinli bir kaynaktan doğrulanabilmelidir.
3. **Arıza verisi erişimi:** [ADR-004](ADR-004-veri-kaynak-lisans.md) politikasına uygun, kaynaklı ve uzman onayına açık arıza bilgisi edinilebilmelidir.
4. **Uzman erişimi:** Varyantı bilen bir araç mekaniği uzmanı kayıtları inceleyebilmelidir.
5. **Servis uyumu:** Pilot bölgedeki ortak servisler bu varyanta hizmet verebilmelidir.

### Değerlendirme kriterleri

| Kriter | Bakılacak girdi |
|---|---|
| Yaygınlık | Pilot bölgedeki ve Türkiye genelindeki araç sayısı |
| Servis talebi | Ortak servislerin bu varyant için aldığı iş yoğunluğu |
| Varyant ayrıştırılabilirliği | Kullanıcının varyantını kolayca belirleyebilmesi |
| Veri güncelliği | Kaynakların yayın tarihi ve bakım durumu |
| Güvenlik karmaşıklığı | Varyanta özgü ek güvenlik ve uzmanlık ihtiyacı |
| Genişletilebilirlik | Aynı motor veya platform ailesine kademeli geçiş imkânı |

### Seçim süreci

1. Proje sahibi ve uzman aday varyant listesini çıkarır.
2. Zorunlu kriterleri karşılamayan adaylar elenir.
3. Kalan adaylar değerlendirme kriterleriyle sıralanır.
4. İlk varyant sayısı, veri ve uzman kapasitesine göre belirlenir.
5. Liste pilot bölge seçimiyle birlikte onaylanır.

### Alınan kararlar

- Elektrikli ve hibrit araçlar ilk kapsama alınmaz; sonraki aşamada değerlendirilir. Yüksek voltaj güvenlik triyajı kuralları yine de korunur.
- Testlerde katalog verisi sentetiktir. Geliştirme ve demo için gerçek marka ve modelleri içeren, lisanslı kaynaktan doğrulanmamış bir demo katalog kullanılabilir; canlı ortamda yüklenemez. Gerçek katalog kaynağı daha sonra belirlenecektir.
- VIN çözümleme MVP'de kullanılmaz.

### Kapsam dışı araçlar

Katalogda bulunmayan veya kullanıcının belirleyemediği varyantlar doğrulama kuyruğuna alınır. Bu araçlar için varyanta özel arıza tahmini üretilmez. Güvenlik triyajı kapsam dışı araçlarda da çalışır.

### Geliştirme üzerindeki etkisi

Faz 3'te yalnızca açıkça sentetik adlı katalog fixture'ı ve bir içe aktarma arayüzü kullanılır. Gerçek katalog, kaynak belirlendikten sonra içe aktarılır.

## Alternatifler

1. **Tüm marka ve modellerle başlamak:** Geniş kullanıcı kitlesi hedefler; veri kalitesi ve lisans açısından uygulanabilir değildir. Reddedildi.
2. **Yalnızca marka/model düzeyinde kapsam:** Daha basittir; motor ve şanzıman farklarını gizlediği için PRD ile çelişir. Reddedildi.
3. **Yabancı katalogdan doğrudan aktarım:** Hızlıdır; Türkiye varyantlarıyla uyumsuzluk riski taşır. Doğrulama olmadan kullanılmaz.

## Sonuçlar

- Olumlu: Ön değerlendirme dar ama güvenilir bir varyant kümesinde başlar.
- Olumlu: Katalog yapısı seçimden bağımsız geliştirilebilir.
- Olumsuz: Kapsam dışı araç sahipleri ilk aşamada sınırlı hizmet alır.
- Takip: [OD-05](../OPEN_DECISIONS.md), [OD-06](../OPEN_DECISIONS.md).

## Durum

**Karar bekliyor** — İlk marka, model ve varyant listesi proje sahibi ile araç mekaniği uzmanı tarafından belirlenecektir.
