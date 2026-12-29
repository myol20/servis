# Personalar ve Uçtan Uca Akış

Bu personalar `docs/PRODUCT_REQUIREMENTS.md` içindeki rollerden türetilmiş varsayımsal profillerdir. Gerçek kişileri temsil etmez ve kullanıcı araştırmasıyla doğrulanmamıştır ([OD-27](OPEN_DECISIONS.md)).

## Persona kartları

### 1. Ziyaretçi

| Alan | Açıklama |
|---|---|
| Profil | Aracıyla ilgili bir sorun yaşayan veya platformu merak eden, henüz kayıt olmamış kişi. |
| Hedef | Platformun ne yaptığını ve güvenilir olup olmadığını anlamak. |
| İhtiyaçlar | Açık ürün tanıtımı, ön değerlendirmenin sınırları, veri kullanımına dair şeffaflık, kolay kayıt. |
| Yetkiler | Ürün tanıtımını, nasıl çalışır bilgisini ve gizlilik bilgisini görür. |
| Sınırlar | Araç, vaka veya kişisel veriye erişemez. |
| Başarı ölçütü | Ürünün amacını anlayıp kayıt adımına geçebilmesi. |

### 2. Araç sahibi

| Alan | Açıklama |
|---|---|
| Profil | Aracındaki bir belirtiyi anlamak ve doğru sonraki adımı öğrenmek isteyen kayıtlı kullanıcı. |
| Hedef | Güvenli ve anlaşılır bir ön değerlendirme almak, gerekirse uygun servise veya ustaya ulaşmak. |
| İhtiyaçlar | Kolay araç ekleme, "Bilmiyorum" seçeneği, kaynaklı ve anlaşılır öneriler, veri paylaşımı üzerinde kontrol. |
| Yetkiler | Kendi araçlarını yönetir, vaka açar, önerileri görür, servis arar, randevu ister, ustayla yazışır, onarım sonucunu teyit eder. |
| Sınırlar | Yalnızca kendi verisine erişir. |
| Başarı ölçütü | Güvenli sonraki adımı anlaması ve sorununu çözüme ulaştırması. |

### 3. Usta

| Alan | Açıklama |
|---|---|
| Profil | Bir servis şubesine bağlı, kimliği ve uzmanlığı doğrulanmış teknik uzman. |
| Hedef | Kendisine atanan vakaları verimli biçimde değerlendirmek ve çözmek. |
| İhtiyaçlar | Düzenli vaka özeti, ek soru sorabilme, hızlı sonuç girişi. |
| Yetkiler | Atanan vakayı kabul eder veya reddeder. Atanmış, paylaşım onayı verilmiş ve yetkili olduğu şubedeki vakaları görür; randevu talebini onaylar, yazışır, not ve onarım sonucu girer. |
| Sınırlar | Doğrulanmadan veya askıdayken vaka alamaz. Paylaşım onayı geri çekilince erişimi kapanır. |
| Başarı ölçütü | Vakayı zamanında yanıtlaması ve yapılandırılmış sonuç girmesi. |

### 4. Servis yöneticisi

| Alan | Açıklama |
|---|---|
| Profil | Bir servis şirketinin şube operasyonundan sorumlu kişi. |
| Hedef | Şubelerini doğru bilgilerle listelemek ve iş yükünü yönetmek. |
| İhtiyaçlar | Kolay başvuru, şube ve personel yönetimi, randevu taleplerinin takibi. |
| Yetkiler | Kendi şirketinin şubelerini, hizmet alanını, çalışma saatlerini, kapasitesini, uzmanlıklarını ve personelini yönetir. Randevu taleplerini onaylar ve vakaları ustalara atar. |
| Sınırlar | Başka şirketin şubesini yönetemez. Kendi şubesini doğrulanmış olarak işaretleyemez. |
| Başarı ölçütü | Şube bilgilerinin güncel kalması ve taleplerin karşılanması. |

### 5. Platform yöneticisi

