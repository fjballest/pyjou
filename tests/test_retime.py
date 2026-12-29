#
# python3 tests/test_retime.py
# retime.py (Francisco, Dec 29): drawings still kept in pixels kept in
# times and prices, showing where they did, the old files kept aside.
#
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from datetime import date

import numpy as np

import dataview
import m15
import retime

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

j = tempfile.mkdtemp()
src = tempfile.mkdtemp()
rng = np.random.default_rng(7)
rows = []
p = 1000.0
mon = date(2026, 11, 30)
for day in range(5):
	for k in range(92):
		t = int(m15.daystart([m15.Data.dayn(mon) + day])[0]) + k * 900
		o = p
		p = round(p + rng.normal(0, 2), 2)
		rows.append((t, o, max(o, p) + 1, min(o, p) - 1, p))
with open(os.path.join(src, "MNQ.m15.csv"), "w", encoding="utf-8") as fd:
	fd.write("time,open,high,low,close\n")
	for row in rows:
		fd.write("%d,%g,%g,%g,%g\n" % row)
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))
data = m15.Data(j)

def fib(x0, y0, x1, y1):
	return {"kind": "fib", "p1": [x0, y0], "p2": [x1, y1], "levels": [0, 0.5, 1], "color": "#2962ff", "width": 1}

def shown(kind, d, tf):
	"""the points of the drawing of kind d in tf as its chart shows it"""
	g = dataview.Geom(data, kind, d, tf).unzoomed()
	return retime.points(dataview.onchart(dataview.fitted(data.readdrawing(kind, d, tf), g, tf), g))

wed = date(2026, 12, 2)
olds = {	# kept in pixels: without its width, and with its width and frame
	("d", wed, 15): {"version": 1, "shapes": [fib(300, 400, 700, 600), {"kind": "rect", "rect": [500, 300, 200, 100],
		"color": "#000000", "width": 1}]},
	("d", wed, 30): {"version": 1, "width": 1800, "frame": [1060, 990, 4, 14], "shapes": [fib(400, 200, 900, 700)]},
	("w", mon, 15): {"version": 1, "shapes": [{"kind": "line", "p1": [200, 300], "p2": [1500, 500], "color": "#ff0000",
		"width": 2, "extend": "after"}]},
	("d", date(2026, 12, 9), 15): {"version": 1, "shapes": [fib(300, 400, 700, 600)]},	# a day with no candles
}
for (k, d, tf), dr in olds.items():
	data.savedrawing(k, d, dr, tf)
tpkey = ("d", date(2026, 12, 3), 15)
tp = {"version": 1, "space": dataview.TIMEPRICE, "shapes": [fib(1764770000, 1000, 1764780000, 1010)]}
data.savedrawing(*tpkey[:2], tp, tpkey[2])
before = {k: shown(*k) for k in olds if k[1] != date(2026, 12, 9)}

got = dict(retime.retime(j, dry=True))
check(len(got) == 4 and sum(1 for w in got.values() if w) == 1, "-n: three to keep in times, one left " + str(got))
check(not dataview.istimeprice(data.readdrawing("d", wed, 15)), "-n changes nothing")

got = dict(retime.retime(j))
for k, pts in before.items():
	dr = data.readdrawing(*k)
	check(dataview.istimeprice(dr), f"{k} kept in times and prices")
	check(retime.same(shown(*k), pts, 1e-6, 1e-6), f"{k} shown where it was")
	check(os.path.exists(os.path.join(j, retime.BACKDIR, os.path.basename(data.drawpath(*k)))), f"{k} kept aside as it was")
check(got["d261209.drw"] == "no candles for it", "a day with no candles left in pixels: " + str(got))
check(not dataview.istimeprice(data.readdrawing("d", date(2026, 12, 9), 15)), "left as it was")
check(data.readdrawing(*tpkey) == json.loads(json.dumps(tp)), "one in times already untouched")
d30 = data.readdrawing("d", wed, 30)
check("width" not in d30 and "frame" not in d30, "no pixel width or frame kept")
check(dict(retime.retime(j)) == {"d261209.drw": "no candles for it"}, "a second run: nothing more to do")
print("ALL OK")
