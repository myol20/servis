# İlk Teşhis Motoru

Motor, yayımlanmış bilgi tabanı kayıtlarını vaka bilgileriyle karşılaştıran açıklanabilir bir kural motorudur. Kesin teşhis koymaz ve olasılık yüzdesi üretmez. Kod `apps/api/app/services/diagnosis/`, ayarlar `apps/api/config/engine.yaml` içindedir.

## Akış

1. **Güvenlik kapısı:** Triyaj yeniden çalışır. `urgent` veya `emergency` ise ya da kayıtlı triyaj bu seviyelerden biriyse sonuç `blocked` olur ve bilgi tabanı okunmaz. Yanıtlanmamış güvenlik sorusu varsa sonuç `safety_questions_pending` olur. Ek soru yanıtlarıyla onaylanan belirti ve uyarı lambaları da bu kapıdan geçer.
2. **Normalizasyon (`normalizer`):** Belirti kodları, koşullar, triyaj yanıtlarından çıkan belirtiler, uyarı lambaları ve arıza kodları standartlaştırılır. Belirsiz kategorideki belirtiler eşleştirmeye girmez. Serbest metinden ayarlardaki anahtar kelimelerle belirti ve OBD biçimli arıza kodu çıkarılır.
3. **Aday seçimi (`candidate_selector`):** Yalnızca yayındaki sürümler kullanılır. Yayın kapısı koşullarını sağlamayan, kapsamı araç varyantına uymayan ve canlı ortamda sentetik olan kayıtlar elenir. Birden çok kapsam uyuyorsa en belirgin olanı seçilir. Aday olmak için en az bir belirti veya arıza kodu eşleşmelidir.
4. **Skorlama (`scorer`):** Varyant belirginliği, belirti, koşul (zaman, kilometre, uyarı lambası), arıza kodu ve kanıt düzeyi puanlanır; her çelişki için ceza düşülür. Puan yalnızca motor içinde kullanılır.
5. **Çelişki ve yeterlilik (`contradiction_checker`):** Çelişkili veya yetersiz adaylar ayıklanır ve güven bandı belirlenir.
6. **Sıralama ve açıklama (`explainer`):** Adaylar puan, güven bandı, başlık ve kimlik sırasıyla dizilir. Her öneri eşleşme gerekçelerini, uyuşmayan noktaları, kaynakları, sonraki adımı ve kayıt sürümünü taşır.

## Güven bandı

| Bant | Koşul |
|---|---|
| `high` | Kesin kapsam, arıza kodu eşleşmesi ve `high` kanıt düzeyi birlikte vardır; çelişki yoktur; puan `high_score` eşiğine ulaşır. |
| `medium` | Çelişki yoktur, kanıt düzeyi `low` değildir ve puan `medium_score` eşiğine ulaşır. |
| `low` | Diğer tüm durumlar. |

Kesin kapsam, `variant_id` içeren ya da motor kodu ile birlikte en fazla `exact_scope.max_year_span` yıllık kapalı bir yıl aralığı içeren kapsamdır. `high` için gereken üç koşul ayarlarla kaldırılamaz.

## Çelişkiler

- **Girdi çelişkisi:** Koşul uyuşmazlığı, kilometrenin aralık dışında olması, girilen arıza kodunun kayıttaki kodlarla uyuşmaması, birincil belirtinin bulunmadığının yanıtlanması.
- **Kaynak çelişkisi:** Aynı başlıklı ve farklı kaynaklı iki kayıt önem, kanıt düzeyi, koşul, kilometre aralığı veya arıza kodu bakımından ayrışır.

Çelişkili aday en fazla `low` alır. Önem farkı büyükse, çelişki sayısı sınırı aşarsa veya puan eşiğin altına düşerse aday gösterilmez. Gösterilecek aday kalmazsa sonuç `inconclusive` olur.

## Yeterlilik ve sorular

Bir adayın gösterilmesi için birincil belirti, arıza kodu veya `min_secondary_symptoms` kadar ikincil belirti eşleşmeli ve puan `min_score` eşiğine ulaşmalıdır. Aksi halde sonuç `insufficient_data` olur.

`question_generator` en fazla 3 ayırt edici soru üretir: eksik koşul, bildirilmemiş belirti ve uyarı lambası. Teşhisi engelleyecek kritik belirtiler bu sorularda sorulmaz. Yanıtlar bir sonraki `evaluate` isteğinde `answers` alanıyla gönderilir ve vakaya kaydedilmez.

Bilgi tabanı boşsa veya eşleşen kayıt yoksa sonuç `no_knowledge` olur ve kullanıcı ustaya ya da servise yönlendirilir.

## Ayarlar

`config/engine.yaml` ağırlıkları, eşikleri, çelişki kurallarını ve metin anahtar kelimelerini içerir. Geçersiz ayar API'nin açılmasını engeller. `engine_version`, uygulama sürümü, ayar sürümü ve ayar içeriğinin özetinden oluşur. Mevcut değerler başlangıç ayarıdır ve [OD-34](OPEN_DECISIONS.md) kapsamında uzman onayı bekler.

## Test

Altın senaryolar `apps/api/tests/golden_diagnosis_set.yaml` içindedir ve yalnızca sentetik veri kullanır.

```bash
cd apps/api
uv run --locked pytest tests/test_diagnosis.py
```
