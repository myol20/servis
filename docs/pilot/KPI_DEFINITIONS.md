# Pilot KPI Tanımları

KPI'lar `analytics_events` tablosundan hesaplanır. Uygulama `apps/api/app/services/analytics.py` içindedir ve sonuçlar `GET /api/v1/admin/pilot/kpis` ile alınır.

## Genel kurallar

- Yalnızca etkin analitik izni olan kullanıcıların olayları sayılır. Sonuçlar bu alt kümeyi temsil eder.
- Dönem, olayın `created_at` değerine göre `[start, end)` aralığıdır. Dönem verilmezse tüm kayıtlar kullanılır.
- Örneklem boşsa değer üretilmez ve panoda `Veri yok` gösterilir.
- Her değer örneklem büyüklüğüyle birlikte raporlanır. Yorum için asgari örneklem: Karar bekliyor.
- Hedef değerler OD-04 kapsamında belirlenir.

## Özet

| KPI | Anahtar | Hedef |
|---|---|---|
| Yanlış yönlendirme oranı | `misrouting_rate` | Karar bekliyor |
| Güvenlik triyajı kaçırma | `triage_misses` | 0 |
| Servis dönüş süresi | `service_response_time` | Karar bekliyor |
| Randevu dönüşümü | `appointment_conversion` | Karar bekliyor |
| Çözüm oranı | `resolution_rate` | Karar bekliyor |
| Kullanıcı memnuniyeti | `satisfaction` | Karar bekliyor |
| Top-3 isabet | `top3_hit_rate` | Karar bekliyor |

## Yanlış yönlendirme oranı

- **Tanım:** İncelenen vakalar içinde, platformun kullanıcıyı uygun olmayan bir sonraki adıma veya servis uzmanlığına yönlendirdiği vakaların payı.
- **Formül:** `yanlış yönlendirme sayısı / yönlendirme incelemesi sayısı`
- **Kaynak:** `routing_review` olayı (`value` 1 = yanlış, 0 = doğru). Platform yöneticisi veya teknik editör `POST /api/v1/admin/pilot/cases/{case_id}/reviews` ile kaydeder. Vaka başına bir inceleme.
- **Hedef:** Karar bekliyor

## Güvenlik triyajı kaçırma

- **Tanım:** Uzman incelemesinde `urgent` veya `emergency` olması gerektiği halde daha düşük seviyede değerlendirildiği saptanan vaka sayısı.
- **Formül:** `triage_review olaylarında value = 1 olanların sayısı`
- **Kaynak:** `triage_review` olayı (`value` 1 = kaçırma, 0 = doğru). İnceleme uç noktasıyla kaydedilir. Vaka başına bir inceleme.
- **Hedef:** 0
- **Not:** Analitik izni olmayan kullanıcıların olayları bu sayıda görünmez. Durdurma kararı olay müdahale kayıtlarını da kapsar.

## Servis dönüş süresi

- **Tanım:** Randevu talebinin oluşturulmasından servis yöneticisi veya ustanın onay ya da ret kararına kadar geçen süre.
- **Formül:** `karar süresi değerlerinin medyanı (saniye)`
- **Kaynak:** `appointment_confirmed` ve `appointment_rejected` olaylarının `value` alanı. Süre `appointments.created_at` ile karar anı arasındaki farktır.
- **Hedef:** Karar bekliyor
- **Not:** Henüz yanıtlanmamış ve kullanıcının iptal ettiği talepler hesaba girmez.

## Randevu dönüşümü

- **Tanım:** Dönemde oluşturulan vakalardan en az bir onaylı randevuya dönüşenlerin payı.
- **Formül:** `onaylı randevusu olan vaka sayısı / dönemde oluşturulan vaka sayısı`
- **Kaynak:** `case_created` ve aynı `case_ref` değerine sahip `appointment_confirmed` olayları. Onay, dönem bitişinden önce gerçekleşmiş olmalıdır.
- **Hedef:** Karar bekliyor

## Çözüm oranı

- **Tanım:** Araç sahibinin karar verdiği onarım sonuçları içinde, arızanın giderildiği bildirilen ve araç sahibince teyit edilenlerin payı.
- **Formül:** `çözülen ve teyit edilen sonuç sayısı / karar verilen sonuç sayısı`
- **Kaynak:** `repair_outcome` olayı. `repair_outcomes.resolved` ve `customer_confirmed` birlikte doğruysa `value` 1, aksi halde 0 olur. İtiraz edilen sonuçlar 0 sayılır.
- **Hedef:** Karar bekliyor
- **Not:** Araç sahibinin henüz karar vermediği sonuçlar dahil değildir.

## Kullanıcı memnuniyeti

- **Tanım:** Araç sahibinin bir vaka deneyimine verdiği 1–5 arası puanın ortalaması.
- **Formül:** `puanların toplamı / puan sayısı`
- **Kaynak:** `satisfaction` olayı. `POST /api/v1/diagnostic-cases/{case_id}/satisfaction` ile vaka başına bir kez kaydedilir.
- **Hedef:** Karar bekliyor

## Top-3 isabet

- **Tanım:** Ustanın doğruladığı arızanın, onarım sonucundan önceki son değerlendirmenin ilk üç önerisi içinde yer aldığı sonuçların payı.
- **Formül:** `isabet sayısı / değerlendirilen sonuç sayısı`
- **Kaynak:** `top3_result` olayı. Araç sahibinin teyit ettiği ve `confirmed_fault_id` içeren onarım sonucu, `diagnostic_suggestions` içindeki `rank <= 3` önerilerle karşılaştırılır.
- **Hedef:** Karar bekliyor
- **Not:** Doğrulanmış arıza kaydı veya öneri bulunmayan sonuçlar dahil değildir.

## Olay şeması

| Olay | `value` | Tetikleyici |
|---|---|---|
| `case_created` | yok | Vaka oluşturuldu |
| `appointment_requested` | yok | Randevu talep edildi |
| `appointment_confirmed` | saniye | Randevu onaylandı |
| `appointment_rejected` | saniye | Randevu reddedildi |
| `repair_outcome` | 0 / 1 | Araç sahibi onarım sonucuna karar verdi |
| `top3_result` | 0 / 1 | Teyit edilen sonuç önerilerle karşılaştırıldı |
| `satisfaction` | 1–5 | Araç sahibi puan verdi |
| `routing_review` | 0 / 1 | Yönlendirme incelemesi |
| `triage_review` | 0 / 1 | Triyaj incelemesi |

Olaylar yalnızca `subject_ref` ve `case_ref` takma kimliklerini, olay türünü, tam sayı değeri ve kayıt zamanını tutar. Serbest metin, kullanıcı veya vaka kimliği, VIN, plaka ve koordinat alanı yoktur.
