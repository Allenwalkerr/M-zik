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
| `mix.flac` / `mix.mp3` (+ isteğe bağlı `mix.opus`, `mix.wav`) | Miksin kendisi: varsayılan olarak kayıpsız 24 bit FLAC ana kopya + her yerde çalan 320 kbps MP3 |
| `tracklist.txt` | Sıra, başlangıç zamanları, BPM, ton (Camelot), enerji, her geçişin türü ve ölçülen hizası |
| `mix.cue` | Oynatıcılarda parça atlamak için CUE dosyası |
| `plan.json` | Her geçişin vuruş dizinleri, tempoları ve zamanları |
| `analiz.json` | Parça analizlerinin önbelleği; aynı dosyalar ikinci kez analiz edilmez |

Program canlı çalmaz, çevrimdışı çalışır: önce bütün seti planlar, sonra sese döker. Ön dinleme,
canlı müdahale ya da MIDI kontrol yoktur.

Piyasadaki ve GitHub'daki benzer programlarla (djay Pro, VirtualDJ, rekordbox, Mixxx, DJ.Studio,
Apple/Spotify, akademik projeler) özellik karşılaştırması: `arastirma/otomatik-dj-yazilimlari.md`.

---

## Kurulum

1. **Python 3.10 veya üstü** gerekir.
2. **ffmpeg** gerekir: MP3, M4A, AAC ve Opus dosyalarını okumak; FLAC, MP3 ve Opus yazmak için.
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

Hazır paketle (`otodj-0.3.1-py3-none-any.whl`) adım adım kurulum (Windows, macOS, Linux), sık
kullanılan seçenekler ve sorun giderme: `KURULUM.md`. Paketi kaynaktan üretmek için: `otodj/`
klasöründe `pip wheel --no-deps -w dist .`

## Kullanım

```
otodj analiz  <klasör|dosyalar|liste.m3u>  [-o çıktı]   # yalnızca analiz tablosu
otodj miksle  <klasör|dosyalar|liste.m3u>  [-o çıktı] [seçenekler]
```

| Seçenek | Varsayılan | Anlamı |
|---|---|---|
| `--sira otomatik\|verilen` | otomatik | Uyuma göre sırala, ya da dosya/çalma listesi sırasını koru |
| `--gecis 16…128` | 64 | Geçiş uzunluğu, vuruş cinsinden (64 vuruş = 16 ölçü ≈ 30 s @128 BPM) |
| `--gecis-turu otomatik\|drop\|eko` | otomatik | Geçiş türü: `otomatik` uzun karışım yapar, olmuyorsa eko; `drop` gelen parçayı drop'undan sokar; `eko` her geçişi kesip eko kuyruğuyla yapar (aşağıya bakın) |
| `--kuyruk otomatik\|eko\|reverb\|eko+reverb` | otomatik | Kesilen parçanın kuyruğu. `otomatik`: drop geçişinde reverb, eko geçişinde eko |
| `--eko-gecikme 1\|3/4\|1/2` | 1 | Eko gecikmesi, vuruş cinsinden (3/4 = noktalı sekizlik, 1/2 = sekizlik nota) |
| `--kesme yok\|1/2\|1/4` | yok | Kesilmeden önceki son ölçüde ritmik kapı ("trans") efekti, vuruşun 1/2'si ya da 1/4'ü periyotla |
| `--ara 1\|2\|4` | 1 | Drop geçişinde önceki parça kesildikten sonra drop'a kadar kalan boşluk, vuruş |
| `--maks-tempo` | 0.08 | Bir parçanın temposu en çok %8 değişir |
| `--maks-sure DK` | yok | Her parça en fazla kaç dakika çalsın (daha hızlı bir set için) |
| `--enerji isinma\|yukselen\|sabit` | isinma | Setin enerji eğrisi |
| `--hedef-lufs` | −14 | Her parça bu ses yüksekliğine eşitlenir |
| `--tavan` | −1.0 | Sınırlayıcı tavanı, **dBTP** (gerçek tepe; kayıplı kopyalar da bu tavana göre denetlenir) |
| `--bicim` | flac,mp3 | Çıktı biçimleri, virgülle: `wav`, `flac`, `mp3`, `opus` (ör. `flac,opus`). Eski `ikisi` = `wav,mp3` |
| `--opus-kbps` | 160 | Opus bit hızı (VBR), 6–510 |
| `--sr` | otomatik | İşleme/çıktı örnekleme hızı; verilmezse kaynakların çoğunluğuna göre 44100 ya da 48000 |
| `--esnetme otomatik\|rubberband\|wsola\|resample` | otomatik | Tempo esnetme yöntemi; `resample` "plak" kipidir, perde de değişir |
| `--bpm-aralik ALT UST` | 80 160 | BPM'ler bu aralığa katlanır (70 → 140, 174 → 87) |

