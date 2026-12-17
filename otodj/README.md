# otodj — otomatik DJ

Bir klasördeki müzik dosyalarını alır, her parçayı analiz eder, birbirine uyan bir sıraya koyar
ve vuruşları eşlenmiş, bas takaslı geçişlerle **tek, kesintisiz bir miks dosyası** üretir.
Yanına çalma listesi (tracklist), CUE dosyası ve ayrıntılı plan da yazar.

```
otodj miksle ~/Muzik/parti -o ~/Muzik/parti_miks
```

Çıktı klasöründe şunlar oluşur:

| Dosya | İçerik |
|---|---|
| `mix.wav` / `mix.mp3` | Miksin kendisi (24 bit WAV ve/veya 320 kbps MP3) |
| `tracklist.txt` | Sıra, başlangıç zamanları, BPM, ton (Camelot), enerji, her geçişin türü ve ölçülen hizası |
| `mix.cue` | Oynatıcılarda parça atlamak için CUE dosyası |
| `plan.json` | Her geçişin vuruş dizinleri, tempoları ve zamanları |
| `analiz.json` | Parça analizlerinin önbelleği; aynı dosyalar ikinci kez analiz edilmez |

Program canlı çalmaz, çevrimdışı çalışır: önce bütün seti planlar, sonra sese döker. Ön dinleme,
canlı müdahale ya da MIDI kontrol yoktur.

---

## Kurulum

1. **Python 3.10 veya üstü** gerekir.
2. **ffmpeg** gerekir: MP3, M4A ve AAC dosyalarını okumak ve MP3 yazmak için.
3. **Rubber Band** (komut satırı aracı) kurmanız önerilir: perdeyi koruyarak en kaliteli tempo
   esnetmeyi o yapar. Kurulu değilse program kendiliğinden yerleşik WSOLA yöntemine geçer.

| Sistem | Kurulum |
|---|---|
| macOS (Homebrew) | `brew install ffmpeg rubberband` |
| Debian/Ubuntu | `sudo apt install ffmpeg rubberband-cli` |
| Windows | ffmpeg: `winget install Gyan.FFmpeg`. Rubber Band: sitesinden (breakfastquay.com/rubberband) komut satırı aracını indirip `PATH`'e ekleyin. |

Ardından depo klasöründe şunları çalıştırın:

```
cd otodj
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e .
otodj --help
```

Kurmadan da çalıştırabilirsiniz: `pip install -r requirements.txt`, ardından `otodj/` klasöründe
`python -m otodj ...`.

## Kullanım

```
otodj analiz  <klasör|dosyalar|liste.m3u>  [-o çıktı]   # yalnızca analiz tablosu
otodj miksle  <klasör|dosyalar|liste.m3u>  [-o çıktı] [seçenekler]
```

| Seçenek | Varsayılan | Anlamı |
|---|---|---|
| `--sira otomatik\|verilen` | otomatik | Uyuma göre sırala, ya da dosya/çalma listesi sırasını koru |
| `--gecis 16…128` | 64 | Geçiş uzunluğu, vuruş cinsinden (64 vuruş = 16 ölçü ≈ 30 s @128 BPM) |
| `--maks-tempo` | 0.08 | Bir parçanın temposu en çok %8 değişir |
| `--maks-sure DK` | yok | Her parça en fazla kaç dakika çalsın (daha hızlı bir set için) |
| `--enerji isinma\|yukselen\|sabit` | isinma | Setin enerji eğrisi |
| `--hedef-lufs` | −14 | Her parça bu ses yüksekliğine eşitlenir |
| `--tavan` | −1.0 | Sınırlayıcı tavanı (dBFS) |
| `--bicim wav\|mp3\|ikisi` | ikisi | Çıktı biçimi |
| `--esnetme otomatik\|rubberband\|wsola\|resample` | otomatik | Tempo esnetme yöntemi; `resample` "plak" kipidir, perde de değişir |
| `--bpm-aralik ALT UST` | 80 160 | BPM'ler bu aralığa katlanır (70 → 140, 174 → 87) |

Çalma listesi (`.m3u`, `.m3u8` ya da `.txt`): her satıra bir dosya yolu yazılır; `#` ile başlayan
satırlar yok sayılır. `--sira verilen` ile birlikte kullanıldığında sıra aynen korunur.

**Ton etiketi:** Dosyalarınıza Mixed In Key, Rekordbox, Traktor gibi bir programın yazdığı bir ton
etiketi varsa (`initialkey`/`TKEY`; örneğin `8A`, `1m`, `Am`, `F#m`, `Bb minor`), program kendi
tahmini yerine o etiketi kullanır. Ton tahmini programın en zayıf parçası olduğu için bu önerilir.

## Nasıl çalışır?

Her aşamanın dayandığı sayılar, depodaki `arastirma/dj-nasil-olunur-kaynak-notlari.md`
dosyasındaki okumalardan gelir.

