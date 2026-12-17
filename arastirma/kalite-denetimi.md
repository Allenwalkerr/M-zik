# otodj — kalite denetimi (17 Aralık 2026)

Denetim, gerçek müzik denemesinde (12 Creative Commons parça, 61 dakikalık miks; bkz.
`gercek-muzik-denemesi.md`) üretilen dosyalar ve programın kodu üzerinde yapıldı. Her bulgu ölçüme
dayanıyor. Düzeltilenler için düzeltmeden önce ve sonra aynı ölçüm tekrarlandı. Her düzeltmeye bir
regresyon testi eklendi; testlerin eski kodda ne yaptığı en sonda yazıyor.

## Yöntem

| Alan | Nasıl ölçüldü |
|---|---|
| Ses yüksekliği | Bağımsız ölçer: ffmpeg `ebur128` (100 ms kare günlüğü) ve `loudnorm`. Parça gövdeleri (geçişler hariç) ve geçişler ayrı ayrı. |
| Gerçek tepe | 4x/8x/16x/32x aşırı örnekleme, farklı süzgeçler, ideal bant sınırlı (FFT) aradeğer ve ffmpeg karşılaştırıldı. |
| Sınırlayıcı | Miks aynı plandan yeniden üretildi; sınırlayıcıdan önceki ve sonraki sinyal örnek örnek bölünerek kazanç azaltımı (GR) çıkarıldı. |
| Tekrarlanabilirlik | Yeniden üretilen miks, diskteki `mix.flac` ile örnek örnek karşılaştırıldı. |
| Esnetme | Rubber Band tek parça üzerinde ayrı denendi: seviye, oktav bantları, L/R ilintisi, vuruşlarda geçici (transient) keskinliği, vuruş hizası. |
| Çıktı biçimleri | FLAC/MP3/Opus çözülmüş uzunluk, örnek kayması, kazanç, SNR; CUE zamanları. |
| Sessizlik | Miksteki M < −30 LUFS bölgeleri bulunup kaynak parçadaki karşılıklarıyla karşılaştırıldı. |
| Kod ve uç durumlar | Kod satır satır okundu. Mono, 48 kHz, 6 kanal, Türkçe karakterli ad, bozuk, sessiz, 6 saniyelik, ritimsiz dosyalar; BOM'lu / `file://` / cp1254 çalma listeleri; 96 kHz; geçersiz bit hızı; kopya dosyalar ile program çalıştırıldı. |

## Bulgular

