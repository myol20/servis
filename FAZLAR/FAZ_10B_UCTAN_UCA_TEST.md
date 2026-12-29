# Faz 10B — Uçtan Uca Test
**Takvim:** Hafta 4 · Gün 3–4 · **Bağımlılık:** Faz 1–10 · ROADMAP'te ayrı faz değil; `CURSOR_PROMPTS.md` Prompt 10'un karşılığı

## Ana senaryo
Kayıt → araç ekle → arıza bildir → güvenlik triyajı → olası nedenler → servis ara (izinli/izinsiz) → randevu iste (paylaşım onayı) → usta yanıtlar → mesajlaşma → onarım sonucu → kullanıcı teyidi → geri bildirim.

## Ek senaryolar
Kritik belirti → emergency ekranı, DIY yok · bilinmeyen varyant → doğrulama kuyruğu · boş bilgi tabanı → "bilgi yok" mesajı · konum izni reddi → il/ilçe çalışır · paylaşım onayı yok/geri çekilmiş → usta veri göremez · yetkisiz erişim denemeleri → 404/403 · mobil görünüm ve klavye gezintisi.

## Teslimatlar
Sentetik seed (tek komut), Playwright + API entegrasyon testleri, `docs/TEST_REPORT.md` (çalıştırılan komutlar, gerçek sonuçlar, açık hatalar).

## Kabul kriterleri
- [ ] Tüm senaryolar geçiyor veya gerekçeli açık hata kaydı var; kritik/yüksek açık hata yok.

## Cursor talimatı
Kullanıcı kayıt olur → araç ekler → arıza bildirir → güvenlik triyajı → olası nedenler → servis arar → randevu ister → usta yanıtlar → onarım sonucu girilir akışını Playwright ve API integration testleriyle test et. Eksikleri düzelt; test sonuçlarını raporla.