Çalma listesi (`.m3u`, `.m3u8` ya da `.txt`): her satıra bir dosya yolu ya da `file://` adresi
yazılır; `#` ile başlayan satırlar yok sayılır. UTF-8 (BOM'lu ya da BOM'suz) ve Windows Türkçe kod
sayfası (cp1254) okunur; listede olup bulunamayan dosyalar ekrana yazılır. `--sira verilen` ile
birlikte kullanıldığında sıra aynen korunur. 30 saniyeden kısa dosyalar ve aynı dosyanın birebir
kopyaları miksten çıkarılır (nedeni ekrana yazılır).
Klasör taranırken önceki otodj çıktı klasörleri (`plan.json` + `tracklist.txt` içerenler) ve
`-o` ile verilen klasör atlanır; eski `mix.*` dosyaları yeni miksin parçası olmaz.

**Hangi biçim?** Ayrıntılı tartışma ve ölçümler: `arastirma/opus-ve-ses-bicimleri.md`. Kısaca:
- Programa elinizdeki en iyi **özgün** dosyaları verin. MP3'leri Opus'a çevirmek kaliteyi
  artırmaz, düşürür.
- Ana kopya FLAC olsun.
- Telefonda dinlemek ya da paylaşmak için `opus` ekleyin.
- CDJ, rekordbox ya da Serato için MP3 320 ya da FLAC kullanın; bunlar Opus çalmaz.

**Ton etiketi:** Dosyalarınıza Mixed In Key, Rekordbox, Traktor gibi bir programın yazdığı bir ton
etiketi varsa (`initialkey`/`TKEY`; örneğin `8A`, `1m`, `Am`, `F#m`, `Bb minor`), program kendi
tahmini yerine o etiketi kullanır. Ton tahmini programın en zayıf parçası olduğu için bu önerilir.

## Nasıl çalışır?

Her aşamanın dayandığı sayılar, depodaki `arastirma/dj-nasil-olunur-kaynak-notlari.md`
dosyasındaki okumalardan gelir.

### 1. Analiz (`analysis.py`)
- **Vuruş ızgarası.** librosa ile kaba vuruş takibi yapılır. Sabit tempo için periyot ve faz,
  1,45 ms çözünürlüklü başlangıç zarfının **katlanmasıyla** (comb/folding) bulunur: zarf aday
  periyotla katlanınca tüm parçadaki darbeler aynı fazda toplanır, en keskin tepeyi veren periyot
  seçilir. Parça 32 vuruşluk bölümlere ayrılır ve her bölümün yerel fazı, küresel fazın ±P/8
  yakınındaki katlama tepesinden okunur. Böylece on altılık perküsyon vuruşun yerine geçemez. Vuruş
  konumunda belirgin darbe olmayan bölümler (davulsuz aralar) atlanır. Bölüm fazlarına doğru
  oturtulur: eğim periyodu, kesişim fazı düzeltir. Bu, güçlü bir girişin keskinlik ölçütünü
  düzleştirip periyodu ~0,014 BPM kaydırdığı durumu giderir. Bölümlerin %85'inin fazı ±15 ms
  içindeyse ızgara "sabit" sayılır, ardından her vuruş inceltilir. Izgaraya oturmayan parçalar
  "değişken" ızgarayla işlenir. Katlamanın nedeni şu: izleyicinin tempo önceliği kaba bir değere
  (ör. 129,2) kilitlenip parça boyunca kayabiliyor ve doğrusal uydurma bunu yanlış
  dizinleyebiliyordu. Bu kırılganlık kayıplı kodlanmış dosyalarla, kayma ve on altılık sorunu ise
  gerçek müzik denemesinde ortaya çıktı.