| # | Önem | Bulgu | Durum |
|---|---|---|---|
| 1 | **Yüksek** | Rubber Band seviyeyi parçaya göre 0,3–2,9 dB düşürüyordu; miks hedefin 1,5 dB altında kaldı | Düzeltildi |
| 2 | Orta | Rubber Band R3 stereo kanalları ayrı işleyip mono uyumunu bozuyordu | Düzeltildi |
| 3 | Orta | Gerçek tepe tavanı (−1 dBTP) bağımsız ölçerlere göre 0,1–0,2 dB aşılıyordu (ffmpeg −0,90, ideal −0,81 dBTP); kayıplı kopya denetimi tavanı 0,05 dB aşmaya izin veriyordu (ilk denemede MP3 −0,98 dBTP) | Düzeltildi |
| 4 | Düşük | Akış hâlinde tepe ölçümünde parça sınırı kenar etkisi | Düzeltildi |
| 5 | Düşük | 30 saniyeden kısa dosyalar mikse giriyordu (6 s'lik kesit 2 s çaldı) | Düzeltildi |
| 6 | Düşük | Aynı dosyanın kopyaları miksi aynı parçayı iki kez çaldırıyordu | Düzeltildi |
| 7 | Düşük | Çalma listesi: BOM'lu UTF-8'de ilk satır kayboluyor, `file://` adresleri ve cp1254 adlar okunmuyor, bulunamayanlar sessizce atlanıyor | Düzeltildi |
| 8 | Düşük | Geçersiz `--opus-kbps` "kodlayıcı yok" diye yanıltıcı ileti veriyordu; ffmpeg hataları çok satırlıydı | Düzeltildi |
| 9 | Düşük | Kayıplı kopya üç denemede de tavanı aşarsa, rapordaki kısma dosyaya uygulanandan farklıydı (sahte durumda −1,10 yerine −1,65 dB) ve uyarı yoktu | Düzeltildi |
| 10 | Açık | Ritimsiz (davulsuz) bir parça "80 BPM, değişken ızgara" sayılıp mikse alınıyor | Öneri |
| 11 | Gözlem | Sessiz bölgelerin hepsi kaynak parçalarda da var; miksin sonunda son parçanın kendi 7,6 s'lik sönümü duruyor | Değişiklik yok |

**Sonradan eklenen not.** Bu denetimden sonra bağımsız bir vuruş izleyiciyle (beat_this)
karşılaştırma yapıldı; bkz. `bagimsiz-vurus-karsilastirmasi.md`. İki hata daha bulunup
düzeltildi (analiz sürümü 8):
- 12 parçanın 3'ünde ızgara arka vuruştaydı. Bu miksin 6, 8, 9 ve 11. geçişlerinde davullar yarım
  vuruş kayık çalıyordu.
- Ölçü başı çoğu parçada bir vuruş kayıktı.

Aşağıdaki "ölçülen hiza farkı" değerleri yarım vuruş hatasını göremez; o belgede açıklanıyor.

### 1. Rubber Band seviye kaybı

**Belirti.**
- Parça gövdeleri −14 LUFS hedefi yerine −14,28 ile −16,66 LUFS arasındaydı; parçalar arası yayılım 2,38 LU.
- Miksin tümü −15,56 LUFS çıktı.
- Kaynak dosyaların ses yüksekliği ffmpeg ile ayrıca ölçüldü; otodj'nin analiz değerleriyle 0,1 dB içinde aynı. Yani ölçüm hatası yok.

**Neden arandı.**
1. Sınırlayıcı değil: gövdelerde ortalama güç kaybı en çok 0,14 dB.
2. Esnetme ayrıca denendi:
   - Aynı parçalarda basit yeniden örnekleme seviyeyi ±0,06 dB içinde korudu.
   - Rubber Band 0,35–2,73 dB düşürdü.
3. Girdi 0,9 dB kısıldığında Rubber Band'in çıkışı yine aynı seviyede kaldı.

**Kök neden.** Rubber Band komut satırı aracı çıktıda 1,0'ı aşan bir örnek görünce işi baştan başlatıyor ve her seferinde kazancı düşürüyor. Araç bunu şöyle bildiriyor: "Clipping detected … restarting with reduced gain". `-q` seçeneği bu notu gizliyordu. Bir parçada dört kez yeniden başlayıp kazancı 0,79'a (−2,1 dB) indirdi. `--ignore-clipping` çözüm değil, çünkü bu kez çıkış 1,0'da sert kırpılıyor (çıkış tepesi tam 0,00 dBFS).

**Düzeltme.**
- Girdi esnetmeden önce −6 dBFS tepeye kısılıyor; R3 tepeleri ~2 dB yükseltebildiği için bu pay bırakıldı. Kazanç çıkışta geri veriliyor.
- R3'ün kendi küçük kaybı (~0,3 dB) için esnetilmiş parçanın ses yüksekliği kaynak bölümle yeniden eşitleniyor.
  Bu eşitleme her esnetme yönteminde yapılıyor. Sentetik test parçasında eski kod hedeften Rubber
  Band'de 0,42, WSOLA'da 0,31, yeniden örneklemede 0,14 dB sapıyordu; şimdi üçü de 0,1 dB içinde.

**Sonuç (aynı 12 parça, aynı plan, son kod).**

| | Önce | Sonra |
|---|---|---|
| Miksin tümü (ffmpeg loudnorm) | −15,56 LUFS | −14,03 LUFS |
| Parça gövdeleri (ffmpeg ebur128) | −14,28 … −16,66 | −13,67 … −14,75 |
| Parçalar arası yayılım | 2,38 LU | 1,08 LU |

Hedefin biraz altında kalan iki parça (Turn −14,75, Miga −14,64) kaynağı tavanı aşan parçalar: gerçek tepeleri +3,77 ve +0,77 dBTP. Bunlarda sınırlayıcı çalışıyor; bu beklenen bir durum.

### 2. Stereo ve mono uyumu

R3'ün varsayılan ayarı sol ve sağ kanalı ayrı işliyor. Ölçülen L/R ilintisi:

| Parça | Kaynak | R3 varsayılan | `--centre-focus` |
|---|---|---|---|
| Pushing us to the top | 0,982 | 0,924 | 0,983 |
| Let's Fly | 0,835 | 0,746 | 0,840 |

`--centre-focus` ile ilinti korunuyor. Vuruş keskinliği aynı ya da biraz daha iyi: Pushing'de 0,844× yerine 0,848×, Let's Fly'da 0,892× yerine 0,919×. Vuruş hizası değişmedi.

Kulüplerde ses sistemleri çoğu zaman mono toplar, bu yüzden bu fark önemli.

### 3. Gerçek tepe tavanı

Sınırlayıcı kendi ölçerine göre tavanı kusursuz tutar, ama sinyali o ölçerin "kör noktasına" kadar iter. İlk sürüm scipy'nin varsayılan süzgeciyle 4x ölçüyordu. Aynı dosya (ilk miks) farklı ölçerlerde şöyle okundu:

| Ölçer | İlk miks |
|---|---|
| otodj 4x (scipy varsayılan) | −1,00 dBTP |
| 8x Kaiser β=10 | −0,93 dBTP |
| ffmpeg loudnorm | −0,90 dBTP |
| ideal bant sınırlı (FFT, 32x) | −0,81 dBTP |

Yalnız süzgeci değiştirmek kör noktayı kaydırdı: Kaiser β=10'lu 8x ölçerle sınırlanan miks ffmpeg'de −0,79 okundu.

**Düzeltme 1: iki aşamalı ölçer.**
- Her yer hızlı bir 4x taramayla ölçülüyor.
- Tavana 1 dB yaklaşan bloklar uzun, ~20 kHz'e kadar düz bir süzgeçle (16x, Kaiser β=8, ±32 örnek) yeniden ölçülüyor.
- Hızlı tarama gerçek miksin sıcak bölgelerinde tepeyi 0,07–0,2 dB eksik okudu; 1 dB'lik pay bunu rahatça kapsıyor.

**Ölçerler arasında kalan fark.** Tavanı tam −1,00 dBTP'ye ayarlanmış bu ölçerle üretilen miks ffmpeg
loudnorm'da −0,96 okundu. Farkın kaynağını bulmak için ffmpeg'in gerçek tepe yolu taklit edildi:
sinyal swr ile 192 kHz'e yükseltilip en büyük örnek alındı. Bu taklit −0,955 dBTP verdi. ffmpeg'in en
yüksek okuduğu 10 bölge üç ölçerle karşılaştırıldı (ilk dördü):

| Bölge | ffmpeg (swr 192 kHz) | otodj 16x | ideal bant sınırlı (FFT, 32x) |
|---|---|---|---|
| 42:34,5 | −0,955 | −1,001 | −1,017 |
| 43:01,2 | −0,961 | −1,001 | −1,007 |
| 41:43,9 | −0,962 | −1,001 | −1,078 |
| 40:57,8 | −0,969 | −1,001 | −0,996 |

- 10 bölgenin hepsinde ffmpeg idealden 0,03–0,12 dB yüksek okuyor. Bu fazla ideal bant sınırlı
  sinyalde yok; büyük olasılıkla ölçerin aradeğer süzgecinden geliyor. Aynı bölgede kesimi tam
  Nyquist'te olan 64x Kaiser β=9 süzgeç −0,953 okudu (ffmpeg'e çok yakın); kesim Nyquist'in %97'sine
  çekilince −0,971.
