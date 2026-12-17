# otodj 0.3.1 — kendi bilgisayarında kurulum ve deneme

otodj, bir klasördeki müzik dosyalarını analiz eder, uyumlu bir sıraya koyar ve vuruşları eşlenmiş,
bas takaslı geçişlerle **tek, kesintisiz bir miks dosyası** üretir. Çevrimdışı çalışır; müziğin
hiçbir yere gönderilmez.

Pakette tek dosya var: `otodj-0.3.1-py3-none-any.whl`. Bu, Python'un kurulum paketidir (içinde
yalnızca otodj'nin kendi kodu var). Gereken kütüphaneleri (numpy, scipy, librosa, soundfile,
pyloudnorm) pip kurulum sırasında kendisi indirir.

## Gerekenler

| | Ne için | Zorunlu mu |
|---|---|---|
| **Python 3.10–3.13** | Programın kendisi | Evet. 3.12 ya da 3.13 önerilir; 3.13 ile denendi |
| **ffmpeg** | MP3/M4A/AAC/Opus okumak; FLAC/MP3/Opus yazmak | Evet. Yalnız WAV/FLAC okuyup WAV yazacaksanız gerekmez |
| **Rubber Band** (komut satırı aracı) | Perdeyi koruyan en kaliteli tempo esnetme | Hayır. Yoksa program yerleşik WSOLA yöntemine kendiliğinden geçer |

Bellek: ~1 GB yeter. Süre: 4 çekirdekte 12 parçalık (61 dk) bir miks, analiz dahil ~10 dakika.

---

## Windows

Aşağıdaki komutları **Komut İstemi** (cmd) ya da **PowerShell**'de yazın. İkisinde de aynı çalışır.

**1. Python.** python.org'dan Python 3.13 kurun. Kurulumun ilk ekranında **"Add python.exe to
PATH"** kutusunu işaretleyin. Ya da şu komutu çalıştırın:

```
winget install Python.Python.3.13
```

**2. ffmpeg.**

```
winget install Gyan.FFmpeg
```

Kurduktan sonra terminali **kapatıp yeniden açın**. Sonra `ffmpeg -version` yazın; sürüm bilgisi
görünmeli.

**3. Rubber Band (isteğe bağlı).**
1. breakfastquay.com/rubberband sayfasından Windows komut satırı aracının zip'ini indirin.
2. İçindeki `rubberband.exe`'yi (ve yanındaki dosyaları) örneğin `C:\Araclar\rubberband` klasörüne
   koyun.
3. Bu klasörü PATH'e ekleyin: Başlat → "ortam değişkenleri" → Path → Yeni.
4. Yeni bir terminalde `rubberband --version` ile denetleyin.

**4. otodj'yi kurun.** `.whl` dosyasının bulunduğu klasöre gidin (örneğin İndirilenler) ve şunları
yazın:

```
cd %USERPROFILE%\Downloads
py -m venv otodj-env
.\otodj-env\Scripts\pip install otodj-0.3.1-py3-none-any.whl
.\otodj-env\Scripts\otodj --version
```

Son satır `0.3.1` yazmalı. PowerShell'de `cd %USERPROFILE%\Downloads` yerine
`cd $env:USERPROFILE\Downloads` yazın.

**5. Deneyin.** Birkaç parçalık bir klasörle başlayın. Yollarda boşluk ya da Türkçe karakter
varsa tırnak içine alın.

```
.\otodj-env\Scripts\otodj analiz "C:\Muzik\Deneme" -o "C:\Muzik\Deneme_analiz"
.\otodj-env\Scripts\otodj miksle "C:\Muzik\Deneme" -o "C:\Muzik\Deneme_miks"
```

Her seferinde tam yolu yazmak istemezseniz önce ortamı etkinleştirin. Sonra yalnız `otodj ...`
yazmak yeter.
- cmd'de: `otodj-env\Scripts\activate`
- PowerShell'de: `.\otodj-env\Scripts\Activate.ps1`

PowerShell betik çalıştırmayı reddederse bir kez şunu yazın:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

## macOS

```
brew install python@3.13 ffmpeg rubberband
python3.13 -m venv ~/otodj-env
~/otodj-env/bin/pip install ~/Downloads/otodj-0.3.1-py3-none-any.whl
~/otodj-env/bin/otodj miksle ~/Music/Deneme -o ~/Music/Deneme_miks
```

## Linux (Debian/Ubuntu)

```
sudo apt install python3-venv ffmpeg rubberband-cli
python3 -m venv ~/otodj-env
~/otodj-env/bin/pip install ~/Downloads/otodj-0.3.1-py3-none-any.whl
~/otodj-env/bin/otodj miksle ~/Muzik/Deneme -o ~/Muzik/Deneme_miks
```

---

## Çıktılar

`-o` ile verdiğiniz klasörde şunlar oluşur:

| Dosya | İçerik |
|---|---|
| `mix.flac` | Kayıpsız ana kopya (24 bit) |
| `mix.mp3` | Her yerde çalan 320 kbps kopya |
| `mix.opus` | İsteğe bağlı: `--bicim flac,mp3,opus`. Aynı kalitede çok daha küçük |
| `tracklist.txt` | Sıra, başlangıç zamanları, BPM, ton (Camelot), enerji, her geçişin zamanı |
| `mix.cue` | Oynatıcıda parça atlamak için |
| `plan.json`, `analiz.json` | Ayrıntılı plan ve analiz önbelleği. Aynı dosyalar ikinci kez analiz edilmez |

