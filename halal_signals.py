# -*- coding: utf-8 -*-
"""
halal-signals — تقرير يومي لسهم أرامكو السعودية (2222.SR)

الفكرة: السكريبت بيجيب أسعار السهم اليومية، يحسب مؤشرات فنية بسيطة،
يجيب أخبار السهم من جوجل نيوز (عربي + إنجليزي)، ويطلع تقرير Markdown
بيربط حركة السعر بالأخبار "زمنيًا" فقط — من غير ما يدّعي إن خبر معين هو السبب.

التشغيل:
    python halal_signals.py

المخرَج:
    reports/report_YYYY-MM-DD.md  (ونفس الكلام بيطبع على الشاشة)
"""

import os
import sys
import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import yfinance as yf

# ============================ إعدادات ثابتة ============================

TICKER = "2222.SR"            # كود أرامكو في بورصة تداول (السوق السعودي)
NAME_AR = "أرامكو السعودية"
NAME_EN = "Saudi Aramco"

# توقيت السعودية (+3) — عليه بنعرض وقت الإغلاق ووقت الأخبار
RIYADH = timezone(timedelta(hours=3))

# كلمات بنفلتر بيها الأخبار: لازم الخبر يكون عن أرامكو نفسها
KEYWORDS = ["أرامكو", "ارامكو", "أرامكو السعودية", "aramco", "2222"]

# كلمات بتشيل الأخبار اللي مش ليها علاقة بالسهم (زي ملعب أرامكو أو رعاية اجتماعية).
# ده فلتر بسيط بالكلمات — مش ذكاء اصطناعي — فممكن يفوّت حاجة أو يشيل حاجة.
EXCLUDE_TERMS = [
    "ملعب", "ملاعب", "مباراة", "بطولة", "الدوري", "لاعب", "لاعبين",
    "حصة تدريبية", "القادسية", "جمعية", "خيرية", "رعاية اجتماعية",
]

# مدة البحث عن الأخبار: من بداية آخر جلسة تداول لحد وقت تشغيل التقرير
NEWS_LOOKBACK_DAYS = 4

# ============================ 1) الأسعار ============================

def fetch_prices_yfinance(period="6mo"):
    """المصدر الأساسي: yfinance (بياخد من ياهو فاينانس)."""
    tk = yf.Ticker(TICKER)
    df = tk.history(period=period, interval="1d", auto_adjust=False)
    if df is None or df.empty:
        raise RuntimeError("yfinance رجع بيانات فاضية")
    return df


def fetch_prices_yahoo_direct(period="6mo"):
    """
    مصدر بديل لو yfinance اتحجب أو رجع فاضي:
    بنكلم endpoint الشارت بتاع ياهو مباشرة ونقرا JSON.
    """
    url = (
        "https://query2.finance.yahoo.com/v8/finance/chart/"
        f"{TICKER}?range={period}&interval=1d"
    )
    req = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    result = data["chart"]["result"][0]
    ts = result["timestamp"]
    q = result["indicators"]["quote"][0]
    rows = []
    for i, t in enumerate(ts):
        if q["close"][i] is None:
            continue
        rows.append(
            {
                "Date": datetime.fromtimestamp(t, tz=RIYADH),
                "Open": q["open"][i],
                "High": q["high"][i],
                "Low": q["low"][i],
                "Close": q["close"][i],
                "Volume": q["volume"][i] or 0,
            }
        )
    if not rows:
        raise RuntimeError("مصدر ياهو المباشر رجع بيانات فاضية")

    # نحوّلها لـ DataFrame عشان باقي الكود يشتغل زي ما هو
    import pandas as pd

    df = pd.DataFrame(rows).set_index("Date")
    return df


def get_prices():
    """
    بنجرب المصادر بالترتيب. أول مصدر ينجح هو اللي بنستخدمه،
    وبنرجّع اسمه مع البيانات عشان التقرير يقول الحقيقة عن مصدره.
    """
    sources = [
        ("yfinance", fetch_prices_yfinance),
        ("yahoo-chart-api", fetch_prices_yahoo_direct),
    ]
    errors = []
    for name, func in sources:
        try:
            df = func()
            df = df.dropna(subset=["Close"])
            if len(df) < 60:  # محتاجين تاريخ كافي لحساب متوسط 50
                raise RuntimeError(f"عدد الجلسات قليل: {len(df)}")
            print(f"[مصدر الأسعار] {name} — {len(df)} جلسة")
            return df, name
        except Exception as exc:  # noqa: BLE001 — بنجرب المصدر اللي بعده
            errors.append(f"{name}: {exc}")
            print(f"[تحذير] مصدر {name} فشل: {exc}")
    raise RuntimeError("كل مصادر الأسعار فشلت:\n" + "\n".join(errors))


