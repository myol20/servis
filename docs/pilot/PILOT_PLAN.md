# Pilot Planı

Bu belge Faz 11 pilot hazırlığıdır. Pilot henüz başlamamıştır. Karara bağlanmamış alanlar `Karar bekliyor` olarak işaretlidir.

## Amaç

Tek bölgede, sınırlı kullanıcı ve servisle uçtan uca akışın güvenli ve yararlı çalıştığını ölçmek. Ölçümler [KPI_DEFINITIONS.md](KPI_DEFINITIONS.md) ile tanımlanır; genişleme [SCALING_PLAN.md](SCALING_PLAN.md) kapılarına bağlıdır.

## Kapsam

| Alan | Değer | İlgili karar |
|---|---|---|
| Pilot il ve ilçeler | Karar bekliyor | OD-02, [ADR-002](../decisions/ADR-002-pilot-bolge.md) |
| Servis ortakları ve ustalar | Karar bekliyor | OD-03 |
| Servis sayısı | Karar bekliyor | OD-04 |
| Kullanıcı sayısı | Karar bekliyor | OD-04 |
| Kullanıcı seçimi ve davet yöntemi | Karar bekliyor | OD-04 |
| Marka, model ve varyantlar | Karar bekliyor | OD-05, [ADR-003](../decisions/ADR-003-arac-kapsami.md) |
| Başlangıç tarihi | Karar bekliyor | OD-04 |
| Bitiş tarihi ve süre | Karar bekliyor | OD-04 |
| KPI hedefleri | Karar bekliyor (triyaj kaçırma: 0) | OD-04 |

Elektrikli ve hibrit araçlar ilk kapsamın dışındadır (OD-07). Güvenlik triyajı kapsam dışı araçlarda da çalışır.

## Roller

Kişi atamaları OD-28'e bağlıdır ve `Karar bekliyor` durumundadır.

| Rol | Sorumluluk |
|---|---|
| Proje sahibi | Kapsam, KPI hedefleri, başlatma, durdurma ve yeniden başlatma kararları |
| Teknik sorumlu | Ortam, izleme, yedekleme, olay müdahalesi ve düzeltmeler |
| Güvenlik uzmanı | Yetki ve veri güvenliği olaylarının incelenmesi |
| Hukuk danışmanı | KVKK metinleri, sözleşmeler ve ihlal değerlendirmesi |
| Araç mekaniği uzmanı / teknik editör | Triyaj ve yönlendirme incelemeleri, bilgi tabanı düzeltmeleri |
| Platform yöneticisi | Servis ve usta doğrulama, pilot panosu takibi, inceleme kaydı |
| Destek sorumlusu | Kullanıcı ve servis başvuruları, şikâyetlerin iletilmesi |
| Servis yöneticisi ve usta | Randevu yanıtı, vaka kabulü ve onarım sonucu |
| Pilot kullanıcı | Araç ve vaka girişi, isteğe bağlı analitik izni ve memnuniyet puanı |

## Giriş koşulları

Pilot, aşağıdaki koşulların tamamı sağlandığında proje sahibinin onayıyla başlar.

1. [GO_LIVE_CHECKLIST.md](../GO_LIVE_CHECKLIST.md) içindeki açık ve hukuk bekleyen maddeler kapanmış ve liste imzalanmış olmalıdır.
2. Kapsam tablosundaki `Karar bekliyor` alanları ve KPI hedefleri onaylanmış olmalıdır.
3. Rollere kişiler atanmış ve olay müdahale iletişim zinciri kurulmuş olmalıdır.
4. Güvenlik triyajı kuralları ve mesajları uzman tarafından onaylanmış olmalıdır (OD-29).
5. Seçilen varyantlar için gerçek katalog ve kaynaklı, uzman onaylı bilgi tabanı kayıtları hazır olmalıdır (OD-06, OD-08, OD-09).
6. Servis ortakları ve ustalar doğrulanmış, sözleşmeleri imzalanmış olmalıdır (OD-31).
7. Analitik izni için açık rıza metni ve saklama süresi hukuk tarafından onaylanmış olmalıdır (OD-30, OD-35).
8. Triyaj ve yönlendirme incelemelerinin nasıl yürütüleceği belirlenmiş olmalıdır (OD-36).
9. Üretim ortamında uçtan uca duman testi ve yedekten geri yükleme doğrulanmış olmalıdır.

## İşleyiş

- Pilot panosu `/yonetim/pilot` adresindedir ve yalnızca platform yöneticisine açıktır.
- Analitik izni varsayılan olarak kapalıdır. Kullanıcı `/hesap` sayfasından açıp kapatabilir.
- Haftalık rapor [SCALING_PLAN.md](SCALING_PLAN.md) şablonuyla hazırlanır.
- Bulgular düzeltme listesine alınır; güvenlikle ilgili düzeltmeler önceliklidir.

## Durdurma kriterleri

Aşağıdaki durumlardan biri gerçekleştiğinde veya bunlara ilişkin somut bir şüphe oluştuğunda **pilot anında durdurulur**.

| Kriter | Örnek | Eylem |
|---|---|---|
| Güvenlik triyajı kaçırma | Kritik bir durumun `urgent` veya `emergency` olarak işaretlenmemesi | Anında durdur |
| Yetki ihlali | Bir kullanıcının başkasına ait araç, vaka veya randevuya erişmesi | Anında durdur |
| Veri sızıntısı | Kişisel verinin, VIN'in, plakanın veya konumun yetkisiz kişiye ya da ortama açılması | Anında durdur |

Durdurma kararı için analitik izni veya pano kaydı beklenmez. Pano yalnızca izin veren kullanıcıları kapsar; her bildirim [INCIDENT_RESPONSE.md](../INCIDENT_RESPONSE.md) sürecine girer.

### Durdurma adımları

1. Bildirimi alan kişi proje sahibine ve teknik sorumluya hemen haber verir.
2. Teknik sorumlu etkilenen akışı veya tüm pilot erişimini kapatır ve kanıtları korur.
3. Olay [INCIDENT_RESPONSE.md](../INCIDENT_RESPONSE.md) adımlarıyla incelenir.
4. Kök neden giderilir ve regresyon testi eklenir.
5. Pilot yalnızca proje sahibinin ve ilgili uzmanın yazılı onayıyla yeniden başlar.

Durdurma şu an operasyonel bir karardır; uygulamada ayrı bir pilot kapatma anahtarı yoktur. Erişimin nasıl kapatılacağı barındırma kurulumunda (OD-26) belirlenir.
