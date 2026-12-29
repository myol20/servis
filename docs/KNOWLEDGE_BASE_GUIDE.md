# Bilgi Tabanı Rehberi

Bu rehber kronik arıza bilgi tabanının nasıl doldurulduğunu, incelendiğini ve yayımlandığını anlatır. Kaynak ve lisans politikası [ADR-004](decisions/ADR-004-veri-kaynak-lisans.md), tablo alanları [DATA_MODEL.md](DATA_MODEL.md), uçlar [API_CONTRACTS.md](API_CONTRACTS.md) içindedir.

Depoda şu anda gerçek bir arıza kaydı yoktur. Geliştirme ve test yalnızca sentetik veriyle yapılır.

## Roller

| İşlem | `technical_editor` | `platform_admin` |
|---|---|---|
| Kayıt oluşturma, düzenleme, silme | Evet | Evet |
| İncelemeye gönderme | Evet | Evet |
| İnceleme kararı | Evet | Hayır |
| Yayımlama, kullanımdan kaldırma, yeni taslak | Evet | Evet |

İnceleme kararı ADR-004 uyarınca ayrı teknik editör rolüne bırakılmıştır. Bir kaydı yayımlamak için en az iki farklı kişi gerekir.

## Kayıt içeriği

- **Başlık ve açıklama:** Olası nedeni kaynağa dayanarak özetler.
- **Önem (`severity`):** `low`, `medium`, `high`, `critical`.
- **Doğrulama adımları (`verification_steps`):** Nedenin nasıl doğrulanacağı.
- **Kullanıcı adımları (`safe_user_actions`):** Yalnızca [AI_AND_DATA_POLICY.md](AI_AND_DATA_POLICY.md) güvenli öneri sınırındaki basit kontroller.
- **Uzman adımları (`professional_actions`):** Usta veya servis tarafından yapılacak işlemler.
- **Kanıt düzeyi (`evidence_level`):** `low`, `medium`, `high`. Bu ölçek [OD-11](OPEN_DECISIONS.md) karara bağlanana kadar geçicidir.
- **Varyant kapsamı:** Marka ve model zorunludur. Belirli varyant, yıl aralığı, nesil, kasa, motor kodu, motor hacmi, yakıt, şanzıman ve pazar isteğe bağlıdır. Boş bırakılan alan kısıt uygulamaz.
- **Belirti bağlantıları:** `apps/api/rules/safety_rules.yaml` belirti kataloğundaki kodlar. Birincil belirti ve `when` koşulu işaretlenebilir.
- **Ek eşleştirme verisi:** Kilometre aralığı, arıza kodları ve uyarı lambaları saklanır. Bunlar [teşhis motorunda](DIAGNOSIS_ENGINE.md) değerlendirilir. Aynı başlıklı iki kayıt farklı kaynaklardan geliyor ve birbiriyle çelişiyorsa motor güveni düşürür veya sonuç üretmez.

## Kaynaklar

| `source_type` | ADR-004 sınıfı | Kural |
|---|---|---|
| `manufacturer_bulletin` | A | Lisans notuyla kullanılabilir. |
| `licensed_provider` | B | Sözleşme kapsamı `usage_scope` alanına yazılır. |
| `service_record` | C | Yazılı izin ve kişisel veriden arındırma gerekir. |
| `public_foreign` | D | `market_match_verified` olmadan tek başına yayına dayanak olamaz. |
| `forum_or_social` | E | Yalnızca ipucudur; tek başına yayımlanamaz. |
| `synthetic` | S | Yalnızca geliştirme ve test. |

Her kaynak için ad, tür, bağlantı veya belge referansı, yayın tarihi, erişim tarihi, lisans notu ve kullanım kapsamı zorunludur. Lisans notuna ADR-004 lisans kontrolünün yanıtlarını yazın.

## Yaşam döngüsü

```text
draft --submit-review--> in_review --review(approved)--> approved --publish--> published --deprecate--> deprecated
in_review --review(changes_requested)--> draft
approved | published | deprecated --new-draft--> draft (yeni sürüm numarası)
```

