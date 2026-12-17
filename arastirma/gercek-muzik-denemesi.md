# otodj — gerçek müzikle ilk deneme (17 Aralık 2026)

Kullanıcının kendi dosyaları henüz yüklenmediği için deneme, **Creative Commons lisanslı gerçek
yayınlarla** yapıldı. Kaynak: Internet Archive netlabel koleksiyonu, house / deep house / techno
etiketli 12 parça, 11 farklı sanatçı. Ses dosyaları bu depoya **eklenmedi**; yalnız sonuçlar
burada. Lisanslar ve atıflar aşağıda.

> **Sonradan eklenen not.** Bu denemenin vuruşları daha sonra bağımsız bir izleyiciyle (beat_this)
> karşılaştırıldı; bkz. `bagimsiz-vurus-karsilastirmasi.md`.
> - Aşağıdaki "4 parçada otomatik düzeltildi" doğruydu. Ama 3 parça (Turn, Mikado, Miga) hâlâ arka
>   vuruştaydı ve bu miksin 6, 8, 9 ve 11. geçişlerinde davullar yarım vuruş kayık çalıyordu.
> - Ölçü başları da çoğu parçada bir vuruş kayıktı.
> - Analiz sürümü 8 ile ikisi de düzeltildi ve miks yeniden üretildi.

## Özet

| | Sonuç |
|---|---|
| Parça / toplam süre | 12 parça (4:21–6:41), miks **1:01:17** |
| Analiz | 12 parça, 4 çekirdekte ~130–140 s |
| Miks + FLAC/MP3/Opus | 624 s (gerçek zamanın ~6 katı hızlı) |
| BPM | 10 parça tam sayı ya da çok yakını (120,00 … 130,01); 2 parça 122,98 ve 110,40 |
| Izgara | 12/12 "sabit"; artıklar 0,8–3,4 ms (ilk sürümde 2 parça "değişken" çıktı, aşağıya bakın) |
| Arka vuruş düzeltmesi | 4 parçada ilk ızgara arka vuruştaydı ve otomatik düzeltildi |
| Geçişler | 11/11 karışım (64 vuruş, bas takaslı), hiç eko çıkışı yok |
| Ölçülen hiza farkı | 9 geçiş ±4 ms içinde; 1 geçiş −21 ms; 1 geçiş −101 ms |
| Gerçek tepe | ana kopya −1,00 dBTP; MP3 −0,98, Opus −1,09 dBTP (−0,44 / −0,69 dB kısılarak) |
| Boyut (61 dk) | FLAC 677 MB, MP3 320 147 MB, Opus 160 86 MB |

> **Kalite denetiminden sonra (aynı gün).** Bu tablodaki sayılar ilk miksin. Kalite denetimi
> (`kalite-denetimi.md`) iki önemli hata buldu ve düzeltti: Rubber Band seviyeyi parçaya göre
> 0,3–2,9 dB düşürüyordu ve gerçek tepe ölçeri başka ölçerlere göre 0,1–0,2 dB eksik okuyordu.
> Aynı parçalar ve planla yeniden üretilen miks: −14,03 LUFS (önce −15,56), parça gövdeleri
> −13,67 … −14,75 LUFS (önce −14,28 … −16,66), gerçek tepe ffmpeg'de −1,06 dBTP (önce −0,90).
> −101 ms ölçülen 1. geçiş artık +1,4 ms; öbür geçişler en çok 0,3 ms farkla aynı. 1. ve 3. geçiş yine
> de dinlenerek doğrulanmalı.

## Denemenin ortaya çıkardığı iki hata (düzeltildi)