- otodj'nin hassas ölçeri idealden en çok 0,005 dB düşük okudu (40:57,8); öbür dokuz bölgede eşit
  ya da yüksek okudu, yani temkinli tarafta.

**Düzeltme 2: ölçer payı.** Sınırlayıcı artık tavanın 0,1 dB altını hedefliyor. Böylece ffmpeg gibi
biraz yüksek okuyan ölçerler de tavanın altını görüyor. Bedeli yalnız tepelerde 0,1 dB; miksin ses
yüksekliği −14,01'den −14,03 LUFS'a indi.

**Düzeltme 3: kayıplı kopyalar.** Eski denetim, kopyanın tepesi tavanı 0,05 dB'den az aşıyorsa onu
kabul ediyordu; ilk denemedeki MP3 bu yüzden −0,98 dBTP kaldı. Şimdi kabul sınırı tavanın kendisi.
Aşan kopya, tepesi tavanın 0,1 dB altına inecek kadar kısılıp yeniden kodlanıyor. Kayıplı
kopyalarda ölçer payı gerekmiyor, çünkü ölçerler arası fark Nyquist yakınındaki içerikten geliyor ve
kayıplı kodlayıcılar orayı kesiyor. Yeni ölçerle ölçülen beş kopyada ffmpeg tepeyi otodj ile aynı ya da daha
düşük okudu (en büyük fark: Opus'ta otodj −1,024, ffmpeg yolu −1,032, ideal −1,024 dBTP).

Bir ara sürümde kabul sınırı tavan − 0,05 dB yapıldı. Bu, 61 dakikalık mikste Opus'u üç kez
kodlattı; o çalıştırma 709 s sürdü. Ölçüm: Opus'ta tepe kazançla doğrusal değişmiyor; −0,747 dB
kısma tepeyi beklenen −1,10 yerine −1,024 dBTP'ye indirdi, bu yüzden ara sürüm üçüncü bir tur
yaptı. Her tur, 61 dakika için yaklaşık 85–90 s kodlama ve 45–60 s ölçüm sürüyor; yani gereksiz tur
~150 s ekliyordu.

Sonuçlar "Son doğrulama" bölümünde.

### 4–9. Küçük düzeltmeler

- **Akış hâlinde tepe ölçümü.**
  - Sorun: her 2M örneklik parçanın sonunda süzgeç sağda sıfır görüyordu.
  - Düzeltme: son 64 örnek bir sonraki parçada bağlamıyla ölçülüyor.
  - Test: 10–2500 örnek uzunluklarda, parça sınırları dahil, bellekteki ölçümle birebir aynı.
- **Kısa dosyalar.** 30 saniyeden kısa dosyalar miksten çıkarılıyor ve nedeni yazılıyor.
- **Kopya dosyalar.** İçeriği birebir aynı dosyalar (SHA-1) bir kez sayılıyor. Kopyası atlanıp ekrana yazılıyor; ayrıca iki kez analiz edilmiyor.
- **Çalma listeleri.**
  - UTF-8 (BOM'lu ya da BOM'suz) ve cp1254 okunuyor.
  - `file://` adresleri çözülüyor (yerel yollar, Windows sürücü harfi ve ağ paylaşımı).
  - Listede olup bulunamayan dosyalar ekrana yazılıyor.
- **İletiler.**
  - ffmpeg hataları tek satıra indirildi. Örnek: "ffmpeg dosyayı çözemedi (Invalid data found …)".
  - Kodlama hatasında ffmpeg'in gerçek nedeni yazılıyor.
  - `--opus-kbps` 6–510 ve `--sr` 8000–192000 aralığında denetleniyor.
- **Kayıplı kopya denetiminin son denemesi.** Kodlama üç denemede de tavanın altına inmezse döngü,
  son dosyayı kodladıktan sonra kazancı bir kez daha değiştiriyordu; rapordaki kısma dosyadakiyle
  uyuşmuyordu. Şimdi son denemede kazanç değişmiyor ve ekrana uyarı yazılıyor.

## Son doğrulama

Aynı 12 parça, aynı analiz ve plan, son kodla baştan miks edildi; tüm ölçümler tekrarlandı.

| Ölçüm | İlk miks (eski kod) | Son miks |
|---|---|---|
| Miks ses yüksekliği (ffmpeg loudnorm) | −15,56 LUFS | −14,03 LUFS |
| Ses yüksekliği aralığı (LRA) | 4,6 LU | 3,5 LU |
| Parça gövdeleri | −14,28 … −16,66 LUFS | −13,67 … −14,75 LUFS |
| Gerçek tepe, otodj | −1,00 dBTP | −1,10 dBTP |
| Gerçek tepe, ffmpeg (FLAC) | −0,90 dBTP | −1,06 dBTP |
| Gerçek tepe, ideal FFT (en sıcak 10 bölgenin en yükseği) | −0,81 dBTP | −1,096 dBTP |
| MP3 320, ffmpeg gerçek tepe | −0,9 dBTP | −1,14 dBTP (otodj −1,12; −0,49 dB kısıldı) |
| Opus 160, ffmpeg gerçek tepe | −1,1 dBTP | −1,03 dBTP (otodj −1,02; −0,75 dB kısıldı) |
| 1. geçişte ölçülen hiza farkı | −100,8 ms | +1,4 ms |
| Öbür 10 geçiş | | en çok 0,3 ms farkla aynı (3. geçiş −21,1 → −20,8 ms) |
| Analiz + miks + FLAC/MP3/Opus süresi | 623 s | 607 s |

MP3 ve Opus kopyalarının ses yüksekliği (−14,52 ve −14,78 LUFS) FLAC'tan, kodlamadan önceki kısma
kadar düşük; bu, tepe denetiminin beklenen bedeli. İlk mikste de kopyalar FLAC'tan 0,5–0,7 LU
düşüktü.

Son kodla iki tam çalıştırma yapıldı (yalnız kayıplı kabul sınırı farklı). FLAC çıktıları bit
düzeyinde aynı çıktı (çözülmüş MD5 aynı); planlar yalnız Opus'un kodlama bilgisinde ayrıldı. Süre
çalıştırmadan çalıştırmaya oynuyor: aynı sayıda kodlamayla bir ara çalıştırma 478 s sürdü. Bu fark
ayrıca incelenmedi.

## Sorunsuz bulunanlar

- **Tekrarlanabilirlik.** Aynı plandan yeniden üretilen miks, `mix.flac` ile en çok 1 LSB (24 bit) farklı: −138,5 dB.
- **Çıktı biçimleri.**
  - FLAC, MP3 ve Opus aynı örnek sayısına çözülüyor; aralarında kayma yok. MP3'te kodlayıcı gecikmesi ve dolgu, Opus'ta ön atlama doğru işleniyor.
  - Bu yüzden CUE zamanları her biçimde geçerli.
  - FLAC'a göre SNR: MP3 320'de 28,6–32,3 dB, Opus 160'ta 22,8–23,7 dB (kodlamadan önceki kısma hesaba katılarak).
- **Sessizlik.**
  - Miksteki tüm sessiz anlar (M < −30 LUFS) kaynak parçalarda da var; bunlar molalar.
  - Miksleme yeni boşluk eklemedi.
  - Başta Let's Fly'ın kendi 2,5 s'lik boşluğu, sonda son parçanın 7,6 s'lik sönümü duruyor.
- **Geçişler.**
  - Geçiş içi ses yüksekliği komşu 30 saniyelere göre −1,7 ile +0,7 LU arasında. Belirgin bir tümsek yok.
  - En büyük çukur (−1,7 LU) gelen parçanın seyrek girişinden kaynaklanıyor.
- **Sınırlayıcı (ilk sürümde).**
  - Zamanın %4,6'sında GR > 0,1 dB, %0,3'ünde > 1 dB. En çok 3,8 dB, Turn'e giren geçişte.
  - Gövdelerde ortalama kayıp ≤ 0,14 dB.
- **Uç durumlar.**
  - Mono, 48 kHz FLAC, 6 kanallı WAV (ffmpeg stereo'ya indiriyor) ve Türkçe karakterli/boşluklu adlar sorunsuz.
  - Bozuk ve sessiz dosyalar nedeni yazılarak atlanıyor.
  - `--sr 96000` ile MP3 yazılabiliyor.

## Açık kalanlar ve öneriler

- **Ritim güveni.**
  - Davulsuz bir ambiyans parçası "80,01 BPM, değişken ızgara, ızgara artığı 111 ms" olarak kabul edildi.
  - Tempo tutmadığı için eko ile geçildi; ama tempo tutsaydı sahte bir ızgarayla karıştırılabilirdi.
  - Öneri: vuruş anlarındaki başlangıç zarfının ortalamaya oranından (gerçek parçalarda 4,3–8,3) bir ritim güveni çıkarmak. Düşük güvenli parçalarda vuruş eşleme yerine düz bir geçiş kullanmak.
- **1. geçişin hizası.**
  - Bu geçiş için ölçülen hiza farkı düzeltmelerden sonra −100,8 ms'den +1,4 ms'ye döndü. Diğer on geçiş en çok 0,3 ms farkla aynı kaldı.
  - Muhtemel açıklama: en çok esnetilen parça Let's Fly'dı (%7,2). R3'ün kanalları ayrı işlemesi ortadaki (L+R) vuruşları bulandırıyor ve tam bant çapraz ilinti yanlış tepeye kayıyordu.
  - Bu kanıtlanmadı; geçiş dinlenerek doğrulanmalı.
- **3. geçiş.** −20,8 ms ile tutarlı biçimde ayrı duruyor. Dinlenerek doğrulanmalı.
- **Esnetmenin vuruş keskinliğine etkisi.**
  - R3 vuruşlardaki başlangıç zarfı tepesini kaynağa göre 0,85–0,97× yapıyor; geçici sesler biraz yumuşuyor.
  - Bu, faz vokoderi tabanlı esnetmenin bilinen bir bedeli.
  - Esnetme oranı küçükse (%1 altı) resample kipi (perde ±%1 değişir) bir seçenek olabilir.
- **Baştaki/sondaki sessizlik.** Kırpılmıyor. İstenirse son parçanın sönümü −60 LUFS altında kesilebilir.

## Testler

Testler 37'den 51'e çıktı; 51'i de geçiyor. 14 yeni test, bir önceki commit'in koduyla ayrıca çalıştırıldı:

| Eski kodda | Sayı | Testler |
|---|---|---|
| Hatayı yakalayıp başarısız | 11 | BOM'lu/`file://`/cp1254 çalma listesi; bulunamayan liste öğesi uyarısı; tek satırlık ffmpeg iletisi; örnekler arası tepe (eski ölçer 0,104 dB eksik okudu); Rubber Band seviyesi (eski kod −2,91 dB); Rubber Band stereo ilintisi (eski kod 0,978 → 0,942); esnetme sonrası ses yüksekliği × 3 yöntem (sapma 0,42 / 0,31 / 0,14 dB); kopya dosya; kayıplı denetimin son denemesi |
| Eski kodda olmayan işlev (içe aktarma hatası) | 2 | `--opus-kbps`/`--sr` denetimi; 30 s'den kısa parça |
| Eski kodda da geçen koruma testi | 1 | akış hâlinde gerçek tepe, parça sınırları dahil |

Ayrıca iki eski test sıkılaştırıldı: sınırlayıcı çıkışı ≤ tavan − 0,1 dB; denetlenmiş kayıplı
kopya ≤ tavan (eski test 0,05 dB aşmaya izin veriyordu).
