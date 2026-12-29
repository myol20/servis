# ML Etiket Kılavuzu

Bu kılavuz, ileride bir model çalışmasında kullanılabilecek arıza etiketlerinin nasıl oluşturulduğunu ve hangi koşullarda dışa aktarıldığını anlatır. Faz 9 yalnızca veri hazırlığı yapar; model eğitilmez.

## Temel kurallar

- Etiket, bir onarım sonucuna dayanan ve yayındaki bir bilgi tabanı kaydına (`confirmed_fault_id`) bağlanan doğrulanmış arızadır.
- Araç sahibinin beyanı ve `suggestion_feedback` kayıtları tek başına etiket değildir.
- Etiketleme ve dışa aktarım için vaka sahibinin etkin `ml_training_data` izni gerekir. İzin varsayılan olarak kapalıdır.
- Bilgi tabanında karşılığı olmayan bir arıza için etiket açılmaz. Önce bilgi tabanı süreci işletilir.

## Kimler etiketleyebilir

| Rol | `labeler_kind` | Koşul |
|---|---|---|
| Usta | `mechanic` | Doğrulanmış ve etkin usta; yalnızca kendi girdiği onarım sonucu için. `symptoms` ve `vehicle` paylaşımı açık olmalı. |
| Teknik editör | `expert` | Etkin `technical_editor`; kendi vakasını etiketleyemez. |

İncelemeyi etiketleyenden farklı bir `technical_editor` yapar. Kimse kendi etiketini doğrulayamaz.

## Doğrulama yöntemi

Etiketleyen, arızanın nasıl doğrulandığını `verification_method` ile belirtir.

| Değer | Anlamı |
|---|---|
| `diagnostic_test` | Ölçüm, arıza tespit cihazı veya kontrollü test |
| `visual_inspection` | Parçanın veya sistemin gözle incelenmesi |
| `part_replacement` | Parça değişimiyle sorunun giderilmesi; onarım sonucunda en az bir parça bulunmalı |
| `road_test` | Yol testi ile doğrulama |

## Durumlar

| `label_status` | Anlamı |
|---|---|
| `proposed` | Etiket önerildi, inceleme bekliyor. |
| `verified` | Bağımsız uzman doğruladı. Dışa aktarılabilen tek durumdur. |
| `disputed` | Çelişki veya itiraz var. Vaka dışa aktarılmaz. |
| `rejected` | Etiket reddedildi. Son durumdur. |

Geçişler:

- `proposed` → `verified`, `disputed`, `rejected`
- `verified` → `disputed`, `rejected`
- `disputed` → `verified`, `rejected`

Aynı vakada farklı arıza gösteren ikinci bir etiket açılırsa etkin etiketlerin tümü `disputed` olur. Araç sahibi onarım sonucuna itiraz ederse vakanın etiketleri `disputed` olur.

Çelişkiyi çözmek için uzman hatalı etiketleri reddeder, ardından kalan etiketi doğrular. Başka bir `disputed` etiket varken doğrulama yapılamaz.

## Kalite kapısı

Kalite kapısı hem doğrulama anında hem dışa aktarımda çalışır. Dışa aktarımda ayrıca etiketin `verified` olması ve inceleyenin hâlâ etkin bir teknik editör olması aranır.

### Tamlık

| Kod | Eksik |
|---|---|
| `missing_variant` | Doğrulanmış araç varyantı yok |
| `missing_mileage` | Kilometre yok |
| `missing_symptoms` | Belirti veya uyarı lambası yok |
| `missing_verification_method` | Doğrulama yöntemi geçersiz |
| `missing_repair_outcome` | Onarım sonucu yok |
| `missing_repair_summary` | Teşhis veya iş özeti boş |
| `repair_not_resolved` | Sorun çözülmemiş |
| `missing_customer_confirmation` | Araç sahibi sonucu teyit etmemiş |

### Çelişki

| Kod | Durum |
|---|---|
| `disputed_label` | Vakada `disputed` etiket var |
| `conflicting_labels` | Etkin etiketler farklı arıza gösteriyor |
| `customer_disputed_outcome` | Araç sahibi bir onarım sonucuna itiraz etmiş |

### Tutarlılık ve yetki

| Kod | Durum |
|---|---|
| `labeler_not_eligible` | Etiketleyen vaka sahibi, doğrulanmamış usta veya etkin olmayan uzman |
| `reviewer_not_eligible` | İnceleyen etkin bir bağımsız uzman değil |
| `mechanic_not_verified` | Onarımı yapan usta doğrulanmamış |
| `branch_not_active` | Şube artık listelenmiyor |
| `assignment_mismatch`, `owner_mismatch` | Kayıt bağlantıları tutarsız |
| `outcome_fault_mismatch` | Onarım sonucundaki arıza etiketle uyuşmuyor |
| `part_replacement_without_parts` | Parça değişimi seçilmiş ama parça yok |
| `unknown_symptom_code` | Belirti veya uyarı lambası katalogda yok |
| `fault_not_published` | Arıza kaydı yayında değil |
| `fault_out_of_scope` | Arıza kapsamı aracın varyantını içermiyor |

Sentetik bilgi tabanı ve sentetik servis kayıtları yalnızca geliştirme ve test ortamında kabul edilir.

## İnceleme kontrol listesi

1. Onarım sonucundaki teşhis ve iş özeti seçilen arızayı destekliyor mu?
2. Doğrulama yöntemi yapılan işle uyumlu mu?
3. Arıza aracın varyantına uygulanabilir mi?
4. Aynı vakada çelişen bir etiket var mı?
5. Belirtiler ve kilometre makul mü?

## Sızıntısız ayrım

Aynı aracı, vakayı, ustayı veya araç sahibini paylaşan kayıtlar tek bir bağlı grup oluşturur. Her grup bütünüyle eğitim ya da test tarafına gider. Vakaya katılmış tüm ustalar hesaba katılır. `split.group_by_branch: true` aynı şubeyi de tek tarafta tutar. Ayrım sonrasında kesişim kontrolü yapılır; kesişim varsa işlem durur.

## Veri yeterliliği

Eşikler `apps/api/config/ml_readiness.yaml` dosyasındadır. Mevcut değerler [OD-33](OPEN_DECISIONS.md) karara bağlanana kadar geçicidir. Eşiklerden biri sağlanmazsa eğitim yapılmaz ve yetersizlik raporu üretilir.
