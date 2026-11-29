# ROB RUN Türkçe Çeviri

ROB RUN (Steam) için gayriresmi Türkçe çeviri. Oyun dosyalarına **dokunmaz**: ekrandaki İngilizce yazıları
Windows'un kendi yazı tanıma (OCR) özelliğiyle okur ve Türkçesini oyunun üstüne, tıklanamayan saydam bir
katmana yazar. Oyunun hile koruması (Easy Anti-Cheat) dosya değişikliğine izin vermediği için bu yöntem kullanılıyor.

- 4.200'e yakın oyun yazısı Türkçe: arayüz, eşyalar, diyaloglar, ipuçları
- Çeviriler oyunun bağlamına göre, oyunun resmi diğer dil çevirileriyle karşılaştırılarak gözden geçirildi
- Kontrol paneli: performans profili, yazı tipi / boyutu / rengi, sözlük düzenleyici, çevrilemeyenler listesi

## Kurulum yok, çift tıkla

1. [Releases](../../releases/latest) kısmından `ROBRUN_Turkce_Ceviri_v2.0.zip` dosyasını indir.
2. Zip'i bir klasöre çıkar (zip'in içinden çalıştırma).
3. `ROBRUN_Turkce_Ceviri.exe` dosyasına çift tıkla.
   Windows "Bilgisayarınız korundu" derse **Ek bilgi → Yine de çalıştır** (program imzasız olduğu için çıkar).
4. Oyunda **Dil: English** ve **Ekran modu: Kenarlıksız Pencere (Borderless)** seç. Tam ekranda çeviri görünmez.

Python ya da başka bir şey kurmana gerek yok. Windows 10 veya 11 yeterli.

## Kısayollar (oyun içinde)

| Tuş | Ne yapar |
|---|---|
| F7 | Paneli aç / kapat |
| F8 | Çeviriyi aç / kapat |
| F9 (basılı tut) | İngilizce aslını göster |
| F10 | Çevirmeni kapat |

## Notlar

- Program saatin yanındaki ay-yıldızlı simgede çalışır; sağ tıklayıp kapatabilirsin.
- Türkçe yazılar ekran görüntülerinde görünmez (bilerek: program kendi yazısını okumasın diye).
- Yanlış bulduğun çeviriyi F7 → Sözlük sekmesinden düzeltebilirsin. Ayarların ve kendi çevirilerin
  `%LOCALAPPDATA%\ROBRUN_TR` klasöründe durur, güncellemede silinmez.
- Oyunda büyük harflerde "I" eksik görünüyorsa (SETT NGS gibi): Windows Ayarları → Zaman ve dil →
  Dil ve bölge → Bölgesel biçim = İngilizce (ABD).
- Gayriresmi hayran çalışmasıdır; oyunun yapımcılarıyla ilgisi yoktur. Kullanım riski kullanıcıya aittir.

## Geliştirme

```
pip install -r requirements.txt
pythonw cevirmen/cevirmen.py           # kaynak koddan çalıştır (ya da CEVIRMENI_BASLAT.bat)
python -I tools/build_release.py       # dist/ altına exe'li zip üretir
```

`ROBRUN_Turkce_Ceviri.exe --test` pencere açmadan paketi sınar ve sonucu
`%LOCALAPPDATA%\ROBRUN_TR\paket_testi.txt` dosyasına yazar.