- Yalnızca `draft` durumundaki kayıt düzenlenebilir.
- Yalnızca hiç yayımlanmamış taslak silinebilir.
- Yayımlanan içerik `knowledge_versions` tablosuna kopyalanır ve değiştirilemez. Düzeltme için `new-draft` açılır.
- Yeni taslak hazırlanırken önceki yayımlanmış sürüm kullanılmaya devam eder. Yeni sürüm yayımlanınca eskisinin yerini alır.
- `deprecate` gerekçe ister ve yayındaki sürümü hemen kullanımdan kaldırır. Açık bir yeni taslak varken de uygulanabilir; bu durumda kayıt `deprecated` olur.
- `deprecated` kayıt yeniden kullanılacaksa yeni taslak açılır ve tüm inceleme süreci tekrarlanır.
- Her yayımlama ve kaldırma `kb_releases` tablosunda yeni bir `kb_version` üretir.

## Yayın kapısı

Kapı sunucu tarafında uygulanır. İçerik koşulları incelemeye göndermede, onayda ve yayımlamada; onay koşulları yayımlamada denetlenir.

1. En az bir kaynak vardır ve her kaynağın lisans notu, kullanım kapsamı, referansı ve tarihleri doludur.
2. Kaynakların tamamı `forum_or_social` değildir.
3. Yabancı kaynak tek dayanaksa kapsam eşleşmesi doğrulanmıştır.
4. En az bir varyant kapsamı vardır ve her kapsam katalogdaki en az bir varyantla eşleşir.
5. En az bir geçerli belirti bağlantısı vardır.
6. Kanıt düzeyi atanmıştır.
7. En az bir doğrulama adımı vardır.
8. `critical` önemdeki veya kritik güvenlik belirtisine bağlı kayıtlarda kullanıcı adımı yoktur.
9. Kayıt sentetik değildir. Sentetik kayıtlar yalnızca `development` ve `test` ortamlarında yayımlanabilir.
10. Onaylayan kişi kaydı oluşturan veya düzenleyen kişilerden biri değildir.
11. Onaylayan kişi yayımlama anında etkin bir `technical_editor` hesabıdır.
12. Yayımlanan içerik onaylanan içerikle aynıdır.

Eksikleri `GET /admin/knowledge-base/faults/{fault_id}/publish-gate` ile görebilirsiniz.

## Aday eşleştirme

`app/knowledge/matching.py` yalnızca yayındaki sürümleri kullanır. Taslaklar, eski sürümler ve `deprecated` kayıtlar dahil edilmez. Bir aday için varyant kapsamının eşleşmesi ve en az bir belirtinin ortak olması gerekir.

Her aday eşleşme gerekçelerini (`why_matched`), kaynaklarını ve sürümünü taşır. Olasılık yüzdesi üretilmez. Veri yoksa sonuç açıkça belirtilir:

- `missing_input`: varyant veya belirti eksik.
- `no_published_knowledge`: yayımlanmış kayıt yok.
- `no_match`: bu varyant ve belirtiler için doğrulanmış bilgi yok.

Bu eşleştirme editörlerin önizlemesi içindir. Güvenlik kapısı, sıralama ve güven bandı [DIAGNOSIS_ENGINE.md](DIAGNOSIS_ENGINE.md) içinde anlatılan teşhis motorundadır.

## Sentetik fixture

`apps/api/app/fixtures/synthetic_knowledge.json` altı adet `SENTETİK` ön ekli yer tutucu kayıt içerir. Kayıtlar sentetik katalogdaki "Sentetik Marka A / Model 1" grubuna bağlıdır.

```bash
cd apps/api
uv run --env-file ../../.env python -m app.fixtures.seed_knowledge
```

Komut kayıtları normal iş akışından geçirerek yayımlar. Yazar ve inceleyen olarak iki sentetik hesap kullanılır; bu hesapların parolası bilinmez ve işlem sonunda askıya alınırlar. Tekrar çalıştırmak mevcut kayıtları çoğaltmaz.

## Test

```bash
cd apps/api
uv run --locked pytest tests/test_knowledge.py
```
