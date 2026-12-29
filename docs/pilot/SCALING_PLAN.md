# Ölçekleme Planı

Bu plan taslaktır. Onay, pilot sonuçları değerlendirildikten sonra verilir. Eşikler ve tarihler `Karar bekliyor` durumundadır (OD-37).

## Genişleme kapıları

Her genişleme adımından önce tüm kapılar değerlendirilir.

| Kapı | Değerlendirilecek konu | Eşik |
|---|---|---|
| Güvenlik | Triyaj kaçırma, yetki ihlali ve veri sızıntısı | Triyaj kaçırma 0; açık güvenlik olayı bulunmaması |
| KPI eşiği | [KPI_DEFINITIONS.md](KPI_DEFINITIONS.md) göstergeleri | Karar bekliyor |
| Örneklem yeterliliği | Her KPI için asgari örneklem ve gözlem süresi | Karar bekliyor |
| Servis ağı yeterliliği | Yeni bölgede doğrulanmış servis, uzmanlık ve kapasite | Karar bekliyor |
| Usta kapasitesi | Yanıt verebilecek doğrulanmış usta sayısı | Karar bekliyor |
| Destek kapasitesi | Başvuru ve şikâyetleri karşılama imkânı | Karar bekliyor |
| Bilgi tabanı kapsamı | Yeni varyantlar için kaynaklı ve onaylı kayıtlar | Karar bekliyor |
| Teknik kapasite | Altyapı, izleme, yedekleme ve paylaşılan rate limit | Karar bekliyor |
| Hukuk ve sözleşmeler | Yeni ortaklar ve veri işleme kapsamı | Karar bekliyor |
| Maliyet | Sağlayıcı ve operasyon bütçesi | Karar bekliyor |

Kapı kararı proje sahibi tarafından yazılı olarak verilir. Karşılanmayan kapı için düzeltme yapılır ve değerlendirme tekrarlanır.

## Kademeli büyüme planı

| Aşama | Kapsam | Tarih |
|---|---|---|
| 1. Pilot | Tek bölgede sınırlı kullanıcı, servis ve varyant | Karar bekliyor |
| 2. Düzeltme ve yeniden ölçüm | Pilot bulgularının giderilmesi | Karar bekliyor |
| 3. Komşu ilçeler | Aynı il içinde ilçe bazında genişleme | Karar bekliyor |
| 4. Varyant genişletme | Aynı motor veya platform ailesinden yeni varyantlar | Karar bekliyor |
| 5. Yeni iller | Doğrulanmış servis ağı kurulan illere geçiş | Karar bekliyor |
| 6. Türkiye geneli | Bölgesel kapsamanın tamamlanması | Karar bekliyor |

- Bölge ve varyant genişlemesi aynı anda yapılacaksa etkileri ayrı izlenir.
- Yeni bölgede önce servis ve usta ağı doğrulanır, ardından kullanıcı erişimi açılır.
- Her yeni varyant [ADR-003](../decisions/ADR-003-arac-kapsami.md) kriterlerinden geçer.
- Elektrikli ve hibrit araçlar ayrıca değerlendirilir (OD-07).
- [PILOT_PLAN.md](PILOT_PLAN.md) durdurma kriterleri her aşamada geçerlidir.

## Haftalık rapor şablonu

```text
Pilot Haftalık Raporu
Rapor dönemi: [başlangıç] – [bitiş]
Hazırlayan: [rol / kişi]
Pilot durumu: [devam ediyor / durduruldu / tamamlandı]

1. Özet
   [Bu haftanın ana bulguları]

2. Katılım
   Etkin kullanıcı sayısı (operasyon): [ ]
   Etkin servis ve usta sayısı: [ ]
   Analitik izni veren katılımcı: [ ]
   Analitik olay sayısı: [ ]

3. KPI'lar
   KPI | Bu hafta | Örneklem | Önceki hafta | Hedef
   Yanlış yönlendirme oranı | [ ] | [ ] | [ ] | Karar bekliyor
   Güvenlik triyajı kaçırma | [ ] | [ ] | [ ] | 0
   Servis dönüş süresi | [ ] | [ ] | [ ] | Karar bekliyor
   Randevu dönüşümü | [ ] | [ ] | [ ] | Karar bekliyor
   Çözüm oranı | [ ] | [ ] | [ ] | Karar bekliyor
   Kullanıcı memnuniyeti | [ ] | [ ] | [ ] | Karar bekliyor
   Top-3 isabet | [ ] | [ ] | [ ] | Karar bekliyor

4. Güvenlik ve olaylar
   Triyaj kaçırma bildirimleri (izin durumundan bağımsız): [ ]
   Yetki ihlali bildirimleri: [ ]
   Veri sızıntısı bildirimleri: [ ]
   Açık olaylar ve durumu: [ ]

5. Destek ve geri bildirim
   Başvuru ve şikâyet sayısı: [ ]
   Öne çıkan konular: [ ]

6. Düzeltmeler
   Tamamlananlar: [ ]
   Planlananlar (sorumlu rol ile): [ ]

7. Kararlar
   Bekleyen kararlar: [ ]
   Alınan kararlar: [ ]
```

Rapora kişisel veri, VIN, plaka, koordinat veya takma kimlik yazılmaz; yalnızca toplu değerler kullanılır.
