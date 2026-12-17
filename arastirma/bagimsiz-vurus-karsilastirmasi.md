# otodj — bağımsız vuruş karşılaştırması (17 Aralık 2026)

Kalite denetiminde (`kalite-denetimi.md`) vuruş ızgarasının doğruluğu yalnız otodj'nin kendi
ölçümleriyle sınanabilmişti. Elle işaretlenmiş bir "doğru cevap" olmadığı için bu kez otodj'den
tamamen bağımsız, eğitilmiş bir vuruş izleyiciyle karşılaştırma yapıldı. İki gerçek hata bulundu
ve düzeltildi:

| # | Bulgu | Etki | Durum |
|---|---|---|---|
| 1 | **Yarım vuruş (arka vuruş) hatası.** 12 parçanın 3'ünde ızgara bas davulun değil, arka vuruştaki basın üstündeydi | Eski mikste 11 geçişin en az 4'ünde (6, 8, 9, 11) iki parçanın davulları yarım vuruş kayık çaldı | Düzeltildi (analiz sürümü 8) |
| 2 | **Ölçü başı bir vuruş kayık.** 26 parçanın yalnız 11'inde ölçü başının tek/çift sınıfı doğruydu | Geçişte bir parçanın el çırpmaları (2. ve 4. vuruş) ötekinin 1. ve 3. vuruşuna düşebiliyordu | Düzeltildi: 23/26 |
| 3 | Miksteki hiza ölçümü (`tracklist.txt`'deki "ölçülen hiza farkı") yarım vuruş hatasını göremiyor | Eski miksteki çakışmalar raporda "0,5 ms" gibi görünüyordu | Belgelendi |
| 4 | Ölçü başının yarım ölçü (2 vuruş) belirsizliği, iki parçada tempo anlaşmazlığı | Cümle hizası 2 vuruş kayabilir | Açık |

## Yöntem

**Bağımsız izleyici.** beat_this 1.1.0 (Foscarin, Schlüter ve Widmer, ISMIR 2024; MIT lisanslı).
Transformer tabanlı, yaklaşık 20 milyon parametreli bir ağ. Vuruş ve ölçü başlarını, sık kullanılan
DBN (dinamik Bayes ağı) son işlemi olmadan, en küçük son işlemle verir. Bu yüzden sabit tempo ya da
ölçü varsayımı yapmaz. "final0" ağırlıkları, 4 çekirdekli CPU'da PyTorch ile çalıştırıldı.
beat_this otodj'nin bağımlılığı **değildir**: yalnız bu karşılaştırma için ayrı bir sanal ortama
kuruldu (PyTorch ile ~5 GB).

**Ölçütler.**
- Çıktısı 50 kare/s'dir (20 ms). Vuruş anları logit tepesinde parabolik aradeğerle inceltildi.
- Vuruş F ölçüsü ±70 ms toleransla (MIREX / mir_eval geleneği), ilk 5 saniye sayılmadan hesaplandı.
- Ayrıca otodj ızgarası yarım vuruş kaydırılmış, iki katına çıkarılmış ve yarıya indirilmiş
  hâlleriyle F hesaplandı (arka vuruş / çift / yarım tempo hataları).
- Ölçü başı için k, beat_this ölçü başlarının otodj'nin ölçü başına göre en sık düştüğü kaymadır
  (0–3 vuruş). "Güven" o kaymanın payıdır.

**beat_this kesin doğru sayılmadı.** Her anlaşmazlık ayrıca iki modelden de bağımsız fiziksel bir
ölçütle incelendi: ses, vuruş aralıklarına göre katlanıp yüzlerce vuruşun ortalaması alındı (aşağıda).

**Veri.**
- Gerçek müzik denemesindeki 12 parça (`gercek-muzik-denemesi.md`).
- Kural seçiminden sonra ayrıca indirilen 14 parça (doğrulama kümesi). Kural bu parçalara
  bakılmadan seçildi.
- Hepsi Internet Archive netlabel koleksiyonundan, Creative Commons lisanslı; liste ve lisanslar en
  sonda.
- Doğrulama kümesinin çoğu NC-ND (türetilemez) lisanslı olduğundan yalnız analizde kullanıldı;
  bunlarla miks yapılmadı ve hiçbir ses dosyası depoya konmadı.

## 1. Yarım vuruş hatası

### Bulgu

| Parça | F (eski, analiz 7) | F (arka vuruş varsayımıyla) | F (yeni, analiz 8) |
|---|---|---|---|
| Pushing us to the top | 1,000 | | 1,000 |
| resize your mind | 0,993 | | 0,993 |
| inside the blue tube | 0,916 | | 0,916 |
| Plaisir | 0,729 | | 0,729 |
| **Turn** | **0,066** | 0,964 | **0,964** |
| **Mikado** | **0,000** | 0,999 | **0,999** |
| Windfall | 0,890 | | 0,890 |
| Der Schuffle Waffle Deep | 0,972 | | 0,972 |
| Some Kind of Sign | 0,984 | | 0,983 |
| **Miga 03 - Capibara Verde** | **0,089** | 0,948 | **0,948** |
| Everything Is Gonna Be Allright | 0,998 | | 0,998 |
| Let's Fly | 0,313 | (tempo: beat_this 186,9, otodj 110,4) | 0,313 |
| **Ortalama / medyan** | 0,663 / 0,903 | | **0,892 / 0,968** |

Uyuşan parçalarda iki izleyicinin vuruşları arasındaki ortalama fark −17 ile +8 ms arasında
kaldı. Bu, ±70 ms toleransın çok içinde ve otodj'nin sabit −9,2 ms ölçüm kayması düzeltmesiyle
tutarlı.

### Fiziksel kanıt: katlanmış profiller

Bir sesin 30–90 Hz bandı (bas davulun gövdesi) ve 8–10,9 kHz bandı (hi-hat) vuruş aralıklarına
göre katlanıp ortalandı. Dört-dörtlük house/techno'da davul vuruşta, açık hi-hat arka vuruştadır.
Yüzlerce vuruşun ortalaması tek tek gürültüleri bastırır.

| | otodj (analiz 7) ızgarasında | beat_this ızgarasında |
|---|---|---|
| Turn | bas yükselişi evre 0,500, hi-hat tepesi 0,000 | 0,995 (≈ 0) ve 0,5 |
| Miga | 0,495 ve 0,000 | 0,995 ve 0,5 |
| Mikado | bas tepesi 0,61 | 0,10, hi-hat 0,5 |
| Uyuşan 9 parça | yükseliş 0,02–0,12, hi-hat ≈ 0,5 | aynı |

Üç parçada otodj'nin "vuruş" dediği yerde hi-hat, "arka vuruş" dediği yerde davul vardı. Bu
anlaşmazlıklarda beat_this haklıydı.

### Neden: eski ölçüt

Eski arka vuruş denetimi, vurmalı (HPSS) bileşenin 120 Hz altı başlangıç zarfını vuruşta ve
yarım vuruş ötesinde karşılaştırıyordu. Oran 0,8'in altındaysa ızgarayı kaydırıyordu. Arka
vuruşta güçlü bas notaları olan parçalarda oran belirsiz bölgede kaldı: Turn 0,89, Mikado 1,01,
Miga 1,35. Doğru kaydırılan parçalarda oran 0,34–0,55 idi.

### Yeni ölçüt: katlanmış bas yükselişinin evresi

Ham sinyalin 30–90 Hz RMS zarfı (10 ms pencere, ~1 ms adım) vuruşlara göre 200 evreye katlanır.
En dik yükselişin evresi φ bulunur (`analysis.rise_phase`). Gerekçe, iki sesin atak hızının
farklı olmasıdır:
- Bas davulun atağı birkaç milisaniyedir.
- Bas notalarınınki çoğunlukla daha yumuşaktır.

Ortalamada en dik yükseliş davulun vuruşudur. Kural şöyle işler:
1. φ ∈ [0,25, 0,75) ise ızgara yarım vuruş kaydırılır.
2. φ sınırlara (0,25 / 0,75) 0,1'den yakınsa aynı ölçüt vurmalı bileşende denenir.
3. O da belirsizse eski orana dönülür.

Seçim, beat_this ile evre tutarlılığı ≥ 0,85 olan 21 parçada yapıldı. Kaydırma kararından önceki
ızgarada doğru karar sayıldı:

| Ölçüt | 12 parça (11 güvenilir) | Doğrulama kümesi (10 güvenilir) | Toplam |
|---|---|---|---|
| Eski oran | 8/11 | 9/10 (AJSARS'ı kaçırıyor, oran 0,87) | 17/21 |
| Ham sinyalde evre | 11/11 (Mikado φ 0,745, sınırda) | 10/10 (Candlelight φ 0,770, sınırda) | 21/21 |
| Vurmalı bileşende evre | 10/11 (Plaisir'i kaçırıyor) | 10/10 | 20/21 |
| **Uygulanan birleşik kural** | 11/11 | 10/10 | **21/21** |

Sınırda kalan iki parça vurmalı bileşenle doğru çözüldü.

### Doğrulama kümesi (analiz 8)

| Parça | F | Not |
|---|---|---|
| Candlelight Session | 0,842 | evre kuralı vurmalı bileşenden, kaydırma yok |
| Du und Ich (A.J.S.A.R.S) | 0,931 | kaydırıldı; eski kural kaydırmazdı |
| quadro / running with stars / Electro Magnetic / stagdoodledoo | 1,000 | |
| sunset at paula's | 0,999 | |
| Moonou (Ill-Luzion Remix) | 0,971 | kaydırıldı |
| Err9rphobia | 0,919 | |
| La Conjoncture Actuelle | 0,918 | |
| Embalse | 0,642 | aşağıya bakın |
| La Xtone / original moscow life form | 0,600 | aşağıya bakın |
| Warriors of waterfalls | 0,238 | tempo anlaşmazlığı: otodj 108, beat_this 135 BPM |

**Düşük F'nin nedeni Embalse, La Xtone ve moscow'da beat_this.**
- Parça 32 vuruşluk dilimlere bölünüp her dilimde iki izleyicinin evre farkı ve yerel tempo ölçüldü.
- Yerel tempolar uyuşuyor: 126,04 / 126,00, 93,99 / 94,00 ve 126,02 / 126,00 BPM.
- beat_this bölümden bölüme 0 ile 0,5 vuruş arasında atlıyor.
- otodj'nin sabit ızgarası parça boyunca tutarlı; katlanmış bas evresi 0,015–0,035.

Sabit tempolu elektronik müzikte bu, sabit ızgara varsayımının bir üstünlüğü. beat_this bu
varsayımı bilerek yapmıyor.

**Warriors (108 / 135 BPM) ve Let's Fly (110 / 187 BPM) gerçek tempo anlaşmazlıkları.** İkisinin de
ritmi belirsiz; açık konular arasında.

### Eski miksteki etkisi

Eski miks (analiz 7) üç yoldan incelendi:
1. **Izgaraların evre farkı.** Her geçişin kullandığı bölgelerde (A'nın son, B'nin ilk 64 vuruşu)
   ızgaraların beat_this'e göre evre farkı ölçüldü. Fark 5, 6, 8, 9 ve 11. geçişlerde ±0,5 vuruştu.
2. **Bas takasında evre sıçraması.** Miksin kendisinde, geçişin ızgarasıyla katlanan 30–90 Hz zarfı
   bas takasında (takastan önce yalnız A'nın, sonra yalnız B'nin bası çalar) yarım vuruş sıçradı:
   3, 6, 7, 8, 9, 10 ve 11. geçişlerde |0,43–0,49|.
3. **Sonuç.** İki gösterge **6, 8, 9 ve 11.** geçişlerde birlikte kesin bir çakışma gösteriyor.
   Diğerlerinde çelişiyorlar. Nedeni: bazı intro/outro'larda davul yok, bas arka vuruşta.
   Aşağıdaki yeni miks denetimi, ikinci göstergenin tek başına neden yanıltıcı olabileceğini de
   gösteriyor.

### Hiza ölçümünün kör noktası

`render.measure_alignment` iki parçanın tam bant başlangıç zarflarını ±P/4 içinde çapraz
ilintiliyor. On altılık hi-hat'ler her çeyrek vuruşta bir tepe ürettiği için yarım vuruşluk bir
hata bu pencerede sıfıra yakın bir gecikme gibi görünür. Eski miksin `tracklist.txt`'sinde
çakışan dört geçiş (6, 8, 9, 11) −0,5 / −0,8 / +0,1 / +0,2 ms okunuyordu. Bu ölçüm yalnız
küçük kaymaları yakalamak içindir; vuruş fazının doğruluğunu kanıtlamaz.

### Küçük kaymaların düzeltilmesi (0.2.1)

Ölçümün güvenilirliği bağımsız bir yöntemle sınandı. Kaynak dosyalarda, geçişte kullanılan her
vuruşun ±¼ vuruş çevresindeki tam bant spektral akı tepesinin ızgaraya göre konumu bulundu. İki
parçanın medyanları farkı esnetme oranıyla miks zamanına çevrildi. Sonuçlar:
- 12 parçalık miksin 11 geçişinin 8'inde iki ölçüm 0–4,5 ms içinde uyuştu.
- 3. geçişte iki ölçüm de aynı yönde: otodj −19,6, bağımsız ölçüm −11,6 ms (kick bandı −14,5).
- İki geçişte ölçümler çelişti:
  - 1. geçiş (belirsiz ritimli Let's Fly): otodj +101,8, bağımsız ölçüm +0,6 ms.
  - 11. geçiş: bağımsız ölçüm güvenilmez. Plaisir'in outro'sunda net atak yok.
- Ayrı bir 5 parçalık denemede 155 BPM'lik bir parçanın (YouTube'dan alınmış, vuruşları bölümden
  bölüme 25–50 ms kayan bir sürüm) 165 BPM'lik bir parçaya geçişinde iki ölçüm de ~38 ms buldu
  (+37,7 / +38,6).

Bu yüzden 0.2.1'de ölçülen fark 8 ms ile ⅛ vuruş arasındaysa gelen parça ve sonrası o kadar
kaydırılıyor (`render.alignment_fix_ms`). Kalan fark yeniden ölçülüp `tracklist.txt`'ye
yazılıyor.
- **Alt sınır:** Kusursuz sentetik parçalarda ölçüm 5,8 ms'ye kadar okuyordu; 8 ms bu gürültünün
  üstünde.
- **Üst sınır:** Let's Fly'daki gibi güvenilmez sonuçları dışarıda bırakıyor.
- **Sonuç:** 5 parçalık denemede 38 ms'lik geçiş "+37,7 ms düzeltildi (kalan −0,2 ms)" oldu.
  12 parçalık mikste bu kural yalnız 3. geçişi değiştirirdi. Bağımsız ölçüme göre fark −11,6
  ms'den +8 ms'ye iner. Kick bandına göre ise −14,5 ms'den +5 ms'ye iner. Bu bir hesap; miks
  yeniden üretilmedi.

### Arka vuruş ipucu: senkoplu davul ve arka vuruştaki bas (analiz 10)

Bas davulu kuralı dört-dörtlük varsayar: bas davulu her vuruştadır. Ayrı bir 10 parçalık deneme
kümesinde (rock, eurodance, phonk, pop; telifli, depoya konmadı) bu varsayım iki parçada çöktü.
beat_this'e göre iki parçada da otodj ızgarası yarım vuruş kaymıştı (otodj vuruşlarının %97'si ve
%94'ü beat_this vuruşlarının tam ortasında):
- **Rock parçası, 98 BPM.** Davul senkoplu: bas davulu çoğu zaman "ve"lerde. Katlanmış bas yükselişi
  vuruşun ortasını gösterdi (evre 0,505) ve kural ızgarayı davula kaydırdı.
- **Eurodance parçası, 134 BPM.** Bas notaları arka vuruşta ve güçlü; bas davulu bandında vuruş ile
  arka vuruş neredeyse eşit (katlanmış vurmalı atak 0,93 / 1,00).

Hangi ızgaranın doğru olduğu iki ayrı fiziksel ölçümle sınandı:
- **Bant katlaması.** Vurmalı (HPSS) bileşenin bantlardaki atak gücü vuruş içi evreye katlandı. Rock
  parçasında trampet gövdesi (150–400 Hz), 2–8 kHz ve armonik bas başlangıçları beat_this
  ızgarasında evre 0'da, otodj ızgarasında evre ½'deydi.
- **İki vuruşluk katlama.** Trampet/çırpma yalnız 2 ve 4'te çaldığı için iki vuruşluk döngüde tek
  taraflı bir tepe verir. Bu tepe beat_this ızgarasında vuruşta (evre 0,94 ve 0,88), otodj
  ızgarasında vuruşun ortasındaydı (0,44 ve 0,38). Katlamada ataklar, STFT penceresi yüzünden
  gerçek andan biraz önce görünür.

Yeni ölçüt aynı `backbeat()` ölçütünü iki ızgarada karşılaştırır: son ızgarada (s₀, oran₀) ve yarım
vuruş kaydırılmışında (sₕ, oranₕ). Ölçüt ±0,12 vuruş penceresiyle çalıştığı için arka vuruştaki
hi-hat'ler ölçüyü etkilemez. Kaydırma koşulu:

- oranₕ ≥ 1,1 ve oranₕ > oran₀ (kaydırılmışta iki arka vuruş da belirgin),
- |sₕ| ≥ 0,1 ve |sₕ| ≥ 3·|s₀| (karşıtlık mevcut ızgaradakinin en az 3 katı).

36 parçadaki değerler (26 CC parçası ve iki 5'lik deneme kümesi; beat_this ilişkisi analiz 9'a göre):

| | Kaydırılması gereken 2 parça | Öteki 34 parça |
|---|---|---|
| \|sₕ\| / \|s₀\| | 5,8 ve 10,6 | 4 parçada > 3 (3,75–20); bunların oranₕ'si < 1,1 ya da \|sₕ\| < 0,1 |
| oranₕ | 1,27 ve 1,20 | oranₕ ≥ 1,1 olan 6 parçada \|sₕ\|/\|s₀\| ≤ 1,74 |
| Karar | 2/2 kaydırıldı | 0/34 kaydırıldı |

İlk taslakta "mevcut ızgarada belirgin arka vuruş yoksa (oran₀ < 1,25)" koşulu vardı. Sentetik bir
rock ritminde (bas davulu yalnız "ve"lerde, trampet 2 ve 4'te) bu koşul kuralı engelledi: yanlış
ızgarada bas davulunun "tık" sesi de iki vuruşta bir tekrarlıyor ve oran₀ = 1,34 çıkıyordu. Koşul,
iki ızgaranın doğrudan karşılaştırılmasıyla değiştirildi. Sentetik ritim artık 0,9 ms hatayla doğru
ızgarada bitiyor; eski sürüm yarım vuruş (300 ms) kayıktı. Bu ritim kalıcı bir test oldu.

**Sonuç (analiz 10):** 36 parçanın 34'ünde ızgara, ölçü başı ve cümle başı analiz 9 ile birebir aynı
(vuruşlar 0,1 ms içinde). Değişen iki parçada beat_this vuruş uyumu 0,00 → 0,97 ve 0,03 → 0,94.
Bu parçalarla yapılan miksler, beat_this'in kaynaktaki vuruşları planın zaman eşlemesiyle miks
zamanına taşınarak denetlendi:
- **Uzun karışımlar.** Eski hâlinde iki geçişte vuruşların %79'u ve %100'ü yarım vuruş ayrı
  düşüyordu. Düzeltmeden sonra %84'ü ve %100'ü 1/8 vuruş içinde (medyan −6,8 ve +5,7 ms).
- **Drop geçişleri.** Drop, çıkan parçanın gerçek ızgarasına göre eskiden +222…+278 ms
  (yaklaşık yarım vuruş) yanlış düşüyordu. Şimdi −33…+31 ms; ±31 ms'lik iki geçişte çıkan
  parçanın son ölçüleri break ya da outro.

Kalan sorun: rock parçasında ölçü başı beat_this'ten yarım ölçü (2 vuruş) farklı. Trampet 2 ve 4'te
olduğu için tek/çift sınıfı doğru (otodj ölçüsünde trampet 2. ve 4. konumda). Ama 1. ile 3. vuruş
arasında hangisinin ölçü başı olduğu, bölüm girişleri karışık konumlarda olduğu için ölçümle
ayrılamadı.

## 2. Ölçü başı (downbeat)

### Bulgu

otodj'nin ölçü başı, akor değişimi (kroma farkı), bas girişi ve enerji artışının en güçlü olduğu
fazı seçiyordu (4'te 1). Bu ölçütün sorunları:
- beat_this ile tam uyum yalnız 10/26 parçadaydı.
- Tek/çift sınıfı (ölçü başı 1 ya da 3'te mi, 2 ya da 4'te mi) yalnız 11/26 parçada uyuşuyordu.
  Bu, yazı-turadan kötü.
- Nedeni: house/techno'da el çırpma ya da trampet 2. ve 4. vuruştadır. Enerji ve başlangıç
  ölçütleri çoğu zaman bu vuruşlarda en güçlü çıkıyor.

Model bağımsız bir sınama için ham sinyalin 1–4 kHz zarfının her vuruş çevresindeki en dik
yükselişi ölçüldü ve ölçüdeki konuma göre ortalandı. Çırpmalar 2 ve 4'te ise
s = (v₂ + v₄ − v₁ − v₃) / Σv > 0 olur. Bu ölçüt de beat_this'in tek/çift sınıfını 26 parçanın
18'inde destekledi; otodj'ninkini yalnız 10'unda destekledi.

### Yeni ölçüt: arka vuruş (backbeat)

Kural `analysis.backbeat` içinde şöyle işler:
1. Vurmalı (HPSS) bileşenin 2–8 kHz zarfı alınır (5 ms pencere). Bu bant çırpma ve trampet
   gürültüsünün bandıdır. Vurmalı bileşen akor ve vokal başlangıçlarını büyük ölçüde dışarıda bırakır.
2. Her vuruşun ±0,12 vuruşluk çevresindeki en dik yükseliş ölçüdeki konuma göre ortalanır: v[0..3].
   Sekizlik ve on altılık hi-hat'ler bu pencerenin dışında kalır.
3. s > 0 ise ölçü başı çift dizinlerde (0 ya da 2), s < 0 ise tek dizinlerdedir.

Kural yalnız arka vuruş **iki taraflı** belirginse uygulanır: iki arka vuruşun ikisi de iki ölçü
başı adayının en az 1,25 katı olmalıdır (`BACKBEAT_ORAN`).
- Trampetin yalnız 3. vuruşta olduğu yarım tempo türlerinde oran 1'in altında kalır ve kural
  devreye girmez. Bu durum sentetik testle sınandı.
- Kural devreye girerse eski öznitelik yalnız kalan iki aday (p ve p+2) arasında seçer.
- Belirgin değilse eski davranış aynen sürer.

### Sonuç (26 parça, analiz 8)

| | Eski | Yeni |
|---|---|---|
| Tek/çift sınıfı beat_this ile uyuşan | 11/26 | **23/26** |
| — beat_this ölçü başı güveni ≥ 0,5 olan 19 parçada | 8/19 | **18/19** |
| Ölçü başı beat_this ile tam aynı | 10/26 | **14/26** |
| — güvenilir 19 parçada | 8/19 | **11/19** |
| 1–4 kHz çırpma sınaması otodj'yi destekliyor (s > 0) | 10/26 | **21/26** |
| Vuruş F ölçüleri | | değişmedi |

Kural 26 parçanın 22'sinde devreye girdi. Girmediği dördünde (Plaisir, Let's Fly, La Conjoncture
Actuelle, Err9rphobia) oran 0,34–0,96 idi. Bu dördünde eski seçim zaten beat_this'le aynı sınıftaydı
(Let's Fly'da beat_this'in ölçü başı güveni 0,32).

**Kalan üç tek/çift anlaşmazlığı (Mikado, Warriors, moscow).** Hem bu kuralın ölçütü (vurmalı
2–8 kHz; oran 1,65 / 2,25 / 3,45) hem ondan bağımsız ham 1–4 kHz sınaması (s = +0,29 / +0,23 /
+0,22) otodj'yi destekliyor. Warriors ve moscow'da beat_this'in ölçü başı güveni de düşük (0,40 ve
0,46). Bu üç parçada hangisinin doğru olduğu dinlenmeden söylenemez.

**Açık konu: yarım ölçü (2 vuruş) belirsizliği.** Tek/çift sınıfı doğru olan parçaların 9'unda
otodj ile beat_this 2 vuruş farklı. Bu durumda çırpmalar yine üst üste gelir, ama cümle
sınırları 2 vuruş kayabilir. Sınıf içindeki seçim için başka öznitelikler de denendi; örneğin yalnız
bas girişi 18 parçada 14 doğru verdi, mevcut birleşik öznitelik 11. Fark küçük örneklemde anlamlı
değil: farklı karar verdikleri 7 parçada 5'e 2, işaret testi p ≈ 0,23. Bu yüzden değiştirilmedi.

## 3. Yeni miksin doğrulanması

Aynı 12 parça analiz 8 ile yeniden mikslendi (61:08, FLAC + Opus 160). Sıra da değişti, çünkü
ölçü ve cümle başları değişti. Denetim beş yoldan yapıldı:

**1. Izgaraların beat_this'e göre evre farkı (geçiş bölgelerinde).**
- 11 geçişin hepsinde en çok 0,041 vuruş.
- Eski mikste 5 geçişte ±0,5 vuruştu.

**2. Geçişlerde çırpmalar üst üste mi?**
- Her geçişin plan gereği eşleşen vuruşları üzerinden, kaynak dosyalarda ölçüldü.
- otodj'nin ölçü başı tahmini kullanılmadı.
- Karar verilebilen 8 geçişin 8'inde çırpmalar üst üste. Kalan 3 geçişte bir parçanın çırpması
  zayıf (|s| < 0,1).
- Eski mikste aynı ölçütle 2 geçişte (7 ve 8) çakışma vardı. Yarım vuruş hatalı parçalarda bu
  ölçüt anlamsızlaştığı için eski miksin sayısı kesin değil.

**3. Her parçanın miksteki gövdesi, kaynaktaki aynı vuruşlarla.**
- Plan yeniden kurulup çıkış vuruş zamanlarıyla katlandı.
- 12 parçanın 10'unda bas evresi kaynakla aynı.
- **Plaisir** mikste 0,515, kaynakta 0,065 çıktı. Rubber Band ile resample çıkışları bant bant
  çapraz ilintilendi: gerçek kayma 30–90 Hz'den 2–8 kHz'e her bantta +1 ms. Yani parça doğru
  yerde.
- Plaisir'in sapmasının nedeni ölçütün kendisi. R3'ün bas bandındaki uzun pencereleri, bu parçada
  davulun alt-bas atağını, arka vuruştaki bas notasının yükselişinden daha yumuşak hâle getiriyor.
- Let's Fly'da (%7 esnetme) da kayma 0 ms.
- Bu kayma ölçümü yalnız Plaisir ve Let's Fly için yapıldı.

**4. Bas takasında evre sıçraması.**
- Dört geçişte yarım vuruşa yakın sıçrama var.
- 3 ve 9: kaynak parçanın o bölümünde de aynı (Windfall'ın outro'su 0,525, Mikado'nun giriş
  bölümü 0,475). Davulsuz bölümde bas arka vuruşta; bu müziğin kendisi.
- 10 ve 11: yukarıdaki Plaisir/R3 etkisi.
- Bu göstergenin tek başına çakışma kanıtı olmadığı böylece görüldü. Sonuç ancak 1. ve 3.
  denetimle birlikte okunmalı.

**5. Gerçek tepe.**
- Mikste −1,10 dBTP.
- Opus çözülünce −1,08 dBTP.

**Dinlenerek doğrulanması gereken geçişler.**
- **1. geçiş (Let's Fly → Der Schuffle Waffle Deep):** Hiza ölçümü +101,8 ms okuyor; eski mikste
  +1,4 ms okuyordu. Değişikliğin nedeni Schuffle'ın giriş vuruşunun yeni ölçü başı yüzünden 1'den
  30'a kayması. Let's Fly'ın ritmi belirsiz (beat_this'e göre 187 BPM). Ritim güvenine göre eko
  geçişe düşme, `kalite-denetimi.md`'deki açık öneri olarak duruyor.
- **3. geçiş:** −19,6 ms ile eskisi gibi ayrı duruyor.

## Testler

Testler 51'den 58'e çıktı; 58'i de geçiyor.
- **Arka vuruşa kanmayan bas evresi.** Her vuruşta keskin ataklı bas davul, her arka vuruşta
  davul kadar güçlü, 30 ms ataklı bas notası kullanıldı. Evre doğru ızgarada ≈ 0, yarım vuruş
  kaymış ızgarada ≈ 0,5 çıkıyor.
- **`offbeat_fix` evre kuralı.** Eski oranı yanıltan (oran > 0,8) bir zarfla kayık ızgarayı
  düzeltiyor, doğru ızgaraya dokunmuyor.
- **Arka vuruş ölçütü.** Çırpmalar tek dizinlerde ve her on altılıkta güçlü hi-hat varken s > 0,5.
  Bir vuruş kaydırınca işaret dönüyor. Yarım tempo (trampet yalnız 3'te) eşiğin altında kalıyor.
- **Ölçü başı tek/çift sınırlaması.** Enerji 2. vuruşta en güçlüyken eski ölçüt faz 1'i seçiyor;
  arka vuruş belirginse 0'ı seçiyor, belirsizse eski davranış sürüyor.
- **Hiza düzeltmesi (2 test).** Eşikler sınanıyor. Ayrıca bir parçanın ızgarası 25 ms bozuluyor: düzeltme
  her iki geçişte de ±25 ms buluyor ve kalan fark 4 ms'nin altında kalıyor.
- **Windows'ta yönlendirilen çıktı.** cp1254 kod sayfasında "✓" yüzünden çökmüyor. Bu ayrı bir
  düzeltme: `otodj analiz . > log.txt` UnicodeEncodeError veriyordu.

**Sınır (belgelendi):** Arka vuruştaki bas notasının atağı davulunki kadar keskinse evre ölçütü de
yanılabilir; o zaman en dik yükseliş bas notasınındır. Sentetik taramada iki durum yanılttı:
- Davula eşit güçte bas, 10 ms atakla. Davulun perde inişi yavaşsa 20 ms atakla da yanılttı.
- Davuldan %40 güçlü bas, 30 ms'ye kadar atakla.

30 ms atak eşit güçte, 50 ms atak güçlü basta yanıltmadı. 26 gerçek parçada böyle bir durum
görülmedi. Sonradan eklenen 10 parçalık kümede iki parça yanılttı (yukarıda, analiz 10); bunları
arka vuruş ipucu düzeltiyor.

Analiz 10 ile iki test eklendi (73 test, hepsi geçiyor):
- **Arka vuruşla yarım vuruş kararı.** Trampet 2 ve 4'te: doğru ızgaraya dokunmuyor, yarım vuruş
  kaymışı kaydırıyor. Yarım tempo (trampet yalnız 3'te) ve trampetsiz parçada karar vermiyor.
- **Senkoplu davul (uçtan uca).** Bas davulu yalnız "ve"lerde, trampet 2 ve 4'te, 100 BPM.
  `analyze_signal` kuralı "arka_vurus" olarak bildiriyor, vuruş hatası < 5 ms, ölçü başı tek/çift
  sınıfı doğru.

## Yeniden üretme

`arastirma/araclar/vurus_karsilastir.py` beat_this'i bir `analiz.json` üzerinde çalıştırır. Her
parça için F, arka vuruş F'si, evre ve tutarlılık ile ölçü başı kaymasını (k, güven) verir.
Kurulum ve kullanım dosyanın başında anlatılıyor. Bu belgedeki diğer ölçümler (katlama, bölge
evresi, çırpma, bas takası, Rubber Band kayması) aynı yöntemle yazılmış kısa betiklerle yapıldı.

## Parçalar ve lisansları

İlk 12 parçanın listesi ve lisansları `gercek-muzik-denemesi.md`'de. Doğrulama kümesinin 14
parçası aşağıda; hepsi yalnız analizde kullanıldı.

| Sanatçı | Parça | Yayın | Lisans | Kaynak |
|---|---|---|---|---|
| GuruFX | Candlelight Session | Various Artists - Celebration Compilation [1bit 006] | [CC BY-NC-SA 2.5](http://creativecommons.org/licenses/by-nc-sa/2.5/) | [archive.org/details/1bit_006](https://archive.org/details/1bit_006) |
| A.J.S.A.R.S | Du und Ich | [alw017] A.J.S.A.R.S # Du und Ich EP | [CC BY-NC-ND 2.0 DE](http://creativecommons.org/licenses/by-nc-nd/2.0/de/) | [archive.org/details/Auflegware017](https://archive.org/details/Auflegware017) |
| Atesh K | Warriors of waterfalls | Atesh K. "Warriors of waterfalls" [ES013] | [CC BY-NC-ND 2.5](http://creativecommons.org/licenses/by-nc-nd/2.5/) | [archive.org/details/Edensonic_013](https://archive.org/details/Edensonic_013) |
| Pablo akaros | La Xtone | Edensonic compilation (2 CDs) | [CC BY-NC-ND 3.0](http://creativecommons.org/licenses/by-nc-nd/3.0/) | [archive.org/details/Edensonic_020](https://archive.org/details/Edensonic_020) |
| Sumergido | Embalse | [YkYk007] Sumergido: Levemente | [CC BY-NC-ND 2.5](http://creativecommons.org/licenses/by-nc-nd/2.5/) | [archive.org/details/YkYk007](https://archive.org/details/YkYk007) |
| Humeka | La Conjoncture Actuelle | [YkYk015] Humeka - Densité Matérielle | [CC BY-NC-ND 3.0 DE](http://creativecommons.org/licenses/by-nc-nd/3.0/de/) | [archive.org/details/YkYk015](https://archive.org/details/YkYk015) |
| djpici | quadro | kind of edits ep | [CC BY-NC-ND 2.5](http://creativecommons.org/licenses/by-nc-nd/2.5/) | [archive.org/details/diginet001](https://archive.org/details/diginet001) |
| 2loop | running with stars | bedroom sessions | [CC BY-NC-ND 2.5](http://creativecommons.org/licenses/by-nc-nd/2.5/) | [archive.org/details/diginet008](https://archive.org/details/diginet008) |
| freddy musri | sunset at paula's (tonossepia remix parte i) | background feelings | [CC BY-NC-ND 2.5](http://creativecommons.org/licenses/by-nc-nd/2.5/) | [archive.org/details/diginet010](https://archive.org/details/diginet010) |
| Westend Ghetto | Err9rphobia | Various - Sushitech Err9r [mnlv04] | [CC BY-NC-ND 2.5](http://creativecommons.org/licenses/by-nc-nd/2.5/) | [archive.org/details/mnlv04](https://archive.org/details/mnlv04) |
| Boy in trouble | Electro Magnetic | VA-The best ON-Mix tracks according to Kodjax [onmp100] | [CC BY-NC 3.0](http://creativecommons.org/licenses/by-nc/3.0/) | [archive.org/details/onmp100](https://archive.org/details/onmp100) |
| den | stagdoodledoo | unhappy anniversary v.2 | [CC BY-NC-ND 2.5](http://creativecommons.org/licenses/by-nc-nd/2.5/) | [archive.org/details/unfound25](https://archive.org/details/unfound25) |
| easy changes | original moscow life form | [unfound29] easy changes - pitch and gas ep | [CC BY-NC-ND 3.0](http://creativecommons.org/licenses/by-nc-nd/3.0/) | [archive.org/details/unfound29](https://archive.org/details/unfound29) |
| Makkadessia | Moonou (Ill-Luzion Remix) | wave002 ~ Makkadessia ~ Moonou | [CC BY-NC-ND 3.0](http://creativecommons.org/licenses/by-nc-nd/3.0/) | [archive.org/details/wave002](https://archive.org/details/wave002) |

## Kaynaklar

- Foscarin, F., Schlüter, J., Widmer, G. (2024). *Beat this! Accurate beat tracking without DBN
  postprocessing.* ISMIR 2024. [arXiv:2407.21658](https://arxiv.org/abs/2407.21658) ·
  [ISMIR 2024 programı](https://ismir2024program.ismir.net/poster_10.html) ·
  [JKU yayın sayfası](https://research.jku.at/en/publications/beat-this-accurate-beat-tracking-without-dbn-postprocessing/)
- beat_this kaynak kodu ve ağırlıkları: [github.com/CPJKU/beat_this](https://github.com/CPJKU/beat_this) ·
  PyPI: [beat-this](https://pypi.org/project/beat-this/)
