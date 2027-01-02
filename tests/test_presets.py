#
# headless tests of the fib levels, rectangles, lines and circles saved by
# name in the drawing menus: QT_QPA_PLATFORM=offscreen python3 tests/test_presets.py
#
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()

from PySide6.QtCore import QEvent, QPoint, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QCursor, QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QGraphicsScene, QMessageBox

from util import drawbar
from util import drawing
from util import viewer
import mainwin
from util import ocrworker
import sandbox
from util.drawing import CircleShape, FibShape, LineShape, RectShape

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

d = tempfile.mkdtemp()
img = QImage(1600, 900, QImage.Format.Format_RGB32)
img.fill(QColor(240, 240, 230))
img.save(os.path.join(d, "day261013.png"))
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])
warned = []
QMessageBox.warning = staticmethod(lambda *a, **k: warned.append(a[2]))
asked, answers = [], []	# the answers to give to the questions, No when none is left
QMessageBox.question = staticmethod(lambda *a, **k: asked.append(a[2]) or
	(answers.pop(0) if answers else QMessageBox.StandardButton.No))
app = QApplication(sys.argv)
w = mainwin.MainWindow(d)
w.resize(1500, 950)
w.show()
QTest.qWaitForWindowExposed(w)
v, vp, bar = w.view, w.view.viewport(), w.drawbar

def later(fn):
	"""run fn on the next dialog opened, then close it with fn's answer"""
	def f():
		dl = QApplication.activeModalWidget()
		if dl is None:
			QTimer.singleShot(30, f)
			return
		fn(dl)
	QTimer.singleShot(30, f)

def drag(a, b):
	QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, a)
	for k in range(1, 6):
		QTest.mouseMove(vp, a + (b - a) * k / 5)
	QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, b)
	app.processEvents()

def newshape(kind, a, b):
	"""draw one with the tool chosen, and return it"""
	before = set(v.shapes())
	drag(a, b)
	new = [s for s in v.shapes() if s not in before and isinstance(s, kind)]
	check(len(new) == 1, "drawn")
	return new[0]

def menu(kind):
	return [a.text() for a in bar.toolacts[kind].menu().actions() if a.text()]

# fibs: Clear unchecks all the levels; a name keeps them in the menu
def fibform(dl):
	dl.clear()
	check(not any(c.isChecked() for c in dl.checks), "Clear unchecks every level")
	dl.edits[0].setText("0.5")
	dl.edits[0].textEdited.emit("0.5")
	dl.edits[1].setText("0.705")
	dl.edits[1].textEdited.emit("0.705")
	dl.namebox.setText(" Mine ")
	dl.accept()
later(fibform)
bar.setfib("Custom")
check(bar.fibname == "Mine" and v.fiblevels == [0.5, 0.705], "the levels named are used")
check("Mine: 0.5 0.705" in menu("fib") and drawbar.savedfibs()["Mine"]["levels"] == [0.5, 0.705], "and saved in the menu")
bar.setfib("OTE")
bar.setfib("Mine")
check(v.fiblevels == [0.5, 0.705] and bar.fibacts["Mine"].isChecked(), "picked again from the menu")
def taken(dl):
	dl.namebox.setText("OTE")
	dl.accept()
	check(dl.isVisible() and asked and "OTE" in asked[-1], "a name in the menu asks to replace it; No keeps the form")
	dl.namebox.setText("Custom")
	dl.accept()
	check(dl.isVisible() and warned and "Custom" in warned[-1], "Custom is never a name")
	dl.reject()
later(taken)
bar.setfib("Custom")
def replaceote(dl):
	for c, e in zip(dl.checks, dl.edits):
		c.setChecked(e.text() in ("0.5", "0.79"))
	dl.namebox.setText("OTE")
	answers.append(QMessageBox.StandardButton.Yes)
	dl.accept()
later(replaceote)
bar.setfib("Custom")
check(bar.fibsets()["OTE"]["levels"] == [0.5, 0.79] and "OTE" not in drawbar.savedfibs(), "Yes replaces the built-in set")
drawbar.setedited("fib", {})
bar.mkfibmenu()
bar.setfib("Mine")

# a double click on a fib opens its levels, checked, and changes them
from util.drawing import FibShape
from PySide6.QtCore import QPointF
w.toolacts["select"].trigger()
fib = FibShape(v.mapToScene(QPoint(300, 500)), v.mapToScene(QPoint(500, 700)), [0, 0.5, 1], "#000000", 2)
v.additem(fib)
seen = {}
def fiblevels(dl):
	seen["on"] = [e.text() for c, e in zip(dl.checks, dl.edits) if c.isChecked()]
	seen["title"] = dl.windowTitle()
	for c, e in zip(dl.checks, dl.edits):
		if e.text() == "0.5":
			c.setChecked(False)
		if e.text() == "0.705":
			c.setChecked(True)
	dl.diagbox.setChecked(True)
	seen["live"] = (list(fib.levels), fib.diagonal)
	dl.accept()
later(fiblevels)
QTest.mouseDClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, v.mapFromScene(QPointF((fib.xs()[0] + fib.xs()[1]) / 2, fib.ys()[1][1])))
check(seen.get("on") == ["0", "0.5", "1"] and seen.get("title") == "Fib Levels", "the form shows its levels checked")
check(fib.levels == [0, 0.705, 1] and fib.diagonal, "and changes them")
v.undo.undo()
check(fib.levels == [0, 0.5, 1] and not fib.diagonal, "undo puts them back")
check(seen.get("live") == ([0, 0.705, 1], True), "the fib shows the levels as they are edited")
def fibcancel(dl):
	for c, e in zip(dl.checks, dl.edits):
		if e.text() == "0.5":
			c.setChecked(False)
	seen["live"] = list(fib.levels)
	dl.reject()
later(fibcancel)
v.editfib(fib)
check(seen["live"] == [0, 1] and fib.levels == [0, 0.5, 1] and v.undo.canRedo(), "and Cancel puts them back, with nothing to undo")
fib.setSelected(True)
def custom(dl):
	for c, e in zip(dl.checks, dl.edits):
		c.setChecked(e.text() in ("0", "0.25", "1"))
	seen["live"] = list(fib.levels)
	dl.reject()