- **Arka vuruş denetimi.** Vuruş izleyiciler bazen hi-hat ve basın çaldığı arka vuruşa (offbeat)
  kilitlenir. Ham sinyalin 30–90 Hz (bas davul gövdesi) RMS zarfı vuruş aralıklarına göre katlanıp
  ortalanır ve en dik yükselişin evresi bulunur. Davulun atağı bas notalarınınkinden keskin
  olduğu için doğru ızgarada bu evre ~0'dır. 0,25–0,75 arasındaysa ızgara yarım vuruş kaydırılır.
  Sınıra yakın durumlarda aynı ölçüt vurmalı (HPSS) bileşende, o da belirsizse eski kick oranıyla
  denenir. Bağımsız bir izleyiciyle (beat_this) 21 güvenilir gerçek parçada 21/21 doğru karar
  verdi. Eski oran ölçütü 17/21'di; arka vuruşta güçlü bas olan parçalarda yanılıyordu.
  Ayrıntılar: `arastirma/bagimsiz-vurus-karsilastirmasi.md`.
- **Arka vuruşla yarım vuruş denetimi (analiz 10).** Bas davulu kuralı dört-dörtlük varsayar.
  Davulu senkoplu bir rock parçasında ve arka vuruşta güçlü bas çalan bir eurodance parçasında
  yanıldı; ikisinde de ızgara yarım vuruş kaymıştı. Trampet/çırpma 2. ve 4. vuruştadır. Bu yüzden
  ızgaranın son hâlinde ve yarım vuruş kaydırılmışında arka vuruş ölçütüne bakılır. Kaydırılmışta
  iki arka vuruş da belirginse (oran ≥ 1,1 ve mevcuttan yüksek) ve karşıtlık mevcuttakinin en az
  3 katıysa ızgara kaydırılır. 36 gerçek parçada yalnız bu iki parçada devreye girdi; beat_this ile
  uyum 0,00 → 0,97 ve 0,03 → 0,94 oldu. Öteki 34 parçanın ızgarası, ölçü ve cümle başı birebir aynı
  kaldı. Eski hâliyle bu parçalarla yapılan uzun karışımlarda gerçek vuruşların %79'u ve %100'ü
  yarım vuruş ayrı düşüyordu ("dıgıdık"); düzeltmeden sonra %84'ü ve %100'ü 1/8 vuruş içinde.
- **Ölçü başı (downbeat).** Önce arka vuruşa bakılır: vurmalı bileşenin 2–8 kHz zarfında el çırpma
  ya da trampet 2. ve 4. vuruşta belirginse, ölçü başı tek/çift sınıfı buradan belirlenir. Bu,
  iki arka vuruşun ikisi de ölçü başı adaylarından en az 1,25 kat güçlüyse uygulanır; böylece
  trampetin yalnız 3. vuruşta olduğu yarım tempo türleri dışarıda kalır. Kalan iki aday arasında
  (ya da arka vuruş belirsizse dört faz arasında) akor değişimi, bas girişi ve enerji artışının en
  güçlü olduğu faz seçilir. Yalnız ikinci ölçüt kullanılırken ölçü başı 26 gerçek parçanın
  15'inde bir vuruş kayıktı. Bunun nedeni enerji girişlerinin çoğu zaman çırpmanın düştüğü
  vuruşlarda en güçlü çıkmasıydı. Arka vuruş ölçütüyle tek/çift sınıfı beat_this ile 23/26
  parçada uyuşuyor.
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
  son vuruşu bassız ve geri beslemeli bir ekoyla söner, B tam seviyede girer. `--gecis-turu eko`
  ile her geçiş böyle yapılır.
- **Drop'a geçiş** (`--gecis-turu drop`). B, intro'sundan değil **drop'undan** girer. Drop,
  alçak bantta (<200 Hz) basın büyük bir sıçramayla geri geldiği ölçü başıdır: önceki 2 ölçünün
  alçak bant ortalaması parçanın 75. yüzdeliğinden en az 6 dB düşük, sonraki 2 ölçününki en çok
  3 dB düşük olmalı, sıçrama ≥ 6 dB ve sonraki 2 ölçünün toplam seviyesi de yüksek olmalı. Aday,
  kendisi ile 4 vuruş sonrası arasından 1 ölçülük sıçraması büyük olana kaydırılır. Drop'tan sonra
  B'nin en az 64 vuruşu kalmalı ve drop parçanın ilk yarısında olmalı. A, kendi ikinci yarısındaki
  son drop'unda (bir sonraki yükselişin yerine) ya da son cümle başında kesilir; ardından
  `--ara` kadar (varsayılan 1 vuruş) boşluk bırakılır ve B'nin drop'u bir ölçü başına oturur.
  Uygun drop bulunamazsa olağan geçiş yapılır ve bu `tracklist.txt`'ye yazılır. Birkaç
  DJ performans kaydında yapılan ölçümlerde drop ölçü başına ±13 ms içinde düşüyor, araya 1
  vuruş ile 1 ölçü arası boşluk bırakılıyordu.
