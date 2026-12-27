#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_exportstudies.py
# File ▸ Export in the data view (studies.py exportstudies): a PNG of each
# study of the row shown (Export Selected) or of the rows of the list
# (Export All), named as the row's captures; from a pane of the multi-TF
# view too, each as one chart; the study shown before comes back; nothing to export says so.
#
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
import time
from datetime import date

import numpy as np
import zipfile
from datetime import date

import numpy as np

def samepixels(a, b):
	"""the share of the pixels of images a and b (of one size) that are the same"""
	pa, pb = (x.convertToFormat(QImage.Format.Format_RGB32) for x in (a, b))
	na = np.frombuffer(pa.constBits(), np.uint32, pa.width() * pa.height())
	nb = np.frombuffer(pb.constBits(), np.uint32, pb.width() * pb.height())
	return float(np.mean(na == nb))

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtCore import QPointF
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
app = QApplication.instance() or QApplication([])
import m15
import mainwin
import sandbox  # noqa: F401 (settings and sockets of its own)
import dataview
dataview.GLOBALTF = 10 ** 9	# drawn on m15 as before the global study (see test_globalstudy)
import studies
from util import ocrworker
from util.drawing import LineShape
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

# m15 of two weeks, whole days
j = tempfile.mkdtemp()
src = tempfile.mkdtemp()
rng = np.random.default_rng(5)
rows = []
p = 1000.0
mon = date(2026, 11, 30)
for day in range(12):
	if day % 7 in (5, 6):
		continue
	for k in range(92):
		t = int(m15.daystart([m15.Data.dayn(mon) + day])[0]) + k * 900
		o = p
		p = round(p + rng.normal(0, 2), 2)
		rows.append((t, o, max(o, p) + 1, min(o, p) - 1, p))
with open(os.path.join(src, "MNQ.m15.csv"), "w") as f:
	f.write("time,open,high,low,close\n")
	for r in rows:
		f.write("%d,%g,%g,%g,%g\n" % r)
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))
wed, thu = ("d", date(2026, 12, 2)), ("d", date(2026, 12, 3))

def settle():
	for _ in range(20):
		app.processEvents()
		time.sleep(0.02)

told = []
QMessageBox.information = staticmethod(lambda *a, **k: told.append(a[2]))
asked = []
def saveas(out):
	"""the file dialog answers out (and keeps the name it started with)"""
	QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (asked.append(os.path.basename(a[2])) or (out, "")))

def zipped(every, win=None):
	"""what Export (every) writes, from win (the window by default)"""
	out = os.path.join(tempfile.mkdtemp(), "out")
	saveas(out)
	(win or w).export(every)
	settle()
	if not os.path.exists(out + ".zip"):
		return None
	with zipfile.ZipFile(out + ".zip") as z:
		return {n: QImage.fromData(z.read(n)) for n in z.namelist()}

w = mainwin.MainWindow(j)
w.resize(1200, 700)
w.show()
w.setdatamode(True)
v = w.view

check(studies.rowname(wed) == "day261202" and studies.rowname(("w", mon)) == "day261129weekprof"
	and studies.rowname(("h", mon)) == "htf261130", "rows named as their captures")

# ---- nothing to export ----
check(zipped(True) is None and told and "No studies" in told[-1], "Export All with no studies: says so, no file")

def drawin(key, study):
	w.pickstudy(key, study)
	settle()
	g = w.datageom
	y = g.T + g.ph / 2
	it = LineShape(QPointF(g.X(3), y), QPointF(g.X(6), y), "#e53935", 3)
	v.additem(it)
	v.pushadd(it)
	settle()

w.pickstudy(wed, None)
settle()
got = zipped(False)
check(got is not None and list(got) == ["day261202.png"] and not got["day261202.png"].isNull(),
	"Export Selected, a day with no studies: its chart")

# ---- studies ----
drawin(wed, "london")
drawin(wed, "nyam")
drawin(thu, "london")
w.pickstudy(wed, "nyam")
settle()
told.clear()
got = zipped(False)
check(got is not None and sorted(got) == ["day261202-london.png", "day261202-nyam.png"] and asked[-1] == "day261202.zip",
	f"Export Selected: a PNG of each study of the day shown: {got and sorted(got)}")
check(all(not x.isNull() and x.width() > 100 for x in got.values()), "each a chart")
check(w.datakey == wed and w.studyshown() == "nyam", "the study shown before is shown again")
single = got["day261202-london.png"]
got = zipped(True)
check(got is not None and sorted(got) == ["day261202-london.png", "day261202-nyam.png", "day261203-london.png"]
	and asked[-1] == os.path.basename(j) + ".zip", f"Export All: those of every row: {got and sorted(got)}")
check(not told, "no message when there is something to export")

# ---- the multi-TF view: from a pane, the window's, each as one chart ----
w.setmultitf(True)
settle()
pane = next(x for tf, x in w.multiwins() if x is not w)
got = zipped(False, pane)
check(got is not None and sorted(got) == ["day261202-london.png", "day261202-nyam.png"],
	f"from a pane of the multi-TF view: the window's export: {got and sorted(got)}")
img = got["day261202-london.png"]
check(img.width() > pane.width() * 1.5, f"one chart of the window in each, not a pane ({img.width()} wide, "
	f"a pane {pane.width()})")
check(img.size() == single.size() and samepixels(img, single) > 0.95,
	f"each as out of the multi-TF view ({img.width()}x{img.height()}, one chart {single.width()}x{single.height()}, "
	f"{samepixels(img, single):.0%} the same)")
check(w.multion() and w.datakey == wed and w.studyshown() == "nyam", "the multi-TF view shown again, as it was")
w.setmultitf(False)
settle()

# ---- captures still exported out of the data view ----
w.setdatamode(False)
settle()
told.clear()
check(zipped(True) is None and told and "No captures" in told[-1], "out of it, the captures (none here)")
print("ALL OK")
