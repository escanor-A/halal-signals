# شرح المشروع بالمصري، سطر بسطر

الملف ده مش ترجمة للـ README. ده شرح لكل ملف في الكود: كل سطر بيعمل إيه، وليه
مكتوب كده. لو فتحت `hs/sharia.py` جنب الملف ده، هتفهم كل سطر.

النسخة القديمة (`halal_signals.py`) لسه شغالة وبتطلع تقرير أرامكو اليومي. الجديد
(`hs/`) هو المشروع الكامل: فلتر تداول، فحص شرعي، تقييم، عوامل اتجاه، وباكتست.

---

## 1) الفكرة باختصار

الأداة بتجاوب على أربع أسئلة، وكل رقم فيها له مصدر:

1. السهم ده ينفع نتداول فيه؟ (سيولة، حجم، سعر، حداثة البيانات)
2. حلال ولا لأ؟ (نشاط الشركة + نسب مالية من معيارين منشورين)
3. سعره العادل كام؟ (مضاعفات من أرقام حقيقية، وDCF بس بافتراضاتك أنت)
4. إيه اللي بيحرك السهم، وإمتى ندخل ونخرج؟ (مومنتوم، إفصاحات، أخبار، تمويل
   شركات ناشئة، وباكتست)

وحاجة مهمة: لو رقم مش موجود في المصدر، بيتكتب `unknown`. مش بيتملى بتخمين، ومش
بيتحول لـ"عدّى".

---

## 2) التركيب

```
halal_signals.py   النسخة القديمة (تقرير أرامكو اليومي)
hs/net.py          طلبات الإنترنت + كاش على الديسك
hs/prices.py       الأسعار اليومية من ياهو
hs/edgar.py        هيئة الأوراق المالية الأمريكية: كود الشركة + الأرقام + الإفصاحات
hs/fundamentals.py الأرقام المالية من مصدرين، وكل رقم معاه مصدره
hs/tradability.py  فلتر التداول
hs/sharia.py       الفحص الشرعي + النسب + التطهير
hs/valuation.py    المضاعفات + DCF + مصادر كل مدخل
hs/trend.py        عوامل الاتجاه + الشركات الناشئة
hs/backtest.py     الدخول والخروج على التاريخ (بدون تنفيذ)
hs/report.py       تجميع التقرير Markdown
hs/cli.py          الأوامر
config.json        إعدادات المشروع (مش معايير شرعية)
tests/test_core.py اختبارات بتشتغل من غير إنترنت
```

---

## 3) `hs/net.py` — الإنترنت والكاش

```python
DEFAULT_UA = "Mozilla/5.0"
```
- `DEFAULT_UA` هو الاسم اللي بنعرّف بيه نفسنا للسيرفر. جربنا سلسلة طويلة بتقول
  إننا كروم 122، وياهو ردّ علينا بـ 429 (Too Many Requests). السلسلة القصيرة
  عدّت. ده مكتوب في التعليق فوق السطر نفسه.

```python
SEC_UA = "halal-signals/0.2 (research tool; contact: apdoo0x0@gmail.com)"
```
- هيئة الأوراق المالية الأمريكية (SEC) بتطلب إن كل برنامج يعرّف نفسه ويحط إيميل
  للتواصل. ده شرط في سياسة الاستخدام بتاعتهم، مش ذوق.

```python
def _paths(url):
    h = hashlib.sha1(url.encode("utf-8")).hexdigest()
```
- بنعمل بصمة (hash) للرابط، ونستخدمها اسم للملف في الكاش. يعني نفس الرابط =
  نفس الملف، مهما طال.

```python
def get(url, *, ua=None, headers=None, ttl=6*3600, offline=None, ...):
```
- `ttl` معناها: الكاش صالح كام ثانية. الافتراضي 6 ساعات. الأسعار 3 ساعات،
  وقوائم الشركات في EDGAR أسبوع.
- `offline=True` معناها: استخدم الكاش بس. لو مفيش كاش، ارمي خطأ. ده اللي
  بيخلّي الاختبارات والشتغل بدون نت ممكن.

