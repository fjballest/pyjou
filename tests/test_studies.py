#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_studies.py
# studies on the data charts (studies.py): a chart shows one study, or
# all its drawings; what is drawn there is of that study, the others
# stay as they were; shared with the time frames below by study; Study…
# puts the drawings selected in one; the rows of the data list (days,
# weeks, HTF) have a chip for each study, to show it; a trade gone to
# with a study keeps its position there.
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

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt
from PySide6.QtGui import QFontMetricsF
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import m15
import mainwin
import sandbox  # noqa: F401 (settings and sockets of its own)
import dataview
dataview.GLOBALTF = 10 ** 9	# drawn on m15 as before the global study (see test_globalstudy)
import studies
from chartdraw import mergestudy
from util import ocrworker
from util.drawing import AddCmd, LineShape, RectShape
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])	# captures added: no OCR

# ---- labels ----
check(sorted(["trade10", "nyam", "trade2", "London"], key=studies.studykey) == ["London", "nyam", "trade2", "trade10"],
	"labels sorted as people do")
check(studies.cleanlabel("  ny  am ") == "ny-am" and studies.cleanlabel("") == ""
	and len(studies.cleanlabel("x" * 50)) == studies.STUDYMAX, "a label: words joined, short")
check(m15.studiesof({"shapes": [{"study": "a"}, {}, {"study": "b"}, {"study": "a"}]}) == {"a", "b"} and m15.studiesof(None) == set(),
	"the studies of a drawing")
a, b, c = {"k": 1}, {"k": 2, "study": "s"}, {"k": 3}
check(mergestudy([a, b, c], "s", [b]) == [a, b, c], "a study shown again unchanged keeps its place")
check(mergestudy([a, b, c], "s", []) == [a, c] and mergestudy([a, c], "s", [b]) == [a, c, b],
	"deleted, it goes; drawn, at the end")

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
day = date(2026, 12, 2)	# a Wednesday
key = ("d", day)

def settle():
	for _ in range(20):
		app.processEvents()
		time.sleep(0.02)

w = mainwin.MainWindow(j)
w.resize(1500, 850)
w.show()
w.setdatamode(True)
v = w.view

def shown(k, tf, study=None):
	"""chart k in tf, with study (not in the study's time frame, as picking it does)"""
	w.datatf = tf
	w.pickdata(k)
	w.datastudy = (k, study) if study else None
	w.datatf = tf
	w.showdata(k, force=True)
	settle()
	return w.datageom

def draw(g, t, kind="line"):
	y = g.T + g.ph / 2
	if kind == "line":
		it = LineShape(QPointF(g.X(t), y), QPointF(g.X(t + 2), y), "#e53935", 2)
	else:
		it = RectShape(QRectF(QPointF(g.X(t), y - 20), QPointF(g.X(t + 2), y + 20)), "#2962ff", 2)
	v.additem(it)
	v.pushadd(it)	# as drawn: put in the study drawn in
	settle()
	return it

def kinds():
	return sorted((x.kind, getattr(x, "study", None) or "") for x in v.shapes())

def pend(k, tf):
	return w.pending.get(w.drawkey(k, tf), {}).get("shapes", [])

# ---- a study shown: only its drawings; what is drawn there is of it ----
g = shown(key, 15)
was, v.addedfn = v.addedfn, None	# a box from before studies: none
draw(g, 3, "rect")
v.addedfn = was
check(kinds() == [("rect", "")] and not w.chartstudies(*key), "a box with no study, the day has none: " + str((kinds(), w.chartstudies(*key))))
g = shown(key, 15, "london")
check(w.studyshown() == "london" and not v.shapes() and "study london" in w.titlelabel.text(),
	"shown as london: none of the others, the title says so")
draw(g, 5)
got = pend(key, 15)
check(sorted((s["kind"], s.get("study", "")) for s in got) == [("line", "london"), ("rect", "")],
	"the line drawn is london's, the box is kept: " + str(got))
