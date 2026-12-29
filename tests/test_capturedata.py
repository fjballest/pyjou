#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_capturedata.py
# Data for Capture (New Window menu, on a capture): the time frame and
# hours a capture shows, read from what the OCR read in it (TradingView's
# header and time axis), and a new window with the data of its day in
# that time frame and those hours; with Drawings, what was drawn on the
# capture put on its chart by the labels of its axes; Drawings to Data
# (in place of Capture) does that in the same window.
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
# title, the time frame, the exchange; the quantity to buy, 2, under them),
# the spread between the buy and sell buttons, labels in the chart, the
# price axis on the right (one misread) and the time axis under it
raw = [["Micro E-mini Nasdaq-100 Index Futures (Dec 2026)", 0.9], ["30", 0.9], ["CME", 0.9], ["2", 1.0], ["0,00", 0.9],
	["026.434,00 H26.442,00 L26.424,50 C26.436,25 +3,00 (+0,01%)", 0.9],
	["4h", 0.9], ["62", 0.9], ["0.705", 0.9],
	["1.050,00", 0.9], ["1.000,00", 0.9], ["950,00", 0.9], ["1.010,00", 0.4], ["04:30", 0.9],
	["01:00", 0.9], ["03:00", 0.9], ["05:00", 0.9], ["04:00", 0.3], ["02:00", 0.9]]
boxes = [[10, 20, 300, 32], [310, 20, 330, 32], [340, 20, 370, 32], [60, 36, 70, 46], [150, 30, 170, 40],
	[380, 20, 750, 32],
	[500, 200, 520, 210], [600, 300, 620, 310], [820, 200, 850, 210],
	[930, 95, 990, 105], [930, 295, 990, 305], [930, 495, 990, 505], [930, 30, 990, 40], [890, 575, 925, 585],
	[80, 575, 120, 585], [480, 575, 520, 585], [880, 575, 920, 585], [100, 575, 140, 585], [300, 100, 340, 110]]
hours, price, edge = capture.axesof(raw, boxes, 1000, 600)
check(abs(price(100) - 1050) < 1e-6 and abs(price(400) - 975) < 1e-6, "prices fitted to the labels of the price axis, a misread one left out")
check(abs(hours(100) - 1) < 1e-6 and abs(hours(700) - 4) < 1e-6, "times to those of the time axis (not a label up in the chart)")
check(edge == 930, "the price axis where its labels start, not a time or a fib level near it")
check(capture.axesof(raw[9:11], boxes[9:11], 1000, 600)[0] is None, "no times without their labels")
check(capture.axesof(raw[14:], boxes[14:], 1000, 600)[1:] == (None, 1000), "no prices without theirs, the axis at the edge")
check(capture.pricein("27.560,00") == capture.pricein("27,560.00") == 27560 and capture.pricein("27560,5") == 27560.5
	and capture.pricein("28.UoUUO") is None, "prices as TradingView writes them")
check(capture.tfof(raw, boxes, 600, TFS) == 30,
	"the time frame on the title line (not the longer prices after it), not the quantity under it nor a 4h in the chart")
check(capture.tfof([["Micro E-mini Nasdaq-100 Index Futures (Dec 2026) . 1 . CME", 0.9]], [[10, 20, 400, 32]], 600, TFS) == 1,
	"or joined to the title")
noTF = raw[:1] + raw[2:]
noTFboxes = boxes[:1] + boxes[2:]
check(capture.tfof(noTF, noTFboxes, 600, TFS) is None, "none when the OCR missed it")
x0, y0, x1, y1 = capture.tfstrip(noTF, noTFboxes, 600)
check(x0 < 300 and 370 < x1 < 380 and y0 < 20 and y1 > 32, "the strip from the title's end through the exchange, read again then")
check(capture.tfin([["1", 0.8]], TFS) == 1 and capture.tfin([["7", 0.8]], TFS) is None, "what it reads there")
# DayJournal's own title (Dec 29): the time frame is a key after it, the prices beside it
dj = [["MNQ · Mon 26-12-14   EST", 0.9], ["m2", 0.8], ["O 26360.25 H 26370 L 26350 C 26367.5", 0.9]]
djboxes = [[10, 2, 300, 24], [310, 4, 340, 22], [360, 4, 700, 22]]
check(capture.tfof(dj, djboxes, 600, TFS) == 2, "DayJournal's key read: m2, not the .5 of the close")
check(capture.tfin([["C 26367.5", 0.9]], TFS) is None, "a price's decimals are no time frame")
check(capture.tfof([], [], 600, TFS) is None and capture.tfstrip([], [], 600) is None, "nothing when nothing was read")

