#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_tfkey.py
# the time frame of a chart is a key after its title, not in its text
# (Francisco, Dec 29): a click shows the time frames, to pick another
#
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
import json
import time
from datetime import date, datetime, timezone

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QDropEvent, QMouseEvent
from PySide6.QtCore import QMimeData
from PySide6.QtWidgets import QApplication, QToolButton
app = QApplication.instance() or QApplication([])
import m15
import mainwin
import sandbox

j, src = tempfile.mkdtemp(), tempfile.mkdtemp()
start = int(datetime(2026, 11, 22, 23, 0, tzinfo=timezone.utc).timestamp())
with open(os.path.join(src, "MNQ.m15.csv"), "w") as f:
	f.write("time,open,high,low,close\n")
	for k in range(96 * 5):
		p = 1000 + (k % 40)
		f.write(f"{start + 900 * k},{p},{p + 2},{p - 2},{p + 1}\n")
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))

w = mainwin.MainWindow(j)
w.resize(2200, 800)
w.show()
app.processEvents()
w.setdatamode(True)
w.datatf = 15
w.showdata(("d", date(2026, 11, 24)), force=True)
app.processEvents()
def settle(*ws):
	end = time.time() + 30
	while any(x.datapending for x in ws) and time.time() < end:
		app.processEvents()
		time.sleep(0.01)
	app.processEvents()

def mouse(w, kind, at, buttons=Qt.MouseButton.LeftButton):
	"""a mouse event of kind at scene point at of w's chart, through its filter"""
	vp = w.view.viewport()
	p = QPointF(w.view.mapFromScene(at))
	b = Qt.MouseButton.NoButton if kind == QEvent.Type.MouseMove and not buttons else Qt.MouseButton.LeftButton
	ev = QMouseEvent(kind, p, QPointF(vp.mapToGlobal(p.toPoint())), b, buttons, Qt.KeyboardModifier.NoModifier)
	return app.sendEvent(vp, ev)	# as Qt sends it: the gestures first (util/gesture.py)

settle(w)

settle(w)
import dataview
g = w.datageom
if len(sys.argv) > 1:
	w.view.viewport().grab().copy(0, 0, 700, 60).save(sys.argv[1])
check("m15" not in dataview.title(w.data, "d", date(2026, 11, 24), 15), "the title says no time frame")
r, ri = dataview.tfkeyrect(g), dataview.indkeyrect(g)
check(r is not None and r.left() > g.L and r.right() < ri.left() and r.bottom() <= dataview.HEADH,
	"its key after the title, before that of the indicators")
mouse(w, QEvent.Type.MouseMove, r.center(), Qt.MouseButton.NoButton)
check(w.view.pixitem.hot == "tf", "lit under the mouse")
menus = []
w.popup = lambda m, at: menus.append(m)
check(mouse(w, QEvent.Type.MouseButtonPress, r.center()), "a press on it taken")
mouse(w, QEvent.Type.MouseButtonRelease, r.center())
acts = {a.text(): a for a in menus[-1].actions()} if menus else {}
check(acts.get("m15") is not None and acts["m15"].isChecked(), "a menu of the time frames, m15 checked: " + str(list(acts)))
pick = next(t for t in acts if t not in ("m15", "") and t.startswith("m"))
acts[pick].trigger()
settle(w)
check(m15.tfname(w.datashowntf) == pick and m15.tfname(w.datageom.tf) == pick, "picked: the chart in " + pick)
w.pending = {}
w.close()
print("ALL OK")