```python
    if resp.headers.get("Content-Encoding") == "gzip":
        raw = gzip.decompress(raw)
```
- بعض السيرفرات (SEC منهم) بترد مضغوط. لو ما فكّكناش الضغط، الـ JSON هيتقري
  كلام مفيش منه فايدة.

```python
    except urllib.error.HTTPError as exc:
        if cached:
            return cached[1]
```
- لو السيرفر رفض، بنستخدم نسخة قديمة من الكاش بدل ما نوقف الشغل كله. ده
  مقصود: تقرير بأرقام قديمة شوية أفضل من مفيش تقرير، بشرط إن تاريخ الجلسة
  بيظهر في التقرير (وهو بيظهر).

---

## 4) `hs/prices.py` — الأسعار

```python
CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range={range_}&interval={interval}..."
```
- ده رابط عام من غير مفتاح API. مش موثّق رسميًا، وبيتغير من غير إعلان، وده
  مكتوب في `docs/SOURCES.md`. لو وقف، التقرير بيقول إنه وقف؛ مش بيخترع شموع.

```python
        close = _at(quote.get("close"), i)
        if close is None:
            continue
```
- ياهو بيرجّع `null` في أيام الإجازات أو لو التداول اتوقف. بنشيل الشمعة دي.
  لو حطيناها صفر، كل المتوسطات هتبوظ.

```python
        day = datetime.fromtimestamp(stamp + offset, tz=timezone.utc).date().isoformat()
```
- التوقيت في ياهو UTC، والبورصة ليها فارق توقيت (`gmtoffset`). بنضيف الفارق
  قبل ما نحوّل لتاريخ، عشان الشمعة تتحسب في يومها الصح مش يوم قبلها.

---

## 5) `hs/edgar.py` — الأرقام الرسمية من الإفصاحات

```python
TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
```
- ملف واحد فيه كل الشركات المسجلة في أمريكا: الكود (AAPL) والرقم (CIK).
  تحويل الكود للرقم خطوة لازمة لأن كل الروابط بعد كده بالرقم.

```python
def pick(facts, tags, unit="USD", annual_only=True, cik=None):
    for tag in tags:
```
- `tags` ليستة أسماء محاسبية مرتبة بالأولوية. الشركات بتسمّي نفس البند بأسماء
  مختلفة، فبنجرب بالترتيب لحد ما نلاقي واحد موجود.
- `annual_only=True` معناها: خد من التقرير السنوي (10-K) بس. الأرقام الربعية
  بتتقلب وبتلبّس.

```python
        rows.sort(key=lambda r: (r.get("end", ""), r.get("filed", "")), reverse=True)
```
- بنرتّب بالقترة وبعدين بتاريخ التقديم، وناخد الأحدث. لو الشركة عدّلت رقم قديم
  وقدّمته تاني، النسخة الأحدث هي اللي تتحسب.

```python
    @property
    def provenance(self):
        return f"SEC XBRL {self.namespace}:{self.tag} = {self.value:,.0f} {self.unit}, {self.form} period ending {self.period_end}, filed {self.filed}"
```
- كل رقم معاه: اسمه المحاسبي، القيمة، نوع التقرير، نهاية الفترة، وتاريخ
  التقديم. ده اللي بيخلّي التقرير قابل للمراجعة بدل "موقع قال كده".

```python
FILING_INDEX_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{accn_nodash}/{accn}-index.htm"
```
- لينك الإفصاح نفسه. أي رقم في التقرير تقدر تفتح أصله بيه.

---

## 6) `hs/fundamentals.py` — مصدرين للأرقام

```python
TAG_CHAINS = {
    "total_assets": (["Assets"], "USD"),
    "revenue": (["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet", ...], "USD"),
```
- الجدول ده هو الخريطة: اسم الحقل عندنا ← الأسماء المحاسبية المحتملة عند الشركة.
- `revenue` بيجرب أربع أسماء لأن الشركات بتغيّر الاسم حسب معيار الإيراد.

```python
        if key == "interest_income" and fact.value < 0:
            note = "reported as a negative (expense) figure; absolute value used"
```
- بعض الشركات بتسجل "InterestIncomeExpenseNonoperating" بالسالب. بناخد القيمة
  المطلقة، وبنكتب في التقرير إننا عملنا كده. مش بنسيب إشارة سالبة تخرب النسبة.

