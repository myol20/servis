# Risk Kaydı

Olasılık ve etki değerleri Faz 0'daki ilk nitel değerlendirmedir. Ölçek: **Düşük**, **Orta**, **Yüksek**, **Kritik**. Sahipler rol olarak belirtilmiştir; bu rollere atanacak kişiler proje sahibi tarafından belirlenecektir ([OD-28](OPEN_DECISIONS.md)).

| ID | Risk | Olasılık | Etki | Önlem | Sahip |
|---|---|---|---|---|---|
| R-01 | **Güvenlik triyajı hatası:** Kritik bir belirtinin kaçırılması veya yanlış seviyede sınıflandırılması. | Orta | Kritik | Teşhis motorundan bağımsız, deterministik ve sürümlü triyaj kuralları; belirsizlikte daha güvenli seviye; `urgent`/`emergency` durumunda DIY önerisinin engellenmesi; altın güvenlik test seti; kuralların uzman onayı; kaçırma durumunda pilotun durdurulması. | Teknik sorumlu ve araç mekaniği uzmanı |
| R-02 | **Veri lisansı:** Kronik arıza veya katalog verisinin izinsiz ya da lisans dışı kullanılması. | Orta | Yüksek | ADR-004 lisans kontrolü; zorunlu lisans notu; yayın kapısı; izinsiz kazıma yasağı; lisansı biten kaydın geri çekilmesi. | Proje sahibi ve hukuk danışmanı |
| R-03 | **KVKK:** Kişisel verinin hukuki dayanak olmadan işlenmesi, gereğinden fazla toplanması veya yurt dışına uygunsuz aktarılması. | Orta | Kritik | Veri minimizasyonu; veri envanteri; amaç bazlı rıza; VIN/plaka şifreleme; log redaksiyonu; koordinatın saklanmaması; sağlayıcı veri işleme sözleşmeleri; canlıya çıkış öncesi hukuk incelemesi. | Proje sahibi ve hukuk danışmanı |
| R-04 | **Servis ortağı bulunamaması:** Pilot bölgede yeterli sayıda ve uygun uzmanlıkta servis veya usta bulunamaması. | Yüksek | Yüksek | ADR-002 kriterleriyle bölge seçimi; erken ortaklık görüşmeleri; bölge ve araç kapsamının birlikte belirlenmesi; geliştirmenin sentetik veriyle sürdürülmesi. | Proje sahibi |
| R-05 | **Kapsam şişmesi:** MVP'ye plan dışı özellik, bölge veya araç eklenmesi. | Yüksek | Orta | ADR-001 kapsam listesi; yeni maddeler için proje sahibi onayı; faz sırasına uyum; ertelenebilir maddeler listesi. | Proje sahibi |
| R-06 | Yanlış veya dayanaksız arıza önerisi. | Orta | Yüksek | Yalnızca yayımlanmış kayıtların kullanılması; güven bandı; çelişki kontrolü; yetersiz veride sonuç üretmeme; uzman onayı. | Araç mekaniği uzmanı |
| R-07 | Araç varyantlarının karışması. | Orta | Yüksek | Varyant düzeyinde katalog; "Bilmiyorum" seçeneği; doğrulama kuyruğu; varyant ayrım testleri. | Teknik sorumlu |
| R-08 | Yetkisiz erişim (IDOR) ile başka kullanıcının verisinin görülmesi. | Orta | Kritik | Merkezi sahiplik ve rol kontrolleri; negatif testler; denetim kaydı; yönetici ve usta için MFA. | Teknik sorumlu |
| R-09 | Sahte servis veya usta kaydı. | Orta | Yüksek | Belge ve telefon doğrulaması; yönetici onayı; askıya alma ve şikâyet süreci. | Platform yöneticisi |
| R-10 | Dosya yüklemeleriyle zararlı içerik veya kişisel veri sızması. | Orta | Yüksek | Tür, boyut ve içerik doğrulaması; zararlı yazılım taraması; özel depolama; süreli erişim; ekler için ayrı paylaşım onayı. | Teknik sorumlu |
| R-11 | Dış sağlayıcı maliyeti, kesintisi veya bağımlılığı. | Orta | Orta | Adapter mimarisi; maliyet tavanı; hız sınırı; sağlayıcı seçiminden önce teklif karşılaştırması. | Proje sahibi ve teknik sorumlu |
| R-12 | Uzman onayı ve hukuk incelemesinin gecikmesi. | Yüksek | Yüksek | Bu bağımlılıkların erken planlanması; sentetik veriyle geliştirme; onaysız canlıya çıkış yapılmaması. | Proje sahibi |
| R-13 | Sentetik verinin gerçek veri gibi yayımlanması. | Düşük | Yüksek | Açık "SENTETİK" işaretleme; ortam ayrımı; üretimde sentetik kaydın yayımının engellenmesi. | Teknik sorumlu |
| R-14 | Kullanıcının ön değerlendirmeyi kesin teşhis sanması. | Orta | Yüksek | Açık uyarı metni; belirsizlik ve kaynak gösterimi; yüzde olasılık kullanılmaması; usta yönlendirmesi. | Proje sahibi |
| R-15 | Sıkıştırılmış takvimin aşılması. | Yüksek | Orta | Geride kalma kuralı; güvenlik-kritik maddelerin korunması; faz bazlı takip. | Proje sahibi |
| R-16 | Veri kaybı veya geri yüklenemeyen yedek. | Düşük | Yüksek | Şifreli yedekleme; geri yükleme tatbikatı; migration geri dönüş planı. | Teknik sorumlu |

## Gözden geçirme

Risk kaydı her faz sonunda ve pilot öncesinde gözden geçirilir. Kaydın ilk onayı [OD-01](OPEN_DECISIONS.md) kapsamındadır.