check(w.chartstudies(*key) == ["london"], "the day has study london, not saved yet")
v.undo.undo()
settle()
check([s["kind"] for s in pend(key, 15)] == ["rect"], "undone, only the box")
v.undo.redo()
settle()
check(w.savedrawings() and w.data.studies("d", day, 15) == {"london"}, "saved, its file has it")
g = shown(key, 15, None)
check(kinds() == [("line", "london"), ("rect", "")], "all the drawings: both, the line still london's")
v.scene().clearSelection()
[x for x in v.shapes() if x.kind == "line"][0].setPos(QPointF(0, -30))
v.drawchanged.emit()
settle()
check([s.get("study") for s in pend(key, 15) if s["kind"] == "line"] == ["london"], "moved there, it stays london's")
w.pending = {}
g = shown(key, 15, "nyam")
check(not v.shapes(), "nyam: nothing yet")
draw(g, 7, "rect")
g = shown(key, 15, "london")
check(kinds() == [("line", "london")], "london: its line only")
v.clearall()
settle()
check(sorted(s.get("study", "") for s in pend(key, 15)) == ["", "nyam"], "Clear takes london's only")
w.pending = {}

# ---- shared with the time frames below, by study ----
g = shown(key, 60, "london")
draw(g, 4)
g = shown(key, 5, "london")
owners = lambda: sorted(getattr(x, "owner", "") for x in v.shapes() if x.kind == "line")
check(owners() == [w.drawkey(key, 15), w.drawkey(key, 60)], "london's m15 and h1 lines on m5 as london: " + str(owners()))
g = shown(key, 5, "nyam")
check(not owners(), "not as nyam")
g = shown(key, 5, None)
check(any(getattr(x, "owner", None) == w.drawkey(key, 60) for x in v.shapes()), "and with all the drawings")
g = shown(key, 5, "london")
it = [x for x in v.shapes() if getattr(x, "owner", "") == w.drawkey(key, 60)][0]
it.setPos(it.pos() + QPointF(0, -40))
v.drawchanged.emit()
settle()
h1 = pend(key, 60)
check(len(h1) == 1 and h1[0].get("study") == "london" and w.drawkey(key, 5) not in w.pending,
	"moved on m5, h1's line moved, still london's")
w.pending = {}

# ---- Study…: the drawings selected put in a study ----
g = shown(key, 15, None)
asked = []
def answer(label):
	def ask(title, text, labels, first=""):
		asked.append((text, labels, first))
		return label
	w.asklabel = ask
answer("asia")
box = [x for x in v.shapes() if x.kind == "rect" and not getattr(x, "study", None)][0]
v.scene().clearSelection()
box.setSelected(True)
w.studyact.trigger()
settle()
check(asked and "london" in asked[-1][1] and "selected" in asked[-1][0], "asked, the day's studies offered: " + str(asked[-1]))
check([s.get("study") for s in pend(key, 15) if s["kind"] == "rect" and s.get("study") != "nyam"] == ["asia"],
	"the box is asia's now")
check(studies.recentstudies()[0] == "asia", "the label used last offered first next time")
v.undo.undo()
settle()
check(w.drawkey(key, 15) not in w.pending, "undone, as saved")
v.scene().clearSelection()
answer("nyam")
w.studyact.trigger()
settle()
check(w.studyshown() == "nyam", "with none selected, it shows the study asked")
answer("")
w.studyact.trigger()
settle()
check(w.studyshown() is None, "empty: all the drawings")
w.pending = {}