# the window: m15 of Wed 9 Dec 2026, and its capture
from PySide6.QtCore import Qt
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
def fakeocr(raw, boxes, strip=None):
	"""the OCR process answering raw and boxes for the capture, and strip
	(the texts read in its header's strip) for any other image"""
	reply = json.dumps({"raw": raw, "boxes": boxes})
	other = json.dumps({"raw": strip or [], "boxes": [[0, 0, 10, 10]] * len(strip or [])})
	ocrworker.ocrcommand = lambda: (sys.executable, ["-c",
		"import json, sys\nfor l in sys.stdin:\n\tr = json.loads(%r if 'day261209' in l else %r)\n"
		"\tr['path'] = l.rstrip()\n\tprint(json.dumps(r), flush=True)" % (reply, other)])

def opened(w, drawings=False):
	"""the window Data for Capture opens from w, once the OCR is done;
	what the windows opened before did not save is dropped (the windows
	on a journal share it, see mainwin.journalpending)"""
	w.pending.clear()
	before = set(mainwin.windows)
	w.capturedata(drawings)
	c = QApplication.overrideCursor()
	cursors.append(c is not None and c.shape() == Qt.CursorShape.BusyCursor)
	end = time.time() + 30
	while set(mainwin.windows) == before and time.time() < end:
		app.processEvents()
		time.sleep(0.01)
	app.processEvents()
	cursors.append(QApplication.overrideCursor() is None)
	new = set(mainwin.windows) - before
	return new.pop() if new else None
cursors = []	# opened: busy while it is read, not after
mainwin.MainWindow.asklabel = lambda self, *a, **k: ""	# the study of the drawings brought: none

w = mainwin.MainWindow(j)
w.resize(1400, 800)
w.show()
e = w.journal.find("day261209.png")
w.show_(e, force=True)
w.filltfwindows()
a = next(a for a in w.newwinmenu.actions() if a.text() == "Data for Capture")
check(a.isEnabled(), "Data for Capture in the New Window menu, on a capture")
check([a.text() for a in w.newwinmenu.actions()] == ["Data for Capture", "Data for Capture with Drawings"],
	"with drawings or not, the only items there on a capture")
fakeocr(raw, boxes)
key = ("d", date(2026, 12, 9))
n = opened(w)
check(n is not None and n.datamode and n.datakey == key and n.datatf == 30,
	"a new window on the data of its day, in its time frame")
g = n.datageom
check(g is not None and abs(g.t0 - 0.5) < 1e-6 and abs(g.vt1 - 5.15) < 1e-6, "showing the hours it shows, up to its price axis")
fakeocr(noTF, noTFboxes, [["1", 0.7]])
n = opened(w)
check(n.datatf == 1 or (not n.hasdatatf(1) and n.datatf == w.datatf), "a time frame missed read again in the strip")
fakeocr(noTF, noTFboxes, [["15", 0.7]])
check(opened(w).datatf == 15, "m15 there")
check(not w.datamode and w.current is not None and w.current.name == e.name, "the capture stays in its window")
fakeocr([], [])
m = opened(w)
check(m.datakey == key and m.datatf == w.datatf, "nothing read: all its day in this window's time frame")
check(cursors and all(cursors), "the busy cursor while the capture is read, read again or not read at all, and none after")

# with a drawing on the capture: it goes on the chart
line = {"kind": "line", "p1": [300.0, 300.0], "p2": [700.0, 100.0], "color": "#e53935", "width": 2.0}
w.journal.savedrawing(e, {"version": 1, "shapes": [line]})
w.show_(e, force=True)
fakeocr(raw, boxes)
n = opened(w)
check(not n.pending.get(n.drawkey(key, 30)), "without drawings, none on the chart")
n = opened(w, True)
name = n.drawkey(key, 30)
g = mainwin.dataview.Geom(n.data, *key, 30)
kept = n.pending.get(name, {})
got = mainwin.dataview.onchart(kept, g)["shapes"] if kept else []
want = [g.X(2 + g.cw / 2), g.Y(1000)], [g.X(4 + g.cw / 2), g.Y(1050)]
near = lambda a, b: all(abs(x - y) <= 0.11 for x, y in zip(a, b))
check(kept.get("space") == mainwin.dataview.TIMEPRICE and len(got) == 1
	and near(got[0]["p1"], want[0]) and near(got[0]["p2"], want[1]) and got[0]["color"] == "#e53935",
	"its line on the chart, at the same times and prices, not saved yet")
