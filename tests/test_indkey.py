#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_indkey.py
# the key of the indicators in a chart's title: a click shows their
# menu, a drag takes them with their inputs to another chart or window,
# which shows the same ones; the Ind button last in the tools at the
# mouse (Space); sets saved under a name (Named Sets), picked, renamed,
# deleted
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
w.setdatamode(True)
w.showdata(("d", date(2026, 11, 24)), force=True)
app.processEvents()

def mimeof(raw):
	md = QMimeData()
	md.setData(mainwin.INDMIME, raw)
	return md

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
import dataview
g = w.datageom
if len(sys.argv) > 1:	# a picture of its title, to look at
	w.view.viewport().grab().copy(0, 0, 900, 120).save(sys.argv[1])
r = dataview.indkeyrect(g)
check(r is not None and r.top() >= 0 and r.bottom() <= dataview.HEADH and r.left() > g.L, "the key of the indicators in the title")
mouse(w, QEvent.Type.MouseMove, r.center(), Qt.MouseButton.NoButton)
check(w.view.pixitem.hot == "ind" and w.view.viewport().cursor().shape() == Qt.CursorShape.OpenHandCursor,
	"lit under the mouse, with a hand")
mouse(w, QEvent.Type.MouseMove, QPointF(g.L + g.pw / 2, g.T + g.ph / 2), Qt.MouseButton.NoButton)
check(w.view.pixitem.hot is None, "and not away from it")

# a click shows the Ind menu of this chart under the key
check(mouse(w, QEvent.Type.MouseButtonPress, r.center()), "a press on the key taken")
check(mouse(w, QEvent.Type.MouseButtonRelease, r.center()), "and its release")
app.processEvents()
m = w.indkeymenu
check(m.isVisible() and [a.text() for a in m.actions() if a.isCheckable() and a.isChecked()] == ["Show Indicators", "Aind"],
	"a click shows the indicators of the chart")
m.hide()

# a drag takes them, with their inputs
dragged = []
class FakeDrag:
	def __init__(self, src):
		pass
	def setMimeData(self, md):
		self.md = md
	def setPixmap(self, pm):
		pass
	def exec(self, *_):
		dragged.append(bytes(self.md.data(mainwin.INDMIME)))
import datamode
datamode.QDrag = FakeDrag
indicators.setinputs("Bind", {"len": 7})
mouse(w, QEvent.Type.MouseButtonPress, r.center())
mouse(w, QEvent.Type.MouseMove, r.center() + QPointF(40, 40))
mouse(w, QEvent.Type.MouseButtonRelease, r.center() + QPointF(40, 40))
app.processEvents()
check(len(dragged) == 1 and not m.isVisible(), "a drag from the key drags them, no menu")
got = json.loads(dragged[0].decode())
check(got["on"] == ["Aind"] and got["inputs"]["Bind"] == {"len": 7}, "the ones on and their inputs")

# dropped on another window with the common inputs: that window's set
w2 = w.newwindow()
w2.setindicator("Aind", False)
settle(w2)
check(w2.windowind() == [], "the other window shows none")
check(w2.takesindicators(mimeof(dragged[0])), "a data chart takes them")
md = mimeof(dragged[0])	# kept while the event is
ev = QDropEvent(QPointF(20, 20), Qt.DropAction.CopyAction, md, Qt.MouseButton.LeftButton,
	Qt.KeyboardModifier.NoModifier)
w2.dropEvent(ev)
check(ev.isAccepted(), "the drop taken")
app.processEvents()
settle(w2)
check(w2.windowind() == ["Aind"] and not indicators.hasown(w2.charttf()), "dropped: on there, in its common set")

# with inputs of its own: the set of the time frame where they go
w.ownset(60, True)
indicators.setinputs("Bind", {"len": 9}, 60)
indicators.settfenabled(60, ["Bind"])
names, values = w.currentset(60)
raw = json.dumps({"on": names, "inputs": values}).encode()
w2.takeindicators(raw)
tf = w2.charttf()
check(tf != 60 and indicators.hasown(tf) and indicators.setof(tf) == (["Bind"], values),
	"other inputs: the set of the chart's time frame, the same as the one dragged")
check(indicators.inputs("Bind") == {"len": 7}, "the common inputs as they were")
w2.takeindicators(b"not json")
check("can't read" in w2.statusBar().currentMessage(), "bad data said, nothing changed")
check(indicators.setof(tf)[0] == ["Bind"], "nothing changed")