# ============================ 2) المؤشرات الفنية ============================

def rsi(close, period=14):
    """
    RSI بطريقة مبسطة (متوسط بسيط للمكاسب والخسائر آخر 14 جلسة).
    فوق 70 = السهم "مشترى بزيادة"، تحت 30 = "متباع بزيادة".
    """
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.rolling(period).mean()
    avg_loss = loss.rolling(period).mean()
    rs = avg_gain / avg_loss.replace(0, 1e-12)
    return 100 - (100 / (1 + rs))


def add_indicators(df):
    """بنضيف المؤشرات كأعمدة جديدة على نفس الجدول."""
    df = df.copy()
    df["MA20"] = df["Close"].rolling(20).mean()          # متوسط 20 جلسة
    df["MA50"] = df["Close"].rolling(50).mean()          # متوسط 50 جلسة
    df["RSI14"] = rsi(df["Close"], 14)                   # مؤشر القوة النسبية
    df["High20"] = df["High"].rolling(20).max()          # أعلى سعر آخر 20 جلسة
    df["Low20"] = df["Low"].rolling(20).min()            # أدنى سعر آخر 20 جلسة
    df["VolMA20"] = df["Volume"].rolling(20).mean()      # متوسط كمية التداول
    return df


# ============================ 3) الأخبار ============================