check(len((n.view.drawingdata() or {}).get("shapes", [])) == 1, "and shown")
check(n.data.readdrawing(*key, 30) is None and "put on the chart" in n.statusBar().currentMessage(), "and says so")
check(w.journal.readdrawing(e)["shapes"] == [line], "the capture's own drawing as it was")
fakeocr(raw[:9] + raw[13:], boxes[:9] + boxes[13:])
n = opened(w, True)
check(not n.pending.get(n.drawkey(key, w.datatf)) and "not on the chart" in n.statusBar().currentMessage(),
	"without a price axis, the drawings stay on the capture, as it says")

# no price axis, but its candles drawn: the prices are theirs, matched to the data's
from PySide6.QtGui import QColor, QPainter
g = mainwin.dataview.Geom(w.data, *key, 30)
wall, o, hi, lo, c, zero = g.bars
Y = lambda p: 300 - 4 * (p - 1000)	# the capture's scale, unknown to it
img = QImage(1000, 600, QImage.Format.Format_RGB32)
img.fill(0xffffff)
pt = QPainter(img)
for t, oo, h, l, cc in zip((wall - zero) / 3600, o, hi, lo, c):
	x = round(100 + (t - 1) * 200)	# where hours puts it
	if 0 < x < 930:
		col = QColor("#089981" if cc >= oo else "#f23645")
		pt.fillRect(x, round(Y(h)), 1, round(Y(l) - Y(h)) + 1, col)
		pt.fillRect(x - 5, round(Y(max(oo, cc))), 11, round(abs(Y(oo) - Y(cc))) + 1, col)
pt.fillRect(0, 250, 1000, 2, QColor("#2962ff"))	# a line across, as an indicator's
pt.end()
img.save(os.path.join(j, "2612", "day261209.png"))
fakeocr(raw[:9] + raw[13:], boxes[:9] + boxes[13:])
n = opened(w, True)
got = n.pending.get(n.drawkey(key, 30), {}).get("shapes", [])
g = mainwin.dataview.Geom(n.data, *key, 30)
ys = [q[1] for q in (got[0]["p1"], got[0]["p2"])] if got else []	# kept in times and prices
check(len(got) == 1 and abs(ys[0] - (1000 - 0 / 4)) < 0.5 and abs(ys[1] - (1000 + 200 / 4)) < 0.5
	and "by its candles" in n.statusBar().currentMessage(), "its line at the prices of the candles under it: " + str(ys))
img.fill(0xffffff)
img.save(os.path.join(j, "2612", "day261209.png"))

# a capture of a day before a change of contract: TradingView's prices
# were those of the old contract, the data's were moved by the roll
roll = int(m15.daystart([m15.Data.dayn(date(2026, 12, 15))])[0])
m15.writerolls(j, [(roll, 273.0)])
w.data.rolls = m15.readrolls(j)	# as a window reading the data now
fakeocr(raw, boxes)
n = opened(w, True)
got = n.pending.get(n.drawkey(key, 30), {}).get("shapes", [])
check(len(got) == 1 and abs(got[0]["p1"][1] - 1273) < 0.01 and abs(got[0]["p2"][1] - 1323) < 0.01,
	"its prices moved by the rolls after its day, as the data was")
m15.writerolls(j, [(int(m15.daystart([m15.Data.dayn(date(2026, 12, 9))])[0]), 273.0)])
w.data.rolls = m15.readrolls(j)
n = opened(w, True)
got = n.pending.get(n.drawkey(key, 30), {}).get("shapes", [])
check(len(got) == 1 and abs(got[0]["p1"][1] - 1000) < 0.01, "not by a roll at the start of its day")
os.remove(os.path.join(j, m15.ROLLFILE))
w.data.rolls = []