1. **Hafif kayan faz → "değişken" ızgara** ("resize your mind", 126 BPM).
   - Güçlü bir giriş bölümü, katlamanın keskinlik ölçütünü periyot ekseninde düz bir platoya
     çeviriyordu ve seçilen periyot az da olsa yanlış oldu.
   - Bunun sonucunda bölüm fazları parça boyunca 0'dan −41 ms'ye doğrusal kaydı. Bu eğim
     (yaklaşık 366 s'de −41 ms, oran ≈ 1,1·10⁻⁴), tempo hatasının ~0,014 BPM olduğunu gösteriyor.
   - v6 parçayı "değişken" saydı, v7 sabit 126,000 BPM buldu (artık 0,95 ms).
   - **Düzeltme:** bölüm fazlarına doğru oturtuluyor. Eğim periyodu, kesişim fazı düzeltir
     (dev(t) = c + (P − per)/per · t).
2. **On altılık perküsyon vuruşu bastırıyordu.**
   - Bazı bölümlerde +P/4'teki (on altılık) bir perküsyon, ±P/4 penceresinde vuruşun kendisinden
     güçlüydü. Bu, 25 bölümün 6'sında 117 ms'lik sahte sapma üretti.
   - **Düzeltme:** bölüm fazına yalnız küresel fazın ±P/8 yakınında bakılıyor. Vuruş konumunda
     belirgin darbe olmayan bölümler (davulsuz aralar) atlanıyor; bunlar yarıdan fazlaysa parça
     sabit sayılmıyor.
   - İki durum için regresyon testi eklendi. Eski kod bu testte kalıyor, yenisi geçiyor.
     Değişken tempoyu reddetme testi de var.
   - Sentetik 16 parçalık test değişmedi: BPM hatası en çok 0,0002, faz en çok 0,11 ms,
     ölçü başı ve cümle başı 16/16.

## Hizalama: ne biliyoruz, ne bilmiyoruz?

Gerçek parçalarda "doğru cevap" (elle işaretlenmiş vuruşlar) yok. Bağımsız bir başvuru izleyiciyi
(Beat This!, ISMIR 2024) kurmak, oturumun otomatik izin denetimince engellendi. Bu yüzden iki
dolaylı ölçü kullanıldı:

- **Tam bant başlangıç zarflarının çapraz ilintisi** (otodj'nin raporladığı "hiza farkı"):
  9 geçiş ±4 ms içinde. Ancak bu ölçü, bir parça yarım vuruş kaymış olsa bile bir parçanın
  davulunu öbürünün hi-hat'iyle eşleyip yanıltıcı biçimde ~0 gösterebilir.
- **Bas davul atak fazı:** HPSS vurmalı bileşen, <120 Hz, ±P/8. Parçalar arasında −5 ile +31 ms
  arası değişiyor. Bu fark kısmen davul **biçiminden** kaynaklanır: uzun, "boom"lu bir davul
  yarım seviyesine geç ulaşır. Yani doğrudan hizalama hatası sayılamaz.

İki ölçü birbirini doğrulamadığı için kesin hüküm **dinlemeyle** verilmeli.

Şüpheli noktalar:
- **Geçiş 1 (Let's Fly → Der Schuffle Waffle Deep, −101 ms).** "Let's Fly" ritmik olarak
  belirsiz:
  - Tempogramda 110, 140 ve 185 BPM sırayla baskın çıkıyor.
  - Güçlü darbeleri vuruşun ±P/5'inde.
  - Bas davul fazının çeyrekler açıklığı 81 ms.
  - Bu parça büyük olasılıkla dört-dörtlük bir house parçası değil; böyle bir parçayla
    beatmatch'li karışım riskli.
  - **Öneri (henüz yapılmadı):** "ritim güveni" düşük parçalarda karışım yerine eko çıkışı
    ya da kısa geçiş kullanmak.
- **Geçiş 3 (Windfall → inside the blue tube, −21 ms).** Kulakla doğrulanmalı.
- **"Mikado" ve "Turn".** Vuruş/arka vuruş bas davul oranı 1,01 ve 0,89, yani belirsiz. Frekans
  bantları birbirini tutmuyor; yarım vuruş hatası olasılığı dışlanamıyor. `kontrol.mp3`'te
  dinlenmeli.

## Ton

Etiket yok, ton tahmini otodj'nin. Güven değerleri 0,13–0,90; 6 parça 0,4'ün altında. Bu
parçaların gerçek tonu bilinmediği için doğruluk ölçülemedi. Sentetik testte isabet 16'da 6'ydı.

## Dinleme dosyaları (depoda değil, oturumun geçici alanında)

- `gecisler.mp3` (12 dk): her geçişin 20 s öncesi → 15 s sonrası. Dizin `gecisler.txt`'de.
- `kontrol.mp3` (3 dk): her parçadan 8 ölçü. Tık = vuruş, tiz tık = ölçü başı, çan = cümle başı.
  Çan bir cümle değişiminde (yeni bölüm, davul girişi, zil) çalmıyorsa ölçü/cümle başı yanlıştır.
  Tıklar davulla aynı anda değilse vuruş fazı yanlıştır.
- `mix.mp3` / `mix.opus` / `mix.flac`: miksin tamamı.

## Parçalar ve lisansları

Miks bu parçaların bir uyarlamasıdır. Yalnız ticari olmayan kullanım içindir; NC-SA lisanslı
parçalar nedeniyle miks yalnız **CC BY-NC-SA** koşullarıyla paylaşılabilir.

| # | Sanatçı | Parça | Yayın | Lisans | Kaynak |
|---|---|---|---|---|---|
| 1 | Mathias Kaden | Turn | Various Artists - Celebration Compilation #2 [1bit 013] | [CC BY-NC-SA 2.5](http://creativecommons.org/licenses/by-nc-sa/2.5/) | [archive.org/details/1bit_013](https://archive.org/details/1bit_013) |
| 2 | Kiorda Däkin | Mikado | Various Artists - Celebration Compilation #2 [1bit 013] | [CC BY-NC-SA 2.5](http://creativecommons.org/licenses/by-nc-sa/2.5/) | [archive.org/details/1bit_013](https://archive.org/details/1bit_013) |
| 3 | Juno6 | Windfall | Juno6 - Ita est [1bit 017] | [CC BY-NC-SA 2.5](http://creativecommons.org/licenses/by-nc-sa/2.5/) | [archive.org/details/1bit_017](https://archive.org/details/1bit_017) |
| 4 | Sven Tasnadi | Der Schuffle Waffle Deep | Sven Tasnadi - Collected Works [1bit 022] | [CC BY-NC-SA 2.5](http://creativecommons.org/licenses/by-nc-sa/2.5/) | [archive.org/details/1bit_022](https://archive.org/details/1bit_022) |
| 5 | Sven Tasnadi | Some Kind of Sign | Sven Tasnadi - Collected Works [1bit 022] | [CC BY-NC-SA 2.5](http://creativecommons.org/licenses/by-nc-sa/2.5/) | [archive.org/details/1bit_022](https://archive.org/details/1bit_022) |
| 6 | Rezkar | inside the blue tube | [JON7NET019] Inside the Blue Tube | [CC BY-NC-SA 2.5](http://creativecommons.org/licenses/by-nc-sa/2.5/) | [archive.org/details/JON7NET019](https://archive.org/details/JON7NET019) |
| 7 | animatek | Miga 03 - Capibara Verde | Animatek - Capibara Tracks - [Miga03] | [CC BY-NC-SA 2.5](http://creativecommons.org/licenses/by-nc-sa/2.5/) | [archive.org/details/Miga03](https://archive.org/details/Miga03) |
| 8 | Oilboy's aftersun | Pushing us to the top | Oilboy's aftersun-Dream sun[onmp054] | [CC BY-NC 3.0](http://creativecommons.org/licenses/by-nc/3.0/) | [archive.org/details/onmp054](https://archive.org/details/onmp054) |
| 9 | max cavalerra | resize your mind | [nws0142] netwaves 04.28: new beats | [CC BY-NC-SA 3.0](http://creativecommons.org/licenses/by-nc-sa/3.0/) | [archive.org/details/nws142](https://archive.org/details/nws142) |
| 10 | Ozka | Plaisir | Aesthetik Label Showcase | [CC BY-NC-SA 3.0](http://creativecommons.org/licenses/by-nc-sa/3.0/) | [archive.org/details/1016AD](https://archive.org/details/1016AD) |
| 11 | DJ Toshio | Everything Is Gonna Be Allright | DJ Toshio - The Turntablist [bump027] | [CC BY-NC-SA 2.5](http://creativecommons.org/licenses/by-nc-sa/2.5/) | [archive.org/details/bump027](https://archive.org/details/bump027) |
| 12 | Vadz | Let's Fly | [dig018] Vadz - Mystique EP | [CC BY-NC 3.0](http://creativecommons.org/licenses/by-nc/3.0/) | [archive.org/details/dig018_mystique_ep](https://archive.org/details/dig018_mystique_ep) |

Miksin sırası: Let's Fly → Der Schuffle Waffle Deep → Windfall → inside the blue tube → Some Kind
of Sign → Mikado → Everything Is Gonna Be Allright → Plaisir → Capibara Verde → Pushing us to
the top → Turn → resize your mind. Enerji (set içinde 1–10 ölçeği) 1,0'dan başlıyor, 9. parçada 10'a çıkıyor, sonda 7,3'e iniyor.
