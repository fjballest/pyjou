#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_capturedata.py
# Data for Capture (New Window menu, on a capture): the time frame and
# hours a capture shows, read from what the OCR read in it (TradingView's
# header and time axis), and a new window with the data of its day in
# that time frame and those hours.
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
# as the OCR reads a capture of TradingView: its header, prices, labels and time axis
raw = [["Micro E-mini Nasdaq-100 Index Futures", 0.96], ["2", 1.0], ["CME", 1.0], ["27.563,25", 0.85],
	["0.705", 0.99], ["8.0", 0.93], ["62", 1.0], ["1", 0.19], ["15m", 0.99], ["18", 0.97],
	["00.30", 0.75], ["01:00", 0.67], ["01.30", 0.78], ["02*00", 0.4], ["02.30", 0.62], ["03:00", 0.72],
	["06:00", 0.74], ["06.30", 0.88], ["07:00", 0.9], ["07:2", 0.34]]
check(capture.dataspan(raw, TFS) == (2, (0.0, 7.5)), "m2, from 00:00 to 07:30: a label before and after those read")
check(capture.dataspan([["4h", 0.9], ["1", 0.2]], TFS) == (240, None), "4h is h4; no times, no hours")
evening = [["30", 0.99], ["20:00", 0.9], ["22:00", 0.9], ["00:00", 0.9], ["02:00", 0.9]]
check(capture.dataspan(evening, TFS) == (30, (-6.0, 4.0)), "from 18:00 on, the evening before")
check(capture.dataspan([["7", 1.0], ["10:00", 0.9]], TFS) == (None, None), "neither when not there")
check(capture.dataspan([], TFS) == (None, None), "nor when nothing was read")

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
img = QImage(400, 200, QImage.Format.Format_RGB32)
img.fill(0xffffff)
img.save(os.path.join(j, "2612", "day261209.png"))

w = mainwin.MainWindow(j)
w.resize(1400, 800)
w.show()
e = w.journal.find("day261209.png")
w.show_(e, force=True)
w.journal.cache[e.name] = {"mtime": w.journal.mtime(e), "raw": [["30", 0.99], ["01:00", 0.9], ["02:00", 0.9],
	["03:00", 0.9], ["04:00", 0.9]]}
w.filltfwindows()
a = next(a for a in w.newwinmenu.actions() if a.text() == "Data for Capture")
check(a.isEnabled(), "Data for Capture in the New Window menu, on a capture")
n = w.capturedata()
app.processEvents()
check(n is not None and n.datamode and n.datakey == ("d", date(2026, 12, 9)) and n.datatf == 30,
	"a new window on the data of its day, in its time frame")
g = n.datageom
check(g is not None and abs(g.t0 - 0) < 1e-6 and abs(g.vt1 - 5) < 1e-6, "showing the hours it shows")
check(not w.datamode and w.current is e, "the capture stays in its window")
w.journal.cache[e.name]["raw"] = []
m = w.capturedata()
check(m.datakey == ("d", date(2026, 12, 9)) and m.datatf == w.datatf, "without the OCR, all its day in this window's")
w.filltfwindows()
check([a.text() for a in w.newwinmenu.actions()] == ["Data for Capture"], "the only item there on a capture")
print("ALL OK")
os._exit(0)