# Drawings to Data: the same in this window, in place of Capture
check(w.todataact.isVisible() and not w.captureact.isVisible(), "To Data on the captures, in place of Capture")
fakeocr(raw, boxes)
w.pending.clear()	# what the windows opened above left (shared, see opened)
before = set(mainwin.windows)
w.asklabel = lambda *a, **k: "london"
w.todataact.trigger()
end = time.time() + 30
while not w.datamode and time.time() < end:
	app.processEvents()
	time.sleep(0.01)
app.processEvents()
check(w.datamode and w.datakey == key and w.datatf == 30 and set(mainwin.windows) == before,
	"the data of its day in this window, in its time frame")
check(abs(w.datageom.t0 - 0.5) < 1e-6 and len(w.pending.get(w.drawkey(key, 30), {}).get("shapes", [])) == 1,
	"its hours, with its drawing, not saved yet")
check([s.get("study") for s in w.pending[w.drawkey(key, 30)]["shapes"]] == ["london"] and w.studyshown() == "london",
	"in the study asked, shown")
check(not w.todataact.isVisible() and w.captureact.isVisible(), "Capture back on the data")
asked = []
w.asklabel = lambda *a, **k: asked.append(a) and None
w.pending = {}
w.setdatamode(False)
w.show_(e, force=True)
w.todataact.trigger()
for _ in range(50):
	app.processEvents()
	time.sleep(0.01)
check(asked and not w.datamode and QApplication.overrideCursor() is None, "the study not given (cancelled), nothing brought")

# Captures to Studies: the captures with drawings of the days, each as a study, by its place in its day
w.asktext = lambda *a, **k: "london, nyam"
w.setdatamode(True)
w.capturestudies()
end = time.time() + 30
while QApplication.overrideCursor() is not None and time.time() < end:
	app.processEvents()
	time.sleep(0.01)
app.processEvents()
got = [sh for k, v in w.pending.items() if k.startswith(mainwin.DRAWPFX) for sh in v.get("shapes", [])]
check(len(got) == 1 and got[0].get("study") == "london" and w.chartstudies(*key) == ["london"],
	"Captures to Studies: the day's capture, its first, as london: " + str(got))
w.capturestudies()
app.processEvents()
check(QApplication.overrideCursor() is None and len([sh for k, v in w.pending.items() if k.startswith(mainwin.DRAWPFX)
	for sh in v.get("shapes", [])]) == 1, "not again: london is there")

# a capture that copies another of its day (saved twice, Dec 2026): left out, said so
import shutil
shutil.copy(os.path.join(j, "2612", "day261209.png"), os.path.join(j, "2612", "day261209b.png"))
w.reload()
e2 = w.journal.find("day261209b.png")
w.journal.savedrawing(e2, w.journal.readdrawing(e))
w.reload()
w.pending = {}
w.asktext = lambda *a, **k: "ldn, ny"
asked = []
w.askyes = lambda title, text: asked.append(text) and False
w.capturestudies()
end = time.time() + 30
while QApplication.overrideCursor() is not None and time.time() < end:
	app.processEvents()
	time.sleep(0.01)
app.processEvents()
got = [sh for k, v in w.pending.items() if k.startswith(mainwin.DRAWPFX) for sh in v.get("shapes", [])]
msg = w.statusBar().currentMessage()
check(e2 is not None and [sh.get("study") for sh in got] == ["ldn"] and "day261209b.png left out" in msg,
	"a copy of a capture of its day, not wanted: left out, and said: " + str(([sh.get("study") for sh in got], msg)))
check(asked == ["day261209b.png has the same drawings as day261209.png. Bring it too, as study ny?"], "asked first: " + str(asked))
w.pending = {}
w.askyes = lambda title, text: True	# the start of another study
w.capturestudies()
end = time.time() + 30
while QApplication.overrideCursor() is not None and time.time() < end:
	app.processEvents()
	time.sleep(0.01)
app.processEvents()
got = [sh for k, v in w.pending.items() if k.startswith(mainwin.DRAWPFX) for sh in v.get("shapes", [])]
check(sorted(sh.get("study") for sh in got) == ["ldn", "ny"], "wanted: brought as its own study: " + str(got))
w.pending = {}
print("ALL OK")
os._exit(0)