| Alan | Açıklama |
|---|---|
| Profil | Platformun güven, içerik ve denetim süreçlerinden sorumlu yetkili. |
| Hedef | Yalnızca doğrulanmış servis, usta ve bilginin kullanıcılara ulaşmasını sağlamak. |
| İhtiyaçlar | Onay kuyrukları, bilgi tabanı inceleme akışı, denetim kayıtları, temel raporlar. |
| Yetkiler | Servis ve usta doğrulama, varyant doğrulama, bilgi tabanı yönetimi, şikâyet ve denetim yönetimi. |
| Sınırlar | Kritik işlemleri denetim kaydına yazılır. Kendi oluşturduğu bilgi kaydını onaylayamaz. MFA zorunludur. |
| Başarı ölçütü | Onayların tutarlı ve izlenebilir biçimde yürütülmesi. |

Bilgi tabanı kayıtlarının teknik incelemesi ayrı bir teknik editör rolü tarafından yapılır.

## Uçtan uca akış

```mermaid
flowchart TD
    Z["Ziyaretçi: ürün tanıtımı"] --> K["Kayıt / giriş"]
    K --> A["Araç sahibi: araç ekle"]
    A --> V{"Varyant belirlendi mi?"}
    V -- Hayır --> Q["Varyant doğrulama kuyruğu"]
    Q --> PY["Platform yöneticisi: varyant incelemesi"]
    PY --> P["Araç profili"]
    V -- Evet --> P
    P --> C["Arıza vakası oluştur"]
    C --> T{"Güvenlik triyajı"}
    T -- "urgent / emergency" --> E["Güvenli duruş ve profesyonel destek uyarısı"]
    T -- "normal / caution" --> D["Kural tabanlı ön değerlendirme"]
    KB["Teknik editör: onaylı bilgi tabanı"] --> D
    D --> R{"Yeterli bilgi var mı?"}
    R -- "Ek bilgi gerekli" --> S["Ek sorular"]
    S --> T
    R -- "Bilgi yok" --> N["Doğrulanmış bilgi bulunamadı"]
    R -- Evet --> O["Olası nedenler, kaynak ve güven bandı"]
    O --> Y{"Sonraki adım"}
    Y -- "Güvenli basit kontrol" --> B["Güvenli kullanıcı kontrolü"]
    B --> F
    Y -- "Servis / usta" --> L
    N --> L
    E --> L{"Konum izni var mı?"}
    L -- Evet --> M["Yakın servis araması"]
    L -- Hayır --> I["İl / ilçe ile arama"]
    M --> G["Doğrulanmış ve aktif servisler"]
    I --> G
    SY["Servis yöneticisi: şube başvurusu ve bilgiler"] --> PO["Platform yöneticisi: servis ve usta onayı"]
    PO --> G
    G --> H{"Paylaşım onayı verildi mi?"}
    H -- Hayır --> X["Veri aktarılmaz"]
    H -- Evet --> RT["Randevu talebi / vaka devri"]
    RT --> AT["Servis yöneticisi: usta ataması"]
    AT --> KA{"Usta kabul etti mi?"}
    KA -- Hayır --> AT
    KA -- Evet --> U["Usta: vaka incelemesi ve mesajlaşma"]
    U --> OR["Usta: teşhis ve onarım sonucu"]
    OR --> UT["Araç sahibi: sonuç teyidi"]
    UT --> F["Geri bildirim"]
    F --> ML{"ML veri izni var mı?"}
    ML -- Evet --> ET["Uzman etiketleme ve veri hazırlığı"]
    ML -- Hayır --> SON["Vaka kapanır"]
    ET --> SON
```

## Akış notları

- Güvenlik triyajı her değerlendirmeden önce çalışır. Ek sorular yanıtlandığında triyaj yeniden çalıştırılır.
- `urgent` ve `emergency` durumlarında olası neden veya evde müdahale önerisi gösterilmez. Can güvenliği riski varsa 112 yönlendirmesi yapılır.
- Varyant doğrulaması bekleyen araçlarda varyanta özel tahmin üretilmez; güvenlik triyajı yine çalışır.
- Konum izni verilse bile koordinat saklanmaz ve loglanmaz.
- Paylaşım onayı belirti, ek, araç ve iletişim bilgisi için ayrı verilebilir ve geri alınabilir.
- Geri bildirim bilgi tabanına otomatik eklenmez; [ADR-004](decisions/ADR-004-veri-kaynak-lisans.md) yayın kapısından geçer.
- Vakayı servis yöneticisi atar; usta kabul eder veya reddeder.
- Randevu talebini servis yöneticisi veya atanan usta onaylar ya da reddeder.