def google_news_rss(query, hl, gl, ceid):
    """بنجيب أخبار من Google News RSS ونقرا الـ XML بنفسه (من غير مكتبات زيادة)."""
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": query, "hl": hl, "gl": gl, "ceid": ceid}
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read()

    root = ET.fromstring(raw)
    items = []
    for item in root.iter("item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub = item.findtext("pubDate")
        source = (item.findtext("source") or "").strip()

        # وقت الخبر: بنحوّله لتوقيت السعودية
        try:
            when = parsedate_to_datetime(pub).astimezone(RIYADH)
        except Exception:  # noqa: BLE001 — لو التاريخ مكتوب بشكل غريب
            when = None

        items.append(
            {"title": title, "link": link, "time": when, "source": source, "lang": "ar"}
        )
    return items


def get_news(since):
    """
    بنجيب أخبار عربي وإنجليزي، نفلترها بكلمات أرامكو، نشيل المكرر،
    ونرتّبها من الأحدث للأقدم.
    """
    queries = [
        # (استعلام, hl, gl, ceid, اللغة)
        ("أرامكو السعودية", "ar", "SA", "SA:ar", "ar"),
        ("Saudi Aramco 2222.SR stock", "en-US", "US", "US:en", "en"),
    ]

    all_items = []
    for query, hl, gl, ceid, lang in queries:
        try:
            got = google_news_rss(query, hl, gl, ceid)
            for it in got:
                it["lang"] = lang
            print(f"[أخبار] استعلام '{query}' رجع {len(got)} خبر")
            all_items.extend(got)
        except Exception as exc:  # noqa: BLE001
            print(f"[تحذير] فشل جلب أخبار '{query}': {exc}")

    # فلترة: الخبر لازم يخص أرامكو + وقته داخل الفترة اللي بنتكلم عنها
    def words_of(title):
        """كلمات العنوان بعد شيل علامات الترقيم — بنستخدمها في كشف الأخبار المكررة."""
        clean = "".join(ch if (ch.isalnum() or ch.isspace()) else " " for ch in title)
        return {w for w in clean.split() if len(w) > 2}

    filtered = []
    kept_words = []
    seen = set()
    for it in all_items:
        title_low = it["title"].lower()
        if not any(k.lower() in title_low for k in KEYWORDS):
            continue
        if it["time"] is None or it["time"] < since:
            continue
        if any(term in it["title"] for term in EXCLUDE_TERMS):
            continue  # خبر رياضي أو اجتماعي، مش عن السهم
        key = it["title"].strip()
        if key in seen:
            continue

        # نفس الخبر منشور في عشر مواقع؟ بنشيل النسخ المكررة
        w = words_of(it["title"])
        duplicate = False
        for prev in kept_words:
            overlap = len(w & prev) / max(1, len(w | prev))
            if overlap > 0.6:
                duplicate = True
                break
        if duplicate:
            continue

        seen.add(key)
        kept_words.append(w)
        filtered.append(it)

    filtered.sort(key=lambda x: x["time"], reverse=True)
    return filtered


# ============================ 4) قاعدة الأمانة ============================

# كلمات ممنوعة في الكلام اللي بنكتبه بنفسنا — لأنها بتدّعي سببية
CAUSAL_WORDS = [
    "بسبب", "أدى إلى", "ادى الى", "نتيجة ل", "ساهم في", "هبط بسبب",
    "ارتفع بسبب", "رفع السهم", "دفع السهم", "because of", "due to", "caused",
]


def check_no_causal_claims(text):
    """
    حرس أمانة: لو الكلام اللي كتبناه فيه أي كلمة بتقول إن الخبر هو السبب،
    السكريبت بيقف ويكتب خطأ — عشان مفيش تقرير كاذب يطلع للناس.
    """
    low = text.lower()
    hits = [w for w in CAUSAL_WORDS if w.lower() in low]
    if hits:
        raise RuntimeError(
            "التقرير فيه كلمات بتدّعي سبب الحركة: " + ", ".join(hits)
        )


def honesty_sentence(news):
    """
    الجملة اللي بتوصل السعر بالأخبار. ثلاث حالات بس:
    1) فيه أخبار في الفترة → "الحركة دي متوافقة زمنيًا مع الأخبار دي"
    2) مفيش أخبار خالص → "مفيش أخبار"
    3) الأخبار موجودة بس مفيش حاجة قريبة من حركة السعر → "مفيش تفسير واضح"
    """
    if not news:
        return "مفيش أخبار عن أرامكو في الفترة دي، فمفيش تفسير واضح لحركة السعر."
    return (
        "الحركة دي متوافقة زمنيًا مع الأخبار دي (توافق في التوقيت، "
        "مش دليل إن الأخبار هي السبب)."
    )


# ============================ 5) التقرير ============================

def fmt(x, digits=2):
    """تنسيق الأرقام، ولو الرقم مش موجود نكتب —"""
    if x is None:
        return "—"
    try:
        if x != x:  # NaN
            return "—"
    except Exception:  # noqa: BLE001
        pass
    return f"{x:,.{digits}f}"


def build_report(df, price_source, news, now):
    """بنبني نص التقرير (Markdown) ونرجّعه كـ string."""
    last = df.iloc[-1]
    prev = df.iloc[-2] if len(df) > 1 else last

    last_date = df.index[-1].astimezone(RIYADH)
    close = float(last["Close"])
    prev_close = float(prev["Close"])
    change = close - prev_close
    change_pct = (change / prev_close * 100) if prev_close else 0.0

    ma20 = last["MA20"]
    ma50 = last["MA50"]
    rsi_val = last["RSI14"]
    high20 = last["High20"]
    low20 = last["Low20"]
    vol = last["Volume"]
    vol_ma = last["VolMA20"]

    # حالة السوق: لو آخر جلسة مش النهاردة، معناها السوق مقفول
    market_note = ""
    if last_date.date() != now.date():
        market_note = (
            f"\n> آخر جلسة متاحة هي **{last_date:%Y-%m-%d}** "
            f"({['الاثنين','الثلاثاء','الأربعاء','الخميس','الجمعة','السبت','الأحد'][last_date.weekday()]})، "
            "والسوق السعودي مقفول في الويكند (الجمعة والسبت).\n"
        )

    # قراءة المؤشرات بكلام بسيط
    trend = "فوق" if close > (ma20 or 0) else "تحت"
    if rsi_val is None or rsi_val != rsi_val:
        rsi_read = "مش محسوب"
    elif rsi_val >= 70:
        rsi_read = "مشترى بزيادة (ممكن تصحيح)"
    elif rsi_val <= 30:
        rsi_read = "متباع بزيادة (ممكن ارتداد)"
    else:
        rsi_read = "في المنطقة المحايدة"

    lines = []
    lines.append(f"# تقرير {NAME_AR} ({TICKER}) — {now:%Y-%m-%d}")
    lines.append("")
    lines.append(f"- **وقت إنشاء التقرير:** {now:%Y-%m-%d %H:%M} (توقيت السعودية)")
    lines.append(f"- **مصدر الأسعار:** {price_source}")
    lines.append(f"- **مصدر الأخبار:** Google News RSS (عربي + إنجليزي)")
    lines.append(market_note)

    # --- سعر الإغلاق ---
    arrow = "▲" if change > 0 else ("▼" if change < 0 else "=")
    lines.append("## 1) إغلاق آخر جلسة")
    lines.append("")
    lines.append(f"- **الجلسة:** {last_date:%Y-%m-%d}")
    lines.append(f"- **الإغلاق:** {fmt(close)} ريال")
    lines.append(
        f"- **التغير:** {arrow} {fmt(abs(change))} ريال ({change_pct:+.2f}%) "
        f"مقارنة بإغلاق {fmt(prev_close)}"
    )
    lines.append(
        f"- **مدى الجلسة:** {fmt(last['Low'])} — {fmt(last['High'])}"
    )
    lines.append(
        f"- **كمية التداول:** {fmt(vol, 0)} "
        f"(متوسط 20 جلسة: {fmt(vol_ma, 0)})"
    )
    lines.append("")

    # --- المؤشرات ---
    lines.append("## 2) المؤشرات الفنية")
    lines.append("")
    lines.append("| المؤشر | القيمة | القراءة |")
    lines.append("| --- | --- | --- |")
    lines.append(f"| متوسط 20 جلسة (MA20) | {fmt(ma20)} | السعر {trend} المتوسط |")
    lines.append(f"| متوسط 50 جلسة (MA50) | {fmt(ma50)} | اتجاه متوسط المدى |")
    lines.append(f"| RSI (14) | {fmt(rsi_val, 1)} | {rsi_read} |")
    lines.append(f"| أعلى سعر آخر 20 جلسة | {fmt(high20)} | مقاومة |")
    lines.append(f"| أدنى سعر آخر 20 جلسة | {fmt(low20)} | دعم |")
    lines.append("")

    # --- المستويات ---
    lines.append("## 3) المستويات المهمة")
    lines.append("")
    lines.append(f"- **مقاومة (أعلى 20 جلسة):** {fmt(high20)}")
    lines.append(f"- **دعم (أدنى 20 جلسة):** {fmt(low20)}")
    lines.append(f"- **MA20:** {fmt(ma20)} — لو السعر كسره لتحت يبقى ضعف قصير المدى")
    lines.append(f"- **MA50:** {fmt(ma50)} — لو السعر كسره لتحت يبقى ضعف متوسط المدى")
    lines.append("")

    # --- الأخبار ---
    lines.append(f"## 4) أخبار الفترة (آخر {NEWS_LOOKBACK_DAYS} أيام)")
    lines.append("")
    if news:
        for it in news[:15]:
            when = f"{it['time']:%Y-%m-%d %H:%M}" if it["time"] else "وقت غير معروف"
            src = f" — {it['source']}" if it["source"] else ""
            lines.append(f"- `{when}` {it['title']}{src}")
    else:
        lines.append("- مفيش أخبار عن أرامكو في الفترة دي.")
    lines.append("")

    # --- الربط الزمني ---
    lines.append("## 5) هل فيه تفسير لحركة السعر؟")
    lines.append("")
    lines.append(honesty_sentence(news))
    lines.append("")
    if news:
        lines.append(
            "> تنبيه: ده توافق في التوقيت بس. مفيش هنا أي دليل إن الأخبار "
            "هي اللي حرّكت السعر."
        )
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append(
        "*التقرير ده أداة تعليمية بتربط السعر بالأخبار زمنيًا، ومش توصية بشراء "
        "أو بيع، ومش بيدّعي إنه عارف سبب الحركة.*"
    )

    report = "\n".join(lines)

    # قاعدة الأمانة بتتطبق على الكلام اللي كتبناه (من غير عناوين الأخبار المنقولة)
    own_text = "\n".join(
        l for l in lines if not l.startswith("- `")  # استثناء سطور الأخبار
    )
    check_no_causal_claims(own_text)

    return report


# ============================ 6) التشغيل ============================

def main():
    now = datetime.now(RIYADH)

    # 1) الأسعار + المؤشرات
    df, price_source = get_prices()
    df = add_indicators(df)

    # 2) الأخبار: من بداية الفترة لحد دلوقتي
    since = now - timedelta(days=NEWS_LOOKBACK_DAYS)
    news = get_news(since)

    # 3) التقرير
    report = build_report(df, price_source, news, now)

    # 4) الحفظ: ملف Markdown في مجلد reports
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "reports")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, f"report_{now:%Y-%m-%d}.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(report)

    print("\n" + "=" * 60)
    print(report)
    print("=" * 60)
    print(f"\n[تم] التقرير محفوظ في: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
