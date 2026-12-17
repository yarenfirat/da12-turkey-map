# DA12 · Nereden katılıyoruz?

Katılımcılar ilini haritadan ya da listeden seçer (yurt dışı için ABD / Birleşik Krallık / Avrupa), Neon'a yazılır, sunum ekranı her 3 saniyede güncellenir.

## Kurulum (yaklaşık 30 dk)

1. **Neon**: mevcut projende yeni bir veritabanı aç (veya `neondb` kullan). *Pooled* connection string'i kopyala. Tabloyu uygulama ilk açılışta kendisi kurar.
2. **GitHub**: bu klasörü yeni bir repoya at (`app.py`, `requirements.txt`, `.gitignore`).
   - İsteğe bağlı: `tr-cities.json` dosyasını şu adresten indirip repo köküne koy; böylece harita GitHub raw'a bağımlı olmaz:
     https://raw.githubusercontent.com/cihadturhan/tr-geojson/master/geo/tr-cities-utf8.json
3. **Streamlit Community Cloud** → New app → repo → `app.py`. Advanced settings → Python 3.12. Secrets alanına `secrets.toml.example` içeriğini kendi değerlerinle yapıştır.
4. Lokal test: `.streamlit/secrets.toml` oluştur → `pip install -r requirements.txt` → `streamlit run app.py`.

## Linkler

| Kim | Link |
|---|---|
| Katılımcılar | `https://<app>.streamlit.app/?c=DA12` |
| Sunum (ekran paylaşımı) | `https://<app>.streamlit.app/?c=DA12&view=sunum` |

`c` parametresi grubu ayırır: DA13'te sadece `?c=DA13` yaz, aynı uygulama ve tablo kullanılır.

## Davranış

- Kişi kimliği URL'deki `v` parametresinde tutulur: sayfayı yenileyen tekrar oy saymaz, şehrini değiştirirse kaydı güncellenir. Yeni sekmede baştan açan kişi ikinci kez sayılabilir (ice-breaker için kabul edilebilir).
- Sunum ekranındaki **Yönetim** bölümünde CSV indirme ve `ADMIN_KEY` ile grubu sıfırlama var; prova oylarını oturum öncesi buradan temizle.
- Tablo: `city_votes(cohort, voter_id, city, updated_at)`. Oturum sonrası analiz için doğrudan SQL:

```sql
SELECT city, count(*) AS kisi
FROM city_votes WHERE cohort = 'DA12'
GROUP BY city ORDER BY kisi DESC;
```

## Oturum öncesi kontrol listesi

- [ ] Uygulamayı 10 dk önce bir kez aç (Streamlit Cloud uyuyan uygulamayı uyandırmak ~30 sn sürer, Neon da ilk sorguda uyanır).
- [ ] 2–3 telefonla prova: haritaya dokun → listede seçili geliyor mu → Kaydet → sunum ekranında 3 sn içinde görünüyor mu.
- [ ] Provadan sonra Yönetim → sıfırla.
- [ ] Katılımcı linkini kısalt / QR yap ve slayta koy.