```python
    debt = edgar.pick(facts, DEBT_COMBINED, unit="USD", cik=cik)
    if debt is not None:
        ...
    else:
        parts = {}
        for tag in DEBT_PARTS:
```
- لو الشركة عندها بند إجمالي للدين، بناخده. لو لأ، بنجمع جزئين (طويل الأجل +
  قصير الأجل). لو واحد منهم ناقص، **مش بنجمع**؛ بنقول الدين غير معروف. جمع
  نصف الدين بيطلع نسبة أقل من الحقيقة، والنسبة الأقل معناها "حلال" غلط.

```python
def _combine_cash(fund):
    cash = fund.get("cash")
    sti = fund.get("short_term_investments")
    total = cash + (sti or 0.0)
```
- "الودائع بفايدة" في المعيار = الكاش + الاستثمارات قصيرة الأجل. لو الشركة
  مش مفصحّة عن استثمارات قصيرة الأجل، بنستخدم الكاش بس، وبنكتب ملاحظة إن
  الرقم ممكن يكون أقل من الحقيقة.

```python
    period = balance_period
    if balance_period is not None and income_period is not None and str(income_period) < str(balance_period):
        period = income_period
```
- ده أهم سطر في ملف ياهو. لو الميزانية سنة 2025 وقائمة الدخل آخر سنة فيها
  بيانات 2023، مينفعش نخلط 2025 مع 2023. بنختار فترة واحدة ونقرأ كل الأرقام
  منها. اللي مش موجود في الفترة دي بيتكتب `unknown`، مش بناخده من سنة تانية.

```python
def load(symbol, offline=False, prefer=None):
    try:
        return from_edgar(symbol, offline=offline)
    except LookupError:
        return from_yahoo(symbol, offline=offline)
```
- القاعدة: لو السهم مسجل في أمريكا (له CIK) استخدم EDGAR لأنه أدق وأقوى في
  التوثيق. لو لأ (أرامكو 2222.SR، البنك التجاري الدولي COMI.CA) استخدم ياهو.

---

## 7) `hs/tradability.py` — السهم ينفع نتداول فيه؟

```python
DEFAULTS = {
    "min_history_bars": 250,
    "min_price": 1.0,
    "min_avg_volume_20d": 50_000,
    "min_avg_traded_value_20d": 1_000_000,
    "max_stale_days": 5,
}
```
- دي **إعدادات المشروع**، مش معيار منشور. مفيش حد في AAOIFI قال سعر السهم لازم
  يبقى دولار. عشان كده هي في `config.json` وبتتطبع في التقرير، ومكتوب جنبها
  في `docs/SOURCES.md` إنها اختيارنا.

```python
    traded_values = [b.close * b.volume for b in bars]
    last20 = traded_values[-20:]
```
- "قيمة التداول" = السعر × الكمية. دي أهم من عدد الأسهم: سهم بـ 0.10 و100 مليون
  سهم متداول مش زي سهم بـ 300 و50 ألف سهم.

```python
        Check("turnover", metrics["avg_traded_value_20d"], f">= {cfg['min_avg_traded_value_20d']:,.0f} ...", ...)
```
- لو متوسط قيمة التداول أقل من الحد، معناها إنك لما تدخل أو تخرج هتحرك السعر
  ضد نفسك.

```python
    if not checks[0].passed:
        verdict = "NOT ENOUGH HISTORY"
```
- أقل من 250 شمعة = مفيش متوسط 200 يوم = أي كلام فني بعد كده كلام فارغ.

---

## 8) `hs/sharia.py` — الفحص الشرعي

### 8/1 النسب: كل حد ومصدره

```python
RatioRule(
    id="aaoifi_debt_30",
    standard="AAOIFI SS 21",
    numerator=("total_debt",),
    denominator="market_cap",
    threshold=0.30,
    source_name="AAOIFI Shari'ah Standard No. 21, para 3/4/2",
    source_url=AAOIFI_URL,
    quote="the collective amount raised as loan on interest ... does not exceed 30% of the market capitalization of the corporation",
)
```
- كل قاعدة فيها: البسط، المقام، الحد، اسم المصدر، لينك المصدر، **ونص الفقرة**.
- النص محفوظ جوه الكود عشان لو حد سأل "الـ 30% دي منين؟" الإجابة تكون في
  الملف نفسه، مش في دماغ حد.