# ---- the chips of the list ----
g = shown(key, 15, "nyam")
draw(g, 7, "rect")
w.savedrawings()
panel = w.datapanel
labels = panel.studiesof(key)
check(labels == ["london", "nyam"], "the day's row has its studies: " + str(labels))
it = panel.rows[key]
panel.tree.scrollToItem(it)
settle()
r = QRectF(panel.tree.visualRect(panel.tree.indexFromItem(it)))
chips = dataview.studychips(r, QFontMetricsF(panel.tree.font()), "d", labels)
check([c[0] for c in chips] == ["london", "nyam"] and all(c[1].bottom() <= r.bottom() + 1 for c in chips),
	"a chip for each study, no all nor none (in the Study menu), on its second line: " + str(chips))
vp = panel.tree.viewport()
w.pickstudy(key, None)
settle()
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, chips[1][1].center().toPoint())
settle()
check(w.datakey == key and w.studyshown() == "nyam" and panel.studyat(key) == ("nyam",), "a click on nyam's chip shows it")
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, chips[1][1].center().toPoint())
settle()
check(w.studyshown() is None and panel.studyat(key) == (None,), "another on it: all the drawings again")
every = len(w.view.drawingdata()["shapes"])
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, chips[0][1].center().toPoint())
settle()
ldn = len(w.view.drawingdata()["shapes"])
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, chips[1][1].center().toPoint())
settle()
both = sorted(sh.get("study") or "" for sh in w.view.drawingdata()["shapes"])
check(w.studiesshown() == ("london", "nyam") and set(both) == {"london", "nyam"} and len(both) > ldn,
	"a shift-click adds nyam to london: " + str(both))
dest = w.drawstudy()
check(dest in ("london", "nyam"), "with both shown, drawn in the one with drawings in view (Dec 26): " + str(dest))
check("study london+nyam" in w.titlelabel.text() and w.studybtn.text() == f"Study: london+nyam → {dest}",
	"the title says both, the button where drawings go: " + w.titlelabel.text() + " / " + w.studybtn.text())
box = draw(w.datageom, 11, "rect")
dest = box.study	# that of the drawings nearest it
was = sum(1 for sh in w.data.readdrawing(*key, w.datashowntf)["shapes"] if sh.get("study") == dest)
check(dest in ("london", "nyam") and w.drawstudy() == dest, "drawn in the study of those near it: " + str(dest))
w.savedrawings()
mine = w.data.readdrawing(*key, w.datashowntf)["shapes"]
check(len(mine) == every + 1 and sum(1 for sh in mine if sh.get("study") == dest) == was + 1,
	"drawn with both shown: in the one drawn in, the others kept")
v.undo.undo()
settle()
w.savedrawings()
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, chips[0][1].center().toPoint())
settle()
check(w.studiesshown() == "nyam", "shift-clicked again, london out of them")
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, chips[1][1].center().toPoint())
settle()
check(w.studiesshown() is None, "and nyam too: all the drawings")
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ShiftModifier, chips[0][1].center().toPoint())
settle()
left = [sh.get("study") or "" for sh in w.view.drawingdata()["shapes"]]
check(w.studiesshown() == ("nyam", dataview.NOSTUDY) and "london" not in left and len(left) == every - ldn,
	"from all, a shift-click hides that one: the others and those of none (Francisco, Dec 25): " + str((left, w.studiesshown(), w.chartstudies(*key))))
w.pickstudy(key, None)
settle()
w.pickstudy(key, dataview.NOSTUDY)	# from the Study menu
settle()
loose = [sh for sh in (w.view.drawingdata() or {}).get("shapes", [])]
check(w.studyshown() == dataview.NOSTUDY and not any(sh.get("study") for sh in loose) and len(loose) < every,
	"the second, none: no study's drawings, those of none only: " + str(len(loose)))
check("study none" in w.titlelabel.text(), "said so in the title: " + w.titlelabel.text())
draw(w.datageom, 9, "rect")
w.savedrawings()
mine = [sh for sh in w.data.readdrawing(*key, w.datashowntf)["shapes"]]
check(sum(1 for sh in mine if not sh.get("study")) == len(loose) + 1 and len(mine) == every + 1,
	"drawn on none: of no study, the others kept: " + str((len(mine), every, len(loose), [sh.get("study") for sh in mine])))