later(custom)
bar.setfib("Custom")
check(seen["live"] == [0, 0.25, 1] and fib.levels == [0, 0.5, 1], "Custom shows its levels on the fibs selected, and Cancel puts them back")
fib.setSelected(False)
v.scene().removeItem(fib)

# a rectangle saved with a name, from its form
w.toolacts["rect"].trigger()
drag(QPoint(200, 200), QPoint(400, 300))
r = [s for s in v.shapes() if isinstance(s, RectShape)][-1]
def rectform(dl):
	dl.fillbox.setChecked(True)
	dl.label.setText("OB")
	dl.namebox.setText("OB")
	dl.accept()
later(rectform)
v.editshape(r)
check("OB" in menu("rect") and drawbar.savedshapes("rect")["OB"]["label"] == "OB", "a rectangle saved by name")
r.setSelected(True)
v.settool("select")
bar.setshape("rect", "OB")
check(v.tool == "rect", "picking a look in the tool's menu takes that tool, though a rectangle is selected")
r.setSelected(False)
r2 = newshape(RectShape, QPoint(500, 200), QPoint(700, 300))
check(r2 is not r and r2.label == "OB" and r2.fill, "new rectangles look like it")

# colors show on the drawing as they are picked, and Cancel puts them back
ln = LineShape(v.mapToScene(QPoint(300, 400)), v.mapToScene(QPoint(500, 420)), "#000000", 2)
v.additem(ln)
def pickred(dl):
	dl.setCurrentColor(QColor("#ff0000"))
	seen["live"] = ln.color
	dl.reject()
def lineform(dl):
	later(pickred)
	dl.color.click()
	seen["after"] = ln.color
	dl.width.setCurrentIndex(dl.width.findData(5.0))
	seen["width"] = ln.width
	dl.reject()
later(lineform)
v.editshape(ln)
check(seen["live"] == "#ff0000" and seen["after"] == "#000000", "a line shows the color picked, and Cancel puts it back")
check(seen["width"] == 5.0 and ln.width == 2, "and its width while the form is open")
ln.setSelected(True)
def pickblue(dl):
	dl.setCurrentColor(QColor("#0000ff"))
	seen["live"] = ln.color
	dl.accept()
later(pickblue)
bar.othercolor()
check(seen["live"] == "#0000ff" and ln.color == "#0000ff", "the bar's color shows on the selection, and OK keeps it")
v.undo.undo()
check(ln.color == "#000000", "in one undo step")
v.scene().removeItem(ln)

# lines, arrows and circles too
w.setcolor("#1e63d6")
w.toolacts["line"].trigger()
drag(QPoint(200, 500), QPoint(500, 500))
ln = [s for s in v.shapes() if isinstance(s, LineShape)][-1]
def lineform(dl):
	dl.label.setText("PDH")
	dl.dash.setCurrentIndex(dl.dash.findData("dash"))
	dl.namebox.setText("PDH")
	dl.accept()
later(lineform)
v.editshape(ln)
check("PDH" in menu("line") and drawbar.savedshapes("line")["PDH"]["dash"] == "dash", "a line saved by name")
w.setcolor("#e53935")
bar.setshape("line", "PDH")
check(v.tool == "line", "picking it takes the line tool")
l2 = newshape(LineShape, QPoint(200, 600), QPoint(500, 600))
check(l2.label == "PDH" and l2.dash == "dash" and l2.color == "#1e63d6", "new lines look like it")
bar.setshape("line", "Plain")
l3 = newshape(LineShape, QPoint(200, 420), QPoint(500, 420))
check(l3.label == "" and l3.color == "#e53935", "Plain draws with the color chosen")
w.toolacts["circle"].trigger()
drag(QPoint(800, 300), QPoint(900, 380))
c = [s for s in v.shapes() if isinstance(s, CircleShape)][-1]
def circleform(dl):
	dl.namebox.setText("Zone")
	dl.accept()
later(circleform)
v.editshape(c)
check("Zone" in menu("circle") and "Zone" not in menu("line"), "circles have their own")

# editing the saved ones: rename and remove; they are kept sorted by name
drawbar.saveshape("line", "EQH", {"color": "#000000", "width": 1.0, "dash": "dot"})
bar.remakemenu("line")
check(menu("line").index("EQH") < menu("line").index("PDH"), "sorted by name, not in the order saved")
def edit(dl):
	check(dl.names() == ["EQH", "PDH"], "the saved ones listed, sorted")
	check(not any(b.text() in ("Up", "Down") for b in dl.findChildren(drawbar.QPushButton)), "no Up and Down")
	dl.select("PDH")
	dl.list.currentItem().setText("ABC")	# renamed in place, to its place by name
	check(dl.names() == ["ABC", "EQH"], "renamed, and sorted again")
	dl.list.item(dl.nbuiltin).setText("PDL")
	check(dl.names() == ["EQH", "PDL"], "renamed again")
	dl.select("EQH")
	dl.list.currentItem().setText("PDL")
	check(dl.names() == ["EQH", "PDL"] and "PDL" in asked[-1], "a name already there asks; No keeps both")
	dl.select("EQH")
	dl.remove()
	dl.accept()
later(edit)
bar.editsaved("line")
check(list(drawbar.savedshapes("line")) == ["PDL"] and "PDL" in menu("line") and "PDH" not in menu("line")
	and "EQH" not in menu("line"), "renamed and removed")
drawbar.saveshape("line", "EQH", {"color": "#000000", "width": 1.0, "dash": "dot"})
bar.remakemenu("line")
def replacing(dl):
	dl.select("EQH")
	answers.append(QMessageBox.StandardButton.Yes)
	dl.list.currentItem().setText("PDL")
	check(dl.names() == ["PDL"], "Yes replaces the one with that name")
	dl.accept()
later(replacing)
bar.editsaved("line")
check(drawbar.savedshapes("line")["PDL"]["dash"] == "dot" and "EQH" not in menu("line"), "the renamed one kept under it")
drawbar.saveshape("line", "PDL", {"color": "#000000", "width": 2.0, "dash": "solid", "label": "PDH"})
# Edit… changes a saved one with its form
def editline(dl):
	dl.list.setCurrentRow(0)
	def form(f):
		check(not f.namebox.isVisibleTo(f) and f.extend is not None, "the line form, without Save as")
		f.dash.setCurrentIndex(f.dash.findData("dot"))
		f.extend.setCurrentIndex(f.extend.findData("across"))
		f.accept()
	later(form)
	dl.edit()
	dl.accept()
