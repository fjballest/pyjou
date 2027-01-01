#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_capturemove.py
# A capture dragged in the list onto the row of another day goes there; a
# week profile too, made a capture of that day (Francisco, Jan 1 2027: a
# week's chart captured by mistake as the week's could not go to its day).
#
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
import sandbox  # noqa: F401 (settings and sockets of its own)
import mainwin
from util import ocrworker
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])	# no OCR

J = tempfile.mkdtemp()
img = QImage(200, 100, QImage.Format.Format_RGB32)
img.fill(QColor("white"))
for name in ("day260310.png", "day260311.png", "day260311b.png", "day260308weekprof.png", "day260308weekprofb.png"):
	img.save(os.path.join(J, name))

def settle():
	for _ in range(20):
		app.processEvents()
		time.sleep(0.02)

w = mainwin.MainWindow(J)
w.resize(1200, 800)
w.show()
settle()
lst = w.list

def rowat(name):
	it = w.items[name]
	lst.scrollToItem(it)
	return lst.visualItemRect(it).center()

week = w.dragdata("day260308weekprofb.png")
day = w.dragdata("day260311.png")
at10 = rowat("day260310.png")
check(lst.dropday(week, at10).isoformat() == "2026-03-10", "a week profile let go on 10 Mar's row goes to that day")
check(lst.dropday(day, at10).isoformat() == "2026-03-10", "a day's capture too")
check(lst.dropday(day, rowat("day260311b.png")) is None, "not on its own day's row (that reorders)")
check(lst.dropday(day, rowat("day260308weekprof.png")) is None, "nor on a week's row")
w.movetodate(w.journal.find("day260308weekprofb.png"), lst.dropday(week, at10), False)
settle()
w.journal.load()
names = sorted(e.name for e in w.journal.entries)
check("day260310b.png" in names and "day260308weekprofb.png" not in names,
	"the week profile is now a capture of 10 Mar: " + str(names))
check(w.journal.find("day260308weekprof.png") is not None, "the other week profile stays")
w.close()
print("ALL OK")
