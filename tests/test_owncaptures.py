#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_owncaptures.py [-w | -f]
# DayJournal reads its own charts back (Francisco, Dec 29: changes must
# not break digesting our own captures): charts of a day in m1, m2 and h1
# drawn as DayJournal draws them, read by the OCR the apps use, give their
# day, time frame and axes. What the OCR read is kept in
# tests/data/owncaptures (-w writes it again), which RoadBook's
# tests/test_djcaptures.py reads too; without the OCR (or with -f, fast),
# those are checked.
#
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from datetime import date, datetime, timezone

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtGui import QGuiApplication
app = QGuiApplication([])
import capture
import dataview
import m15

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "owncaptures")
DAY = date(2026, 12, 14)	# a Monday
TFS = [1, 2, 3, 5, 15, 30, 60, 240]

# m1 of the day, from Sunday 18:00 NY, a slow wave
j, src = tempfile.mkdtemp(), tempfile.mkdtemp()
start = int(datetime(2026, 12, 13, 23, 0, tzinfo=timezone.utc).timestamp())
def px(t):
	k = (t - start) // 60
	return 25000 + 40 * ((k // 90) % 2) + (k % 90) * (1 if (k // 90) % 2 == 0 else -1) * 0.5
with open(os.path.join(src, "MNQ.m1.csv"), "w") as f:
	f.write("time,open,high,low,close\n")
	for k in range(60 * 23):
		t = start + 60 * k
		f.write(f"{t},{px(t)},{px(t) + 1.5},{px(t) - 1.5},{px(t + 60)}\n")
m15.importfile(j, os.path.join(src, "MNQ.m1.csv"))
m15d, m1d = m15.Data(j), m15.Data(j, 1)

try:
	from util import ocr
	import easyocr  # noqa: F401
except ImportError:
	ocr = None
write = "-w" in sys.argv
if "-f" in sys.argv:	# fast: only what the OCR read before
	ocr = None

for tf in (1, 2, 60):
	name = f"day{DAY:%y%m%d}-{m15.tfname(tf)}"
	path = os.path.join(src, name + ".png")
	low = m1d if m15.needslow(tf) else None
	img = dataview.render(m15d, "d", DAY, path, tf, low)
	check(img is not None, f"{name}: drawn as DayJournal draws it")
	fixture = os.path.join(FIXTURES, name + ".json")
	w, h = img.width(), img.height()
	if ocr is not None:
		got = ocr.readboxes(path)
		raw = [[t, c] for _, t, c in got]
		boxes = [list(b) for b, _, _ in got]
		sraw = []
		if capture.tfof(raw, boxes, h, TFS) is None:	# read again larger, as the window does (MainWindow.captureheader)
			x0, y0, x1, y1 = (round(v) for v in capture.tfstrip(raw, boxes, h))
			strip = img.copy(x0, y0, x1 - x0, y1 - y0)
			strip = strip.scaled(strip.width() * capture.STRIPZOOM, strip.height() * capture.STRIPZOOM)
			sp = os.path.join(src, name + "-strip.png")
			strip.save(sp)
			sraw = [[t, c] for _, t, c in ocr.readboxes(sp)]
		if write or not os.path.exists(fixture):
			with open(fixture, "w", encoding="utf-8") as f:
				json.dump({"w": w, "h": h, "raw": raw, "boxes": boxes, "strip": sraw}, f, ensure_ascii=False, indent=0)
	else:
		print("no OCR here: what it read before is checked")
		with open(fixture, encoding="utf-8") as f:
			kept = json.load(f)
		raw, boxes, sraw = kept["raw"], kept["boxes"], kept["strip"]
	day, week, _ = capture.guess(path, raw)
	check(day == DAY and not week, f"{name}: its day, {day}")
	got = capture.tfof(raw, boxes, h, TFS)
	if got is None:
		got = capture.tfin(sraw, TFS)
	check(got == tf, f"{name}: its time frame, not a price's decimals: {got}")
	hours, price, _ = capture.axesof(raw, boxes, w, h)
	check(hours is not None and price is not None, f"{name}: both axes read")
	g = dataview.Geom(m15d, "d", DAY, tf, low)
	y = g.Y(25010)
	check(abs(price(y) - 25010) < 2, f"{name}: a price where it is drawn: {price(y):.2f}")
	at = g.tx(int(datetime(2026, 12, 14, 15, 0, tzinfo=timezone.utc).timestamp()))	# 10:00 NY
	check(abs(hours(g.X(at)) - 10) < 0.5, f"{name}: a time where it is drawn: {hours(g.X(at)):.2f}")
print("ALL OK")