- `aaoifi_debt_30`: الدين بفايدة ÷ القيمة السوقية ≤ 30% (3/4/2).
- `aaoifi_deposits_30`: الودائع/الاستثمارات بفايدة ÷ القيمة السوقية ≤ 30% (3/4/3).
- `aaoifi_income_5`: الدخل من مصدر محرم ÷ إجمالي الدخل ≤ 5% (3/4/4).
- `msci_debt_assets_33`: إجمالي الدين ÷ إجمالي الأصول ≤ 33.33% (MSCI 2.2.1).
- `msci_cash_assets_33`: الكاش + أوراق بفايدة ÷ إجمالي الأصول ≤ 33.33%.
- `msci_receivables_70`: المدينون + الكاش ÷ إجمالي الأصول ≤ 70%.
- `msci_income_5`: نفس حد الـ 5% بس بتعريف MSCI لإجمالي الدخل.

### 8/2 النشاط: ليه ده "تقريبي"

```python
ACTIVITY_FLAGS = [
    ActivityFlag("Alcohol", "exclude", ((2082, 2085),), ("distiller", "brewery", ...), "..."),
```
- MSCI بيستثني الشركة لما **أكتر من 5% من إيرادها** ييجي من نشاط محرم. نسبة
  الـ 5% دي محتاجة تفصيل الإيراد بالقطاع، والتفصيل ده مش موجود في XBRL ومش
  مجاني عند حد.
- فبنستخدم كود الصناعة (SIC) من EDGAR كتقريب: 6022 = بنك تجاري، 2111 = تبغ.
- وبنكتب في التقرير حرفيًا: "ده تقريب، راجع ملاحظة القطاعات في التقرير السنوي".
- وتقدر تدخل النسبة الحقيقية بنفسك من `--override` أو `business` في ملف JSON،
  والتقرير هياخدها ويحط مصدرها.

### 8/3 ليه `unknown` مش فشل ولا نجاح

```python
    if missing or not denominator:
        return RatioResult(rule=rule, value=None, status=UNKNOWN, missing=missing, ...)
```
- لو البسط أو المقام مش معروف، النسبة `unknown`. مش `pass`.
- السبب: "معرفتش أتحقق" حاجة تانية خالص عن "اتأكدت إنها حلال". لو خلطنا
  الاتنين، الأداة هتقول حلال لشركة معرفناش عنها حاجة، وده أخطر غلطة ممكنة هنا.

### 8/4 التطهير

```python
    share = interest / total_income
    out["msci_dividend_adjustment_factor"] = 1.0 - share
    out["aaoifi_prohibited_income_per_share"] = interest / shares
```
- MSCI (2.3): معامل تعديل التوزيعات = (إجمالي الدخل − (إيراد أنشطة محرمة +
  دخل الفايدة)) ÷ إجمالي الدخل.
- AAOIFI (3/4/6): لازم تتخلص من الدخل المحرم اللي مربوط بالأسهم اللي معاك،
  يعني دخل الفايدة ÷ عدد الأسهم × عدد أسهمك.
- إحنا بنحسب الجزء اللي نقدر نقيسه (دخل الفايدة) وبنقول إن ده **حد أعلى**،
  لأن إيراد الأنشطة المحرمة مش مفصح عنه لوحده.

---

## 9) `hs/valuation.py` — السعر العادل

```python
    missing = [f"{k}: {REQUIRED_ASSUMPTIONS[k]}" for k, v in given.items() if v is None]
    if missing:
        raise ValueError("DCF cannot run without these assumptions:\n  - " + "\n  - ".join(missing))
```
- الـ DCF محتاج: التدفق النقدي الحر، معدل النمو، عدد السنين، النمو الأبدي،
  معدل الخصم، عدد الأسهم. مفيش قيمة افتراضية لأي واحد فيهم.
- لو ناقص واحد، الدالة بترفض تشتغل وبتقول الناقص إيه. مش بتحط 8% من دماغها.

