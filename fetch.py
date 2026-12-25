import json, os, urllib.request, urllib.parse, unicodedata, datetime
from zoneinfo import ZoneInfo
B = "https://pizzaalesraa-menu.goatcounter.com/api/v0"
T = os.environ["GC_TOKEN"]
START = "2026-11-26"
cairo = ZoneInfo("Africa/Cairo")
now = datetime.datetime.now(cairo)
today_s = now.strftime("%Y-%m-%d")
end_q = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1)).strftime("%Y-%m-%dT00:00:00Z")

def get(p, start, extra=""):
    q = f"start={start}T00:00:00Z&end={end_q}{extra}"
    r = urllib.request.Request(f"{B}/{p}?{q}", headers={"Authorization": "Bearer " + T, "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=30))

LABELS = {"order":"أوردر","click-whatsapp":"واتساب","click-hotline":"الخط الساخن","click-location":"لوكيشن الفرع","click-website":"الموقع","click-branch-map":"خريطة الفروع","click-credit-call":"اتصال (كارت المنيو)","click-credit-whatsapp":"واتساب (كارت المنيو)","search-used":"البحث في المنيو","click-hours":"مواعيد العمل","click-reviews":"التقييمات","click-facebook":"فيسبوك","click-instagram":"انستجرام","click-tiktok":"تيك توك","app-install":"تثبيت الأيقونة","app-open":"فتح المنيو من الأيقونة","video-play":"تشغيل الفيديو"}
RN = {"":"مباشر / غير معروف","Google":"جوجل","www.bing.com":"Bing","search-dra.dt.dbankcloud.com":"بحث هواوي","www.facebook.com":"فيسبوك","www.petalsearch.com":"Petal"}
CN = {"Egypt":"مصر","United States":"أمريكا","Italy":"إيطاليا"}
SZ = {"phone":"موبايل","tablet":"تابلت","desktop":"كمبيوتر","desktophd":"كمبيوتر HD","unknown":"غير معروف"}

# Full-range hits with per-day breakdown (days are site timezone = Cairo).
hits = get("stats/hits", START, "&daily=true")
page = next((h for h in hits["hits"] if not h["event"]), None)
stats = [s for s in (page["stats"] if page else []) if s["day"] <= today_s]
byday = {s["day"]: s for s in stats}
days = sorted(byday)
daily = [{"day": d, "count": byday[d]["daily"]} for d in days]
hourly_by_day = {d: byday[d]["hourly"] for d in days}
SEARCH_P = "search-used:"
NONE_P = "search-none:"

def _norm(t):
    t = unicodedata.normalize("NFKC", t or "").strip().lower()
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ة", "ه"), ("ى", "ي")):
        t = t.replace(a, b)
    t = "".join(ch for ch in t if not ("\u064B" <= ch <= "\u0652") and ch != "\u0640")
    return " ".join(t.split())

def _term(path, prefix):
    try:
        t = urllib.parse.unquote(path[len(prefix):])
    except Exception:
        t = path[len(prefix):]
    return " ".join(t.split())[:40]

def _merge(dst, src):
    for d, c in src.items():
        dst[d] = dst.get(d, 0) + c
    return dst

events_daily = {}
search_daily = {}
search_none_daily = {}
for h in hits["hits"]:
    if not h["event"]:
        continue
    path = h.get("path") or ""
    per = {s["day"]: s["daily"] for s in (h.get("stats") or []) if s["day"] <= today_s}
    low = path.lower()
    is_none = low.startswith(NONE_P)
    if is_none or low.startswith(SEARCH_P):
        term = _term(path, NONE_P if is_none else SEARCH_P)
        if term:
            bucket = search_none_daily if is_none else search_daily
            k = _norm(term)
            agg = bucket.setdefault(k, {"term": term, "days": {}})
            _merge(agg["days"], per)
        _merge(events_daily.setdefault("search-used", {}), per)
    elif path in events_daily:
        _merge(events_daily[path], per)
    else:
        events_daily[path] = per

def day_n(n):
    return (now.date() - datetime.timedelta(days=n-1)).isoformat()

PRESETS = {"all": START, "today": today_s, "7d": day_n(7), "30d": day_n(29)}

def preset_days(st):
    return [d for d in days if d >= st]

def preset_events(pdays):
    ev = {}
    for eid, ed in events_daily.items():
        c = sum(ed.get(d, 0) for d in pdays)
        if c:
            ev[eid] = c
    return sorted([{"id": k, "label": LABELS.get(k, k), "count": v} for k, v in ev.items()], key=lambda e: -e["count"])

def terms_for(bucket, st, limit=15):
    out = []
    for agg in bucket.values():
        c = sum(v for d, v in agg["days"].items() if d >= st)
        if c:
            out.append({"term": agg["term"], "count": c})
    out.sort(key=lambda x: -x["count"])
    return out[:limit]

presets = {}
for key, st in PRESETS.items():
    pdays = preset_days(st)
    h = get("stats/hits", st)
    total = h["total"]
    refs = get("stats/toprefs", st)["stats"]
    countries = get("stats/locations", st)["stats"]
    systems = get("stats/systems", st)["stats"]
    browsers = get("stats/browsers", st)["stats"]
    sizes = get("stats/sizes", st)["stats"]
    events = preset_events(pdays)
    phone = next((s["count"] for s in sizes if s["id"] == "phone"), 0)
    presets[key] = {
        "visits": total,
        "clicks": sum(e["count"] for e in events if e["id"].startswith("click-")),
        "orders": sum(e["count"] for e in events if e["id"] == "order"),
        "searches": sum(e["count"] for e in events if e["id"].startswith("search-")),
        "phone_pct": round(100 * phone / total) if total else 0,
        "events": events,
        "refs": [{"label": RN.get(r["name"], r["name"] or "مباشر / غير معروف"), "count": r["count"]} for r in refs],
        "countries": [{"label": CN.get(c["name"], c["name"]), "count": c["count"]} for c in countries],
        "systems": [{"label": s["name"], "count": s["count"]} for s in systems],
        "browsers": [{"label": s["name"], "count": s["count"]} for s in browsers],
        "sizes": [{"label": SZ.get(s["id"], s["id"]), "count": s["count"]} for s in sizes if s["count"]],
        "search_terms": terms_for(search_daily, st),
        "search_none": terms_for(search_none_daily, st),
    }

WD_AR = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
MON_AR = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]

def hour_lab(h):
    def f(x):
        x %= 24
        if x == 0:
            return "12 ص"
        if x < 12:
            return f"{x} ص"
        if x == 12:
            return "12 م"
        return f"{x - 12} م"
    return f"{f(h)} - {f(h + 1)}"

daily_map = {x["day"]: x["count"] for x in daily}

def hourly_of(d):
    return hourly_by_day.get(d) or [0] * 24

# strongest weekday x hour slots
slots = {}
for d, arr in hourly_by_day.items():
    wd = datetime.date.fromisoformat(d).weekday()
    for i, v in enumerate(arr or []):
        slots[(wd, i)] = slots.get((wd, i), 0) + (v or 0)
top_slots = sorted(slots.items(), key=lambda kv: -kv[1])[:3]
insights = [f"{WD_AR[wd]} {hour_lab(hh)} — {v} زيارة" for (wd, hh), v in top_slots if v]

h_now = now.hour
alerts = []
first_visit_day = next((x["day"] for x in daily if x["count"] > 0), None)

def cum(d, upto):
    return sum(hourly_of(d)[:upto + 1])

def active(d):
    return first_visit_day is None or d >= first_visit_day

prev_days = [(now.date() - datetime.timedelta(days=i)).isoformat() for i in range(1, 8)]
prev_days = [d for d in prev_days if d in hourly_by_day and active(d)]
if prev_days and h_now >= 1:
    base = sum(cum(d, h_now) for d in prev_days) / len(prev_days)
    today_cum = sum(hourly_of(today_s)[:h_now + 1])
    if base >= 15 and today_cum < 0.4 * base:
        alerts.append({"level": "warn", "text": f"الزيارات النهارده لحد {h_now}:00 أقل من المعتاد: {today_cum} مقابل متوسط {round(base)} في نفس الوقت من آخر {len(prev_days)} يوم."})
# --- button_alerts: زرار اتقفل خالص؟ أيام كاملة بس، ومقارنة بعدد الزيارات ---
def button_alerts(events_daily, daily_map, days, today_s):
    """A button that normally gets real clicks but records none for a run of
    complete days (today never counts, it is still running). The bar is the
    number of clicks we expected over that run at the same traffic, so a rare
    bottom-of-page button needs a much longer silence than WhatsApp or the
    hotline before it is worth a warning."""
    MIN_STREAK = 3         # complete days in a row with zero clicks
    BASE_DAYS = 14         # how far back the button's normal rate is measured
    MIN_BASE_DAYS = 2      # need at least this much history before judging
    MIN_BASE_VISITS = 100  # ...and at least this much traffic in it
    MIN_EXPECTED = 10      # expected clicks over the silent run before silence means anything
    tracked_from = min((d for ed in events_daily.values() for d, c in ed.items() if c), default=None)
    if tracked_from is None:
        return []
    complete = [d for d in days if tracked_from <= d < today_s]
    hits = []
    for eid in sorted(events_daily):
        if not eid.startswith("click-"):
            continue
        ed = events_daily[eid]
        streak = 0
        for d in reversed(complete):
            if ed.get(d, 0) > 0:
                break
            streak += 1
        if streak < MIN_STREAK:
            continue
        silent_days = complete[-streak:]
        base_days = complete[:-streak][-BASE_DAYS:]
        if len(base_days) < MIN_BASE_DAYS:
            continue
        base_visits = sum(daily_map.get(d, 0) for d in base_days)
        base_clicks = sum(ed.get(d, 0) for d in base_days)
        if base_visits < MIN_BASE_VISITS or base_clicks == 0:
            continue
        silent_visits = sum(daily_map.get(d, 0) for d in silent_days)
        expected = base_clicks / base_visits * silent_visits
        if expected < MIN_EXPECTED:
            continue
        hits.append((expected, {"level": "warn", "text": f"زرار {LABELS.get(eid, eid)} من غير ولا ضغطة من {streak} أيام كاملة، والطبيعي إنه يتضغط حوالي {round(expected)} مرة في نفس عدد الزيارات. جرّب تضغطه بنفسك وتتأكد إنه شغال."}))
    hits.sort(key=lambda x: -x[0])   # الأهم (أكبر فرق عن المتوقع) الأول
    return [h[1] for h in hits]
# --- end button_alerts ---

last7 = [(now.date() - datetime.timedelta(days=i)).isoformat() for i in range(7)]
alerts.extend(button_alerts(events_daily, daily_map, days, today_s))
today_hours = hourly_of(today_s)
if 11 <= h_now <= 23 and sum(today_hours) > 0 and sum(today_hours[max(0, h_now - 1):h_now + 1]) == 0:
    alerts.append({"level": "bad", "text": "مفيش زيارات خالص في آخر ساعتين."})
alerts = alerts[:4]

yest = (now.date() - datetime.timedelta(days=1)).isoformat()
active7 = [d for d in last7 if d in hourly_by_day and active(d)]
avg7 = round(sum(cum(d, h_now) for d in active7) / len(active7)) if active7 else 0
yest_cum = cum(yest, h_now) if yest in hourly_by_day else None
today_v = daily_map.get(today_s, 0)
today_ev = {eid: ed.get(today_s, 0) for eid, ed in events_daily.items()}
today_clicks = sum(v for k, v in today_ev.items() if k.startswith("click-"))
today_top = max(((LABELS.get(k, k), v) for k, v in today_ev.items() if k.startswith("click-")), key=lambda x: x[1], default=None)
conv = round(100 * today_clicks / today_v, 1) if today_v else 0
top_h = max(range(24), key=lambda i: today_hours[i]) if today_v else None

S = [f"📊 ملخص منيو الإسراء — {WD_AR[now.weekday()]} {now.day} {MON_AR[now.month - 1]}"]
if yest_cum is not None:
    S.append(f"• الزيارات: {today_v} — أمس لحد نفس الوقت {yest_cum}، ومتوسط الأيام اللي فاتت {avg7}")
else:
    S.append(f"• الزيارات: {today_v} — متوسط الأيام اللي فاتت {avg7}")
if today_clicks:
    S.append(f"• ضغطات الأزرار: {today_clicks} — أعلاها {today_top[0]} ({today_top[1]})")
    S.append(f"• نسبة الضغط: {conv} من كل 100 زائر")
else:
    S.append("• مفيش ضغطات أزرار النهارده لحد دلوقتي")
ord_today = today_ev.get("order", 0)
if ord_today:
    S.append(f"• الأوردرات: {ord_today} أوردر اتبعت على واتساب النهارده")
vid_today = today_ev.get("video-play", 0)
if vid_today:
    S.append(f"• الفيديو: {vid_today} واحد شغّل الفيديو اللي فوق المنيو النهارده")
app_today_i = today_ev.get("app-install", 0)
app_today_o = today_ev.get("app-open", 0)
if app_today_i or app_today_o:
    S.append(f"• الأيقونة: {app_today_i} تثبيت جديد النهارده — المنيو اتفتح من الأيقونة {app_today_o} مرة")
if today_v and top_h is not None:
    S.append(f"• أعلى ساعة: {hour_lab(top_h)} ({today_hours[top_h]} زيارة)")
if insights:
    S.append("• أعلى وقت في الأسبوع: " + insights[0])
for a in alerts[:3]:
    S.append("⚠️ " + a["text"])
if not alerts:
    S.append("✅ مفيش تنبيهات")
summary = "\n".join(S)

# --- عدادات التطبيق: تثبيت الأيقونة وفتح المنيو منها (أرقام يومية زي الباقي) ---
app_ed_i = events_daily.get("app-install", {})
app_ed_o = events_daily.get("app-open", {})
app_first = min((d for ed in (app_ed_i, app_ed_o) for d, c in ed.items() if c), default=None)
app_block = {
    "installs_today": app_ed_i.get(today_s, 0),
    "opens_today": app_ed_o.get(today_s, 0),
    "installs_total": sum(app_ed_i.values()),
    "opens_total": sum(app_ed_o.values()),
    "first_day": app_first,
    "note": "التثبيت بيتحسب لما المتصفح يخلّص تثبيت الأيقونة، والفتح بيتحسب لما المنيو يتفتح من الأيقونة نفسها. العدّ بدأ 7 ديسمبر 2026، فأي تثبيت قبل كده مش محسوب.",
}

data = {
    "generated_at": now.strftime("%Y-%m-%d %H:%M"),
    "generated_ts": int(now.timestamp()),
    "insights": insights,
    "alerts": alerts,
    "summary": summary,
    "start": START, "end": today_s,
    "today": byday.get(today_s, {}).get("daily", 0),
    "daily": daily,
    "hourly_by_day": hourly_by_day,
    "events_daily": events_daily,
    "labels": LABELS,
    "app": app_block,
    "presets": presets,
}
json.dump(data, open("data.json", "w"), ensure_ascii=False, indent=1)

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

def sheet(wb, name, rows, header, total=None):
    ws = wb.create_sheet(name); ws.sheet_view.rightToLeft = True
    ws.append(header)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="C8102E"); c.alignment = Alignment(horizontal="center")
    s = sum(r[1] for r in rows) or 1
    for r in rows:
        ws.append([r[0], r[1], r[1] / (total or s)])
    for row in ws.iter_rows(min_row=2):
        row[2].number_format = "0.0%"
    ws.column_dimensions["A"].width = 30; ws.column_dimensions["B"].width = 14; ws.column_dimensions["C"].width = 12