v.undo.undo()	# as it was, for what comes next
settle()
w.savedrawings()
w.pickstudy(key, None)
settle()
# the bug: a chip that didn't fit was left out, with nothing to say so
fm = QFontMetricsF(panel.tree.font())
many = ["london", "nyam", "nypm"]
wide = sum(fm.horizontalAdvance(x) + 2 * dataview.CHIPPAD + dataview.CHIPGAP for x in many)
narrow = QRectF(r.left(), r.top(), wide * 0.8 + dataview.profilewidth("d", QRectF(0, 0, wide, 10)), r.height())
texts = dataview.chiptexts(narrow, fm, "d", many)
got = dataview.studychips(narrow, fm, "d", many)
check(texts == ["a", "b", "c"] and [c[0] for c in got] == many,
	"studies whose names don't fit: chips a, b, c, none left out: " + str((texts, got)))
check(dataview.chiptexts(QRectF(r.left(), r.top(), 3000, r.height()), fm, "d", many) == many,
	"and their names when they fit")
from PySide6.QtGui import QHelpEvent
from PySide6.QtWidgets import QToolTip
at = chips[1][1].center().toPoint()
QApplication.sendEvent(vp, QHelpEvent(QEvent.Type.ToolTip, at, vp.mapToGlobal(at)))
settle()
check(QToolTip.isVisible() and QToolTip.text() == "nyam", "the mouse kept on a chip: its study's name: " + QToolTip.text())
QToolTip.hideText()
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, chips[0][1].center().toPoint())
settle()
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, (r.topRight() + QPointF(-30, 5)).toPoint())
settle()
check(w.studyshown() is None, "a click on the row off its chips, all of them")
check(not panel.studiesof(("d", date(2026, 12, 3))), "a day with none has no chips")
other = ("d", date(2026, 12, 3))
g = shown(key, 15, "london")
w.pickstudy(other, None)
settle()
check(w.datakey == other and w.studyshown() is None, "another day: all its drawings")
w.pickstudy(key, None)
settle()
check(w.studyshown() is None and len(kinds()) == 3, "back: all of them again: " + str(kinds()))

# ---- HTF and weeks too ----
hk = next(k for k in panel.keys() if k[0] == "h")
g = shown(hk, m15.WEEKLY, "2022rangos")
draw(g, 0.5, "rect")
check(w.chartstudies(*hk) == ["2022rangos"] and panel.studiesof(hk) == ["2022rangos"], "the HTF chart has its studies")
wk = ("w", mon)
g = shown(wk, 15, "weekly")
draw(g, 1)
check("weekly" in panel.studiesof(wk), "and a week's")

# ---- a week's study dragged onto a day's row: that day's drawings of it go there (Francisco, Jan 1) ----
s0 = int(m15.daystart([m15.Data.dayn(day)])[0])
g = shown(wk, 15, "weekly")
draw(g, g.tx(s0 + 3 * 3600), "rect")
draw(g, g.tx(s0 + 86400 + 3 * 3600), "rect")	# on 3 Dec
def weeks():
	return [sh.get("study") for sh in pend(wk, 15) if sh["kind"] == "rect"]
def days(d):
	return [sh.get("study") for sh in pend(("d", d), 15) if sh["kind"] == "rect"]