```python
    for year in range(1, int(years) + 1):
        fcf = fcf * (1 + growth_rate)
        pv = fcf / (1 + discount_rate) ** year
```
- كل سنة: نكبر التدفق، وبعدين نخصمه للنهاردة. مجموع الخصم = القيمة الحالية
  للسنين الصريحة.

```python
    terminal_value = fcf * (1 + terminal_growth) / (discount_rate - terminal_growth)
```
- قيمة ما بعد السنين: صيغة جوردون. لو معدل الخصم أقل من النمو الأبدي، الرقم
  بيبقى مالانهاية، عشان كده في `raise` قبلها.

```python
    sensitivity = []
    for d in (discount_rate - 0.02, ..., discount_rate + 0.02):
```
- جدول حساسية: بنعيد الحساب بمعدل خصم ±2% ونمو ±1%. الغرض إنك تشوف إن الرقم
  بيتحرك جامد، يعني إن "السعر العادل" مش رقم مقدس.

```python
def multiples(fund, price):
```
- المضاعفات (P/E، P/S، EV/EBITDA، عائد التدفق الحر) كلها قسمة على أرقام
  حقيقية + سعر الإغلاق. دي مش رأي، دي حساب.

---

## 10) `hs/trend.py` — إيه اللي بيحرك السهم

```python
    out["trend_score"] = f"{score}/3"
    out["note"] = "Momentum describes the past. It is not a forecast."
```
- المومنتوم وصف للماضي: السعر فوق المتوسط 200 يوم؟ عائد 3 و6 شهور موجب؟ ده
  كله تاريخ. عشان كده الجملة دي بتتطبع مع الرقم.

```python
def filings(symbol, ...):
    cik = edgar.ticker_to_cik(symbol)
    if cik is None:
        return {"available": False, "reason": "No SEC CIK: this listing does not file with the SEC..."}
```
- الشركات غير الأمريكية مش بتقدّم 8-K للـ SEC، فمفيش خلاصة إفصاحات. بنقول كده
  صريح بدل ما نرجّع ليستة فاضية وتفتكر إن مفيش إفصاحات.

```python
def startup_radar(limit=15, ...):
    form_d = _atom_entries(FORM_D_URL.format(form="D", ...))
```
- Form D هو إخطار بتجميع أموال من مستثمرين (جولة تمويل) للشركات الأمريكية.
  الـ feed بيرجّع اسم الشركة والرابط والتاريخ. الرقم (مبلغ الجولة) جوه ملف XML
  مش مقروء لحد الآن، وده مكتوب في `docs/ROADMAP.md`.
- S-1 = طلب طرح عام أولي (IPO).
- **مهم:** جولات التمويل في مصر والخليج مش في Form D، لأنها مش إفصاح أمريكي.
  المصدر المدفوع لده MAGNiTT أو Crunchbase، والتقرير بيقول كده.

```python
def availability():
    return [
        {"factor": "Price momentum", "status": "available", ...},
        {"factor": "Analyst estimates...", "status": "not available", ...},
```
- جدول "إيه اللي متاح وإيه اللي لأ" بيتطبع في كل تقرير. الغرض إنك تعرف حدود
  الأداة من غير ما تسأل.

---

## 11) `hs/backtest.py` — الدخول والخروج

```python
  entry : close > SMA(slow) AND close > highest close of the previous `breakout` sessions
  exit  : close < SMA(slow) OR the stop is hit
```
- القاعدة مكتوبة فوق الملف بالكامل، عشان تبقى قابلة للاختبار، مش "استراتيجية
  سرية".

```python
        if in_position:
            if bar.low <= stop:
                fill = min(stop, bar.open)
```
- لو السعر نزل تحت الوقف في نفس الشمعة، بننفذ عند الوقف. لكن لو السوق فتح
  تحت الوقف (gap)، التنفيذ بيبقى عند سعر الفتح، مش عند الوقف. ده الفرق بين
  باكتست واقعي وباكتست بيجمّل النتيجة.

```python
        if not in_position and slow is not None and atr is not None and i + 1 < len(bars):
            ...
                entry_price = bars[i + 1].open * (1 + fee)
```
- الإشارة بتتحسب من إغلاق النهاردة، والتنفيذ بكرة عند الفتح. أي باكتست بيشتري
  بإغلاق نفس الشمعة بيصنع أرباح مش موجودة في الحقيقة.