## Sık kullanılan seçenekler

| Seçenek | Ne yapar |
|---|---|
| `--bicim flac,mp3,opus` | Çıktı biçimleri (wav, flac, mp3, opus) |
| `--gecis 32` | Geçiş uzunluğu, vuruş (16–128; varsayılan 64 = 16 ölçü) |
| `--sira verilen` | Sırayı değiştirmeden çal. Bir `.m3u` ya da `.txt` listesiyle birlikte kullanın |
| `--maks-sure 4` | Her parça en fazla ~4 dakika çalsın |
| `--enerji yukselen` | Enerji eğrisi: `isinma` (varsayılan), `yukselen`, `sabit` |
| `--esnetme wsola` | Esnetme yöntemi: `otomatik`, `rubberband`, `wsola`, `resample` |
| `--isci 2` | Aynı anda kaç parça analiz edilsin (bellek azsa düşürün) |
| `--gecis-turu drop` | Gelen parçayı drop'undan sokar: önceki parça kesilir, 1 vuruş boşluk, drop ölçü başında girer |
| `--gecis-turu eko` | Her geçişi kesip eko kuyruğuyla yapar |
| `--kuyruk eko+reverb` | Kesilen parçanın kuyruğu: `otomatik`, `eko`, `reverb`, `eko+reverb` |
| `--eko-gecikme 3/4` | Eko gecikmesi: `1`, `3/4`, `1/2` vuruş |
| `--kesme 1/2` | Kesilmeden önceki son ölçüde ritmik kapı ("trans"): `yok`, `1/2`, `1/4` |
| `--ara 2` | Drop geçişinde boşluk, vuruş: `1`, `2`, `4` |

Hepsi için `otodj miksle --help` yazın.

Örnek: `otodj miksle Muzik -o Cikti --gecis-turu drop --kesme 1/2 --bicim flac,opus`

0.3.0'da analiz biçimi değişti (alçak bant enerjisi eklendi), 0.3.1'de yarım vuruş denetimi
iyileştirildi (senkoplu davul ve arka vuruştaki bas için). Önceki sürümlerin `analiz.json`
önbelleği kullanılmaz; parçalar bir kez yeniden analiz edilir.

## Neyi dinlemeli

`tracklist.txt` her geçişin başını ve bas takasının zamanını yazar. Bu anlara atlayıp şunlara
bakın:

- **Davullar üst üste mi, yoksa "dıgıdık" diye mi çalıyor?** İkincisi yarım vuruş hatası demektir.
- **Clap'ler (el çırpmaları) aynı anda mı?** Bir parçanınki ötekinin arasına düşüyorsa ölçü başı
  hatası vardır.
- **Geçiş müzikal bir yerde mi başlıyor?** Cümle (8 ölçü) başında olmalı.
- **Drop geçişlerinde** drop gerçekten bir yükselişin sonu mu, yoksa parçanın ortasındaki rastgele
  bir bas dönüşü mü? Program drop'u yalnız bas enerjisinin sıçramasından buluyor.

Bir sorun duyarsanız parça adını ve geçişin zamanını not edin.

## Sorun giderme

| Belirti | Çözüm |
|---|---|
| `'otodj' is not recognized` / `komut bulunamadı` | Tam yolu kullanın (`.\otodj-env\Scripts\otodj`) ya da önce ortamı etkinleştirin |
| "Uyarı: ffmpeg yok" ya da "MP3 yazılamadı (ffmpeg yok)" | ffmpeg'i kurduktan sonra terminali yeniden açın; `ffmpeg -version` çalışmalı |
| `rubberband bulunamadı` | Yalnız `--esnetme rubberband` seçilirse çıkar. Ya Rubber Band'i PATH'e ekleyin ya da `--esnetme otomatik` kullanın |
| Bir parça atlandı | Bozuk, sessiz, 30 saniyeden kısa ya da vuruşu bulunamayan dosyalar nedeni yazılarak atlanır |
| pip kurulumunda numba/llvmlite hatası | Python 3.14 gibi çok yeni bir sürüm kullanıyor olabilirsiniz. 3.12 ya da 3.13 ile yeni bir ortam kurun |
| Çok yavaş ya da bellek yetmiyor | `--isci 1` ya da `--isci 2` deneyin |

Program bu ortamda Linux'ta (Python 3.13) sıfırdan bir sanal ortama kurularak denendi. Windows'a
özgü iki durum da benzetilerek sınandı (0.2.1):
- Çıktının Türkçe Windows kod sayfasına (cp1254) yönlendirilmesi. Burada bir
  çökme vardı (0.2.1'de düzeltildi).
- Paralel analizin Windows'taki "spawn" süreç başlatma yöntemi.

Gerçek bir Windows ya da macOS makinesinde **denenmedi**. Bir hata alırsanız komutu ve hata
iletisinin tamamını gönderin.

## Telif

Kendi satın aldığınız ya da indirdiğiniz müziklerle yaptığınız miksler kişisel kullanım içindir.
Yayınlamak (YouTube, SoundCloud, radyo vb.) parçaların lisansına bağlıdır.
