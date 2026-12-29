# ADR-002 — Pilot Bölge Seçim Kriterleri

## Bağlam

`docs/ROADMAP.md` Faz 11, önce tek bölgede sınırlı kullanıcı ve servisle pilot yapılmasını, ardından il/ilçe bazında genişlenmesini öngörür. Depoda pilot il/ilçe, servis ortağı veya kullanıcı sayısı hakkında doğrulanmış bilgi yoktur.

## Karar

Pilot bölge bu fazda seçilmez. Seçim, aşağıdaki kriterlere göre proje sahibi tarafından yapılır.

### Zorunlu kriterler

Bir aday bölge bu kriterlerin tamamını karşılamalıdır.

1. **Servis ortağı erişimi:** Bölgede doğrulanmaya ve pilot işbirliğine açık servis ortakları bulunmalıdır.
2. **Uzmanlık uyumu:** Ortak servisler, [ADR-003](ADR-003-arac-kapsami.md) kapsamında seçilecek araç varyantlarına hizmet verebilmelidir.
3. **Usta katılımı:** Vakaları yanıtlayacak ve onarım sonucu girecek doğrulanabilir ustalar bulunmalıdır.
4. **Saha erişimi:** Proje ekibi ortaklarla görüşebilmeli, yerinde doğrulama ve destek sağlayabilmelidir.
5. **Hukuki uygunluk:** Ortaklık ve veri paylaşımı için gerekli sözleşmeler kurulabilmelidir.

### Değerlendirme kriterleri

| Kriter | Bakılacak girdi | Beklenen kaynak |
|---|---|---|
| Araç yoğunluğu | Bölgedeki kayıtlı araç sayısı ve seçilen varyantların yaygınlığı | Resmi istatistik veya lisanslı veri |
| Servis çeşitliliği | Ortak servislerin uzmanlık dağılımı | Servis ortağı görüşmeleri |
| Coğrafi kapsama | İlçe sınırları içinde makul erişim mesafesi | Harita verisi ve saha bilgisi |
| Kullanıcı erişimi | Pilot kullanıcıya ulaşma kanalları | Proje sahibi |
| Operasyon kapasitesi | Destek, şikâyet ve doğrulama işlerini yürütme imkânı | Proje sahibi |
| Maliyet | Saha, ortak edinme ve destek maliyeti | Proje sahibi |
| Genişleme potansiyeli | Komşu ilçelere kademeli büyüme imkânı | Proje sahibi |

### Seçim süreci

1. Proje sahibi aday il/ilçe listesini oluşturur.
2. Her aday zorunlu kriterlerden geçirilir.
3. Kalan adaylar değerlendirme kriterleriyle karşılaştırılır. Kriter ağırlıklarını proje sahibi belirler.
4. Bölge ve araç kapsamı birlikte kesinleştirilir.
5. Pilot kullanıcı sayısı, servis sayısı ve KPI hedefleri ayrıca belirlenir.

### Geliştirme üzerindeki etkisi

Geliştirme aşamasında bölgeye özgü sabit değer kullanılmaz. İl/ilçe verisi yapılandırılabilir tutulur ve testlerde sentetik servis kayıtları kullanılır.

## Alternatifler

1. **Birden fazla ilde eşzamanlı pilot:** Daha fazla veri sağlar; operasyon ve destek yükünü artırır. İlk aşama için uygun görülmedi.
2. **Bölge sınırı olmadan çevrim içi açılış:** Geniş erişim sağlar; servis ağı ve destek kalitesini kontrol etmeyi zorlaştırır. Reddedildi.
3. **Yalnızca ekip içi kapalı test:** Düşük risklidir; gerçek kullanıcı ve servis davranışını ölçmez. Pilot öncesi ara adım olarak kullanılabilir.

## Sonuçlar

- Olumlu: Seçim ölçülebilir ve tekrar edilebilir bir sürece bağlanır.
- Olumlu: Bölge ile araç kapsamının uyumsuz seçilmesi riski azalır.
- Olumsuz: Somut bölge belirlenene kadar saha hazırlığı ve ortaklık görüşmeleri başlayamaz.
- Takip: [OD-02](../OPEN_DECISIONS.md), [OD-03](../OPEN_DECISIONS.md), [OD-04](../OPEN_DECISIONS.md).

## Durum

**Karar bekliyor** — Somut pilot il/ilçe ve ilk servis ortakları proje sahibi tarafından belirlenecektir.