was = weeks().count("weekly")
check(w.studytoday(wk, "weekly", date(2026, 12, 4)) == 0 and weeks().count("weekly") == was, "none on 4 Dec: nothing moves")
check(w.studytoday(wk, "weekly", day) == 1, "one drawn on 2 Dec moves")
check(weeks().count("weekly") == was - 1 and days(day).count("weekly") == 1, "out of the week's, into 2 Dec's, in its study")
check("weekly" in w.chartstudies("d", day) and "weekly" in w.chartstudies(*wk), "a chip of the day; the week keeps the rest")
check(dataview.istimeprice(w.pending[w.drawkey(key, 15)]), "kept in times and prices")
it = panel.rows[key]
tree = panel.tree
tree.scrollToItem(it)
at = tree.visualRect(tree.indexFromItem(it)).center()
check(panel.todayat(wk, at) == day and panel.todayat(key, at) is None, "a chip let go on 2 Dec's row goes there, not 2 Dec's own")
nxt = ("d", date(2026, 12, 3))
check(panel.todayat(nxt, at) == day, "nor another day's")
check(w.studytoday(key, "weekly", nxt[1]) == 1 and days(day).count("weekly") == 0 and days(nxt[1]).count("weekly") == 1,
	"a day's study dragged onto 3 Dec: all of it goes there (Francisco, Jan 1: dragged to the wrong day)")
check("weekly" not in w.chartstudies(*key) and "weekly" in w.chartstudies(*nxt), "its chip with it")
w.pending = {}

# ---- a capture of a week zoomed into a day: of that day (Francisco, Jan 1) ----
g = shown(wk, 15)
t0, t1 = g.tx(s0 + 3600), g.tx(s0 + 20 * 3600)
w.datazooms[(*wk, 15)] = (*g.pricesin(t0, t1), t0, t1)
w.showdata(wk, force=True)
settle()
check(w.dayinview() == day, "zoomed into 2 Dec: that day's")
w.datazooms.pop((*wk, 15))
w.showdata(wk, force=True)
settle()
check(w.dayinview() is None, "the whole week: the week's")
w.pending = {}

# ---- a trade with a study: its position kept in it ----
g = shown(key, 15, None)
t0 = int(m15.daystart([m15.Data.dayn(day)])[0]) + 30 * 900
r = {"at": t0, "exitat": t0 + 1800, "dir": 1, "trade": 7, "price": 1000.0, "exitprice": 1004.0, "sl": 990.0,
	"tpprice": 1010.0, "study": studies.tradestudy(7), "names": []}
w.gototrade(r)
settle()
check(w.studyshown() == "trade7", "a trade gone to with its study shows it")
pos = [s for s in pend(key, w.datashowntf) if s["kind"] == "trade"]
check(len(pos) == 1 and pos[0].get("study") == "trade7", "its position is trade7's: " + str(pos))
w.tradeedit = (w, pos[0].get("label") or "")
w.dropposition()
check([s["kind"] for s in pend(key, w.datashowntf)].count("trade") == 1, "going to another trade keeps it there")
w.pending = {}

# ---- ⌘A and the Study button of the toolbar ----
g = shown(key, 15, None)
check(w.studybtnact.isVisible() and w.studybtn.text().startswith("Study: all"), "the Study button, on the data, says all: " + w.studybtn.text())
v.scene().clearSelection()
w.selallact.trigger()
seen = v.mapToScene(v.viewport().rect()).boundingRect()
n = len([x for x in v.shapes() if x.sceneBoundingRect().intersects(seen)])
check(n >= 2 and len(v.scene().selectedItems()) == n, "Select All Drawings selects every one in view")
check(w.selallact.shortcut().toString() == "Ctrl+A", "with ⌘A")
v.scene().clearSelection()
m = w.studymenu
w.fillstudies(m)
texts = [a.text() for a in m.actions()]
check(texts[:5] == ["All Drawings", "None", "london", "nyam", "New Study…"] and m.actions()[0].isChecked(),
	"the menu: all of them (checked), none, the chart's studies, a new one: " + str(texts))