later(editline)
bar.editsaved("line")
pdl = drawbar.savedshapes("line")["PDL"]
check(pdl["dash"] == "dot" and pdl["extend"] == "across" and pdl["label"] == "PDH", "the saved line changed, its label kept")
def editfiblevels(dl):
	check(dl.list.item(0).text() == "OTE (built-in)" and dl.names() == ["Mine"], "the built-in sets listed first, then the saved")
	dl.select("Mine")
	def form(f):
		check(not f.namerow.isVisibleTo(f) and [e.text() for c, e in zip(f.checks, f.edits) if c.isChecked()] == ["0.5", "0.705"],
			"the fib form with its levels, without a name")
		for c, e in zip(f.checks, f.edits):
			if e.text() == "0.79":
				c.setChecked(True)
		f.accept()
	later(form)
	dl.edit()
	dl.accept()
later(editfiblevels)
bar.setfib("Mine")
bar.editsaved("fib")
check(drawbar.savedfibs()["Mine"]["levels"] == [0.5, 0.705, 0.79] and v.fiblevels == [0.5, 0.705, 0.79],
	"a level added to the saved fib, and drawn with it as it is in use")
def editfibs(dl):
	dl.remove()
	dl.accept()
later(editfibs)
bar.editsaved("fib")
check(drawbar.savedfibs() == {} and not any(t.startswith("Mine") for t in menu("fib")) and bar.fibname == "OTE",
	"the fib levels removed; back to OTE")

# the width and style of a saved fib, and editing a built-in set and look
drawbar.savefib("Mine", [0, 0.5, 1], False)
bar.mkfibmenu()
def fibwidth(dl):
	dl.select("Mine")
	def form(f):
		check(f.width is not None and f.dash is not None, "the saved fib's form has Width and Style")
		f.width.setCurrentIndex(f.width.findData(3.0))
		f.dash.setCurrentIndex(f.dash.findData("dash"))
		check(f.color is not None, "and Color")
		f.color.setcolor("#1e63d6")
		f.color.picked.emit()
		f.accept()
	later(form)
	dl.edit()
	dl.accept()
later(fibwidth)
bar.editsaved("fib")
check(drawbar.savedfibs()["Mine"].get("width") == 3.0 and drawbar.savedfibs()["Mine"].get("dash") == "dash",
	"a saved fib keeps its width and style")
bar.setfib("Mine")
w.toolacts["fib"].trigger()
before = set(v.shapes())
drag(QPoint(300, 300), QPoint(400, 400))
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(600, 400))
QTest.qWait(QApplication.doubleClickInterval() + 100)
nf = [s for s in v.shapes() if s not in before and isinstance(s, FibShape)]
check(drawbar.savedfibs()["Mine"].get("color") == "#1e63d6", "a saved fib keeps its color")
check(len(nf) == 1 and nf[0].width == 3.0 and nf[0].dash == "dash" and nf[0].color == "#1e63d6", "fibs drawn with it have them")
v.scene().removeItem(nf[0])
def editote(dl):
	dl.select("OTE")
	def form(f):
		for c, e in zip(f.checks, f.edits):
			if e.text() == "0.5":
				c.setChecked(False)
		f.accept()
	later(form)
	dl.edit()
	dl.accept()
later(editote)
bar.editsaved("fib")
check(bar.fibsets()["OTE"]["levels"] == [0.62, 0.705, 0.79] and any(t.startswith("OTE: 0.62") for t in menu("fib")),
	"a built-in fib set edited")
def resetote(dl):
	dl.select("OTE")
	dl.remove()
	check(dl.list.count() == len(drawing.FIBSETS) + 1, "Remove does not take a built-in one out")
	dl.accept()
later(resetote)
bar.editsaved("fib")
check(bar.fibsets()["OTE"]["levels"] == list(drawing.FIBSETS["OTE"]), "and Remove puts it back as it came")
def editfvg(dl):
	dl.select("FVG")
	def form(f):
		f.label.setText("GAP")
		f.accept()
	later(form)
	dl.edit()
	dl.accept()
later(editfvg)
bar.editsaved("rect")
check(bar.shapesets("rect")["FVG"]["label"] == "GAP" and drawing.RECTSETS["FVG"]["label"] == "FVG", "a built-in rectangle look edited")
bar.setshape("rect", "FVG")
check(v.rectpreset["label"] == "GAP", "and drawn as edited")
drawbar.setedited("rect", {})
drawbar.setedited("fib", {})
drawbar.setsaved("fib", {})
bar.mkfibmenu()
bar.remakemenu("rect")
bar.setshape("rect", "Plain")
bar.setfib("OTE")
# From 2: the fib lines start at the second point
from util.drawing import fromdict
from PySide6.QtCore import QRectF
from PySide6.QtGui import QContextMenuEvent
w.toolacts["select"].trigger()
fib = FibShape(v.mapToScene(QPoint(300, 500)), v.mapToScene(QPoint(500, 700)), [0, 0.5, 1], "#000000", 2,
	right=v.mapToScene(QPoint(800, 0)).x())
v.additem(fib)
check(abs(fib.xs()[0] - fib.p1.x()) < 0.01, "the lines start at the first point")
def from2form(dl):
	check(dl.from2box.text() == "From 2" and not dl.from2box.isChecked(), "the fib form has From 2, off")
	dl.from2box.setChecked(True)
	seen["live"] = fib.xs()[0]
	dl.accept()
later(from2form)
v.editfib(fib)
check(abs(seen["live"] - fib.p2.x()) < 0.01 and fib.from2 and abs(fib.xs()[0] - fib.p2.x()) < 0.01,
	"From 2 starts them at the second point, shown while editing")
g = fromdict(fib.todict())
check(g.from2 and fromdict({**fib.todict(), "from2": False}).from2 is False, "and it is saved with the drawing")
v.undo.undo()
check(not fib.from2, "undo puts it back")

# width and line style in the fib and rectangle forms, shown while open
def fibstyle(dl):
	dl.width.setCurrentIndex(dl.width.findData(5.0))
	dl.dash.setCurrentIndex(dl.dash.findData("dot"))
	dl.color.setcolor("#ff0000")
	dl.color.picked.emit()
	seen["live"] = (fib.width, fib.dash, fib.color)
	dl.accept()
