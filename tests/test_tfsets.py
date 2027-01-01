#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_tfsets.py
# the sets of the time frames (Ind ▸ Use for m15, Copy from, Use for
# All Time Frames): a time frame with its own has its indicators on and
# their inputs, changed there only; the others use the common set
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
from datetime import date, datetime, timezone

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import m15
import mainwin
import sandbox
import indicators
from util import ocrworker
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

j, src = tempfile.mkdtemp(), tempfile.mkdtemp()
start = int(datetime(2026, 11, 22, 23, 0, tzinfo=timezone.utc).timestamp())
with open(os.path.join(src, "MNQ.m15.csv"), "w") as f:
	f.write("time,open,high,low,close\n")
	for k in range(96 * 5):
		p = 1000 + (k % 40)
		f.write(f"{start + 900 * k},{p},{p + 2},{p - 2},{p + 1}\n")
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))

w = mainwin.MainWindow(j)
for nm in ("Aind", "Bind"):
	with open(os.path.join(src, nm + ".txt"), "w") as f:
		f.write('indicator("%s", overlay = true)\nlabel.new(bar_index, high, "%s")\n' % (nm, nm))
indicators.importfiles([os.path.join(src, "Aind.txt"), os.path.join(src, "Bind.txt")])
w.windowind()	# they appear, on
w.indon = ["Aind"]
w.resize(2200, 800)
w.show()
app.processEvents()
w.setdatamode(False)	# a journal of data only opens on its data
check(not w.indbtnact.isVisible(), "no Ind menu with the captures")
w.setdatamode(True)
w.showdata(("d", date(2026, 11, 24)), force=True)
app.processEvents()
check(w.indbtnact.isVisible() and w.indbtn.text() == "Ind", "the Ind menu on the drawing bar in the data view")
bar = w.drawbar
for a in (bar.undoact, bar.redoact, bar.delact):
	b = bar.widgetForAction(a)

def settle():
	end = time.time() + 30
	while w.datapending and time.time() < end:
		app.processEvents()
		time.sleep(0.01)
	app.processEvents()

def show(tf):
	w.datatf = tf
	w.showdata(("d", date(2026, 11, 24)), force=True)
	settle()
	return sorted(w.shownind())

settle()
check(show(15) == ["Aind"] and show(60) == ["Aind"], "no set of its own: the window's")
check(indicators.ownsets() == [], "no time frame has its own")

# m15 gets its own: Bind on there only
show(15)
w.ownset(15, True)
check(indicators.hasown(15) and indicators.ownsets() == [15], "Use for m15: m15 has its own")
w.setindicator("Bind", True)
check(show(15) == ["Aind", "Bind"], "Bind turned on on m15")
check(show(60) == ["Aind"], "not on h1")
check(w.indon == ["Aind"], "the window's as it was")

# inputs of its own
indicators.setinputs("Aind", {"x": 3}, 15)
check(indicators.inputs("Aind", 15) == {"x": 3} and indicators.inputs("Aind", 60) == {} and indicators.inputs("Aind") == {},
	"inputs changed on m15 are m15's")
indicators.setinputs("Aind", {"x": 7}, 60)
check(indicators.inputs("Aind") == {"x": 7} and indicators.inputs("Aind", 15) == {"x": 3},
	"changed on h1 (none of its own): the common ones")
show(15)
key = [t for t in indicators.needed(w.data, None, w.datageom, 15)[2] if t[0] == "Aind"][0]
check(key[3] == {"x": 3}, "a run on m15 takes m15's inputs")

# borrowed by h4, then all the same again
show(240)
w.copyset(15, 240)
check(show(240) == ["Aind", "Bind"] and indicators.inputs("Aind", 240) == {"x": 3}, "Copy from m15: h4 has m15's set")
w.setindicator("Aind", False)
check(show(240) == ["Bind"] and show(15) == ["Aind", "Bind"], "and changes it alone")
show(15)
w.allsets(15)
check(indicators.ownsets() == [], "Use for All Time Frames: none has its own")
check(show(60) == ["Aind", "Bind"] and show(240) == ["Aind", "Bind"] and indicators.inputs("Aind", 60) == {"x": 3},
	"and every one has m15's set")

# dropped: back to the common one
w.ownset(5, True)
w.ownset(5, False)
check(not indicators.hasown(5), "Use for m5 unchecked: the common set again")

# the menus
m = mainwin.IndMenu(w)
m.fill()
texts = [a.text() for a in m.actions()]
check(f"Use for {m15.tfname(w.charttf())}" in texts and "Use for All Time Frames" in texts, "the Ind menu has them: " + str(texts))
w.ownset(w.charttf(), True)
w.ownset(5, True)
m.fill()
texts = [a.text() for a in m.actions()]
check(f"{m15.tfname(w.charttf())} Uses the Common Set" in texts and "Copy from" in texts, "and with sets of their own: " + str(texts))
print("ALL OK")
os._exit(0)
