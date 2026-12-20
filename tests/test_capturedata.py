#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_capturedata.py
# Data for Capture (New Window menu, on a capture): the time frame and
# hours a capture shows, read from what the OCR read in it (TradingView's
# header and time axis), and a new window with the data of its day in
# that time frame and those hours, with what was drawn on the capture
# put on its chart by the labels of its axes.
#
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
from datetime import date

import numpy as np

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

import capture

TFS = [1, 2, 3, 5, 15, 30, 60, 240]
# as the OCR reads a capture of TradingView, 1000 by 600: its header (the
# time frame, joined to the title or alone), the spread between the buy
# and sell buttons, labels in the chart, the price axis on the right (one
# misread) and the time axis under it
raw = [["Micro E-mini Nasdaq-100 Index Futures (Dec 2026) . 30 . CME", 0.9], ["0,00", 0.9], ["4h", 0.9], ["62", 0.9],
	["1.050,00", 0.9], ["1.000,00", 0.9], ["950,00", 0.9], ["1.010,00", 0.4], ["0.705", 0.9],
	["01:00", 0.9], ["03:00", 0.9], ["05:00", 0.9], ["04:00", 0.3], ["02:00", 0.9]]
boxes = [[10, 20, 400, 35], [150, 30, 170, 40], [500, 200, 520, 210], [600, 300, 620, 310],
	[930, 95, 990, 105], [930, 295, 990, 305], [930, 495, 990, 505], [930, 30, 990, 40], [940, 200, 960, 210],
	[80, 575, 120, 585], [480, 575, 520, 585], [880, 575, 920, 585], [100, 575, 140, 585], [300, 100, 340, 110]]
hours, price = capture.axesof(raw, boxes, 1000, 600)
check(abs(price(100) - 1050) < 1e-6 and abs(price(400) - 975) < 1e-6, "prices fitted to the labels of the price axis, a misread one left out")
check(abs(hours(100) - 1) < 1e-6 and abs(hours(700) - 4) < 1e-6, "times to those of the time axis (not a label up in the chart)")
check(capture.axesof(raw[4:6], boxes[4:6], 1000, 600)[0] is None, "no times without their labels")
check(capture.pricein("27.560,00") == capture.pricein("27,560.00") == 27560 and capture.pricein("27560,5") == 27560.5
	and capture.pricein("28.UoUUO") is None, "prices as TradingView writes them")
tf, (h0, h1) = capture.dataspan(raw, boxes, 1000, 600, TFS)
check(tf == 30 and abs(h0 - 0.5) < 1e-9 and abs(h1 - 5.15) < 1e-9,
	"m30, from the left edge to the price axis: not the spread (0,00) nor a 4h in the chart")
check(capture.tfof([["Futures", 0.9], ["2", 1.0], ["CME", 1.0]], [[0, 20, 90, 30], [95, 20, 99, 30], [100, 20, 130, 30]], 600, TFS) == 2,
	"the time frame alone in the header")
check(capture.dataspan(raw[2:4], boxes[2:4], 1000, 600, TFS) == (None, None), "neither when not there")
check(capture.dataspan([], [], 1000, 600, TFS) == (None, None), "nor when nothing was read")

# the window: m15 of Wed 9 Dec 2026, and its capture
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import m15
import mainwin
import sandbox
from util import ocrworker
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

j = tempfile.mkdtemp()
src = tempfile.mkdtemp()
rng = np.random.default_rng(3)
p = 1000.0
with open(os.path.join(src, "MNQ.m15.csv"), "w") as f:
	f.write("time,open,high,low,close\n")
	for day in (date(2026, 12, 8), date(2026, 12, 9)):
		for k in range(92):
			t = int(m15.daystart([m15.Data.dayn(day)])[0]) + k * 900
			o = p
			p = round(p + rng.normal(0, 2), 2)
			f.write("%d,%g,%g,%g,%g\n" % (t, o, max(o, p) + 1, min(o, p) - 1, p))
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))
os.makedirs(os.path.join(j, "2612"))
img = QImage(1000, 600, QImage.Format.Format_RGB32)
img.fill(0xffffff)
img.save(os.path.join(j, "2612", "day261209.png"))

import json
import time
def fakeocr(raw, boxes):
	"""the OCR process answering raw and boxes for any image"""
	reply = json.dumps({"raw": raw, "boxes": boxes})
	ocrworker.ocrcommand = lambda: (sys.executable, ["-c",
		"import json, sys\nfor l in sys.stdin:\n\tr = json.loads(%r)\n\tr['path'] = l.rstrip()\n\tprint(json.dumps(r), flush=True)" % reply])

def opened(w):
	"""the window Data for Capture opens from w, once the OCR is done"""
	before = set(mainwin.windows)
	w.capturedata()
	end = time.time() + 30
	while set(mainwin.windows) == before and time.time() < end:
		app.processEvents()
		time.sleep(0.01)
	app.processEvents()
	new = set(mainwin.windows) - before
	return new.pop() if new else None

w = mainwin.MainWindow(j)
w.resize(1400, 800)
w.show()
e = w.journal.find("day261209.png")
w.show_(e, force=True)
w.filltfwindows()
a = next(a for a in w.newwinmenu.actions() if a.text() == "Data for Capture")
check(a.isEnabled(), "Data for Capture in the New Window menu, on a capture")
check([a.text() for a in w.newwinmenu.actions()] == ["Data for Capture"], "the only item there on a capture")
fakeocr(raw, boxes)
key = ("d", date(2026, 12, 9))
n = opened(w)
check(n is not None and n.datamode and n.datakey == key and n.datatf == 30,
	"a new window on the data of its day, in its time frame")
g = n.datageom
check(g is not None and abs(g.t0 - 0.5) < 1e-6 and abs(g.vt1 - 5.15) < 1e-6, "showing the hours it shows")
check(not w.datamode and w.current is e, "the capture stays in its window")
fakeocr([], [])
m = opened(w)
check(m.datakey == key and m.datatf == w.datatf, "nothing read: all its day in this window's time frame")

# with a drawing on the capture: it goes on the chart
line = {"kind": "line", "p1": [300.0, 300.0], "p2": [700.0, 100.0], "color": "#e53935", "width": 2.0}
w.journal.savedrawing(e, {"version": 1, "shapes": [line]})
w.show_(e, force=True)
fakeocr(raw, boxes)
n = opened(w)
name = n.drawkey(key, 30)
g = mainwin.dataview.Geom(n.data, *key, 30)
got = n.pending.get(name, {}).get("shapes", [])
want = [round(g.X(2 + g.cw / 2), 1), round(g.Y(1000), 1)], [round(g.X(4 + g.cw / 2), 1), round(g.Y(1050), 1)]
check(len(got) == 1 and (got[0]["p1"], got[0]["p2"]) == want and got[0]["color"] == "#e53935",
	"its line on the chart, at the same times and prices, not saved yet")
check(len((n.view.drawingdata() or {}).get("shapes", [])) == 1, "and shown")
check(n.data.readdrawing(*key, 30) is None and "put on the chart" in n.statusBar().currentMessage(), "and says so")
check(w.journal.readdrawing(e)["shapes"] == [line], "the capture's own drawing as it was")
fakeocr(raw[9:], boxes[9:])
n = opened(w)
check(not n.pending.get(n.drawkey(key, w.datatf)) and "not on the chart" in n.statusBar().currentMessage(),
	"without a price axis, the drawings stay on the capture, as it says")
print("ALL OK")
os._exit(0)
