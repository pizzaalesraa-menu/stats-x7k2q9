import json, os, urllib.request, datetime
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

LABELS = {"click-whatsapp":"واتساب","click-hotline":"الخط الساخن","click-location":"لوكيشن الفرع","click-website":"الموقع","click-branch-map":"خريطة الفروع","click-credit-call":"اتصال (كارت المنيو)","search-used":"البحث في المنيو","click-hours":"مواعيد العمل","click-reviews":"التقييمات","click-facebook":"فيسبوك","click-instagram":"انستجرام","click-tiktok":"تيك توك"}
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
events_daily = {}
for h in hits["hits"]:
    if h["event"]:
        events_daily[h["path"]] = {s["day"]: s["daily"] for s in (h.get("stats") or []) if s["day"] <= today_s}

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
        "searches": sum(e["count"] for e in events if e["id"].startswith("search-")),
        "phone_pct": round(100 * phone / total) if total else 0,
        "events": events,
        "refs": [{"label": RN.get(r["name"], r["name"] or "مباشر / غير معروف"), "count": r["count"]} for r in refs],
        "countries": [{"label": CN.get(c["name"], c["name"]), "count": c["count"]} for c in countries],
        "systems": [{"label": s["name"], "count": s["count"]} for s in systems],
        "browsers": [{"label": s["name"], "count": s["count"]} for s in browsers],
        "sizes": [{"label": SZ.get(s["id"], s["id"]), "count": s["count"]} for s in sizes if s["count"]],
    }

data = {
    "generated_at": now.strftime("%Y-%m-%d %H:%M"),
    "start": START, "end": today_s,
    "today": byday.get(today_s, {}).get("daily", 0),
    "daily": daily,
    "hourly_by_day": hourly_by_day,
    "events_daily": events_daily,
    "labels": LABELS,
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
    for r in [("الفترة", f"{pdays[0] if pdays else st} إلى {today_s}"), ("آخر تحديث", data["generated_at"]), ("إجمالي الزيارات", p["visits"]), ("زيارات اليوم", data["today"]), ("إجمالي ضغطات الأزرار", p["clicks"]), ("عمليات البحث", p["searches"]), ("نسبة الموبايل %", p["phone_pct"])]:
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