later(fibstyle)
v.editfib(fib)
check(seen["live"] == (5.0, "dot", "#ff0000") and (fib.width, fib.dash, fib.color) == (5.0, "dot", "#ff0000")
	and fib.levels == [0, 0.5, 1], "the fib form sets its width, style and color")
v.undo.undo()
check((fib.width, fib.dash, fib.color) == (2, "solid", "#000000"), "undo puts them back")

# Extend right in the form of a fib drawn, shown while open, one undo step
def fibextend(dl):
	check(dl.extendbox is not None and not dl.extendbox.isChecked(), "the fib form has Extend right, off")
	dl.extendbox.setChecked(True)
	seen["live"] = fib.extend
	dl.accept()
later(fibextend)
right = fib.xs()[1]
v.editfib(fib)
check(seen["live"] and fib.extend and fib.xs()[1] > right + 1, "Extend right takes the lines to the right edge")
check(fromdict(fib.todict()).extend, "and it is saved with the drawing")
def fibunextend(dl):
	check(dl.extendbox.isChecked(), "on, when the fib is extended")
	dl.extendbox.setChecked(False)
	dl.accept()
later(fibunextend)
v.editfib(fib)
check(not fib.extend and abs(fib.xs()[1] - max(fib.p1.x(), fib.p2.x())) < 0.01, "off, they end at its rightmost point")
v.undo.undo()
v.undo.undo()
check(not fib.extend and abs(fib.xs()[1] - right) < 0.01, "undo puts it back")

# the levels at the left, and their size, from the form; kept with the drawing
def fiblabels(dl):
	check(dl.labelat.currentData() == "right" and dl.size.currentData() == float(fib.size), "the form shows the labels' side and size")
	dl.labelat.setCurrentIndex(dl.labelat.findData("left"))
	dl.size.setCurrentIndex(dl.size.findData(22.0))
	seen["live"] = (fib.labelat, fib.size)
	dl.accept()
later(fiblabels)
v.editfib(fib)
left, right = fib.xs()
h = 30
check(seen["live"] == ("left", 22.0) and fib.labelat == "left" and fib.size == 22.0, "the form puts the levels at the left, bigger")
check(fib.labelrect(left, right, 0, h).right() < left and fib.boundingRect().left() < left - fib.labelwidth(),
	"before the left end of the lines")
g = fromdict(fib.todict())
check(g.labelat == "left" and g.size == 22.0 and "labelat" not in FibShape(fib.p1, fib.p2, [0, 1], "#000", 1).todict(),
	"saved with the drawing, only when at the left")
v.undo.undo()
check(fib.labelat == "right" and fib.labelrect(left, right, 0, h).left() > right, "undo puts them at the right again")
from util.drawbar import fibpreset, fibstyle
check(fibstyle(fibpreset({"levels": [0, 1], "labelat": "left", "size": 20})) == {"labelat": "left", "size": 20.0},
	"a fib set keeps the side and size of its levels")

# a text label at each level, after it at the right, before it at the
# left; the texts in the middle that overlap others are not drawn
# (Francisco, Dec 29 2026)
def fibtext(dl):
	check(dl.label is not None and dl.label.text() == "", "the fib form has a Text field, empty")
	dl.label.setText("london")
	seen["live"] = fib.label
	dl.accept()
later(fibtext)
w0 = fib.labelwidth()
v.editfib(fib)
check(seen["live"] == "london" and fib.label == "london", "the form sets the fib's label, shown while open")
check(fib.leveltext(0.5) == "0.5 london" and fib.labelwidth() > w0, "it goes after the level at the right")
fib.labelat = "left"
check(fib.leveltext(0.5) == "london 0.5", "and before it at the left")
fib.labelat = "right"
check(fromdict(fib.todict()).label == "london" and "label" not in FibShape(fib.p1, fib.p2, [0, 1], "#000", 1).todict(),
	"saved with the drawing, only when it has one")
v.undo.undo()
check(fib.label == "" and fib.leveltext(0.5) == "0.5", "undo takes it away")
check(fibstyle(fibpreset({"levels": [0, 1], "label": "OTE"})) == {"label": "OTE"}, "a fib set keeps its label")
near = FibShape(QPointF(0, 0), QPointF(100, 100), [0, 0.05, 0.1, 0.3, 0.35, 0.7, 0.95, 1], "#000", 1)
shown = [l for l, _ in near.shownys(20)]
check(shown == [1, 0.7, 0.35, 0], "overlapping texts in the middle are hidden, the top and bottom ones kept")
ys = [y for _, y in near.shownys(20)]
check(all(b - a >= 20 for a, b in zip(ys, ys[1:])), "none of those shown overlap")
check([l for l, _ in near.shownys(4)] == [1, 0.95, 0.7, 0.35, 0.3, 0.1, 0.05, 0], "all shown when they fit")
check(len(FibShape(QPointF(0, 0), QPointF(100, 1), [0, 1], "#000", 1).shownys(20)) == 2, "two levels always shown")

# only the fib's own set is checked in its menu: the label counts, and
# of several that fit, the one with most of its look (Francisco, Jan 2 2027)
from util.drawbar import fibsetof
ce = FibShape(QPointF(0, 0), QPointF(100, 100), [0.5], "#000000", 1, label="WICK")
sets = {"CE": fibpreset({"levels": [0.5]}), "H1 WICK CE": fibpreset({"levels": [0.5], "label": "WICK", "color": "#000000"}),
	"H4 WICK CE": fibpreset({"levels": [0.5], "label": "WICK", "color": "#ff0000"}),
	"WICK": fibpreset({"levels": [0.5], "label": "WICK"})}
check(fibsetof(sets, [ce]) == "H1 WICK CE", "a labelled fib: the set with its label and color, not CE")
ce.label = ""
check(fibsetof(sets, [ce]) == "CE", "without a label: CE")
ce.levels = [0.62]
check(fibsetof(sets, [ce]) is None and fibsetof(sets, []) is None, "none when none fits")
rs = RectShape(QRectF(v.mapToScene(QPoint(200, 200)), v.mapToScene(QPoint(400, 300))), "#ff0000", 2)
v.additem(rs)
def rectstyle(dl):
	dl.width.setCurrentIndex(dl.width.findData(3.0))
	dl.dash.setCurrentIndex(dl.dash.findData("dash"))
	seen["live"] = (rs.width, rs.dash)
	dl.accept()
