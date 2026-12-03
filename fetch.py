import json, os, urllib.request, datetime
from zoneinfo import ZoneInfo
B = "https://pizzaalesraa-menu.goatcounter.com/api/v0"
T = os.environ["GC_TOKEN"]
START = "2026-11-26"
cairo = ZoneInfo("Africa/Cairo")
now = datetime.datetime.now(cairo)
end = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=1)).strftime("%Y-%m-%dT00:00:00Z")
q = f"start={START}T00:00:00Z&end={end}"
def get(p, extra=""):
    r = urllib.request.Request(f"{B}/{p}?{q}{extra}", headers={"Authorization": "Bearer " + T, "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=30))
hits = get("stats/hits", "&daily=true")
refs = get("stats/toprefs")["stats"]
countries = get("stats/locations")["stats"]
systems = get("stats/systems")["stats"]
browsers = get("stats/browsers")["stats"]
sizes = get("stats/sizes")["stats"]
LABELS = {"click-whatsapp":"واتساب","click-hotline":"الخط الساخن","click-location":"لوكيشن الفرع","click-website":"الموقع","click-branch-map":"خريطة الفروع","click-credit-call":"اتصال (كارت المنيو)","search-used":"البحث في المنيو","click-hours":"مواعيد العمل","click-reviews":"التقييمات","click-facebook":"فيسبوك","click-instagram":"انستجرام","click-tiktok":"تيك توك"}
events = [{"id":h["path"],"label":LABELS.get(h["path"],h["path"]),"count":h["count"]} for h in hits["hits"] if h["event"]]
events.sort(key=lambda e:-e["count"])
page = next((h for h in hits["hits"] if not h["event"]), None)
daily = [{"day":s["day"],"count":s["daily"]} for s in page["stats"]] if page else []
daily = [d for d in daily if d["day"] <= now.strftime("%Y-%m-%d")]
today = next((s for s in (page["stats"] if page else []) if s["day"] == now.strftime("%Y-%m-%d")), None)
RN = {"":"مباشر / غير معروف","Google":"جوجل","www.bing.com":"Bing","search-dra.dt.dbankcloud.com":"بحث هواوي","www.facebook.com":"فيسبوك","www.petalsearch.com":"Petal"}
refs2 = [{"label":RN.get(r["name"], r["name"] or "مباشر / غير معروف"),"count":r["count"]} for r in refs]
CN = {"Egypt":"مصر","United States":"أمريكا","Italy":"إيطاليا"}
total = hits["total"]
phone = next((s["count"] for s in sizes if s["id"]=="phone"), 0)
data = {
 "generated_at": now.strftime("%Y-%m-%d %H:%M"),
 "start": START, "end": now.strftime("%Y-%m-%d"),
 "visits": total,
 "clicks": sum(e["count"] for e in events if e["id"].startswith("click-")),
 "searches": sum(e["count"] for e in events if e["id"].startswith("search-")),
 "phone_pct": round(100*phone/total) if total else 0,
 "today": today["daily"] if today else 0,
 "hourly_today": today["hourly"] if today else [],
 "daily": daily, "events": events, "refs": refs2,
 "countries": [{"label":CN.get(c["name"],c["name"]),"count":c["count"]} for c in countries],
 "systems": [{"label":s["name"],"count":s["count"]} for s in systems],
 "browsers": [{"label":s["name"],"count":s["count"]} for s in browsers],
 "sizes": [{"label":{"phone":"موبايل","tablet":"تابلت","desktop":"كمبيوتر","desktophd":"كمبيوتر HD","unknown":"غير معروف"}.get(s["id"],s["id"]),"count":s["count"]} for s in sizes if s["count"]],
}
json.dump(data, open("data.json","w"), ensure_ascii=False, indent=1)

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
wb = Workbook(); wb.remove(wb.active)
def sheet(name, rows, header, total=None):
    ws = wb.create_sheet(name); ws.sheet_view.rightToLeft = True
    ws.append(header)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="C8102E"); c.alignment = Alignment(horizontal="center")
    s = sum(r[1] for r in rows) or 1
    for r in rows:
        ws.append([r[0], r[1], r[1]/(total or s)])
    for row in ws.iter_rows(min_row=2):
        row[2].number_format = "0.0%"
    ws.column_dimensions["A"].width = 30; ws.column_dimensions["B"].width = 14; ws.column_dimensions["C"].width = 12
ws = wb.create_sheet("ملخص"); ws.sheet_view.rightToLeft = True
ws.append(["المؤشر","القيمة"])
for c in ws[1]:
    c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="C8102E")
for r in [("الفترة", f'{START} إلى {data["end"]}'),("آخر تحديث", data["generated_at"]),("إجمالي الزيارات", total),("زيارات اليوم", data["today"]),("إجمالي ضغطات الأزرار", data["clicks"]),("نسبة الموبايل %", data["phone_pct"])]:
    ws.append(list(r))
ws.column_dimensions["A"].width = 28; ws.column_dimensions["B"].width = 26
sheet("الزيارات اليومية", [(d["day"], d["count"]) for d in daily], ["اليوم","الزيارات","النسبة"], total)
H = ["البند","العدد","النسبة"]
sheet("الأزرار", [(e["label"], e["count"]) for e in events], H)
sheet("المصادر", [(e["label"], e["count"]) for e in refs2], H, total)
sheet("الدول", [(e["label"], e["count"]) for e in data["countries"]], H, total)
sheet("الأجهزة", [(e["label"], e["count"]) for e in data["systems"]], H, total)
sheet("المتصفحات", [(e["label"], e["count"]) for e in data["browsers"]], H, total)
wb.save("menu-stats-report.xlsx")
print("ok", total, data["generated_at"])