### 1. Analiz (`analysis.py`)
- **Vuruş ızgarası.** librosa ile kaba vuruş takibi yapılır, sonra doğrusal bir ızgara oturtulur
  (sabit tempolu parçalarda). Ardından her vuruş 1,45 ms çözünürlüklü bir başlangıç zarfında
  inceltilir ve eğim ile kayma yeniden uydurulur. Izgaraya oturmayan parçalar "değişken" ızgarayla
  işlenir.
- **Arka vuruş denetimi.** Vuruş izleyiciler bazen hi-hat ve basın çaldığı arka vuruşa (offbeat)
  kilitlenir. Bunu yakalamak için HPSS ile ayrılmış vurmalı bileşenin 120 Hz altı (bas davul)
  zarfına bakılır: doğru fazda bu zarf, yarım vuruş ötesindekinden belirgin biçimde güçlüdür.
- **Ölçü başı (downbeat).** Akor değişimi (kroma farkı), bas girişi ve enerji artışının en güçlü
  olduğu faz (4'te 1) seçilir.
- **Cümle başı.** 32 vuruşluk (8 ölçü) cümlenin başı aranır. Bölüm değişimlerini gösteren yenilik
  eğrisi ve zil (crash) girişleri kullanılır. Kim vd. (2020) DJ geçişlerinin 32 vuruşun katlarında
  yoğunlaştığını göstermiştir.
- **Ton.** Krumhansl–Kessler profilleri kullanılır; bu profiller notaların üst harmoniklerini
  hesaba katacak biçimde genişletilmiştir. Sonuç Camelot koduna çevrilir ve bir güven değeri
  hesaplanır. Güven düşükse ton, sıralamada az ağırlık taşır.
- **Enerji (1–10).** Tempo, başlangıç yoğunluğu, parlaklık (spektral merkez), vurmalı enerji oranı
  ve yüksek seviyede geçen süreden hesaplanır. Ölçek koleksiyonun kendisine göredir; Mixed In Key'in
  enerjisiyle aynı değildir.
- **Ses yüksekliği.** ITU-R BS.1770 tümleşik LUFS ile ölçülür; sonuç pyloudnorm ile aynıdır.

### 2. Sıralama (`ordering.py`)
Her parça çifti için bir maliyet hesaplanır, en iyi sıra ışın aramasıyla (64 genişlik) bulunur.
- **Tempo** — Ishizaki vd. (2009). Rahatsızlık, hızlanmada L = 0,765(f−1), yavaşlamada L = 1/f − 1.
  Eşik L* ≈ 0,174'tür (×1,227 hızlanma ya da ×0,852 yavaşlama). İki parça eşit rahatsızlıkla bir
  ara tempoda buluşur: 120 ve 128 BPM, 124,5 BPM'de buluşur (L = 0,028). Yalnız birini değiştirmek
  daha kötüdür: 0,051 ya da 0,067.
- **Armoni** — Camelot uzaklığı (aynı kod, ±1 ya da A↔B "uyumlu" sayılır), ton güveniyle
  ağırlıklandırılır. Buna, çıkan parçanın sonu ile gelenin başı arasındaki kroma benzerliği eklenir.
- **Enerji** — Varsayılan `isinma` eğrisi düşük başlar, setin %72'sinde tepeye çıkar, sonra hafifçe
  iner (ısınma DJ'liği ilkesi). Setin ilk %70'inde tempo düşüşleri ayrıca hafifçe cezalandırılır.

### 3. Geçiş planı (`planner.py`)
- Çıkan parça (A), müziği bitmeden önceki son uygun **cümle başında** geçişe başlar. Gelen parça
  (B), kendi ilk cümle başından girer; böylece iki parçanın cümleleri üst üste oturur.
- İki parça, geçiş boyunca **buluşma temposunda** sabit bir ızgaraya kilitlenir. Gövdelerinde tempo
  bir sonraki buluşma temposuna doğru yavaşça kayar; her parçanın değişimi en çok ±%8'dir.
  Kim vd. (2020): parçaların %86,1'i %5'ten, %94,5'i %10'dan az tempo değişimiyle çalınmış.
- Tempolar bu sınırlar içinde buluşamıyorsa geçiş **eko çıkışı** olur. A bir cümle başında kesilir,
  son vuruşu bassız ve geri beslemeli bir ekoyla söner, B tam seviyede girer.
- Parçalar kısaysa geçiş 64 → 48 → 32 → 16 vuruşa kısaltılır.

### 4. Sese döküm (`render.py`, `stretch.py`)
- Her parça, vuruştan vuruşa çıkarılan zaman haritasıyla esnetilir. Rubber Band `--timemap` ile R3
  motoru kullanılır; perde korunur (Kim vd.: parçaların yalnız %2,5'i transpoze edilmiş, yani
  key lock çoğunlukla açık).
- **3 bantlı izolatör, bas takası.** Bantlar alçak (<200 Hz), orta ve yüksek (>2,5 kHz) olarak
  sıfır fazlı süzgeçlerle ayrılır; üçünün toplamı özgün sinyali birebir verir. B bassız girer:
  yüksekleri ilk çeyrekte, ortaları ilk yarıda açılır. Geçişin tam ortasındaki cümle başında
  (64 vuruşluk geçişte 8. ölçünün sonu) baslar takas edilir, sonra A'nın ortaları ve yüksekleri
  kısılır. Bu, Digital DJ Tips'in anlattığı "iki cümle sonra bas takası" yöntemidir.
- Parçalar hedef LUFS'a eşitlenir. Toplam sinyal, ileri bakışlı bir tepe sınırlayıcıdan geçer;
  tavan aşılmaz.
- **Kalite denetimi.** Her karışım geçişinde iki parçanın başlangıç zarfları çapraz ilintilenir ve
  hiza farkı milisaniye olarak `tracklist.txt`'ye yazılır.

## Test sonuçları

`pytest` ile 28 test geçiyor. Testler, doğru cevabı bilinen sentetik house benzeri parçalarla
yapılıyor; parçaları `otodj/synth.py` ve `tools/make_test_tracks.py` üretiyor.

| Ölçüm | Sonuç |
|---|---|
| BPM | ±0,02 BPM içinde (çoğu ±0,001) |
| Vuruş fazı | < 5 ms (sabit −9,2 ms ölçüm kayması düzeltildikten sonra sapma < 0,1 ms) |
| Ölçü başı / cümle başı | 16/16 ve 16/16 |
| Ton (tam isabet) | 16 parçada 6, başka bir 24'lük kümede 14 |
| Geçişte ölçülen hiza farkı | Rubber Band en çok ±2,8 ms, WSOLA en çok 5,8 ms; test sınırı 10 ms |
| Uyumsuz tempo (126 → 100 BPM) | Eko çıkışına düşüyor, geçişte sessizlik yok |
| Sınırlayıcı | Tepe ≤ −1 dBFS (garanti) |
| BS.1770 LUFS | pyloudnorm ile aynı (−21,334 / −21,334) |
| Süre ve bellek | 8 parça (~3,7 dk), 26,5 dk'lık miks: 4 çekirdekte 192 s, ~1 GB RAM |

## Sınırlamalar

- Gerçek şarkılarla **henüz dinleme testi yapılmadı**; yukarıdaki doğruluklar sentetik parçalardan.
- **Ton tahmini** hataya açıktır. Bu yalnız bu programın sorunu değildir: Gebhardt (2016), Traktor'ün
  tonunun uzmanla 20 parçanın yalnız 6'sında (%30) uyuştuğunu bulmuştur. Mümkünse ton etiketi kullanın.
- **Ölçü ve cümle başı** sezgiseldir. Alışılmadık yapılı parçalarda cümleler bir ölçü kayabilir;
  vuruş hizası yine de korunur.
- Davulu olmayan ya da çok serbest tempolu parçalar (ambient, canlı kayıt) analizde atlanabilir
  ya da zayıf hizalanabilir.
- Vokallerin çakışması denetlenmez; iki vokal üst üste binebilir.
- Bellek, miksin her saati için yaklaşık 0,6 GB artar.

## Müziğimi nasıl vereceğim?

En iyi yol, programı kendi bilgisayarınızda çalıştırmaktır; dosyalarınız hiçbir yere gitmez.
**Bu GitHub deposu herkese açık (public)**: telif hakkı olan müzik dosyalarını buraya yüklemeyin.

## Dosya yapısı

```
otodj/
  otodj/analysis.py   vuruş ızgarası, ölçü/cümle başı, ton, enerji, LUFS
  otodj/camelot.py    ton profilleri, Camelot çarkı, ton etiketi çözümleme
  otodj/ordering.py   Ishizaki tempo maliyeti, enerji eğrisi, ışın araması
  otodj/planner.py    giriş/çıkış noktaları, buluşma tempoları, zaman haritaları
  otodj/stretch.py    Rubber Band / WSOLA / değişken hızlı yeniden örnekleme
  otodj/render.py     izolatör, bas takası, eko çıkışı, sınırlayıcı, hiza ölçümü
  otodj/report.py     tracklist, CUE, plan.json
  otodj/synth.py      test için sentetik parça üreteci
  tests/              pytest testleri
  tools/make_test_tracks.py
```

## Kaynaklar

- Kim, T., Choi, M., Sacks, E., Yang, Y.-H., & Nam, J. (2020). *A Computational Analysis of
  Real-World DJ Mixes using Mix-To-Track Subsequence Alignment.* ISMIR 2020.
- Ishizaki, H., Hoashi, K., & Takishima, Y. (2009). *Full-Automatic DJ Mixing System with Optimal
  Tempo Adjustment based on Measurement Function of User Discomfort.* ISMIR 2009.
- Gebhardt, R. B., Davies, M. E. P., & Seeber, B. U. (2016). *Psychoacoustic Approaches for Harmonic
  Music Mixing.* Applied Sciences 6(5):123.
- Krumhansl, C. L., & Kessler, E. J. (1982). Ton profilleri (*Psychological Review* 89).
- ITU-R BS.1770: ses yüksekliği ölçümü.
- Mixed In Key: Camelot çarkı ve enerji ölçeği. Digital DJ Tips: bas takası. Mixmag ve Sub Club:
  ısınma setleri.
- Rubber Band Library (Breakfast Quay): zaman esnetme.
