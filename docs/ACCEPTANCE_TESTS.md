# Faz Sonu Kabul Testleri

## Genel
- [ ] Temiz kurulum dokümana göre tamamlanıyor.
- [ ] `.env.example` var; gerçek sırlar repoda yok.
- [ ] Lint, type-check ve testler geçiyor.
- [ ] API health endpoint'i doğru cevap veriyor.
- [ ] Hata mesajları kullanıcıya stack trace/sır göstermiyor.

## Kimlik ve yetki
- [ ] Kullanıcı başka kullanıcının araç/vaka/randevu verisini okuyamıyor.
- [ ] Usta yalnızca atanmış veya yetkili olduğu şube vakalarını görebiliyor.
- [ ] Servis yöneticisi başka şirketin şubesini yönetemiyor.
- [ ] Yönetici kritik işlemleri audit log'a yazılıyor.

## Araç ve teşhis
- [ ] Model yılı/motor/şanzıman varyantları karışmıyor.
- [ ] Bilinmeyen varyantta sistem tahmin uydurmak yerine ek bilgi istiyor.
- [ ] Kaynaksız kronik arıza bilgisi yayınlanamıyor.
- [ ] Her öneride açıklama, güven bandı ve kaynak var.
- [ ] Kritik belirti varsa DIY tavsiyesi gösterilmeden güvenli akış çalışıyor.
- [ ] Belirti yetersizse sistem ek soru soruyor veya sonuç vermiyor.

## Servis ve usta
- [ ] Konum izni verilmeden koordinat toplanmıyor.
- [ ] Konum izni reddedilince il/ilçe araması kullanılabiliyor.
- [ ] Servis yalnızca doğrulanmış/aktif ise listeleniyor.
- [ ] Uzmanlık ve uygunluk filtreleri çalışıyor.
- [ ] Kullanıcı onayı olmadan vaka/telefon bilgisi servise aktarılmıyor.
- [ ] Usta yanıtı ve onarım sonucu vaka geçmişine kaydediliyor.

## Güvenlik
- [ ] Rate limit ve dosya yükleme kontrolleri var.
- [ ] SQL injection/XSS/CSRF/IDOR testleri yapıldı.
- [ ] Yedekten geri yükleme denendi.
- [ ] KVKK/hukuk ve güvenlik incelemesi tamamlanmadan canlıya çıkılmıyor.