put = next(a.menu() for a in m.actions() if a.menu() is not None and "Selected" in a.text())
check(not put.isEnabled(), "putting in a study needs drawings selected")
next(a for a in m.actions() if a.text() == "nyam").trigger()
settle()
check(w.studyshown() == "nyam" and w.studybtn.text() == "Study: nyam", "picked there, nyam shown, the button says so")
w.fillstudies(m)
check(next(a for a in m.actions() if a.text() == "nyam").isChecked(), "and checked")
w.selallact.trigger()
w.fillstudies(m)
put = next(a.menu() for a in m.actions() if a.menu() is not None and "Selected" in a.text())
check(put.isEnabled() and "No Study" not in [a.text() for a in put.actions()], "with some selected: put them in one (not in none, as nyam)")
next(a for a in put.actions() if a.text() == "london").trigger()
settle()
check(all(sh.get("study") in ("london", None) for sh in pend(key, 15)) and pend(key, 15), "nyam's put in london")
v.undo.undo()
settle()
w.asklabel = lambda *a, **k: "asia"
next(a for a in m.actions() if a.text() == "New Study…").trigger()
settle()
check(w.studyshown() == "asia" and not v.shapes(), "New Study… shows an empty one")
w.pending = {}
w.setdatamode(False)
check(not w.studybtnact.isVisible(), "no Study button on the captures")

# ---- on the list: Del removes a study, a drag moves it, the mouse held renames it, ✎ hides them ----
w.setdatamode(True)
g = shown(key, 15, None)
w.pending = {}
L, NO = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
def chipsnow():
	panel.tree.scrollToItem(panel.rows[key])
	settle()
	r = QRectF(panel.tree.visualRect(panel.tree.indexFromItem(panel.rows[key])))
	return dict(dataview.studychips(r, QFontMetricsF(panel.tree.font()), "d", panel.chipsof(key)))
check(w.chartstudies(*key) == ["london", "nyam"], "london and nyam, sorted")
c = chipsnow()
a, b = c["london"].center().toPoint(), c["nyam"].center().toPoint()
QTest.mousePress(vp, L, NO, a)
for k in range(1, 9):
	QTest.mouseMove(vp, a + (b - a) * k / 8 + QPointF(25, 0).toPoint())
QTest.mouseRelease(vp, L, NO, b + QPointF(25, 0).toPoint())
settle()
check(w.chartstudies(*key) == ["nyam", "london"] and w.data.studyorder(*key) == ["nyam", "london"]
	and w.studyshown() is None, "london dragged past nyam: after it, kept in the journal, nothing picked")
c = chipsnow()
QTest.mousePress(vp, L, NO, c["london"].center().toPoint())
time.sleep(dataview.HOLDMS / 1000 + 0.2)
settle()
ed = panel.chipeditor
check(ed is not None and ed.isVisible() and ed.text() == "london", "the mouse held on london: its label edited there")
QTest.mouseRelease(vp, L, NO, c["london"].center().toPoint())
ed.setText("ldn open")
QTest.keyClick(ed, Qt.Key.Key_Return)
settle()
check(w.chartstudies(*key) == ["nyam", "ldn-open"] and panel.chipeditor is None, "renamed, in its place: " + str(w.chartstudies(*key)))
check(w.studyshown() is None, "and not picked")
c = chipsnow()
QTest.mousePress(vp, L, NO, c["nyam"].center().toPoint())
time.sleep(dataview.HOLDMS / 1000 + 0.2)
settle()
QTest.mouseRelease(vp, L, NO, c["nyam"].center().toPoint())
QTest.keyClick(panel.chipeditor, Qt.Key.Key_Escape)
settle()
check(w.chartstudies(*key) == ["nyam", "ldn-open"], "Esc leaves it as it was")
QTest.mouseClick(vp, L, NO, c["nyam"].center().toPoint())
settle()
check(w.studyshown() == "nyam", "a click shows it")
n0 = len(w.chartdrawings(*key)[15]["shapes"])
panel.tree.setFocus()
QTest.keyClick(panel.tree, Qt.Key.Key_Backspace)
settle()
check(w.chartstudies(*key) == ["ldn-open"] and w.studyshown() is None and len(w.chartdrawings(*key)[15]["shapes"]) < n0,
	"Del removes it, its drawings too, all the drawings shown")