later(rectstyle)
v.editshape(rs)
check(seen["live"] == (3.0, "dash") and (rs.width, rs.dash) == (3.0, "dash"), "the rectangle form sets its width and style")
v.undo.undo()
check((rs.width, rs.dash) == (2, "solid"), "undo puts them back")
v.scene().removeItem(rs)

# the right button on a drawing: its configurations, to change it to one
def popup(pick):
	def f():
		m = QApplication.activePopupWidget()
		if m is None:
			QTimer.singleShot(30, f)
			return
		seen["menu"] = [(x.text(), x.isChecked()) for x in m.actions() if x.text()]
		hit = [x for x in m.actions() if x.text().startswith(pick)]
		m.close()
		if hit:
			hit[0].trigger()
	QTimer.singleShot(30, f)
def rightclick(it, at):
	popup_at = v.mapFromScene(at)
	ev = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, popup_at, v.viewport().mapToGlobal(popup_at))
	QApplication.sendEvent(v.viewport(), ev)
v.scene().clearSelection()
popup("Quadrants")
rightclick(fib, QPointF((fib.xs()[0] + fib.xs()[1]) / 2, fib.ys()[1][1]))
check(fib.isSelected() and ("Quadrants: 0 0.25 0.5 0.75 1", False) in seen["menu"], "the fib's menu lists the fib sets")
check(fib.levels == [0, 0.25, 0.5, 0.75, 1], "and picking one changes its levels")
v.undo.undo()
check(fib.levels == [0, 0.5, 1], "in one undo step")
rect = RectShape(QRectF(v.mapToScene(QPoint(200, 200)), v.mapToScene(QPoint(400, 300))), "#ff0000", 2)
v.additem(rect)
popup("FVG")
rightclick(rect, rect.rect().topLeft() + QPointF(1, 30))
names = [n for n, _ in seen["menu"]]
check(rect.isSelected() and not fib.isSelected() and "BRK" in names and "FVG" in names, "a rectangle's menu lists its looks")
check(rect.label == "FVG" and rect.fill == "#ff9800", "and picking one changes it")
popup("BRK")
rightclick(rect, rect.rect().topLeft() + QPointF(1, 30))
check(("FVG", True) in seen["menu"], "the one it has is checked")
v.scene().removeItem(rect)
v.scene().removeItem(fib)

# names sorted by their letters, case and punctuation ignored; the
# Save as box lists those in the menu, to pick one to replace
for n in ("b-two", "A one", "_c", "B.One"):
	drawbar.saveshape("arrow", n, {"color": "#000000", "width": 1.0})
check(list(drawbar.savedshapes("arrow")) == ["A one", "B.One", "b-two", "_c"], "sorted, case and punctuation ignored")
check(list(json.loads(drawbar.fibsettings().value("savedarrows"))) == ["A one", "B.One", "b-two", "_c"], "and saved so")
drawbar.savefib("zz", [0, 1], False)
drawbar.savefib("Aa", [0, 1], False)
check(list(drawbar.savedfibs())[:2] == ["Aa", "zz"], "fib sets sorted too")
def namelist(dl):
	check(dl.namebox.names() == sorted(dl.namebox.names(), key=viewer.namekey) and "B.One" in dl.namebox.names()
		and dl.namebox.text() == "", "the Save as list has the names in the menu, sorted, and starts empty")
	dl.namebox.setCurrentIndex(dl.namebox.names().index("B.One"))
	check(dl.name() == "B.One", "picking one gives its name")
	dl.reject()
arr = LineShape(v.mapToScene(QPoint(100, 100)), v.mapToScene(QPoint(300, 100)), "#ff0000", 2, True)
v.additem(arr)
later(namelist)
v.editshape(arr)
v.scene().removeItem(arr)
def fibnames(dl):
	check("Aa" in dl.namebox.names() and "OTE" in dl.namebox.names(), "the fib form lists the sets")
	dl.reject()
later(fibnames)
bar.setfib("Custom")

