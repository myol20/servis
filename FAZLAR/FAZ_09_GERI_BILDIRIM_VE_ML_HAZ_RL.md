# Faz 9 — Geri Bildirim ve ML Hazırlığı
**Takvim:** Hafta 4 · Gün 1 · **Bağımlılık:** Faz 6, 8 · Model eğitimi kapsam dışı — yalnızca veri hazırlığı

## Teslimatlar
- `suggestion_feedback, label_records (confirmed_fault_id, etiketleyen, label_status: proposed|verified|disputed|rejected)`; `consents` içine ayrı `ml_training_data` izni (varsayılan kapalı).
- Kalite kontrolleri: tamlık, çelişki (`disputed`), yalnızca doğrulanmış usta/uzman etiketi (kullanıcı beyanı tek başına etiket değil), tutarlılık.
- `docs/ML_LABEL_GUIDE.md`, `docs/DATA_DICTIONARY.md`.
- Anonim dışa aktarım betiği: ad/e-posta/telefon/VIN/plaka/konum çıkarılır, tuzlu hash takma kimlik, dışa aktarım denetim kaydı.
- **Sızıntısız ayrım**: aynı araç/vaka/usta hem eğitimde hem testte olamaz; otomatik sızıntı testi.
- Offline değerlendirme çerçevesi; "yeterli veri" eşiği yapılandırmadan okunur, sağlanmazsa "eğitim yapılmadı" raporu.

## Test planı
Onay vermeyenin verisi dışa aktarımda yok · onay geri çekilince sonraki aktarımda yok · çıktıda kişisel veri yok (desen taraması) · sızıntı testi: eğitim∩test(araç/usta)=∅ · yetersiz veride eğitim çalışmaz, rapor üretir.

## Kabul kriterleri
- [ ] Dışa aktarım kişisel veri içermiyor, rıza filtreli; sızıntı testi geçiyor; veri sözlüğü/etiket kılavuzu hazır.

**Çıkış kriteri:** Veri sözlüğü, etiket kılavuzu ve offline değerlendirme raporu hazır.

## Cursor talimatı
ROADMAP Faz 9'u uygula. Geri bildirim/onarım sonucu veri şemasını ve veri kalite kontrollerini oluştur. Eğitim verisi dışa aktarımında kişisel verileri çıkar/anonimleştir. Train/test ayrımında aynı araç/vaka kaynaklı sızıntıyı önle. Yeterli veri yoksa model eğitimi yapma; veri hazırlık raporu üret.