w.pending = {}
w.datapanel.mark()
settle()
it = panel.rows[key]
mk = None
r = panel.tree.visualRect(panel.tree.indexFromItem(it))
for x in range(r.left(), r.right()):
	if panel.markat(QPointF(x, r.top() + 8).toPoint()) == key:
		mk = QPointF(x + 2, r.top() + 8).toPoint()
		break
check(mk is not None, "the ✎ of the day, found")
QTest.mouseClick(vp, L, NO, mk)
settle()
check(not panel.chipsof(key) and panel.studiesof(key), "a click on it hides its chips")
QTest.mouseClick(vp, L, NO, mk)
settle()
check(panel.chipsof(key), "another shows them again")
w.pending = {}

# ---- a study shown in its time frame; the right button on a row; studies to captures ----
g = shown(key, 15, None)
g = shown(key, 60, "hourly")
draw(g, 6)
w.savedrawings()
g = shown(key, 15, None)
check(w.tfofstudy(key, "hourly") == 60, "a study drawn on h1 is seen whole there")
w.pickstudy(key, "hourly")
settle()
check(w.datatf == 60 and w.studyshown() == "hourly", "picked, the chart goes to h1")
w.pickstudy(key, None)
settle()
menus = []
def fakeexec(m, at):
	menus.append([x.text() for x in m.actions()])
	pick = next((x for x in m.actions() if x.text() == menus_pick[0]), None)
	if pick is not None:
		pick.trigger()
menus_pick = ["New Study…"]
panel.popup = fakeexec
w.asklabel = lambda *a, **k: "fromrow"
it = panel.rows[("d", date(2026, 12, 3))]
panel.tree.scrollToItem(it)
settle()
panel.rowmenu(panel.tree.visualRect(panel.tree.indexFromItem(it)).center())
settle()
check(menus and "New Study…" in menus[-1] and w.datakey == ("d", date(2026, 12, 3)) and w.studyshown() == "fromrow",
	"the right button on a day: New Study… there: " + str(menus[-1]))
c = chipsnow()
menus_pick[0] = ""
panel.rowmenu(c["hourly"].center().toPoint())
check(menus[-1][:3] == ["Show hourly", "Rename…", "Remove hourly"], "on a chip: show, rename, remove it: " + str(menus[-1]))
w.pickstudy(key, "hourly")
settle()
n0 = len(w.journal.entries)
name = w.studytocapture()
check(name and len(w.journal.entries) == n0 + 1 and w.journal.find(name).title == "hourly", "Study to Capture: a capture titled hourly")
check(w.studytocapture() is None, "not twice")
w.askyes = lambda *a: True
names = w.studiestocaptures()
check(len(names) >= 1 and "hourly" not in [w.journal.find(n).title for n in names], "All Studies to Captures: the others: " + str(names))
check(w.datakey == key and w.studyshown() == "hourly", "and back where it was")
w.pending = {}

# ---- a study picked: the chart shows its times ----
g = shown(key, 15, "early")
y = g.T + g.ph / 2
it = LineShape(QPointF(g.X(1), y), QPointF(g.X(2), y), "#e53935", 2)
v.additem(it)
v.undo.push(AddCmd(v.scene(), it))
settle()
g = shown(key, 15, None)
w.showhours(key, 15, 10, 14)	# the afternoon
settle()
check(w.datageom.t0 >= 9.9, "shown from 10:00")
w.pickstudy(key, "early")
settle()
g = w.datageom
check(g.t0 <= 1 and g.vt1 >= 2 and g.vt1 - g.t0 < 6, "picked, its times are shown: " + str((g.t0, g.vt1)))
w.pending = {}