def build_xlsx(key, fname):
    p = presets[key]
    st = PRESETS[key]
    pdays = preset_days(st)
    wb = Workbook(); wb.remove(wb.active)
    ws = wb.create_sheet("ملخص"); ws.sheet_view.rightToLeft = True
    ws.append(["المؤشر", "القيمة"])
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="C8102E")
    for r in [("الفترة", f"{pdays[0] if pdays else st} إلى {today_s}"), ("آخر تحديث", data["generated_at"]), ("إجمالي الزيارات", p["visits"]), ("زيارات اليوم", data["today"]), ("إجمالي ضغطات الأزرار", p["clicks"]), ("الأوردرات", p["orders"]), ("عمليات البحث", p["searches"]), ("نسبة الموبايل %", p["phone_pct"])]:
        ws.append(list(r))
    ws.column_dimensions["A"].width = 28; ws.column_dimensions["B"].width = 26
    sheet(wb, "الزيارات اليومية", [(d, byday[d]["daily"]) for d in pdays], ["اليوم", "الزيارات", "النسبة"], p["visits"])
    H = ["البند", "العدد", "النسبة"]
    sheet(wb, "الأزرار", [(e["label"], e["count"]) for e in p["events"]], H)
    sheet(wb, "المصادر", [(e["label"], e["count"]) for e in p["refs"]], H, p["visits"])
    sheet(wb, "الدول", [(e["label"], e["count"]) for e in p["countries"]], H, p["visits"])
    sheet(wb, "الأجهزة", [(e["label"], e["count"]) for e in p["systems"]], H, p["visits"])
    sheet(wb, "المتصفحات", [(e["label"], e["count"]) for e in p["browsers"]], H, p["visits"])
    wb.save(fname)

build_xlsx("all", "menu-stats-report.xlsx")
build_xlsx("today", "menu-stats-report-today.xlsx")
build_xlsx("7d", "menu-stats-report-7d.xlsx")
build_xlsx("30d", "menu-stats-report-30d.xlsx")
print("ok", presets["all"]["visits"], data["generated_at"])
