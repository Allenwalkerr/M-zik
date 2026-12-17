# Otomatik DJ yazılımları: piyasada ve GitHub'da neler var, neler yok?

*Derleme tarihi: 17 Aralık 2026. Ticari ürünler için önce **resmî kılavuzlar** okundu; üretici
basın bültenleri ve haberler "iddia" olarak ayrıca işaretlendi. Açık kaynak projelerin kodu
(çalıştırılmadan) okundu ya da README'leri incelendi. Yıldız sayıları GitHub arama API'sinden,
17.12.2026 tarihlidir.*

Bu belgede "otomatik DJ" (automix) şunu anlatır: bir parça listesinden, insan müdahalesi olmadan
**sırayı seçen** ve/veya **geçişleri yapan** yazılım. Bir DJ'in işi iki düzeyde düşünülür
(Cliff 2000/2006'nın ayrımı): **makro düzey** (sıralama: hangi parça, hangi sırayla) ve **mikro
düzey** (miksleme: nerede, ne kadar uzun, tempo/EQ nasıl).

---

## 1. Karşılaştırma tablosu

İşaretler: **✔** belgelenmiş · **~** kısmen / koşullu · **✘** yok (belgede açıkça yok ya da işlev
başka türlü tanımlanmış) · **?** belgelenmemiş (var olup olmadığı doğrulanamadı) ·
**(i)** yalnız üretici/basın iddiası, kılavuzda ayrıntı yok.

| Ürün / proje | Otomatik sıralama | Ton (Camelot) | Enerji eğrisi | Beatmatch | Cümle (phrase) hizası | EQ / bas takası | Vokal çakışması | Geçiş başına düzenleme | Dosyaya miks (çevrimdışı) | Yerel dosya | Açık kaynak |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **djay Pro** (Algoriddim) | ~ "Matching Songs"/karıştırma ton ve tempoyu dikkate alır; Pro 6 Automix 2.0 uyuma göre sıralar (i) | ~ | ? | ✔ Sync / Tempo Blend | ✔ (i) Automix 2.0 | ✔ (i) 2017 Automix AI | ? | ~ köşeli parantez düzenlenir ama **kaydedilmez** | ✘ (gerçek zamanlı kayıt) | ✔ (+ akış) | ✘ |
| **VirtualDJ** | ✘ (yalnız karıştır) | ✘ | ✘ | ~ tempo yakınsa (±%10) | ? | ? | ? | ✔ Automix Editor, çift başına kayıtlı | ✘ (gerçek zamanlı kayıt) | ✔ | ✘ |
| **rekordbox** | ✘ (liste sırası) | ✘ | ✘ | ✔ MIX POINT LINK + BEAT SYNC | ? | ? | ? | ✔ kullanıcının koyduğu mix point'ler | ✘ | ✔ | ✘ |
| **Serato DJ Pro** | ✘ | ✘ | ✘ | ✘ (Autoplay: biten parçadan sonrakine geçer) | ✘ | ✘ | ✘ | ✘ | ✘ | ✔ | ✘ |
| **Traktor Pro** | ✘ | ✘ | ✘ | ? | ✘ | ✘ | ✘ | ~ fade-out işaretleri | ✘ | ✔ | ✘ |
| **Engine DJ** (Denon) | ✘ | ✘ | ✘ | ✘ (yalnız sürekli çalma) | ✘ | ✘ | ✘ | ✘ | ✘ | ✔ | ✘ |
| **Mixxx** | ✘ (rastgele ekle / kasalar) | ✘ | ✘ | ✘ saniye tabanlı crossfade | ✘ | ✘ | ✘ | ✔ intro/outro işaretleri | ✘ (gerçek zamanlı kayıt) | ✔ | ✔ GPL |
| **DJ.Studio** | ✔ BPM + Camelot, öncelik sürgüsü | ✔ | ✘ | ✔ | ? | ? | ? | ✔ zaman çizelgesi editörü | ✔ WAV/MP3/FLAC/MP4, DJ yazılımı listeleri | ✔ | ✘ |
| **Apple Music AutoMix** | ✘ (listeyi miksler) | ✘ | ✘ | ✔ zaman esnetme + beatmatch | ? | ? | ? | ✘ | ✘ | ✘ (yalnız katalog) | ✘ |
| **Spotify Mix** (beta) | ✘ | ~ BPM/ton gösterir | ✘ | ? | ? | ~ hazır geçişler (Fade/Rise/Blend) | ? | ✔ özel geçiş | ✘ | ✘ | ✘ |
| **lenvdv/auto-dj** (akademik, 2017) | ✔ tema (PCA) + ton | ✔ yarım ton uzaklığı | ~ yüksek/düşük enerji bölümleri | ✔ | ✔ downbeat + yapı | ✔ ses/alçak/yüksek profilleri | ✔ şarkı sesi modeli | ✘ | ✘ (canlı çalar) | ✔ | ✔ |
| **MZehren/Automix** (akademik, 2020) | ? | ? | ✘ | ✔ | ✔ kural tabanlı cue noktaları | ? | ✘ | ✘ | ✔ | ✔ | ✔ |
| **DJtransGAN** (ICASSP 2022) | ✘ (iki parça verilir) | ✘ | ✘ | ✔ | ~ | ✔ türevlenebilir fader + EQ (GAN) | ✘ | ✘ | ✔ | ✔ | ✔ |
| **VertexSelection/automix-engine** (2026) | ✘ (iki parça) | ? | ✘ | ✔ Rubber Band | ✔ CUE-DETR + 32 vuruş | ~ stem tabanlı | ✔ Demucs; vokal boşluğu bekler | ✘ | ✔ + JSON raporu | ✔ | ✔ LGPL-2.1 |
| **otodj** (bu depo) | ✔ ışın araması: tempo + ton + kroma + enerji | ✔ (etiket öncelikli) | ✔ ısınma / yükselen / sabit | ✔ Rubber Band / WSOLA, Ishizaki tempo buluşması | ✔ 32 vuruşluk cümle | ✔ 3 bantlı bas takası | ✘ | ✘ (plan.json okunur, düzenleme yok) | ✔ WAV/FLAC/MP3/Opus + CUE | ✔ | ✔ |

### Tablonun dayanakları (özet)

- **djay Pro** — Mac kılavuzu: Automix iki kipte çalışır. *DJ Mix* beatmatch yapar; *Auto Play*
  parçayı baştan sona çalar ve saniye cinsinden crossfade uygular ("Skip Trim Sections"
  seçeneği var). Tempo eşleme seçenekleri: *Sync*, *Sync + Tempo Blend*, *Automatic*. Diğer
  seçenekler: "Use Saved Transition Markers" ve "Limit Playback Duration per Song". Geçiş noktaları
  otomatik seçilir. Her geçişin köşeli parantezleri düzenlenebilir, ama düzenlemeler saklanmaz.
  Kaynak seçenekleri: Current Playlist, Matching Songs, Queue, Manual. "Shuffle … takes the key and
  tempo into account."
  - 2017 "Automix AI": insan DJ setleriyle eğitilmiş; intro/outro bulur, EQ/filtreyi
    eniyiler (basın).
  - djay Pro 6 (1 Aralık 2026): cihaz üzerinde bölüm algılayan "TrackSense" ve uyuma göre sıralayan,
    cümleye hizalı geçişler yapan "Automix 2.0" (basın; kılavuzda henüz ayrıntı yok).
- **VirtualDJ** — kılavuz: Automix türleri *Smart* (outro/intro'dan en iyi nokta, ~4–8 s),
  *Fade* (Intro/Outro'yu kaldır | sessizliği kaldır | hiçbir şey), *Fade out/Cut in* ve *None*.
  - Fade kipinde beatmatch yalnız tempolar yakınsa yapılır (`autoMixBeatMatchOnFade`).
  - `automixTempoMode` en çok ±%10 tempo değişimine izin verir; `automixMaxLength` parça başı çalma
    süresini sınırlar.
  - Ton sıralaması yok, yalnız karıştırma (shuffle) var.
  - Automix Editor'da her parça çifti için mix noktası ve "Match BPM" ayarlanır ve kaydedilir.
- **rekordbox** — Automix, listeyi "smooth and natural mixing" ile çalar. *MIX POINT LINK*,
  kullanıcının koyduğu cue noktalarını BEAT SYNC ile bağlar. Yani geçiş noktalarını kullanıcı
  belirler; yarı otomatiktir. Bazı MIDI cihazlarında plana bağlı olarak kilitlidir.
- **Serato DJ Pro** — *Autoplay*, çalan parça bitince sıradakini başlatır (çevrimdışı kipte).
  Kullanıcılar otomatik crossfade istemiştir.
- **Traktor** — *Cruise Mode*, listeyi "Auto Crossfade Time" ve fade-out işaretleriyle çalar.
  Traktor Pro 4'te esnek (değişken) beat ızgarası vardır; Cruise Mode'un bununla ilişkisi
  belgelenmemiştir.
- **Engine DJ** — yalnız sürekli çalma vardır; toplulukta "automix" istekleri açık duruyor.
- **Mixxx** — kılavuz (2.6): Auto DJ kipleri *Full Intro + Outro* (varsayılan), *Fade At Outro
  Start*, *Full Track*, *Skip Silence* ve *Skip Silence Start Full Volume*.
  - Sessizlik eşiği −60 dBFS. Intro bitişini ve outro başlangıcını kullanıcı işaretler.
  - Kılavuzun kendi ifadesi: "does not take into account the volume … frequency content … rhythms".
  - Kod okuması (`src/library/autodj/autodjprocessor.cpp`, 1967 satır): geçişler saniye tabanlı
    crossfader hareketleridir; vuruş ya da EQ mantığı yoktur.
- **DJ.Studio** — "Harmonize" (eski adı Automix), BPM ve Camelot tonuna göre sıralar; ikisi
  arasındaki öncelik bir sürgüyle ayarlanır. Enerji kriteri yoktur.
  - Zaman çizelgesinde geçişler düzenlenir.
  - Dışa aktarım: WAV/MP3/FLAC/MP4, rekordbox/Serato vb. için listeler, Ableton projesi.
- **Apple Music AutoMix** (iOS 26, 2025) — zaman esnetme ve beatmatch yapar. Yalnız akış kataloğuyla
  çalışır; yerel dosya kullanmaz, AirPlay üzerinden çalışmaz.
- **Spotify Mix** (Ağustos 2025 beta, Premium) — kullanıcının kendi listelerinde otomatik ya da
  özel geçişler yapar. Hazır geçiş türleri Fade/Rise/Blend'dir; BPM ve ton gösterilir. Gerçek
  zamanlı DJ'lik değildir.
- **lenvdv/auto-dj** — Vande Veire & De Bie 2018 (EURASIP JASMP). Kod okundu. Bileşenler:
  - Drum & Bass'e özel: ML downbeat izleyici, yüksek/düşük enerji bölümlerine yapısal ayırma.
  - Üç geçiş türü: *double drop*, *rolling*, *relaxed*. Uzunluklar 16/32 downbeat; türler arası
    bir geçiş olasılık matrisi var.
  - Ses, alçak ve yüksek EQ için geçiş profilleri.
  - Şarkı sesi (vokal) modeliyle vokal çakışması tahmini.
  - Tema PCA'sıyla parça seçimi; `MAX_SONGS_IN_SAME_KEY = 6`.
  - Makaleye göre 160 + 220 parçada açıklamaların %91'i tamamen doğru. 18 D&B dinleyicisiyle
    dinleme testi yapılmış.
- **MZehren/Automix** — Zehren, Alunno & Bientinesi. Cue noktaları DJ görüşmelerinden çıkarılan
  kurallarla bulunur: öznitelik başına "checkerboard" yenilik eğrisi, tepe seçimi, ölçüye
  nicemleme. Ön baskıya göre üretilen noktaların ~%96'sı miks için iyi kalitede. Dergi sürümü:
  *Computer Music Journal* 46(3), 2022. Kurulumu eski bir madmom çatalına ve Python 2 ortamına
  dayanıyor.
- **DJtransGAN** — Chen vd., ICASSP 2022. İki parça arasındaki geçişi türevlenebilir fader ve
  EQ'yla bir GAN'a ürettirir. Eğitim verisi lisans nedeniyle paylaşılmamış; önceden eğitilmiş
  model var.
- **VertexSelection/automix-engine** — yalnız iki şarkı (song1/song2) alır. Bileşenler:
  - CUE-DETR cue noktaları ve Demucs ile 4 stem.
  - 32 vuruşluk örtüşme; vokal boşluğunu bekler.
  - Tempo özgün değerine 6,48 s içinde döner.
  - Rubber Band `--fine` kullanır; kayan sonuçları reddeder ve JSON raporu yazar.
  - LGPL-2.1 lisanslı, 17★.

### GitHub'daki diğer projeler (yıldız sırasıyla, 17.12.2026)

| Proje | ★ | Ne? |
|---|---|---|
| mixxxdj/mixxx | 7534 | Tam DJ yazılımı (C++), Auto DJ dahil |
| MTG/essentia | 3853 | MIR kütüphanesi (AGPL): ton, BPM, ses yüksekliği |
| CPJKU/madmom | 1752 | MIR kütüphanesi: vuruş/downbeat (RNN+DBN) |
| mir-aidj/all-in-one | 902 | Vuruş + downbeat + bölüm sınırı + bölüm etiketi (intro/verse/chorus…), MIT |
| breakfastquay/rubberband | 828 | Zaman esnetme / perde kaydırma (GPL-2) — otodj bunu kullanıyor |
| CPJKU/beat_this | 526 | DBN'siz vuruş + downbeat izleyici (ISMIR 2024), MIT |
| dodiku/MixingBear | 131 | İki parçayı otomatik miksleme (2018) |
| ChenPaulYu/DJtransGAN | 119 | GAN ile geçiş üretimi (ICASSP 2022) |
| beneaze/ClubCraft | 77 | Rust, 2026 |
| kckDeepak/AI-DJ-Mixing-System | 67 | Öğrenci projesi düzeyinde otomatik miks |
| mir-aidj/djmix-analysis | 66 | Gerçek DJ mikslerinin hesaplamalı analizi (ISMIR 2020) |
| mir-aidj/transition-analysis | 50 | Geçiş bölgelerinin alt bant analiziyle tersine mühendisliği (NIME 2021) |
| MZehren/Automix | 44 | Cue noktası algılama (CMJ 2022) |
| walkywalker/automix | 25 | — |
| cameronbracken/mix-machine | 21 | 2015 |
| VertexSelection/automix-engine | 17 | Stem duyarlı iki parça miksi (2026) |
| lenvdv/auto-dj | 13 | Drum & Bass otomatik DJ (2017) |

> ⚠️ **Uyarı.** GitHub aramasında "rekordbox Professional 7 Free…", "djay Pro AI Windows" gibi
> adlarla **korsan/kırık sürüm** dağıttığını ima eden depolar çıktı. Bunlar meşru yazılım değildir
> ve sık sık **zararlı yazılım** taşır. Listeye alınmadı; indirilmemeli, çalıştırılmamalı.

---

## 2. Akademik soy ağacı

| Yıl | Çalışma | Katkı |
|---|---|---|
| 2000/2006 | Cliff, *hpDJ* (HP Labs; HPL-2000-104, HPL-2005-88) | İlk tam otomatik dans müziği DJ'i; makro (sıralama) / mikro (miks) ayrımı; zaman esnetmeyle beatmatch |
| 2009 | Ishizaki vd., ISMIR (Kobe) | Tempo değişiminin dinleyicide yarattığı **rahatsızlık fonksiyonu**; en iyi buluşma temposu (otodj bunu kullanıyor) |
| 2018 | Vande Veire & De Bie, EURASIP JASMP | Ham sesten tam otomatik D&B DJ'i; açık kaynak |
| 2020 | Kim vd., ISMIR | 1.557 gerçek miks / 20.765 geçiş: cue noktası, geçiş uzunluğu, tempo/ton değişimi istatistikleri |
| 2021 | Kim vd., NIME | Geçişlerde fader/EQ eğrilerini alt bant + dışbükey eniyilemeyle geri çıkarma |
| 2022 | Chen vd., ICASSP (DJtransGAN) | Türevlenebilir DJ mikseri + GAN |
| 2022 | Zehren, Alunno & Bientinesi, CMJ 46(3) | DJ görüşmelerinden kural tabanlı cue noktaları |
| 2023 | Kim & Nam, WASPAA (All-In-One) | Stemlerden vuruş + downbeat + yapı, tek modelde |
| 2024 | Foscarin, Schlüter & Widmer, ISMIR (Beat This!) | DBN son işlemesiz vuruş/downbeat |
| 2024 | Argüello, Lanzendörfer & Wattenhofer, ISMIR (CUE-DETR) | Cue noktası = mel spektrogramda nesne algılama; EDM-CUE veri kümesi (4.710 parça, ~21 bin cue) |

---

## 3. Neler var, neler **yok**? (piyasadaki boşluklar)

1. **Enerji eğrisi / set dramaturjisi yok.** İncelenen hiçbir ticari otomatik DJ'in belgelerinde
   "ısınma → tepe → iniş" gibi bir enerji planı yok. Sıralama yapanlar (DJ.Studio, djay)
   BPM ve tona bakıyor; enerji eğrisi insan DJ'liğinin temeli olduğu halde otomasyonda eksik.
2. **Şeffaflık ve ölçüm yok.** Ticari ürünler bir geçişi *neden* seçtiğini ya da hizalamanın
   kaç milisaniye tuttuğunu söylemiyor. Açık kaynakta yalnız automix-engine ve otodj rapor yazıyor.
3. **Vokal çakışmasını önleme yalnız araştırmada.** lenvdv/auto-dj (şarkı sesi modeli) ve
   automix-engine (Demucs + vokal boşluğu) bunu yapıyor. Ticari belgelerde böyle bir özellik yok.
   Stem ayırma artık her büyük yazılımda var, ama automix'e bağlandığı belgelenmemiş.
4. **Çevrimdışı, tekrarlanabilir dışa aktarım nadir.** DJ yazılımlarının automix'i gerçek
   zamanlıdır; "dosyaya miks" ancak canlı kayıtla alınır. DJ.Studio bu boşluğu dolduran ticari
   istisnadır.
5. **Akış servislerinin automix'i kapalı bahçe.** Apple ve Spotify yalnız kendi kataloglarında
   çalışıyor; yerel dosya ve dışa aktarım yok.
6. **Tempo değişimi kural tabanlı ve kaba.** Örnek: VirtualDJ ±%10 sınırı. Dinleyicinin algısına
   dayalı bir rahatsızlık modeli (Ishizaki 2009) ticari belgelerde görülmüyor.
7. **Türe genelleme zayıf.** Araştırma sistemleri tek bir türe göre ayarlanmış: D&B (lenvdv), EDM
   (CUE-DETR, Zehren). Değişken tempolu müzikte (canlı davul, eski disko) otomatik miks kalitesi
   belgelenmemiş.
8. **Ortak değerlendirme ölçütü yok.** Otomatik miks kalitesi için standart bir kıyaslama
   (benchmark) yok. Dinleme testleri küçük, ör. 18 dinleyici.
9. **Opus desteği DJ dünyasında yok.** rekordbox, CDJ/XDJ ve Serato'nun desteklediği biçimler
   arasında Opus bulunmuyor. Ayrıntı: `opus-ve-ses-bicimleri.md`.

## 4. otodj nerede duruyor?

**Güçlü yanları** (ölçümler README'de):
- Sıralamada enerji eğrisi ile tempo, ton ve kroma uyumunu birlikte kullanıyor.
- Ishizaki'nin rahatsızlık modeliyle iki parçayı ortak tempoda buluşturuyor.
- Cümleye hizalı, bas takaslı geçişler yapıyor.
- Hizalama hatasını ölçüp raporluyor (sentetik testte ±3 ms).
- Çevrimdışı WAV/FLAC/MP3/Opus ve CUE dosyası yazıyor; tümüyle açık.

**Eksikleri** (dürüst liste):
- **Ton algılama zayıf:** sentetik testte 16 parçanın yalnız 6'sı tutuyor. Dosyada Mixed In
  Key/rekordbox ton etiketi varsa o kullanılıyor.
- **Yapı algısı kaba:** yalnız yenilik eğrisine ve 32 vuruşluk cümleye bakıyor; "drop",
  "breakdown", "vokal" gibi etiketler yok.
- **Vokal çakışması kontrolü yok.**
- **Geçiş başına önizleme/düzenleme arayüzü yok.**
- **Gerçek müzikte henüz sınanmadı:** testler sentetik parçalarla yapıldı.

## 5. Önerilen yol haritası (öncelik sırasıyla)

1. **Gerçek müzikle doğrulama.** Kullanıcının parçalarıyla hizalama ve downbeat hatalarını
   ölçmek; gerekirse `beat_this` (MIT) ya da `allin1` (MIT; NATTEN + madmom gerektirir) isteğe
   bağlı arka uç olarak eklemek.
2. **Yapı etiketleri.** `allin1` bölüm etiketleri ya da CUE-DETR cue noktalarıyla geçişi "outro →
   intro" veya "breakdown" bölgelerine yerleştirmek.
3. **Vokal çakışmasını önleme.** Demucs (MIT) ile vokal etkinliğini bulmak; iki vokal üst üste
   geliyorsa geçişi kaydırmak ya da vokali kısmak.
4. **Daha iyi ton algılama.** Daha güçlü bir model kullanmak. Essentia'nın anahtar çıkarıcısı
   AGPL lisanslı; lisans uyumu ayrıca düşünülmeli.
5. **Geçiş başına önizleme ve düzenleme.** `plan.json` üzerinden çift yönlü çalışan küçük bir
   arayüz.
6. **Küçük bir dinleme testi.** MUSHRA benzeri bir düzenle otodj geçişlerini insan DJ
   geçişleriyle karşılaştırmak.

---

## Kaynaklar

**Ticari ürün belgeleri**
- Algoriddim, djay Pro Mac kılavuzu — Automix ayarları: <https://help.algoriddim.com/user-manual/djay-pro-mac/settings/automix>; Automix kullanımı: <https://help.algoriddim.com/user-manual/djay-pro-mac/mixing/automix/using-automix>
- VirtualDJ kılavuzu — Automix: <https://www.virtualdj.com/manuals/virtualdj/interface/browser/sideview/automix.html>; Automix Editor: <https://www.virtualdj.com/manuals/virtualdj/editors/automixeditor.html>
- rekordbox — MIX POINT LINK SSS: <https://rekordbox.com/en/support/faq/mixpoint-link-7/>
- Serato DJ Pro 4.0 yazılım özeti: <https://support.serato.com/hc/en-us/articles/14173738028175-Software-Overview-Serato-DJ-Pro-4-0>
- Native Instruments — Traktor Cruise Mode: <https://support.native-instruments.com/support/solutions/articles/69000879534>
- Mixxx kılavuzu 2.6 — DJing with Mixxx: <https://manual.mixxx.org/2.6/en/chapters/djing_with_mixxx>; intro/outro blog yazısı: <https://mixxx.org/news/2020-07-09-intro-outro-sections>
- DJ.Studio — Automix yardım sayfası: <https://help.dj.studio/en/articles/7878402-automix>; Harmonize: <https://dj.studio/harmonize>; Sound On Sound incelemesi: <https://www.soundonsound.com/reviews/dj-studio>
- Apple Music AutoMix: Apple destek sayfaları ve MacRumors/TechRadar haberleri (2025)
- Spotify Mix: TechCrunch (19.08.2025) ve Tom's Guide haberleri
- djay Pro 6 / Automix 2.0: DJ Mag, Attack Magazine, Magnetic Magazine, Digital DJ Tips haberleri (Aralık 2026)

**Akademik**
- Cliff, D. hpDJ üzerine HP Labs teknik raporu HPL-2005-88 (2000 tarihli HPL-2000-104 raporunun devamı; içeriği bu derlemede ayrıntılı okunmadı): <https://eprints.soton.ac.uk/262144/>
- Ishizaki, H. vd. (2009). *Full-automatic DJ mixing system with optimal tempo adjustment based on measurement function of user discomfort.* ISMIR, 135–140: <https://zenodo.org/record/1418230>
- Vande Veire, L., De Bie, T. (2018). *From raw audio to a seamless mix: creating an automated DJ system for Drum and Bass.* EURASIP JASMP: <https://link.springer.com/article/10.1186/s13636-018-0134-8>
- Kim, T., Choi, M., Sacks, E., Yang, Y.-H., Nam, J. (2020). *A computational analysis of real-world DJ mixes using mix-to-track subsequence alignment.* ISMIR: <https://arxiv.org/abs/2008.10267>
- Chen, B.-Y. vd. (2022). *Automatic DJ transitions with differentiable audio effects and generative adversarial networks.* ICASSP: <https://arxiv.org/abs/2110.06525>
- Zehren, M., Alunno, M., Bientinesi, P. (2022). *Automatic detection of cue points for the emulation of DJ mixing.* Computer Music Journal 46(3): 67–82. Ön baskı: <https://arxiv.org/abs/2007.08411>
- Kim, T., Nam, J. (2023). *All-in-one metrical and functional structure analysis with neighborhood attentions on demixed audio.* WASPAA: <https://arxiv.org/abs/2307.16425>
- Foscarin, F., Schlüter, J., Widmer, G. (2024). *Beat this! Accurate beat tracking without DBN postprocessing.* ISMIR: <https://arxiv.org/abs/2407.21658>
- Argüello, G., Lanzendörfer, L. A., Wattenhofer, R. (2024). *Cue point estimation using object detection.* ISMIR: <https://arxiv.org/abs/2407.06823>

**Kod depoları** (çalıştırılmadan okundu): github.com/mixxxdj/mixxx, lenvdv/auto-dj,
MZehren/Automix, ChenPaulYu/DJtransGAN, VertexSelection/automix-engine, mir-aidj/all-in-one,
CPJKU/beat_this.
