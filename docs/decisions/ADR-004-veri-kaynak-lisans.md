# ADR-004 — Kronik Arıza Veri Kaynağı ve Lisans Politikası

## Bağlam

Kronik arıza bilgisi, ön değerlendirme motorunun temel dayanağıdır. `docs/AI_AND_DATA_POLICY.md` ve `docs/REFERENCES.md` kaynak türlerini ve sınırlarını tanımlar. Depoda lisanslanmış gerçek bir veri kaynağı veya onaylanmış arıza kaydı bulunmaz.

## Karar

### Kaynak sınıfları

| Sınıf | Kaynak türü | Kullanım kuralı |
|---|---|---|
| A | Üretici/ithalatçı servis bültenleri, geri çağırma duyuruları ve resmi teknik dokümanlar | Kullanım ve lisans koşulları kontrol edildikten sonra kullanılabilir. |
| B | Lisanslı araç katalogları ve ticari veri sağlayıcıları | Sözleşme kapsamı, saklama, gösterim ve süre koşulları doğrulanarak kullanılabilir. |
| C | Yetkili veya bağımsız servislerden uzman onaylı kayıtlar | Yazılı izin, kişisel veriden arındırma ve uzman incelemesiyle kullanılabilir. |
| D | Kamuya açık yabancı kaynaklar (ör. NHTSA) | Araştırma ve aday belirleme içindir. Türkiye varyantına doğrudan genellenmez. |
| E | Forum ve sosyal medya içeriği | Yalnızca inceleme ipucudur; tek başına yayımlanamaz. |
| S | Sentetik test verisi | Yalnızca geliştirme ve testte kullanılır; açıkça "SENTETİK" olarak işaretlenir. |

### Zorunlu kaynak bilgileri

Her kronik arıza kaydı en az şu bilgileri taşır:

- Kaynak adı ve türü
- Kaynak bağlantısı veya belge referansı
- Yayın tarihi ve erişim tarihi
- Lisans notu ve kullanım izni kapsamı
- Araç varyantı kapsamı
- Kanıt düzeyi
- İnceleyen uzman ve inceleme tarihi
- Bilgi tabanı sürümü

### Yayın kapısı

Bir kayıt yalnızca şu koşulların tamamı sağlandığında yayımlanır:

1. Kaynak ve lisans notu vardır.
2. Varyant kapsamı tanımlıdır.
3. En az bir belirti bağlantısı vardır.
4. Kanıt düzeyi atanmıştır.
5. Onaylayan kişi kaydı oluşturan kişiden farklıdır ve yetkili roldedir.
6. Forum veya sosyal medya içeriği tek kaynak değildir.
7. Kayıt sentetik değildir.

Bilgi tabanı incelemesi için ayrı bir teknik editör rolü tanımlanır. Bu rolü üstlenecek uzman henüz atanmamıştır ([OD-10](../OPEN_DECISIONS.md)).

Durum akışı: `draft → in_review → approved → published → deprecated`. Yayımlanan sürüm değiştirilmez; düzeltme yeni taslakla yapılır.

### Lisans kontrolü

Her gerçek kaynak için kullanımdan önce şu sorular yazılı olarak yanıtlanır:

- Ticari kullanım serbest mi?
- İçeriğin saklanması ve kullanıcılara gösterilmesi serbest mi?
- Türev içerik (özet, çeviri, yapılandırılmış kayıt) üretilebilir mi?
- Atıf zorunluluğu var mı?
- ML eğitiminde kullanılabilir mi?
- Lisans sona erdiğinde verinin silinmesi gerekiyor mu?
- Erişim kotası veya teknik kısıt var mı?

Yanıtı belirsiz olan kaynak kullanılmaz. İzinsiz kazıma yapılmaz.

### Yabancı kaynaklar

NHTSA gibi yabancı kaynaklar ABD veya ilgili pazara özgüdür. Bu kaynaklardan gelen bilgi, Türkiye varyantıyla eşleşmesi uzman tarafından doğrulanmadan ve kullanım şartları incelenmeden yayımlanmaz.

### Geri bildirimden bilgi üretimi

Kullanıcı ve usta geri bildirimi ayrı saklanır. Bilgi tabanına veya eğitim verisine otomatik eklenmez. Bunun için kullanıcı izni, uzman doğrulaması ve yayın kapısı gerekir.

### Güncellik ve geri çekme

Çelişkili, eskimiş veya lisansı sona ermiş kayıtlar `deprecated` durumuna alınır ve öneri motorunda kullanılmaz. Periyodik gözden geçirme aralığı ayrıca belirlenecektir.

## Alternatifler

1. **Forum içeriklerini toplu aktarmak:** Hızlı içerik üretir; doğruluk ve lisans riski yüksektir. Reddedildi.
2. **Yalnızca tek bir ticari sağlayıcıya bağlanmak:** Yönetimi kolaydır; sağlayıcı bağımlılığı ve maliyet riski taşır. Sağlayıcı araştırması sonrasında değerlendirilebilir.
3. **Üretken AI ile arıza içeriği oluşturmak:** Kaynaksız ve doğrulanamaz içerik üretir. Reddedildi.

## Sonuçlar

- Olumlu: Her öneri kaynağına kadar izlenebilir.
- Olumlu: Lisans ve doğruluk sorunları yayından önce yakalanır.
- Olumsuz: İçerik üretimi yavaşlar ve en az iki yetkili kişi gerektirir.
- Olumsuz: Gerçek kaynaklar onaylanana kadar bilgi tabanı yalnızca sentetik veriyle test edilir.
- Takip: [OD-08](../OPEN_DECISIONS.md), [OD-09](../OPEN_DECISIONS.md), [OD-10](../OPEN_DECISIONS.md), [OD-11](../OPEN_DECISIONS.md).

## Durum

**Kabul** — Politika proje sahibi tarafından onaylandı. Geliştirmede şimdilik sentetik veri kullanılır. Somut veri kaynakları, lisans incelemesi ve uzman ataması karar bekliyor.
