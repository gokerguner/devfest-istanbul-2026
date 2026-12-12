# CLAUDE.md

Göker Güner'in DevFest İstanbul sunumunun (19 Aralık 2026) eşlik eden reposu: **"Don't Trust the Leaderboard, Run the Code: Building Your Own LLM Benchmark on Agent Platform."** Slaytlardaki her sayı bu repodan gelir. Repo Göker'in kişisel GitHub hesabında yayımlanır ve dinleyiciler onu klonlayacak; bu yüzden küçük, okunur ve dürüst kalmalı.

**Kod yazmadan önce `SPEC.md`'yi oku.** Track'leri (T1 TurkishMMLU, T2 Türkçe yazışmalardan sentetik bilgi çıkarma), modelleri, bütçeyi, istatistiği, çıktıları ve bitti tanımını orası belirler. `PREREG.md` yazılıp commit'lendikten sonra dondurulmuştur.

**Son tarih: 11 Aralık akşamı sonuçlar hazır, 12 Aralık'ta teslim.** Kapsamı korumak, kapsamı genişletmekten önemlidir. Bir şey yetişmeyecekse önce Göker'e sor; sessizce kısaltma.

## Ortam

- Python 3.12, `uv` ile. Her zaman `uv run ...`; `pip install` yok, elle venv aktive etmek yok.
- GCP: Gemini Enterprise Agent Platform (eski adıyla Vertex AI). Kimlik doğrulama yalnızca Application Default Credentials ile. Proje, bölge, bütçe ve T2 test seed'i `.env`'den gelir (bkz. `.env.example`).
- Anahtar, token, service account JSON'u ya da T2 test seed'i hiçbir izlenen dosyaya, log satırına ya da commit'e yazılmaz.
- Bir modeli kullanmadan önce ID'sini, bölgesini ve kotasını Model Garden'da ve `make smoke` ile doğrula. Model ID'si ya da SDK imzası tahmin etme; güncel Agent Platform dokümanına bak. Python SDK paketi `google-cloud-agentplatform` (eski `google-cloud-aiplatform`).

## Benchmark bütünlüğü kuralları (pazarlığa kapalı)

Bu kurallar sunumun dayandığı rehberden geliyor (Enes Fehmi Manan, *LLM ve Embedding Benchmark Rehberi*). Birini çiğnersen sunumun argümanı da çöker. Rehberin kendisi repoya konmaz ve linklenmez.

1. **Bakmadan dondur.** `PREREG.md` herhangi bir skorlu koşudan önce commit'lenir. Sonrasında yalnızca, o ana kadar hangi sonuçların görüldüğünü yazan tarihli bir addendum ile değişir. sha256'sı her manifest'e girer.
2. **Simetrik ayarlar.** Her model aynı veriyi, prompt şablonunu, decoding parametrelerini, cevap çıkarma kuralını ve token bütçesini alır. Kaçınılmaz bir asimetri (ör. bir sağlayıcının temperature'ı yok sayması ya da reasoning'in kapatılamaması) manifest'e yazılır ve sonuçlarda adıyla belirtilir.
3. **Test setinde ayar yapma.** Prompt ve parser geliştirme T2'nin public demo seed'iyle ya da T1'in HF dev bölümüyle yapılır, asla skorlanan item'larla değil.
4. **Her koşu için item başına kayıt ve manifest.** Bütün istatistikler item başına JSONL'den yeniden hesaplanır. Manifest'i istenen ayarlarla uyuşmayan koşu durur.
5. **Elle yazılmış sayı yok.** `results/*.csv` ve grafikler yalnızca `bench analyze` / `bench figures` ile üretilir. Bir sayıyı değiştirmek için betiği yeniden çalıştır.
6. **Etkin ayarı ölç.** API'nin döndürdüğü model ID'sini kontrol et, kesilen çıktıları say (`finish_reason` = length), istenen ayar gerçekten etkin değilse yüksek sesle hata ver.
7. **Hatalar veridir.** Cevap çıkarma hatası, geçersiz JSON, zaman aşımı ve reddetme 0 puan alır, sayılır ve raporlanır. Sessizce atılmaz, başarıya dönene kadar tekrar denenmez.
8. **Belirsizliği raporla, karar dilini kullan.** Tekil skorlarda Wilson aralığı; farklarda paired bootstrap, McNemar ya da sign-flip; ön kayıttaki her ailenin içinde Holm. "Saptanabilir fark yok" yaz, asla "fark yok" yazma (ifade tablosu SPEC.md §5'te).
9. **Kayıpları da raporla.** Hikâyeye uymayan sıralamalar da sonuçlarda kalır.

## Maliyet kuralları

- Varsayılan sert tavan `BUDGET_USD=80`. Beklenen toplam harcama yaklaşık 40–100 USD aralığının alt tarafı; ayrıntı SPEC.md §3'te.
- Runner, 5 item'lık bir probe ile maliyeti tahmin eder ve kalan bütçeyi aşacak koşuyu başlatmaz.
- Smoke testleri: model başına en fazla 10 item.
- **Tahmini 10 USD'yi aşan her tek koşudan önce Göker'e sor**; sorarken tahmini, model listesini ve item sayısını ver.
- Her faturalı çağrıyı `runs/ledger.jsonl`'a yaz.

## Kod kuralları

- Küçük modüller, type hint'ler; docstring yalnızca niyet açık değilse. Çalışma zamanı bağımlılıkları: `google-genai`, `anthropic[vertex]`, `openai`, `google-auth`, `datasets`, `pydantic`, `pyyaml`, `numpy`, `scipy`, `pandas`, `matplotlib`, `rich`, `typer`. Başka bir şey eklemeden önce sor.
- İstatistik fonksiyonlarının ve scorer'ların birim testleri var. İstatistik testleri SPEC.md §7'deki çözümlü örnekleri tutturur.
- Her yerde deterministik seed; seed'ler `sha256(ad)`'dan türetilir.
- Türkçe metin: scorer'larda Türkçe duyarlı küçük harfe çevirme (İ→i, I→ı). Türkçe string'de düz `.lower()` kullanma.
- Kod yorumları, değişken adları ve commit mesajları İngilizce olabilir. README iki dosyadır: İngilizce `README.md` ve Türkçe `README.tr.md`. Başlığın altındaki bağlantılar iki dil arasında geçiş sağlar. İkisi aynı içeriği taşır, biri değişince öteki de güncellenir. Hızlı başlangıç bölümü yeni gelen birini klondan `make demo`'ya en fazla 10 komutta götürür.
- README ve kod nötr ve teknik kalır: şirket, ürün ya da topluluk tanıtımı yok.

## Komutlar

```
make smoke         # model başına bir çağrı; dönen model id, token, latency
make test          # uv run pytest
make run-t1        # TurkishMMLU, iki varyant, bütün modeller
make run-t2        # sentetik bilgi çıkarma, 300 item, bütün modeller (+ gürültü tabanı tekrarı)
make analyze       # results/*.csv
make figures       # results/figures/*
make demo          # 2 model x 20 demo item, < 90 sn
make demo-cached   # aynı tablo kaydedilmiş sonuçlardan, çevrimdışı
```

## Sonuçlar gelince

Kısa bir `results/summary.md` yaz: her track için ana sonuç (ön kayıttaki ifadeyle), gerçekte harcanan para ve ters giden her şey (kesilmeler, geçersiz JSON, kota hataları). Göker 11 Aralık akşamı bunu slaytlara taşıyacak.