```python
    result.caveats = [
        "One symbol, one parameter set, no walk-forward...",
        "No execution: this module never talks to a broker and never places an order.",
    ]
```
- التحذيرات بتتطبع مع الأرقام، مش في صفحة تانية محدش بيقراها.

---

## 12) `hs/report.py` و `hs/cli.py`

```python
def build(symbol, tradability, screen, multiples, trend_block, backtest_block, ...):
```
- التقرير 6 أقسام بالترتيب: التداول، الحلال، التقييم، عوامل الاتجاه، الدخول
  والخروج، ومصادر كل رقم.

```python
    for key, value in fund.fields.items():
        add(f"| {key} | {_fmt(value.number, 0)} | {value.source}...")
    for key, why in fund.missing.items():
        add(f"| {key} | unknown | {why} |")
```
- القسم الأخير بيسرد كل حقل: قيمته ومصدره، أو إنه غير معروف وليه.

```python
    p = sub.add_parser("screen", ...)
```
- الأوامر: `screen` (تقرير كامل)، `trend`، `startups`، `backtest`، `dcf`،
  `sources`، `selftest`.

---

## 13) إزاي تشغّل

```bat
pip install -r requirements.txt
python -m hs screen 2222.SR
python -m hs screen AAPL MSFT --out reports
python -m hs trend 2222.SR
python -m hs startups
python -m hs backtest AAPL --range 10y
python -m hs selftest
```

- `screen` بيكتب ملف لكل سهم في مجلد `reports`.
- `selftest` بيشغّل 17 اختبار من غير إنترنت: حساب النسب، الـ DCF، إن الإشارة
  مش بتتنفذ على شمعتها، وإن الحقل الناقص بيطلع `unknown`.
- لو عايز تشتغل من غير نت خالص: `HS_OFFLINE=1` (بيستخدم الكاش بس).

## 14) إزاي تضيف سهم

1. شغّل `python -m hs screen TICKER` وشوف النتيجة.
2. لو مكتوب `INCOMPLETE`، شوف القسم الأخير: الحقل الناقص اسمه إيه.
3. دوّر على الرقم في التقرير السنوي للشركة، واعمل ملف JSON زي ده:

```json
{
  "symbol": "2222.SR",
  "source_name": "Aramco Annual Report 2025, note 12",
  "source_url": "https://...",
  "period": "2025-12-31",
  "fields": { "interest_income": 8587000000 }
}
```

4. `python -m hs screen 2222.SR --override aramco.json`
5. لو الشركة نشاطها مش واضح من كود الصناعة، ضيف `"business"` في نفس الملف.

---

## 15) الماشين ليرننج (المرحلة الجاية)

مكتوب كامل في `docs/ML-PLAN.md`. الخلاصة بالمصري:

**الفكرة:** موديل ياخد عوامل الاتجاه اللي بنيناها (مومنتوم، إفصاحات EDGAR،
الأخبار، Form D، والنسب المالية) ويطلع **سكور اتجاه**: احتمال إن السعر بعد 20
جلسة يبقى أعلى من النهاردة بمقدار أكبر من تكلفة الصفقة (0.2%). ده **سكور، مش
توصية تنفيذ، ومش سعر مستهدف**، والتنفيذ بيدك على الديمو.

**ليه متأخر عن الأساس؟** لأن الموديل لو اتدرب قبل ما خط البيانات يبقى سليم،
هيتعلم أخطاء الخط مش السوق. وكمان الأخبار وForm D مفيش لهم أرشيف مجاني
تاريخي — الـ RSS والـ feed بيوصفوا اللحظة الحالية بس. فالأول لازم نجمع
سناب شوت يومي، والساعة بتبدأ من يوم ما نجمعه.

**الليبل (الإجابة اللي الموديل بيتعلمها):**
`1` لو الإغلاق بعد 20 جلسة أعلى من النهاردة بأكتر من 0.2%، و`0` غير كده.