# ---- the Studies box: every row's chips shown or hidden, a row's ✎ flips it ----
check(panel.studiesbox.isChecked() and panel.chipsof(key), "Studies checked: the chips shown")
panel.studiesbox.setChecked(False)
check(not panel.chipsof(key) and panel.studiesof(key), "unchecked: hidden")
panel.togglestudies(key)
check(panel.chipsof(key) and panel.chipsflipped == {key}, "a row's ✎: shown there only")
check(mainwin.settings().value(dataview.STUDIESKEY) in (False, "false"), "kept for next time")
panel.studiesbox.setChecked(True)
check(panel.chipsof(key) and not panel.chipsflipped, "checked again: all shown, none flipped")

# ---- shift-click adds to the selection; ⌘A only what is in view; from one study to another ----
g = shown(key, 15, None)
w.pending = {}
w.datazooms.clear()
g = shown(key, 15, "sel")
a = draw(g, 2, "rect")
b = draw(g, 12, "rect")
v.scene().clearSelection()
vpv = v.viewport()
def at(it):
	r = it.rect()
	return v.mapFromScene(it.mapToScene(QPointF(r.center().x(), r.top())))	# on its edge
QTest.mouseClick(vpv, L, NO, at(a))
settle()
QTest.mouseClick(vpv, L, Qt.KeyboardModifier.ShiftModifier, at(b))
settle()
check(a.isSelected() and b.isSelected(), "shift-click adds a drawing to those selected")
QTest.mouseClick(vpv, L, Qt.KeyboardModifier.ShiftModifier, at(b))
settle()
check(a.isSelected() and b.isSelected(), "shift-click on one selected leaves them so")
w.showhours(key, 15, 1, 6)
settle()
v.scene().clearSelection()
w.selallact.trigger()
sel = [x.sceneBoundingRect().center().x() for x in v.scene().selectedItems()]
check(len(sel) == 1, "⌘A: only what is in view, not the box scrolled out of it: " + str(len(sel)))
w.fillstudies(m)
put = next(x.menu() for x in m.actions() if x.menu() is not None and "Selected" in x.text())
next(x for x in put.actions() if x.text() == "london").trigger()
settle()
got = sorted((s.get("study"), s["kind"]) for s in pend(key, 15) if s["kind"] == "rect" and s.get("study") in ("sel", "london"))
check(got == [("london", "rect"), ("sel", "rect")], "Put Selected In moves it from sel to london: " + str(got))
g = shown(key, 15, "sel")
check(len([x for x in v.shapes() if x.kind == "rect"]) == 1, "sel shown again: only the other one")
# the room past the last candle drawn, with candles after the now not drawn
# (Francisco, Dec 25: a study's chart cut at 08:48 kept its drawings there)
from util.drawing import cliprect
g = w.datageom
check(g.roomx() == g.L + g.pw, "candles to the edge: no room")
n = len(g.bars[0])
g.utcs = g.bars[0].astype(int)	# times the candles start at, as a lower time frame's chart has
g.upto = int(g.utcs[n // 2])
tt = (g.bars[0] - g.bars[5]) / g.unit
x = g.X(float(tt[n // 2 - 1]) + g.cw)
check(abs(g.roomx() - x) < 1e-6 and abs(w.chartroom() - x) < 1e-6, "after the now: from the last candle drawn")
it = LineShape(QPointF(x + 20, g.T + 50), QPointF(x + 60, g.T + 50), "#e53935", 2)
v.additem(it)
check(abs(cliprect(it).right() - x) < 1e-6, "a line drawn there: kept out of it")
v.scene().removeItem(it)
g.upto = g.utcs = None
# a margin: the view ends at vt1, the candles after it (there are) not drawn
# (Francisco, Dec 25: drawings after 09:22 of Mon 21 kept in it)
g.margin = (g.t1 - g.t0) / 4
g.vt1, g.t1 = g.t1 - g.margin, g.t1
check(abs(g.roomx() - g.X(g.vt1)) < 1e-6 and g.roomx() < g.L + g.pw, "with a margin, from its start: " + str((g.roomx(), g.X(g.vt1))))
w.pending = {}
print("ALL OK")
os._exit(0)
