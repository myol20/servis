# Yapay Zekâ ve Araç Verisi Politikası

## Teşhis stratejisi

### Aşama A — Kural tabanlı motor
İlk sürümde uzman tarafından yazılmış ve kaynaklandırılmış kurallar kullan. Örnek:
- Araç varyantı eşleşmesi
- Belirti eşleşmesi
- Kilometre aralığı
- Soğuk/sıcak motor, hız, yük gibi koşullar
- Arıza kodu (kullanıcı veya OBD adaptöründen)
- Bilgi kaydının güncelliği ve kanıt kalitesi

Kural motoru olası nedenleri sıralar; kesin tanı koymaz. Birbiriyle çelişen kaynaklarda düşük güven gösterir veya sonuç üretmez.

### Aşama B — Veri toplama ve kalite
- Usta tarafından doğrulanmış teşhis ve onarım sonucu
- Değişen parça ve yapılan test
- Sorunun çözüldüğüne dair müşteri teyidi
- Araç varyantı ve kilometre
- Veri kaynağı/izin/etiketleyen kişi
Eksik ve doğrulanmamış veriyi eğitim setine alma.

### Aşama C — ML
Yeterli veri ve uzman etiketlemesi oluşunca sınıflandırma/ranking modeli dene. Araç varyantı ve servis/usta kaynaklı veri sızıntısını önle. Modeli ayrı test setinde değerlendir; yanlış negatiflerin güvenlik etkisini ölç. Model kartı ve sürüm takibi tut.

## Kaynak stratejisi

- Üretici servis bültenleri, geri çağırma duyuruları ve resmi teknik dokümanlar: kullanım/lisans koşullarını kontrol ederek.
- Yetkili/bağımsız servislerden uzman onaylı kayıtlar.
- Lisanslı araç katalogları ve ticari veri sağlayıcıları.
- Kamuya açık yabancı kaynaklar yalnızca kapsamı uygunsa; Türkiye varyantına doğrudan genellenmez.
- Forum/sosyal medya içeriği tek başına kronik arıza kanıtı değildir.

NHTSA'nın ABD kapsamındaki araç güvenlik geri çağırma, şikâyet ve VIN/araç bilgisi servisleri araştırma amaçlı yararlı olabilir; Türkiye'deki tüm marka/model varyantlarının kronik arıza kaynağı yerine geçmez. NHTSA verisi ABD pazarına özgü olabilir ve kullanım şartları/limitleri kontrol edilmelidir.

## Güvenli öneri sınırı

Kullanıcıya sunulabilecek basit kontroller örneği: kullanım kılavuzuna göre lastik basıncı kontrolü, görünür sıvı sızıntısını uzaktan gözlemleme, uyarı lambasının fotoğrafını çekme, güvenli yerde motor kapalıyken kullanıcı kılavuzundaki temel kontrol. Aracın altına girme, sıcak/çalışan motor parçalarına dokunma, fren-hava yastığı-yakıt-yüksek voltaj sistemine müdahale önerilmez.

## Değerlendirme metrikleri

- Top-3 olası neden içinde doğrulanmış neden oranı
- Kritik vakalarda güvenli yönlendirme recall'ı
- Gereksiz servis yönlendirme oranı
- Usta tarafından düzeltme oranı
- Kullanıcı memnuniyeti ve çözüm oranı
- Araç varyantı eşleştirme doğruluğu

Modelin yüksek doğruluk göstermesi tek başına canlıya çıkış için yeterli değildir; güvenlik testleri ve uzman onayı gerekir.