- Parçalar kısaysa geçiş 64 → 48 → 32 → 16 vuruşa kısaltılır.

### 4. Sese döküm (`render.py`, `stretch.py`)
- Her parça, vuruştan vuruşa çıkarılan zaman haritasıyla esnetilir. Rubber Band `--timemap` ile R3
  motoru kullanılır; perde korunur (Kim vd.: parçaların yalnız %2,5'i transpoze edilmiş, yani
  key lock çoğunlukla açık). Stereo `--centre-focus` ile işlenir (mono uyumu korunur). Girdi
  esnetmeden önce −6 dBFS tepeye kısılıp sonra geri yükseltilir: Rubber Band aracı çıktıda
  kırpılma görünce kazancı kendiliğinden düşürüp baştan başlıyordu. Esnetilmiş parçanın ses
  yüksekliği kaynakla yeniden eşitlenir.
- **3 bantlı izolatör, bas takası.** Bantlar alçak (<200 Hz), orta ve yüksek (>2,5 kHz) olarak
  sıfır fazlı süzgeçlerle ayrılır; üçünün toplamı özgün sinyali birebir verir. B bassız girer:
  yüksekleri ilk çeyrekte, ortaları ilk yarıda açılır. Geçişin tam ortasındaki cümle başında
  (64 vuruşluk geçişte 8. ölçünün sonu) baslar takas edilir, sonra A'nın ortaları ve yüksekleri
  kısılır. Bu, Digital DJ Tips'in anlattığı "iki cümle sonra bas takası" yöntemidir.