# sets saved under a name: saved, picked in another window, renamed, deleted
from PySide6.QtWidgets import QInputDialog, QMenu
w.saveindset("london")
london = w.currentset(w.charttf())
check(indicators.savedsets() == ["london"] and w.indsetname() == "london", "the set of the chart saved as london")
check(w.indsetchanged() is None, "not changed")
w.setindicator("Aind", "Aind" not in w.indfor())
check(w.indsetname() == "", "one more or less on: not london")
check(w.indsetchanged() == "london", "london changed since")
fm = QMenu()
w.addnamedsets(fm)
check(fm.actions()[0].text() == "Named Sets: london *", "the menu says so")
sm = fm.actions()[0].menu()
w.fillindsets(sm)
save = sm.actions()[0]
check(save.text() == "Save london", "with Save london first")
changedto = w.currentset(w.charttf())
save.trigger()
check(w.indsetchanged() is None and w.indsetname() == "london", "saved: london as it is now")
w.setindicator("Aind", "Aind" not in w.indfor())
w.useindset("london")
settle(w)
check(w.currentset(w.charttf()) == changedto and w.indsetchanged() is None, "picked again: as saved")
london = changedto
w2.setindicator("Aind", "Aind" not in w2.indfor())
check(w2.indsetname() == "", "the other window shows another set")
w2.useindset("london")
settle(w2)
check(w2.indsetname() == "london" and w2.currentset(w2.charttf()) == london, "london picked there: the same ones, same inputs")
w2.picktf(60)	# saved in one window: the other, that picked it, on another time frame, shows it as saved
w2.useindset("london")
settle(w2)
check(w2.charttf() == 60 and w2.indsetchanged() is None, "london on h1 in the other window")
w.setindicator("Bind", "Bind" not in w.indfor())
w.saveindset("london")
settle(w, w2)
london = w.currentset(w.charttf())
check(w2.currentset(w2.charttf()) == london and w2.indsetchanged() is None, "saved in one window: the others that use it too")
w2.setindicator("Aind", "Aind" not in w2.indfor())	# w2 changed: kept as it is when w saves it
mine = w2.currentset(w2.charttf())
w.saveindset("london")
check(w2.currentset(w2.charttf()) == mine and w2.indsetchanged() == "london", "but not one changed since: it keeps its changes")
w2.useindset("london")
settle(w2)
fm = QMenu()
w2.fillindsets(fm)
texts = [a.text() for a in fm.actions()]
check(texts[0] == "london" and fm.actions()[0].isChecked() and "Rename" in texts and "Delete" in texts and "Save As…" in texts,
	"its menu: london, checked, Rename, Delete, Save As…")
w.indkeymenu.fill()
check("Named Sets" in [a.text() for a in w.indkeymenu.actions()], "Named Sets in the Ind menu")
w.fillindicators()
check("Named Sets" in [a.text() for a in w.indmenu.actions()], "and in View ▸ Indicators")
QInputDialog.getText = staticmethod(lambda *a, **k: ("ny am", True))
w.renameindset("london")
check(indicators.savedsets() == ["ny am"] and w2.indsetname() == "ny am" and w.indsetlast == "ny am", "renamed")
w.delindset("ny am")
check(indicators.savedsets() == [] and w2.indsetname() == "", "deleted")
warned = []
datamode.QMessageBox.warning = staticmethod(lambda *a: warned.append(a[2]))
w.useindset("gone")
check(warned and "gone" in warned[0] and w2.currentset(w2.charttf()) == london, "one not there: said, nothing changes")

# the Ind button last in the tools at the mouse
bar = w.drawbar
bar.quick(w.view.viewport().mapToGlobal(QPoint(300, 300)))
app.processEvents()
q = bar.quickbar
tb = q.tools
last = tb.widgetForAction(tb.actions()[-1])
check(isinstance(last, QToolButton) and last.text() == "Ind" and isinstance(last.menu(), mainwin.IndMenu),
	"the Ind button last in the tools at the mouse")
check(last.menu() in q.menus, "its menu closes with them")
q.close()
w.setdatamode(False)
app.processEvents()
bar.quick(w.view.viewport().mapToGlobal(QPoint(300, 300)))
app.processEvents()
tb = bar.quickbar.tools
check(not any(isinstance(tb.widgetForAction(a), QToolButton) and tb.widgetForAction(a).text() == "Ind" for a in tb.actions()),
	"none with the captures")
bar.quickbar.close()
w2.close()
print("ALL OK")
os._exit(0)