# the wheel on a tool's button: its looks in a list centered on it, the
# one in use lit on the button; the wheel turns them through that row,
# round and round, the list staying put; Enter or a click picks, and space
# or the mouse leaving closes it
from PySide6.QtCore import QPointF
from PySide6.QtGui import QMouseEvent, QWheelEvent
S = drawbar.WHEELSTEP	# the wheel for one look
def wheelev(w, dy, ph=Qt.ScrollPhase.NoScrollPhase, px=False, p=None):
	"""the wheel at global point p (w's center), given to w"""
	g = p if p is not None else w.mapToGlobal(w.rect().center())
	pix = QPoint(0, dy) if px else QPoint()
	ev = QWheelEvent(QPointF(w.mapFromGlobal(g)), QPointF(g), pix, QPoint(0, dy if not px else dy // 2),
		Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, ph, False)
	app.sendEvent(w, ev)
	app.processEvents()
def wheel(w, dy):
	wheelev(w, dy)
def wp():
	return bar.wheelpick
def lit():
	return bar.wheelpick.lit() if bar.wheelpick else None
def move(w, p):
	ev = QMouseEvent(QEvent.Type.MouseMove, QPointF(w.mapFromGlobal(p)), QPointF(p), Qt.MouseButton.NoButton,
		Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
	app.sendEvent(w, ev)
	app.processEvents()
looks = [n for n in ["Plain"] + list(bar.shapesets("rect"))]
def look(n):
	return bar.shapeacts["rect"][n]
bar.setshape("rect", "Plain")
v.settool("select")
b = bar.widgetForAction(bar.toolacts["rect"])
wheel(b, -S)
m = wp().menu
check(m.isVisible() and lit() is look("Plain"), "the rect looks, the one in use lit")
check(bool(m.windowFlags() & Qt.WindowType.WindowTransparentForInput),
	"its window takes no mouse from macOS (it would stop a Magic Mouse's scroll); Qt gives it the mouse")
c = b.mapToGlobal(b.rect().center())
r = m.actionGeometry(m.activeAction())
h = r.height()
check(abs(m.mapToGlobal(r.center()).y() - c.y()) <= h // 2 + 1, "the one lit on the button (or nearest, by the screen's edge)")
at, row = m.pos(), m.activeAction()
wheel(m, -S)
check(lit() is look(looks[1]) and m.activeAction() is row and m.pos() == at,
	"the wheel down turns the next one into that row; the list stays (macOS stops a Magic Mouse's scroll when it moves)")
wheel(m, -S // 2)
wheel(m, -S // 2)
wheel(m, S)
check(lit() is look(looks[1]) and m.activeAction() is row, "a notch at a time, up and down")
for _ in range(len(looks) - 1):
	wheel(m, -S)
check(lit() is look("Plain"), "round and round")
wheel(m, S)
check(lit() is look(looks[-1]), "the other way too")
QTest.keyClick(m, Qt.Key.Key_Space)
app.processEvents()
check(wp() is None and bar.shapenames["rect"] == "Plain" and v.tool == "select", "space closes it, picking nothing")
pos = QCursor.pos()
wheel(b, -S)
m = wp().menu
wheel(m, -S)
wheel(m, -S)
check(QCursor.pos() == pos, "the mouse is not moved (it would need Accessibility on macOS)")
QTest.keyClick(m, Qt.Key.Key_Return)
app.processEvents()
check(wp() is None and bar.shapenames["rect"] == looks[2] and v.tool == "rect", "Enter picks it, and its tool")
bar.setshape("rect", "Plain")
v.settool("select")
wheel(b, -S)
m = wp().menu
wheel(m, -S)
other = [x for x in m.actions() if x is not m.activeAction()][0]
QTest.mouseClick(m, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, m.actionGeometry(other).center())
app.processEvents()
check(wp() is None and bar.shapenames["rect"] == looks[1], "a click picks the one lit")
# moves while the wheel turns, and of a mouse standing still, light nothing
v.settool("select")
wheel(b, -S)
m = wp().menu
wheel(m, -S)
first = m.mapToGlobal(m.actionGeometry(m.actions()[0]).center())
move(m, first)
check(lit() is look(looks[2]), "moves while the wheel turns leave the one lit (a Magic Mouse drifts)")
quiet, drawbar.QUIET = drawbar.QUIET, 0
for _ in range(10):
	move(m, QCursor.pos())
check(lit() is look(looks[2]), "moves of a mouse standing still leave the one lit")
move(m, first)
check(m.activeAction() is m.actions()[0], "a real move lights the row under it")
move(m, m.geometry().bottomRight() + QPoint(20, 20))
check(wp() is None and bar.shapenames["rect"] == looks[1], "the mouse leaving it closes it, picking nothing")
drawbar.QUIET = quiet
# a Magic Mouse or trackpad: the rest of its scroll goes to the window
# where it began; its pixels, a row a look, one an event; its coasting
# moves nothing; and after it closed, the rest of a scroll opens nothing
bar.setshape("rect", "Plain")
wheelev(b, -2, Qt.ScrollPhase.ScrollBegin, px=True)
m = wp().menu
check(m.isVisible() and lit() is look("Plain"), "a scroll that begins on the button opens it")
h = m.actionGeometry(m.actions()[0]).height()
win = b.window().windowHandle()
ev = QWheelEvent(QPointF(b.mapTo(b.window(), b.rect().center())), QPointF(c), QPoint(0, -h), QPoint(0, -h // 2),
	Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.ScrollUpdate, False)
app.sendEvent(win, ev)
app.processEvents()
check(lit() is look(looks[1]), "the scroll goes on from the button's window, a row of pixels a look")
wheelev(m, -(h // 2 + 1), Qt.ScrollPhase.ScrollUpdate, px=True)
wheelev(m, -(h // 2 + 1), Qt.ScrollPhase.ScrollUpdate, px=True)
check(lit() is look(looks[2]), "half rows add up")
wheelev(m, -h * 5, Qt.ScrollPhase.ScrollUpdate, px=True)
check(lit() is look(looks[3]), "a fast swipe moves one look an event, skipping none")
for _ in range(5):
	wheelev(m, -h * 2, Qt.ScrollPhase.ScrollMomentum, px=True)
check(lit() is look(looks[3]), "its coasting moves nothing")
QTest.keyClick(m, Qt.Key.Key_Space)
app.processEvents()
for ph in (Qt.ScrollPhase.ScrollUpdate, Qt.ScrollPhase.ScrollMomentum, Qt.ScrollPhase.ScrollEnd):
	wheelev(b, -h, ph, px=True)
check(wp() is None and QApplication.activePopupWidget() is None, "the rest of the scroll, once it closed, opens nothing")
wheelev(b, 0, Qt.ScrollPhase.ScrollBegin, px=True)
wheelev(b, -h, Qt.ScrollPhase.ScrollUpdate, px=True)
check(wp() is not None, "a new scroll opens it again")
wp().menu.close()
app.processEvents()
# by the top of the screen the list is lower: never moved after it shows
# (that stops a Magic Mouse's scroll), the row on the button is lit, with
# the one in use in it
bar.setshape("rect", "MB")
real = drawbar.QMenu.popup
moves = []
def popup(self, p, *a):
	real(self, p + QPoint(0, 2 * h), *a)	# as popup keeping it on the screen
	moves.append(self.pos())
drawbar.QMenu.popup = popup
wheel(b, -S)
drawbar.QMenu.popup = real
m = wp().menu
r = m.actionGeometry(m.activeAction())
check(m.pos() == moves[-1] and lit() is look("MB") and abs(m.mapToGlobal(r.center()).y() - c.y()) <= h // 2 + 1,
	"lower by the screen's top: not moved, the row on the button lit with the one in use")
row = m.activeAction()
wheel(m, -S)
check(lit() is look(looks[looks.index("MB") + 1]) and m.activeAction() is row and m.pos() == moves[-1],
	"and turns from there, not moved")
m.close()
app.processEvents()
bar.setshape("rect", "Plain")
v.settool("select")
# a new scroll that macOS sends to the button of the last one opens the
# looks of the tool under the mouse
fb = bar.widgetForAction(bar.toolacts["fib"])
wheelev(fb, 0, Qt.ScrollPhase.ScrollBegin, px=True, p=c)
wheelev(fb, -h, Qt.ScrollPhase.ScrollUpdate, px=True, p=c)
check(wp() is not None and lit() in bar.shapeacts["rect"].values(), "the looks of the tool under the mouse")
wp().menu.close()
app.processEvents()
# the tools at the mouse (space): the wheel on them too
bar.quick(QPoint(400, 400))
app.processEvents()
q = bar.quickbar
wheel(q.tools.widgetForAction(bar.toolacts["rect"]), -S)
m = wp().menu
check(m.isVisible() and lit() is look("Plain"), "the wheel on the tools at the mouse")
QTest.keyClick(m, Qt.Key.Key_Space)
app.processEvents()
check(wp() is None and bar.quickbar is q and q.isVisible(), "space closes it, back to the tools at the mouse")
QTest.keyClick(q, Qt.Key.Key_Space)
app.processEvents()
check(bar.quickbar is None, "and space again closes those")
bar.quick(QPoint(400, 400))
app.processEvents()
q = bar.quickbar
wheel(q.tools.widgetForAction(bar.toolacts["rect"]), -S)
m = wp().menu
wheel(m, -S)
QTest.keyClick(m, Qt.Key.Key_Return)
app.processEvents()
check(bar.shapenames["rect"] == looks[1] and v.tool == "rect" and bar.quickbar is None, "Enter picks there too, and they go")
# a click elsewhere closes the list, and the tools at the mouse, and does nothing else
v.settool("select")
n = len(v.shapes())
bar.quick(QPoint(400, 400))
app.processEvents()
q = bar.quickbar
wheel(q.tools.widgetForAction(bar.toolacts["rect"]), -S)
m = wp().menu
wheel(m, -S)
far = vp.mapToGlobal(QPoint(1200, 700))
QTest.mouseClick(m, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, m.mapFromGlobal(far))
app.processEvents()
check(wp() is None and bar.quickbar is None, "a click elsewhere closes the list and the tools at the mouse")
check(bar.shapenames["rect"] == looks[1] and v.tool == "select" and len(v.shapes()) == n, "and picks or draws nothing")
wheel(b, -S)
m = wp().menu
QTest.mouseClick(m, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, m.mapFromGlobal(far))
app.processEvents()
check(wp() is None and bar.shapenames["rect"] == looks[1] and len(v.shapes()) == n, "the same from the bar")
bar.quick(QPoint(400, 400))
app.processEvents()
fm = bar.toolacts["fib"].menu()
fm.popup(QPoint(420, 420))
app.processEvents()
QTest.mouseClick(fm, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, fm.mapFromGlobal(far))
app.processEvents()
check(not fm.isVisible() and bar.quickbar is None, "a click out of a menu of the tools at the mouse closes both")
# fibs too; tools without looks have none
bar.setfib("OTE")
v.settool("select")
wheel(bar.widgetForAction(bar.toolacts["fib"]), -S)
m = wp().menu
check(lit() is bar.fibacts["OTE"], "the fib sets, the one in use lit")
wheel(m, -S)
QTest.keyClick(m, Qt.Key.Key_Return)
app.processEvents()
check(bar.fibname == "Quadrants" and v.tool == "fib", "Enter picks it")
wheel(bar.widgetForAction(bar.toolacts["select"]), -S)
check(wp() is None and QApplication.activePopupWidget() is None, "no list for a tool without looks")
v.settool("select")

# text boxes: their looks in the Text menu, built-in note, plain and
# bigblue; a look's form (Look… on its menu) saves one by name
check(menu("text")[1:4] == ["note", "plain", "bigblue"], "the built-in text looks")
bar.setshape("text", "bigblue")
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(300, 500))
app.processEvents()
t = [i for i in v.shapes() if isinstance(i, drawing.TextShape)][-1]
check((t.color, t.size, t.border, t.bg) == ("#1e63d6", 18, True, "#ffffff"), "a text drawn with bigblue")
t.clearFocus()
app.processEvents()
d = t.todict()
u = drawing.fromdict(d)
check((u.style, u.border, u.bg, u.size) == (t.style, t.border, t.bg, t.size), "its look saved and read back")
old = drawing.fromdict({"kind": "text", "pos": [0, 0], "text": "x", "color": "#000000", "size": 18})
check(old.border and old.bg == drawing.TEXTBG and old.style == "normal", "old text boxes as they were")
def textform(dl):
	dl.textstyle.setCurrentIndex(dl.textstyle.findData("boldslant"))
	dl.border.setChecked(False)
	dl.hasbg.setChecked(False)
	dl.namebox.setText("Loud")
	dl.accept()
later(textform)
v.editshape(t)
check(t.style == "boldslant" and not t.border and t.bg == "" and t.font().bold() and t.font().italic(),
	"the text form changes it")
check(drawbar.savedshapes("text")["Loud"] == {"color": "#1e63d6", "size": 18.0, "style": "boldslant", "border": False, "bg": "",
	"alpha": drawing.TEXTALPHA},
	"and keeps its look under a name")
check("Loud" in menu("text"), "in the Text menu")
v.undo.undo()
check(t.style == "normal" and t.border and t.bg == "#ffffff", "undo puts it back")
pm = drawbar.QMenu()
bar.presetmenu(pm, "text", [t])
names = [a.text() for a in pm.actions() if a.text()]
check(names[0] == "Look…" and "plain" in names and "Loud" in names, "its right click menu: Look… and the looks")
next(a for a in pm.actions() if a.text() == "plain").trigger()
check(not t.border and t.bg == "", "picking one there changes it")
v.scene().removeItem(t)

# the fill of text boxes, ellipses and rectangles can be made more or less
# see-through, the fill alone; left alone, the form keeps it as it was
t = drawing.TextShape(v.mapToScene(QPoint(300, 500)), "see", "#000000", 14)
v.additem(t)
check(t.alpha == drawing.TEXTALPHA, "a text box's background as opaque as before")
later(lambda dl: dl.accept())
v.editshape(t)
check(t.alpha == drawing.TEXTALPHA, "its form, left alone, keeps its transparency")
def seethrough(dl):
	dl.alpha.setValue(50)
	seen["live"] = t.alpha
	dl.accept()
later(seethrough)
v.editshape(t)
check(seen["live"] == t.alpha == 128, "the text form sets how see-through its background is: " + str(t.alpha))
u = drawing.fromdict(t.todict())
check(u.alpha == 128, "and it is saved")
v.scene().removeItem(t)
c = drawing.CircleShape(QRectF(0, 0, 100, 60), "#000000", 2)
check(c.fill is None and "fill" not in c.todict(), "an ellipse without a fill, by default")
old = drawing.fromdict({"kind": "circle", "rect": [0, 0, 100, 60], "color": "#000000", "width": 2})
check(old.fill is None and old.alpha == drawing.FILLALPHA, "old ellipses read as they were")
v.additem(c)
def fillit(dl):
	dl.fillbox.setChecked(True)
	dl.alpha.setValue(80)
	dl.accept()
later(fillit)
v.editshape(c)
check(c.fill == "#000000" and c.alpha == 51 and c.color == "#000000", "the ellipse form fills it, see-through")
u = drawing.fromdict(c.todict())
check((u.fill, u.alpha) == ("#000000", 51), "and it is saved")
check(c.contains(c.rect().center()), "a filled ellipse is picked by its inside too")
v.scene().removeItem(c)
def pixels(it, at):
	"""it drawn alone on white: the colors of the scene points at"""
	sc = QGraphicsScene(0, 0, 200, 120)
	sc.addItem(it)
	im = QImage(200, 120, QImage.Format.Format_ARGB32)
	im.fill(QColor("#ffffff"))
	p = QPainter(im)
	sc.render(p)
	p.end()
	sc.removeItem(it)
	return [im.pixelColor(int(x), int(y)) for x, y in at]
for alpha in (51, 200):
	e = drawing.CircleShape(QRectF(20, 20, 160, 80), "#000000", 4, fill="#ff0000", alpha=alpha)
	inside, edge = pixels(e, ((100, 60), (100, 20)))
	check(inside.red() == 255 and abs(inside.green() - (255 - alpha)) <= 2, f"the fill as see-through as {alpha}: {inside.name()}")
	check(edge.name() == "#000000", "and the border as solid as ever")

# ---- Edit Looks: many looks at once, and the drawings with them ----
dl = drawbar.SavedDialog("line", (), w)
check(all(l.wordWrap() for l in dl.findChildren(drawbar.QLabel)), "the Edit Saved text in lines, not a wide form")
dl.deleteLater()
drawbar.saveshape("line", "Brown", {"color": "#8d6e63", "width": 2.0, "size": 14.0, "label": "x"})
bl = LineShape(v.mapToScene(QPoint(300, 600)), v.mapToScene(QPoint(500, 620)), "#8d6e63", 2.0, label="x")
bl.size = 14.0
other = LineShape(v.mapToScene(QPoint(300, 700)), v.mapToScene(QPoint(500, 720)), "#000000", 2.0)
for it in (bl, other):
	v.additem(it)
done = bar.applylooks([("line", "Brown", False), ("rect", "BRK", True), ("fib", "OTE", True)],
	{"size": 20.0, "width": 3.0, "border": False}, True)
check(len(done) == 3, "three looks changed: " + str(len(done)))
brown = drawbar.savedshapes("line")["Brown"]
check(brown["size"] == 20.0 and brown["width"] == 3.0 and "border" not in brown and brown["label"] == "x",
	"a saved line look gets size and width, not a text box's frame: " + str(brown))
brk = bar.shapesets("rect")["BRK"]
check(brk["size"] == 20.0 and brk["width"] == 3.0 and drawing.RECTSETS["BRK"]["size"] == 14, "a built-in one edited: " + str(brk))
ote = bar.fibsets()["OTE"]
check(ote["width"] == 3.0 and ote["size"] == 20.0 and ote["levels"] == list(drawing.FIBSETS["OTE"]), "a fib set too, its levels kept")
check(bl.size == 20.0 and bl.width == 3.0 and other.width == 2.0, "the drawing with the look changed, the other not")
v.undo.undo()
check(bl.size == 14.0, "which can be undone")
def looksform(dl):
	dl.check("text")
	c, box = dl.fields["size"]
	c.setChecked(True)
	box.setCurrentIndex(box.findData(22.0))
	dl.accept()
later(looksform)
bar.looksact.trigger()
check(drawbar.savedshapes("text")["Loud"]["size"] == 22.0 and bar.shapesets("text")["note"]["size"] == 22.0,
	"the form: all the text looks, saved and built-in, get size 22")
check(drawbar.savedshapes("line")["Brown"]["size"] == 20.0, "the others not")
fib = FibShape(v.mapToScene(QPoint(600, 300)), v.mapToScene(QPoint(800, 500)), list(drawing.FIBSETS["OTE"]), "#000000", 1.0)
v.additem(fib)
def applyform(dl):
	dl.check("line")	# Line checked whole: every line, whatever its look
	dl.check("fib")
	c, box = dl.fields["size"]
	c.setChecked(True)
	box.setCurrentIndex(box.findData(12.0))
	dl.drawingsbox.setChecked(True)
	dl.applybtn.click()
	got.append((bl.size, other.size, fib.size, dl.isVisible()))
	box.setCurrentIndex(box.findData(16.0))
	dl.applybtn.click()
	got.append((bl.size, other.size, fib.size))
	dl.reject()
got = []
later(applyform)
bar.looksact.trigger()
check(got[0] == (12.0, 12.0, 12.0, True), "Apply: every line and fib, of a look or none, gets 12, the form stays: " + str(got))
check(got[1] == (16.0, 16.0, 16.0) and drawbar.savedshapes("line")["Brown"]["size"] == 16.0,
	"Apply again: 16, and Cancel after it keeps what was applied: " + str(got))
v.scene().removeItem(fib)
green = LineShape(v.mapToScene(QPoint(300, 800)), v.mapToScene(QPoint(500, 820)), "#2e7d32", 3.0, label="x")
v.additem(green)
bar.applylooks([("line", "Brown", False)], {"size": 18.0}, True)
check(green.size == 18.0 and green.color == "#2e7d32" and other.size == 16.0,
	"a look's drawings go by its label, even changed by hand, and get only what was checked")
v.scene().removeItem(green)
check(w.looksact in [a for m in w.menuBar().actions() if m.menu() for a in m.menu().actions()], "in the Edit menu")
for it in (bl, other):
	v.scene().removeItem(it)

w.pending = {}
w.close()
print("ALL OK")
