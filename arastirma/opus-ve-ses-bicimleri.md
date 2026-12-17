# Opus mu, MP3 mü, FLAC mı? otodj için ses biçimi kararı

*17 Aralık 2026. Soru: "Opus müzik dosyaları yapsak kalite bakımından daha iyi olmaz mı?" Bu
belge soruyu iki ayrı soruya böler: **girdi** (otodj'ye hangi dosyaları vermeli) ve **çıktı**
(miks hangi biçimde yazılmalı). Ölçümler bu depodaki otodj ile sentetik parçalar üzerinde
yapıldı; dinleme testleri literatürden alındı.*

## Kısa cevap

| Soru | Cevap |
|---|---|
| Elimdeki MP3'leri Opus'a çevirip otodj'ye vereyim mi? | **Hayır.** Kayıplı → kayıplı dönüştürme kaliteyi **düşürür** (kuşak kaybı). Elinizdeki **en iyi özgün** dosyayı verin: FLAC/WAV > yüksek bit hızlı MP3/AAC/Opus. otodj her dosyayı zaten 32 bit kayan noktaya çözüp öyle işliyor. |
| Miksin ana kopyası ne olsun? | **FLAC** (kayıpsız; bu testlerde 24 bit WAV'ın ~%65–70'i boyutta). Bu sürümle varsayılan budur. |
| Dinlemek/paylaşmak için küçük kopya? | **Opus 160 kbps** iyi bir seçim. Dinleme testlerinde Opus, düşük ve orta bit hızlarında MP3/AAC/Vorbis'ten iyi çıkıyor; yüksek bit hızlarında fark istatistiksel olarak kayboluyor. |
| Miksi bir DJ'e ya da CDJ'ye vereceğim? | **MP3 320 ya da FLAC/WAV.** rekordbox/CDJ ve Serato Opus çalmıyor. |

otodj'de: `--bicim flac,mp3,opus` (virgülle istediğiniz kadar biçim). Ayrıca `--opus-kbps` var
(varsayılan 160). Opus için 48 kHz'e yüksek kaliteli (soxr) örnekleme yapılır. Sınırlayıcı
artık **gerçek tepeyi (true-peak)** dinler. Kayıplı kopyalar kodlandıktan sonra çözülüp
ölçülür; tavanı aşarlarsa gerektiği kadar kısılıp yeniden kodlanır.

---

## 1. Kavramlar

- **Kayıpsız (lossless):** FLAC, WAV, AIFF, ALAC. Çözülen örnekler özgünle **birebir aynıdır**.
  FLAC yalnızca sıkıştırır; testte 24 bit WAV ile FLAC'ın çözülmüş örnekleri bit bit eşit çıktı.
- **Kayıplı / algısal (lossy, perceptual):** MP3, AAC, Vorbis, Opus. Kodlayıcı bir
  **psikoakustik modelle** duyulmayacağını tahmin ettiği bilgiyi atar. Atılanın yerine gelen
  kuantalama gürültüsü, maskeleme eşiğinin altına saklanmaya çalışılır.
- **Kalite nasıl ölçülür?** Fark sinyalinin enerjisi (SNR) algısal kaliteyi **göstermez**.
  Algısal kodlayıcı gürültüyü bilerek duyulmayacağı yere koyar. Asıl ölçüt kontrollü **dinleme
  testleridir**: ABX, ITU-R BS.1116, MUSHRA. Hydrogenaudio'nun uyarısıyla: bir dinleme testi
  "biçimleri" değil, *belirli kodlayıcı sürümlerini belirli bit hızlarında* karşılaştırır.

## 2. Dinleme testleri ne diyor?

- **2011, ~64 kbps, Hydrogenaudio:** 531 dinleyici, 30 örnek. ANOVA ortalamaları:
  - Opus 4,00
  - Apple HE-AAC 3,82
  - Nero HE-AAC 3,55
  - Vorbis 3,51
  - AAC-LC@48k (alt çapa) 1,66
- **2014, ~96 kbps, Kamedo2:**
  - Ayarlar: opusenc `--bitrate 96`, qaac `--cvbr 96`, aoTuV `-q2.2`, lame `-V5` (MP3 %29 daha fazla
    bit kullandı).
  - Sayfadaki özet: "Opus clear winner, Apple AAC second, Vorbis third, MP3 … tied to Vorbis".
  - Ortalamalar (ikincil özetten, daha az kesin): Opus 4,65, AAC 4,40, MP3 4,24, Vorbis 4,24.
- **Saydamlık (transparency):**
  - Xiph'in önerilen ayarlar sayfası müzik depolama için 96–128 kbps önerir; 128 kbps VBR Opus'u
    "pretty much transparent" diye niteler.
  - FFmpeg'in yüksek kaliteli ses rehberine göre varsayılan 96 kbps "çok yakın", ama gerçek
    saydamlık için "160+" gerekir.
  - Kişiye ve parçaya göre değişir; tek bir "saydam bit hızı" yoktur.
- **Sonuç:** Opus, aynı bit hızında eşit ya da daha iyi algısal kalite verir; bu yüzden **aynı
  kalite için daha küçük dosya** demektir. Yüksek bit hızlarında (≥192 kbps) MP3 320 / AAC 256
  ile farkın duyulması beklenmez. Bu bölgede biçim seçimi kaliteden çok **uyumluluk** sorusudur.

## 3. Kendi ölçümlerimiz

### 3a. Miksin kodlanması (otodj miksinden 10 dakikalık kesit, 44,1 kHz / 24 bit kaynak)

Bu tablodaki ana kopya **eski** sınırlayıcıyla yapıldı: örnek tepesi −1,00 dBFS, gerçek tepesi
**−0,03 dBTP**.

| Biçim | Gerçek bit hızı | MB / saat | Akış hızı | Çözülmüş gerçek tepe | Bant genişliği | Fark-SNR* |
|---|---|---|---|---|---|---|
| FLAC 24 bit | 1460 kbps | 657 | 44,1 kHz | −0,03 dBTP (aynı) | tam | ∞ (birebir) |
| MP3 320 CBR | 320 | 144 | 44,1 kHz | −0,13 | ~20 kHz | 26,9 dB |
| MP3 V0 | 261 | 117 | 44,1 kHz | −0,19 | tam | 29,2 dB |
| MP3 128 | 128 | 58 | 44,1 kHz | −0,26 | ~16,5 kHz | 19,9 dB |
| AAC 256 (ffmpeg yerleşik) | 282 | 127 | 44,1 kHz | −0,19 | tam | 28,9 dB |
| Opus 96 | 135 | 61 | 48 kHz | **+0,08** | 20 kHz | 19,0 dB |
| Opus 128 | 176 | 79 | 48 kHz | −0,13 | 20 kHz | 21,0 dB |
| Opus 160 | 217 | 98 | 48 kHz | −0,14 | 20 kHz | 22,7 dB |
| Opus 192 | 255 | 115 | 48 kHz | −0,13 | 20 kHz | 23,4 dB |
| Opus 256 | 330 | 149 | 48 kHz | −0,09 | 20 kHz | 24,1 dB |

\* Fark-SNR algısal kalite **değildir** (bkz. §1). Burada yalnız "ne kadar değişiklik var"ı ve
kuşak kaybını karşılaştırmak için verildi. Opus'un SNR'ının düşük çıkması daha kötü duyulduğu
anlamına gelmez.

Gözlemler:
- **Opus'un VBR'ı bu sentetik içerikte hedefin üstüne çıktı** (128 → 176, 160 → 217 kbps).
  Sentetik parçalar çok keskin geçişli ve tonal; libopus VBR zor içeriğe daha çok bit veriyor.
  Gerçek müzikte ortalama hedefe daha yakın olur.
- **Bant genişliği:** Opus tam bandı tasarım gereği 20 kHz'te keser. Bu, insan işitmesinin
  kabul edilen üst sınırıdır. MP3 320'de LAME ~20 kHz'te, MP3 128'de ~16,5 kHz'te kesiyor.
  Sonuncusu özellikle genç dinleyicilerin duyabildiği bir bölgedir.
- **Gecikme:** Hiçbir biçimde zaman kayması ölçülmedi (0 örnek). ffmpeg MP3 kodlayıcı gecikmesini
  ve Opus "pre-skip"ini doğru işliyor.
- **Kuşak kaybı (transcode):**

  | Zincir | Fark-SNR | Doğrudan kodlama |
  |---|---|---|
  | WAV → MP3 320 → Opus 160 | 22,5 dB | 22,7 dB |
  | WAV → MP3 128 → Opus 160 | **18,9 dB** | 22,7 dB |
  | WAV → Opus 128 → Opus 128 | **18,8 dB** | 21,0 dB |
  | WAV → MP3 320 → MP3 320 | 26,7 dB | 26,9 dB |

  Kötü bir kaynağı (MP3 128) yüksek bit hızlı Opus'a çevirmek kaybı geri getirmez: 16,5 kHz
  üstü zaten gitmiştir, MP3'ün gürültüsü de "müzik" sayılıp yeniden kodlanır. Aynı kodlayıcıdan
  ikinci kez geçmek de kayıp ekler. **Bu yüzden "MP3'lerimi Opus'a çevireyim" kaliteyi artırmaz.**

### 3b. Gerçek tepe sorunu ve düzeltmesi

Ölçüm iki şey gösterdi:
1. otodj'nin sınırlayıcısı yalnız **örnek tepesine** bakıyordu. Örnekler −1 dBFS'deyken
   örnekler arası sinyal −0,03 dBTP'ye çıkıyordu.
2. Kayıplı kodlama tepeyi **daha da yükseltiyor.** Yeni sınırlayıcıyla ana kopya tam
   **−1,00 dBTP** olduğu halde 26,5 dakikalık miksin çözülmüş tepeleri şöyle çıktı:

| Kopya (ek düzeltme olmadan) | Boyut | Çözülmüş gerçek tepe |
|---|---|---|
| FLAC | 272,4 MB | −1,00 dBTP |
| MP3 320 | 63,6 MB | −0,62 dBTP |
| Opus 160 | 41,8 MB | −0,58 dBTP |
| Opus 96 | 26,0 MB | **+0,32 dBTP** (örnek tepesi +0,31 dBFS: tam sayıya çevrilince **kırpılır**) |
| AAC 256 (ffmpeg) | 53,8 MB | **+0,39 dBTP** |

Bu, AES TD1004'ün ve Spotify'ın kayıplı kodlama için −1 dBTP tavanı önermesinin nedenidir. Düşük
bit hızlarında −1 dB'nin bile yetmeyebileceği bilinir; EBU dağıtım önerileri ve Sound On Sound
−3 dBTP'yi anar. otodj'deki çözüm iki adımlı:
- **Gerçek tepe sınırlayıcı:** algılama aşırı örneklenmiş sinyalde yapılır (ITU-R BS.1770-4
  yöntemi), yani tavan artık dBTP. Testte tavanı en çok 0,0009 dB aştı; bu da sonda düzeltiliyor.
  Not: ilk sürüm tek aşamalı 4x ölçer kullanıyordu. Kalite denetiminde 61 dakikalık gerçek miks
  ideal bant sınırlı aradeğerle −0,81 dBTP çıktı (ffmpeg −0,90), yani 4x ölçer tepeyi ~0,2 dB
  eksik okuyordu. Artık ölçer iki aşamalı: hızlı 4x tarama, tavana yakın yerlerde 16x hassas
  ölçüm. Sınırlayıcı tavanın 0,1 dB altını hedefliyor (ölçerler arası fark payı; bkz.
  `kalite-denetimi.md`).
- **Denetimli kayıplı kodlama:** kopya kodlanır, çözülür ve gerçek tepesi ölçülür. Tavanı
  aşıyorsa fark kadar kısılıp yeniden kodlanır. 26,5 dakikalık miksteki sonuç (eski 4x ölçerle;
  güncel sonuçlar `kalite-denetimi.md`'de):
  - MP3 320: −0,43 dB kısıldı → −1,04 dBTP
  - Opus 160: −0,68 dB kısıldı → −0,96 dBTP

  Bedeli: kayıplı biçim başına bir çözme ve en çok iki kodlama daha. Biçimler paralel kodlanıyor;
  26,5 dakikalık miks için toplam ~2 dakika ek süre.

### 3c. Kayıplı girdi analizi bozar mı?

6 sentetik parça (121–129 BPM) her biçime kodlanıp yeniden analiz edildi. Karşılaştırma ölçütü
WAV'ın analizi.

| Biçim | BPM farkı (en çok) | Vuruş fazı farkı (en çok) | Downbeat | Cümle | Ton | LUFS farkı (en çok) |
|---|---|---|---|---|---|---|
| MP3 128 | 0,0000 | 0,22 ms | 6/6 | 6/6 | 6/6 | 0,53 dB |
| MP3 320 | 0,0000 | 0,04 ms | 6/6 | 6/6 | 6/6 | 0,04 dB |
| AAC 256 | 0,0001 | 0,17 ms | 6/6 | 6/6 | 6/6 | 0,03 dB |
| Opus 64 | 0,0001 | 0,36 ms | 6/6 | 6/6 | 6/6 | 0,04 dB |
| Opus 96 | 0,0001 | 0,32 ms | 6/6 | 6/6 | 6/6 | 0,04 dB |
| Opus 160 | 0,0001 | 0,29 ms | 6/6 | 6/6 | 6/6 | 0,04 dB |

**Dürüst not:** Bu tablo düzeltmeden *sonraki* sonuçtur. İlk denemede Opus 64'te 2, Opus 96'da 1
parçanın ölçü başı ve cümlesi bir vuruş kaydı. İnceleyince suç Opus'un değil **otodj'nin**
çıktı:
- librosa'nın vuruş izleyicisi tempoyu kaba bir değere (129,2 BPM) kilitleyip parça boyunca
  kayıyordu.
- otodj'nin doğrusal uydurması bu kaymayı "değişken tempo" sanıp yanlış ızgara kuruyordu.
- Kodlamadaki çok küçük değişiklikler bu kırılgan yolu tetikledi.

Düzeltme: sabit tempo için periyot ve faz artık başlangıç zarfı **katlanarak** (comb/folding)
bulunuyor. Parça 32 vuruşluk bölümlere ayrılıyor; bölümlerin %85'i küresel fazdan ±15 ms
içindeyse ızgara sabit kabul ediliyor. 16 sentetik parçalık testin sonucu: BPM hatası en çok
0,0002, faz hatası (medyan) en çok 0,11 ms, downbeat 16/16, cümle 16/16.

Sonuç: Kayıplı girdi (makul bit hızında) analizi anlamlı biçimde bozmuyor. LUFS'ta MP3 128'in
0,5 dB sapması, yüksek frekansları kesmesinden geliyor.

## 4. DJ ekipmanı ve yazılım uyumluluğu

| Yazılım / cihaz | Opus | Kaynak |
|---|---|---|
| rekordbox / CDJ / XDJ | ✘ (desteklenen: MP3, AAC, WAV, AIFF, FLAC, ALAC) | rekordbox SSS, XDJ-1000MK2 kılavuzu |
| Serato DJ Pro | ✘ OGG listede, ama bir kullanıcı raporuna göre yalnız Vorbis | Serato desteklenen dosyalar + forum |
| Traktor | ✘ (toplulukta istek konusu) | NI topluluk forumu |
| djay | ✘ (toplulukta istek konusu) | Algoriddim topluluk forumu |
| VirtualDJ | ~ resmî liste bulunamadı; bir kullanıcıya göre çalıyor ama tarayıcı listesine elle eklenmesi gerekiyor | VirtualDJ forumu |
| Mixxx | ✔ libopusfile ile | Mixxx kaynak kodu, Launchpad |

## 5. Örnekleme hızı

Opus kodlayıcısı yalnız 8/12/16/24/48 kHz kabul eder. 44,1 kHz bir kaynak kodlamadan önce
48 kHz'e örneklenir; Ogg Opus başlığı özgün hızı yalnız bilgi olarak saklar. otodj'de bu yüzden:

- `--sr` verilmezse kaynak dosyaların **çoğunluğunun ailesi** seçilir: 44,1 kHz ya da 48 kHz.
  Böylece çoğu dosya yüklenirken hiç yeniden örneklenmez.
- Opus kopyası 48 kHz'e **soxr** (en yüksek hassasiyet) ile örneklenir. ffmpeg'de soxr yoksa
  yerleşik örnekleyici kullanılır.

## 6. Karar tablosu

| Senaryo | Öneri |
|---|---|
| otodj'ye kaynak vermek | Elinizdeki en iyi özgün: FLAC/WAV, yoksa MP3 320/AAC 256. **Dönüştürmeyin.** |
| Miksi arşivlemek / yeniden düzenlemek | FLAC (varsayılan) |
| Telefonda dinlemek, mesajla göndermek | Opus 128–160 (`--bicim flac,opus`) |
| Mixcloud/SoundCloud'a yüklemek | Kayıpsız ya da en yüksek kalite yükleyin; servis kendisi yeniden kodlar (kuşak kaybını azaltır) |
| CDJ / rekordbox / Serato ile çalmak | MP3 320 ya da FLAC/WAV |

## Kaynaklar

- Hydrogenaudio wiki — Opus: <https://wiki.hydrogenaud.io/?title=Opus>
- Hydrogenaudio 64 kbps çoklu biçim dinleme testi (2011): <https://listening-tests.hydrogenaudio.org/igorc/results.html>
- Kamedo2, 96 kbps dinleme testi (2014): <http://listening-test.coresv.net/results.htm>
- Xiph — Opus Recommended Settings: <https://wiki.xiph.org/Opus_Recommended_Settings>
- FFmpeg wiki — Encode/HighQualityAudio: <https://trac.ffmpeg.org/wiki/Encode/HighQualityAudio>
- Opus, 44,1 kHz örnekleme (Xiph posta listesi, 2012): <https://lists.xiph.org/pipermail/opus/2012-October/001789.html>; Mozilla hata kaydı 922247: <https://bugzilla.mozilla.org/show_bug.cgi?id=922247>
- Spotify — Loudness normalization: <https://artists.spotify.com/help/article/loudness-normalization>
- AES TD1004 özeti (resmî olmayan kopya, Scribd): <https://www.scribd.com/document/440898812/AESTD1004-1-15-10-pdf>; Radio World: <https://www.radioworld.com/?p=95793>
- Sound On Sound (true-peak ve kayıplı kodlama): <https://www.soundonsound.com/node/4920355>
- rekordbox SSS: <https://rekordbox.com/en/support/faq/v7/>; Pioneer DJ XDJ-1000MK2 kılavuzu: <https://docs.pioneerdj.com/Manuals/XDJ_1000MK2_DRI1396A_manual/?Page=3>
- Serato desteklenen dosya türleri: <https://support.serato.com/hc/en-us/articles/228119608-Supported-File-Types>; Serato forum: <https://serato.com/forum/discussion/1496873>
- NI topluluğu — Opus desteği: <https://community.native-instruments.com/discussion/44512/opus-file-format-support>
- Algoriddim topluluğu — Opus isteği: <https://community.algoriddim.com/t/add-opus-codec-support/37296>
- VirtualDJ forumu — Opus dosyaları: <https://virtualdj.com/forums/229736/General_Discussion/Opus_Files_-_Cannot_find..html>
- Mixxx Opus desteği (Launchpad): <https://bugs.launchpad.net/bugs/1530236>