**الحقول اللي هتتغذى للموديل:**
- من الأسعار: عوائد 1 و3 و6 و12 شهر، البعد عن أعلى قمة 52 أسبوع، فوق متوسط
  200 يوم، فرق متوسط 50 و200، التذبذب، أقصى تراجع، لوغاريتم قيمة التداول،
  أيام بدون تداول، تكرار الفتحات بفجوة.
- من الإفصاحات: كام يوم من آخر 8-K، عدد 8-K في 90 يوم، كام يوم من آخر 10-Q،
  متأخر في التقديم ولا لأ، وعدد مشتريات ومبيعات المطلعين (محتاج قراءة XML).
- من المالية: الدين/الأصول، الكاش/الأصول، المدينون+الكاش/الأصول، عائد التدفق
  الحر، P/E، نمو الإيراد، هامش الربح.
- من الأخبار: عدد العناوين في 7 و30 يوم، وكام يوم من آخر خبر.
- من الشركات الناشئة: عدد Form D في نفس القطاع في 30 يوم، ومجموع مبالغ
  الجولات لما نقرأ الـ XML.
- من الاقتصاد: تغير عائد السند 10 سنين في 20 جلسة، ومستوى VIX وتغيره.

**منع التسريب (أهم جزء في الخطة كلها):**
- كل حقل بيتحسب "باعتبار تاريخ" (`as_of`)، وممنوع يستخدم أي بيانات بعد
  التاريخ ده. تقرير 10-K لسنة 2025 لو اتقدّم في فبراير 2026، الرقم بيظهر
  للموديل في فبراير 2026 مش في ديسمبر 2025.
- التقسيم walk-forward مش عشوائي: تدرّب على فترة، وبعدين **تطهير (purge)**
  بطول 20 جلسة (نفس أفق الليبل)، وبعدين **تهدئة (embargo)** 5 جلسات، وبعدها
  تختبر. من غير كده الصفوف اللي في التدريب بتطل على فترة الاختبار.
- ممنوع تظبيط أي حاجة على فترة الاختبار، وممنوع تختار الأفق بعد ما تشوف
  النتيجة.
- اختبار في الكود بيتأكد إنك لو ضفت صفوف مستقبلية، قيم الماضي متتغيرش.

**المقارنة:** لازم يغلب ثلاثة حاجات، مش "يغلب 50%": إنك تشتري دايماً، والشراء
والاحتفاظ، وقاعدة المتوسط 200 + الاختراق اللي موجودة أصلاً في `backtest.py`.

**شرط النشر:** متوسط AUC خارج العينة فوق 0.55، وعائد أعلى 10% من السكورات
يستحمل التكلفة. غير كده النتيجة تتكتب كـ"نتيجة سلبية" وتنشر برضه — ده نتيجة
حقيقية، مش فشل نتخبى منه.

**الترتيب:** M1 مخزن سناب شوت يومي ← M2 باني الحقول بنظام as-of ← M3 مشغّل
الـ walk-forward ← M4 موديل لوجستيك الأول وبعده Gradient Boosting ← M5 كون
من 50 سهم عشان موديل مجمّع.

**اللي الموديل مش بيعمله أبدًا:** مفيش أوامر، مفيش بروكر، مفيش MT5، ومش
بيرجّع سعر عادل، ومش بديل للفحص الشرعي — الفحص الشرعي والسكور بيجاوبوا على
سؤالين مختلفين وممنوع نخلطهم في رقم واحد.

## 16) حاجات متعمّدة إنها ناقصة

- **مفيش تنفيذ صفقات ولا اتصال بوسيط.** مفيش أي سطر كود يقدر يبعت أمر شراء
  أو بيع. التحليل بيطلع على الشات، وأنت بتنفذ على الديمو بإيدك.
- **مفيش "سعر عادل" جاهز.** المضاعفات بس، والـ DCF بافتراضاتك.
- **مفيش تقديرات محللين.** مش مجانية، ومش موجودة في أي مصدر مجاني مرخّص.
- **جولات تمويل الشركات الناشئة في مصر والخليج مش موجودة**، لأن Form D
  أمريكي. المتاح: الشركات الأمريكية بس.
- **الفحص الشرعي مش فتوى.** معيارين منشورين بيتطبقوا آليًا؛ لو شيخ حكم بحاجة
  تانية في شركة معينة، حكمه هو اللي يمشي.