- **Kesme efektleri** (eko ve drop geçişleri). Hepsinin süresi vuruşa kilitlidir; aynı
  kayıtlarda ölçülen efekt süreleri vuruşun tam kesirleriydi (fark < %0,7). Bu, rekordbox
  Beat FX'in BPM'e göre çalışmasıyla tutarlı ([Pioneer DJ DDJ-FLX4 kılavuzu](https://docs.pioneerdj.com/Manuals/DDJ_FLX4_DRI1804A_manual/?Page=69)).
  - *Eko:* gecikme 1, 3/4 ya da 1/2 vuruş. Her yansıma 0,5^d kadar söner (d vuruş cinsinden
    gecikme), yani söndürme vuruş başına hep −6 dB'dir. Toplam kuyruk enerjisi gecikmeden
    bağımsız olarak 1 vuruşluk ekoyla eşitlenir; kuyruk 8 vuruş sürer.
  - *Reverb:* parçanın son 2 vuruşu, 300 Hz yüksek geçirenden sonra artan bir gönderme rampasıyla
    sentetik bir oda yanıtına evriştirilir. Yanıt: stereo, ilintisiz gürültü, RT60 = 2 s, 12 ms
    ön gecikme, 7 kHz alçak geçiren; seviye −6 dB. Kuyruk bassızdır, drop'un basını bulandırmaz.
  - *Kesme (kapı / "trans"):* kesimden önceki son ölçüde ses her 1/2 ya da 1/4 vuruşta bir açılıp
    kapanır; her dilimin ilk yarısı açık, kenarlar 3 ms yükselen kosinüsle yumuşatılır.
  - Drop geçişinde kuyruklar drop'tan sonraki 1 vuruşta sıfıra iner; B'nin drop'u boşluktan
    temiz çıkar. Etkin efektler `tracklist.txt`'de her geçişin altına yazılır (ör. "eko 3/4 vuruş
    + reverb, son ölçüde 1/2 kesme").
- Parçalar hedef LUFS'a eşitlenir. Toplam sinyal, ileri bakışlı bir **gerçek tepe (true-peak)**
  sınırlayıcıdan geçer. Örnekler arası tepeler de ölçülür; ölçer iki aşamalıdır (ITU-R BS.1770-4
  en az 4x aşırı örnekleme ister). Her yer hızlı bir 4x taramayla ölçülür; tavana 1 dB yaklaşan
  bloklar uzun, ~20 kHz'e kadar düz bir süzgeçle 16x yeniden ölçülür. Bu ölçer, ideal bant sınırlı
  aradeğerden en çok 0,005 dB düşük okudu (çoğu yerde eşit ya da yüksek). Tek aşamalı 4x/8x ölçerle
  sınırlanan miksler başka ölçerlerde 0,1–0,2 dB yüksek okunuyordu. Sınırlayıcı tavanın 0,1 dB
  altını hedefler, çünkü ffmpeg gibi ölçerler tepeyi idealden 0,03–0,12 dB yüksek okuyabilir.
- **Kayıplı kopyaların denetimi.** MP3 ve Opus kopyaları kodlanır, ardından çözülüp gerçek tepeleri
  ölçülür. Kayıplı kodlama tepeyi tavanın üstüne çıkardıysa kopya, tepesi tavanın 0,1 dB altına
  inecek kadar kısılıp yeniden kodlanır. Örnek: 61 dakikalık gerçek miksde MP3 −0,49 dB, Opus
  −0,75 dB kısıldı. Opus 48 kHz'e soxr ile örneklenir. Biçimler paralel kodlanır.
- **Kalite denetimi.** Her karışım geçişinde iki parçanın başlangıç zarfları çapraz ilintilenir ve
  hiza farkı milisaniye olarak `tracklist.txt`'ye yazılır. Fark 8 ms ile ⅛ vuruş arasındaysa
  **düzeltilir**: gelen parça ve sonrası o kadar kaydırılır, kalan fark yeniden ölçülür. Bu,
  vuruşları bölümden bölüme birkaç on ms kayan kayıtlar (ör. kurgulanmış video sürümleri) içindir.
  Bir denemede 155 → 165 BPM'lik bir geçişte ataklar 38 ms ayrı düşüyordu (bağımsız atak ölçümü
  +38,6 ms, otodj +37,7 ms). Düzeltmeden sonra kalan −0,2 ms. ⅛ vuruşun üstü güvenilmez sayılır ve
  düzeltilmez: belirsiz ritimli bir parçada ölçüm +101,8 ms okudu, bağımsız ölçüm ise +0,6 ms. Bu
  ölçüm ±¼ vuruş içinde arar; yarım vuruşluk bir hatayı göremez, çünkü on altılık hi-hat'ler her
  çeyrekte tepe ürettiği için böyle bir hata sıfıra yakın okunur.

## Test sonuçları

`pytest` ile 73 test geçiyor. Testler, doğru cevabı bilinen sentetik house benzeri parçalarla
yapılıyor; parçaları `otodj/synth.py` ve `tools/make_test_tracks.py` üretiyor. Gerçek müzikle
yapılan ilk deneme (12 CC lisanslı house/techno parçası, 61 dakikalık miks) ayrıca
`arastirma/gercek-muzik-denemesi.md` dosyasında anlatılıyor.

| Ölçüm | Sonuç |
|---|---|
| BPM | 16 parçada en çok 0,0002 BPM hata (katlamalı ızgarayla; önce ±0,02) |
| Vuruş fazı | medyan sapma en çok 0,11 ms (sabit −9,2 ms ölçüm kayması düzeltildikten sonra) |
| Ölçü başı / cümle başı | 16/16 ve 16/16 |
| Ton (tam isabet) | 16 parçada 6, başka bir 24'lük kümede 14 |
| Geçişte ölçülen hiza farkı | Rubber Band en çok ±2,8 ms, WSOLA en çok 5,8 ms; test sınırı 10 ms |
| Uyumsuz tempo (126 → 100 BPM) | Eko çıkışına düşüyor, geçişte sessizlik yok |
| Eko kuyruğu (1, 3/4, 1/2 vuruş) | Kopyalar tam gecikmede (±1 örnek); kopya oranı 0,5^d, yani vuruş başına −6,02 dB; toplam kuyruk enerjisi 1 vuruşluk ekodan en çok 0,05 dB farklı; d = 1'de eski ekoyla örnek örnek aynı |
| Kesme (kapı) 1/2, 1/4 | Dilim başında açık, ikinci yarısında tam kapalı (kazanç 0); ortalama kazanç, yarım dilimden 3 ms'lik kenar kaybı düşülmüş değerden en çok 0,005 farklı |
| Reverb dürtü yanıtı | Kanal başına birim enerji, L/R ilintisi < 0,05, Schroeder T30'dan RT60 2 s'nin %10'u içinde, ön gecikme 12 ± 1 ms; kuyrukta alçak bant ortadan > 20 dB düşük |
| Drop bulma (sentetik) | Bilinen drop vuruşu birebir bulunuyor (testteki 2 parça ve ayrı bir 3 parçalık deneme); arası olmayan parçada drop yok |
| Drop geçişi (gerçek miks, 12 CC parçası, 57 dk, 6 drop geçişi) | Kapı periyodu 0,500–0,504 vuruş (6/6). Boşlukta bas drop'un 31–49 dB altında. beat_this'in drop'taki vuruşu, aynı parçanın gövdesindeki farkından en çok 11 ms ayrı; ölçü başı 5/6 geçişte beat_this'le aynı (birinde beat_this yarım ölçü kaydırıyor). Ritim sürekliliği (spektral akı tepeleri, bu miks ve ayrı bir 5 parçalık deneme): A'nın son ölçülerinde atakların net olduğu (çeyrekler arası açıklık < 7 ms) 4 geçişte drop, A'nın vuruşlarına göre −3,3…+1,7 ms içinde; öteki 6 geçişte A'nın son ölçüleri break, outro ya da belirsiz ritimli olduğu için ölçülemedi. Sınırlayıcı öncesi tepe +4,6 dBFS (aynı parçalarla olağan miks: +5,2) |
| Eko 3/4 vuruş (gerçek miks, 5 parça, 4 geçiş) | Son vuruşla eşleşik süzgeçte 1–6 vuruş arasındaki en güçlü tepe 4/4 geçişte 1,500 vuruşta (3/4'lük ekonun 2. kopyası), 2,250'de de tepe var; sapma ≤ 1 ms |
| Sınırlayıcı | Gerçek tepe ≤ −1 dBTP, iç hedef −1,1 (ölçer payı). 61 dk'lık gerçek miks: otodj −1,10, ffmpeg −1,06, ideal bant sınırlı aradeğer en çok −1,096 dBTP. Eski kipte örnek tepe −1 dBFS iken gerçek tepe −0,03 dBTP'ydi |
| Kayıplı girdi | MP3 128/320, AAC 256, Opus 64/96/160 kodlanmış 6 parçada BPM, faz (≤0,4 ms fark), ölçü/cümle başı ve ton WAV ile aynı |
| Kayıplı çıktı | Denetimden sonra çözülmüş gerçek tepe (61 dk'lık miks): MP3 320 −1,12 (ffmpeg −1,14), Opus 160 −1,02 (ffmpeg −1,03) dBTP |
| BS.1770 LUFS | pyloudnorm ile aynı (−21,334 / −21,334) |
| Süre ve bellek | 8 parça (~3,7 dk), 26,5 dk'lık miks: 4 çekirdekte WAV+MP3 için 192 s; FLAC+MP3+Opus (tepe denetimli) için 321 s; ~1 GB RAM. 61 dk'lık gerçek miks (12 parça): analiz + miks + FLAC/MP3/Opus 607 s (bir başka çalıştırmada 478 s) |

## Sınırlamalar

- Yukarıdaki doğruluklar sentetik parçalardan. Gerçek müzikte vuruşları elle işaretlenmiş bir
  "doğru cevap" yok. Bunun yerine 26 Creative Commons parçasında bağımsız bir izleyiciyle
  (beat_this) karşılaştırma yapıldı. beat_this'le evre tutarlılığı ≥ 0,85 olan 19 parçada vuruş F
  ölçüsü 0,84–1,00 (medyan 0,98). Anlaşmazlıklar fiziksel ölçümlerle incelendi (bkz.
  `arastirma/bagimsiz-vurus-karsilastirmasi.md`). Kesin değerlendirme yine dinleyerek yapılmalı.
- **Ritmi belirsiz parçalar** (ör. dört-dörtlük olmayan, tempogramı 110/140/185 arasında gidip
  gelen bir parça) yine de "sabit" ızgarayla karışıma sokulabiliyor. Denemede böyle bir geçişte
  önce −101 ms hiza farkı ölçüldü; esnetme düzeltmelerinden sonra (bkz. `arastirma/kalite-denetimi.md`)
  aynı geçiş +1,4 ms ölçülüyor, ama dinlenerek doğrulanmadı. Ritim güvenine göre eko/kısa geçişe
  düşme henüz yok.
- Arka vuruştaki bas notasının atağı bas davulunki kadar keskinse ya da davul senkopluysa bas
  davulu kuralı yanılabilir. Bunu 2. ve 4. vuruştaki trampet/çırpma düzeltir (analiz 10); trampeti
  zayıf ya da hiç olmayan parçalarda bu yedek de çalışmaz. 36 gerçek parçada 2 parça bu yüzden
  yanılmıştı ve ikisi de düzeltildi.
- **Yarım ölçü (2 vuruş) belirsizliği**: trampet 2 ve 4'te olduğu için tek/çift sınıfı doğru çıkar,
  ama ölçü başı 1. mi 3. mü, buna akor ve enerji değişimleriyle karar verilir. Rock gibi türlerde
  bu zayıf kalabilir (yukarıdaki rock parçasında beat_this ile uyuşmuyor; hangisinin doğru olduğu
  ölçümle ayrılamadı).
- **Ton tahmini** hataya açıktır. Bu yalnız bu programın sorunu değildir: Gebhardt (2016), Traktor'ün
  tonunun uzmanla 20 parçanın yalnız 6'sında (%30) uyuştuğunu bulmuştur. Mümkünse ton etiketi kullanın.
- **Ölçü ve cümle başı** sezgiseldir. Arka vuruş ölçütüyle tek/çift sınıfı çoğunlukla doğru
  (26 parçada beat_this ile 23 uyum). Ölçü başı yine de yarım ölçü (2 vuruş) kayabilir: 26 parçanın
  9'unda beat_this'ten 2 vuruş farklı. O zaman çırpmalar üst üste gelir ama cümle sınırları 2
  vuruş kayar. Vuruş hizası her durumda korunur.
- Davulu olmayan ya da çok serbest tempolu parçalar (ambient, canlı kayıt) analizde atlanabilir
  ya da zayıf hizalanabilir.
- **Drop bulma** yalnız alçak banttaki enerji sıçramasına bakar. Basın kesilip döndüğü her yeri
  (ör. ikinci yarıdaki bir ara) drop sayabilir; bassız ya da basını hiç kesmeyen parçalarda drop
  bulamaz. 12 CC parçasının 10'unda drop bulundu, hepsi ölçü başında; bir kısmı cümle başından
  4 vuruş sonra (müzikte de böyle olabilir, ama dinleyerek doğrulanmadı).
- Vokallerin çakışması denetlenmez; iki vokal üst üste binebilir.
- Bellek, miksin her saati için yaklaşık 0,6 GB artar.
- Opus çıktısını CDJ/rekordbox/Serato çalmaz (bkz. `arastirma/opus-ve-ses-bicimleri.md`).

## Müziğimi nasıl vereceğim?

En iyi yol, programı kendi bilgisayarınızda çalıştırmaktır; dosyalarınız hiçbir yere gitmez.
**Bu GitHub deposu herkese açık (public)**: telif hakkı olan müzik dosyalarını buraya yüklemeyin.

## Dosya yapısı

```
otodj/
  otodj/analysis.py   vuruş ızgarası, ölçü/cümle başı, ton, enerji, LUFS
  otodj/camelot.py    ton profilleri, Camelot çarkı, ton etiketi çözümleme
  otodj/ordering.py   Ishizaki tempo maliyeti, enerji eğrisi, ışın araması
  otodj/planner.py    giriş/çıkış noktaları, drop bulma, buluşma tempoları, zaman haritaları
  otodj/stretch.py    Rubber Band / WSOLA / değişken hızlı yeniden örnekleme
  otodj/render.py     izolatör, bas takası, eko/drop geçişi, eko, reverb, kapı, sınırlayıcı, hiza ölçümü
  otodj/peaks.py      gerçek tepe (true-peak) ölçümü, dosyadan akışla ölçüm
  otodj/audio_io.py   okuma, FLAC/MP3/Opus yazma, kayıplı kopyanın tepe denetimi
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
- ITU-R BS.1770-4: ses yüksekliği ve gerçek tepe ölçümü. AES TD1004 ve Spotify: kayıplı kodlama için −1 dBTP.
- Mixed In Key: Camelot çarkı ve enerji ölçeği. Digital DJ Tips: bas takası. Mixmag ve Sub Club:
  ısınma setleri.
- Rubber Band Library (Breakfast Quay): zaman esnetme.
