"""Builds dashboard.html (includes daily report) from paper.db."""
import datetime, html
from paper_engine import db, report, START
c = db(); r = report(c); now = datetime.datetime.now(datetime.timezone.utc)
day = int(now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp() * 1000)
n, p = c.execute("SELECT COUNT(*),COALESCE(SUM(pnl),0) FROM trades WHERE closed>=?", (day,)).fetchone()
def table(where):
    rows = c.execute(f"SELECT symbol,side,entry,exit,pnl,reason FROM trades WHERE closed IS {where} ORDER BY id DESC LIMIT 50").fetchall()
    if not rows: return "<p>لا توجد صفقات</p>"
    return "<div style='overflow-x:auto'><table><tr><th>العملة<th>النوع<th>دخول<th>خروج<th>الربح<th>السبب</tr>" + "".join(
        "<tr>" + "".join(f"<td>{html.escape(str('—' if v is None else round(v,4) if isinstance(v,float) else v))}" for v in x) for x in rows) + "</table></div>"
cards = [("الرصيد المحقق", f"${r['balance']}"), ("الربح/الخسارة", f"${r['balance']-START:.4f}"),
         ("نسبة النجاح", "—" if r["win_rate"] is None else f"{r['win_rate']}%"), ("العمولات", f"${r['fees']}"),
         ("مفتوحة", r["open"]), ("مغلقة", r["closed"])]
agents = ["market-monitor","technical-analyst","news-sentiment","risk-specialist","portfolio-manager","learning-agent","system-builder"]
page = f"""<!doctype html><html lang=ar dir=rtl><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>لوحة التداول الورقي</title>
<meta name="claude:search" content="لوحة تداول ورقي تعرض الرصيد والأرباح والصفقات وتقرير اليوم.">
<style>:root{{color-scheme:light dark}}body{{font:16px system-ui;margin:16px;background:Canvas;color:CanvasText}}.g{{display:grid;grid-template-columns:1fr 1fr;gap:8px}}.g div{{border:1px solid #8885;border-radius:12px;padding:12px}}b{{display:block;font-size:22px}}td,th{{padding:4px 8px}}</style>
<h1>التداول الورقي</h1><p>أموال افتراضية — لقطة {now:%Y-%m-%d %H:%M} UTC</p>
<div class=g>{"".join(f"<div>{k}<b>{v}</b></div>" for k,v in cards)}</div>
<h2>تقرير اليوم</h2><p>صفقات مغلقة: {n} — صافي: ${p:.4f}</p>
<h2>المفتوحة</h2>{table("NULL")}<h2>المغلقة</h2>{table("NOT NULL")}
<h2>الوكلاء</h2>{"".join(f"<p>{a}: لم يُختبر</p>" for a in agents)}</html>"""
open("dashboard.html","w",encoding="utf-8").write(page); print(r)
