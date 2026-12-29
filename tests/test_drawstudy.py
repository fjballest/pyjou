#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_drawstudy.py
# the study drawings go in when several are shown (Francisco, Dec 26):
# that of the drawings near the first one drawn, else a new one, anon;
# the one scrolled to after that; its chip marked; a study put into
# another. And text: label size and style, rectangles 14 bold, a double
# click on a text box opens its form, a click on it selected writes
# there with the caret shown, Edit All of a saved look.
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

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import m15
import mainwin
import sandbox  # noqa: F401 (settings and sockets of its own)
import dataview
dataview.GLOBALTF = 10 ** 9	# drawn on m15 as before the global study (see test_globalstudy)
from util import drawbar, drawing
from util.drawing import RectShape, TextShape
from util.viewer import TEXTHOLDMS, haslook

def settle():
	for _ in range(15):
		app.processEvents()
		time.sleep(0.02)

# ---- text: styles and sizes of labels ----
r = RectShape(QRectF(0, 0, 100, 40), "#000000", 2, label="FVG")
check(r.style == "bold" and r.font().bold() and not r.font().italic(), "a label bold, as before")
r.setprops({"style": "slant", "size": 20})
d = r.todict()
check(d["style"] == "slant" and d["size"] == 20, "its style and size kept: " + str(d))
u = drawing.fromdict(d)
check(u.style == "slant" and u.font().italic() and not u.font().bold() and u.font().pixelSize() == 20, "and read back")
old = drawing.fromdict({"kind": "line", "p1": [0, 0], "p2": [10, 0], "color": "#000000", "label": "x"})
check(old.style == "bold" and "style" not in old.todict(), "old labels bold, nothing more kept")
pos = drawing.LineShape(QPointF(0, 0), QPointF(40, 0), "#000000", 1.5, False, "dash", "IN", None, "above", "right", 12, True)
check(pos.style == "bold" and pos.extend == "across", "a line made with its arguments in order (trades.py) keeps them (the bug: a crash)")
f = drawing.fromdict({"kind": "fib", "p1": [0, 0], "p2": [10, 10], "right": 10, "levels": [0, 1], "color": "#000000"})
check(f.style == "normal" and not f.font().bold(), "fib levels plain, as before")
check(all(v["size"] == 14 and v["style"] == "bold" for v in drawing.RECTSETS.values()), "rectangle looks: labels 14, bold")
check("size" in drawbar.SHAPEKEYS["rect"] and "style" in drawbar.SHAPEKEYS["line"], "saved looks keep the label's size and style")

# m15 of a week
j = tempfile.mkdtemp()
src = tempfile.mkdtemp()
rng = np.random.default_rng(3)
rows = []
p = 1000.0
mon = date(2026, 11, 30)
for day in range(5):
	for k in range(92):
		t = int(m15.daystart([m15.Data.dayn(mon) + day])[0]) + k * 900
		o = p
		p = round(p + rng.normal(0, 2), 2)
		rows.append((t, o, max(o, p) + 1, min(o, p) - 1, p))
with open(os.path.join(src, "MNQ.m15.csv"), "w") as fd:
	fd.write("time,open,high,low,close\n")
	for row in rows:
		fd.write("%d,%g,%g,%g,%g\n" % row)
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))
day = date(2026, 12, 2)
key = ("d", day)

w = mainwin.MainWindow(j)
w.resize(1500, 850)
w.show()
w.setdatamode(True)
v = w.view

def shown(study=None):
	w.datatf = 15
	w.pickdata(key)
	w.datastudy = (key, study) if study else None
	w.datamore = None
	w.showdata(key, force=True)
	settle()
	return w.datageom

def draw(g, t, h=6):
	y = g.T + g.ph / 2
	it = RectShape(QRectF(QPointF(g.X(t), y - 20), QPointF(g.X(t + 0.25), y + 20)), "#2962ff", 2)
	v.additem(it)
	v.pushadd(it)
	settle()
	return it

def studies():
	return sorted((getattr(x, "study", None) or "") for x in v.shapes())

# ---- a day with no studies draws in a new one, anon ----
g = shown()
a = draw(g, 3)
check(a.study == "anon", "no studies on the day: drawn in anon: " + str(getattr(a, "study", None)))
v.undo.undo()
settle()

# a london study early, a nyam one late
g = shown("london")
draw(g, 3)
g = shown("nyam")
draw(g, 9)
check(w.chartstudies(*key) == ["london", "nyam"], "two studies")

# ---- all shown: the first drawing goes in the study of the ones near it ----
g = shown()
check(w.severalshown(), "all of a day with studies: several")
w.datadest = None
b = draw(g, 9.5)
check(b.study == "nyam" and w.drawstudy() == "nyam", "drawn by nyam's: in nyam, drawn in from now on: " + str(b.study))
check(w.studybtn.text() == "Study: all → nyam", "the button says where drawings go: " + w.studybtn.text())
check(w.datapanel.destat(key) == "nyam", "its chip marked")
c = draw(g, 3.5)
check(c.study == "london" and w.drawstudy() == "london", "drawn by london's: in london, whatever was drawn in (Dec 26): " + str(c.study))
v.undo.undo()
settle()

# ---- scrolled to london's: drawn there ----
w.showhours(key, 15, 2, 4.5)
settle()
check(w.drawstudy() == "london", "scrolled to london's drawings only: drawn in london")
w.datazooms.clear()
w.showdata(key, force=True)
settle()
mid = v.mapToScene(v.viewport().rect().center())
check(w.drawstudy() == w.neareststudy(mid), "both in view again: that of those nearest the middle (Dec 26): " + str(w.drawstudy()))

# ---- nothing near: a new study, anon ----
w.datadest = None
w.showhours(key, 15, 13.5, 16)
settle()
check(w.drawstudy() is None, "no drawings in view: not known yet")
e = draw(w.datageom, 14.5)
check(e.study == "anon" and w.drawstudy() == "anon", "drawn with none near: in a new study, anon: " + str(e.study))
w.savedrawings()
check("anon" in w.chartstudies(*key), "the day has it")
check(w.newanon(key) == "anon2", "the next one would be anon2")

# ---- several picked by shift-clicks: the new one joins them ----
w.datazooms.clear()
g = shown("london")
w.clickstudy(key, "nyam", True)
settle()
check(w.studiesshown() == ("london", "nyam"), "london and nyam shown")
w.datadest = None
w.showhours(key, 15, 15, 16.5)
settle()
x = draw(w.datageom, 16)
check(x.study in ("anon", "anon2"), "near anon (not shown) or none: a study of its own: " + str(x.study))
check(x.study in w.studiesshown(), "and it is shown with them: " + str(w.studiesshown()))
v.undo.undo()
settle()

# ---- a study put into another ----
w.datazooms.clear()
g = shown()
w.savedrawings()
n = w.mergestudy(key, "anon", "nyam")
settle()
check(n == 1 and "anon" not in w.chartstudies(*key) and w.studyshown() == "nyam", "anon put into nyam, nyam shown")
check(all(s == "nyam" for s in studies()), "its drawings are nyam's: " + str(studies()))
m = w.studymenu
w.fillstudies(m)
into = next(a.menu() for a in m.actions() if a.menu() is not None and a.text() == "Put nyam Into")
check([a.text() for a in into.actions()] == ["london"], "the Study menu puts it into the others")
w.pending = {}

# ---- text boxes: double click opens the form, a click when selected writes ----
g = shown()
t = TextShape(QPointF(g.L + g.pw / 2, g.T + g.ph / 3), "hello", "#000000", 14)
v.additem(t)
v.pushadd(t)
settle()
vp = v.viewport()
at = v.mapFromScene(t.mapToScene(t.boundingRect().center()))
forms = []
def closeform():
	dlg = getattr(v, "shapedlg", None)
	if dlg is not None and dlg.isVisible():
		forms.append(type(dlg).__name__)
		dlg.reject()
QTimer.singleShot(300, closeform)
QTest.mouseDClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
settle()
check(forms == ["TextDialog"] and not t.editing(), "a double click on a text box opens its form: " + str(forms))
v.scene().clearSelection()
t.setSelected(True)
QTest.qWait(500)	# not a double click
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
settle()
check(not t.editing() and t.isSelected(), "a click on it selected does not write in it (Dec 26): " + str((t.editing(), t.isSelected())))
QTest.qWait(500)
QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
QTest.qWait(TEXTHOLDMS + 200)
QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
settle()
check(t.editing() and not t.textCursor().hasSelection(), "the button held on it writes in it, where held")
cr = t.caretrect()
check(cr.width() > 0 and cr.height() > 0 and t.boundingRect().contains(cr.center()), "its caret is drawn, in it: " + str(cr))
c = t.textCursor()
c.movePosition(c.MoveOperation.End)
t.setTextCursor(c)
end = t.caretrect()
c.movePosition(c.MoveOperation.Start)
t.setTextCursor(c)
check(t.caretrect().x() < end.x(), "at the start left of at the end")
over = RectShape(t.sceneBoundingRect(), "#e53935", 2.0)	# another drawing over the text
v.additem(over)
left = v.mapFromScene(t.mapToScene(QPointF(t.boundingRect().left() + 3, t.boundingRect().center().y())))
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, left)
settle()
check(t.editing() and t.textCursor().position() == 0, "a click in it, over another drawing: the caret goes there: "
	+ str(t.textCursor().position()))
c = t.textCursor()
c.movePosition(c.MoveOperation.End)
t.setTextCursor(c)
QTest.keyClick(vp, Qt.Key.Key_Escape)
settle()
check(not t.editing(), "Esc ends the writing")
v.scene().removeItem(over)
v.scene().clearSelection()
t.setSelected(True)
QTest.qWait(500)
QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
QTest.qWait(TEXTHOLDMS + 200)
QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
settle()
check(t.editing(), "held again: written")
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at + QPoint(0, 120))
settle()
check(not t.editing(), "a click outside ends the writing")
v.commitedit()
new = TextShape(QPointF(10, 10), "", "#000000", 14)
v.additem(new)
new.startedit()
check(new.caretrect().height() > 0, "an empty one shows its caret too")
v.scene().removeItem(new)

# ---- Edit All: the drawings with a saved look given it as edited ----
look = {"color": "#33af58", "width": 2.0, "label": "BRK", "align": "center", "labelcolor": "#000000"}
r1 = RectShape(QRectF(g.L + 20, g.T + 20, 60, 30), "#33af58", 2.0, label="BRK", labelcolor="#000000")
r2 = RectShape(QRectF(g.L + 120, g.T + 20, 60, 30), "#e53935", 2.0, label="BRK", labelcolor="#000000")
for it in (r1, r2):
	v.additem(it)
	v.pushadd(it)
check(haslook(r1, look) and not haslook(r2, look), "a drawing has a look when it has all of it")
new = dict(look, label="BRK2", size=18.0, style="slant")
check(v.applylook("rect", look, new) == 1 and r1.label == "BRK2" and r1.size == 18 and r1.style == "slant"
	and r2.label == "BRK", "Edit All changes those with the look only")
v.undo.undo()
check(r1.label == "BRK", "in one undo step")
bar = w.drawbar
drawbar.saveshape("rect", "brk", look)
def editform():
	dlg = bar.saveddlg
	dlg.select("brk")
	def change():
		f = bar.shapedlg
		f.label.setText("Break")
		f.accept()
	QTimer.singleShot(200, change)
	dlg.editall()
	dlg.accept()
if True:
	QTimer.singleShot(200, editform)
	bar.editsaved("rect")
	settle()
	check(r1.label == "Break" and r2.label == "BRK", "Edit All… in Edit Saved: the drawing with that look changed too")
# ---- Edit All reaches every day: the journal's files and what isn't saved ----
import json
w.savedrawings()
other = ("d", date(2026, 12, 3))
w.pickdata(other)
settle()
g = w.datageom
r3 = RectShape(QRectF(g.L + 20, g.T + 20, 60, 30), "#33af58", 2.0, label="BRK", labelcolor="#000000")
v.additem(r3)
v.pushadd(r3)
settle()
w.savedrawings()
path = w.data.drawpath(*other)
check(any(sh.get("label") == "BRK" for sh in json.load(open(path, encoding="utf-8"))["shapes"]), "a BRK box saved on another day")
w.pickdata(key)
settle()
look2 = dict(look, label="Nowhere")
n = w.relookall("rect", look2, dict(look2, label="BRK3"))
saved = json.load(open(path, encoding="utf-8"))["shapes"]
check(n == 0 and not any(sh.get("label") == "BRK3" for sh in saved), "a look no drawing has changes none")
n = w.relookall("rect", look, dict(look, label="BRK3", style="slant"))
saved = json.load(open(path, encoding="utf-8"))["shapes"]
check(n >= 1 and any(sh.get("label") == "BRK3" and sh.get("style") == "slant" for sh in saved),
	"Edit All gives the new look to the day not shown, in its file: " + str(n))
w.pickdata(other)
settle()
check(any(getattr(x, "label", "") == "BRK3" for x in v.shapes()), "and it shows so")

# ---- the context menu says the study and the time frame drawn on ----
it = next(x for x in v.shapes() if getattr(x, "label", "") == "BRK3")
info = w.drawinginfo(it)
check(info[1] == "Drawn on: " + m15.tfname(w.datashowntf) and info[0].startswith("Study: "), "its study and TF: " + str(info))
it.owner = mainwin.DRAWPFX + "w:2026-11-30:1"
drawn = w.drawinginfo(it)[1]
here = m15.tfname(w.datashowntf)
check(drawn[0] == f"Drawn on: {m15.tfname(1)} (its week), Move Here ({here})", "one of its week's, on m1: " + str(drawn))
was = it.study
drawn[1]()
if w.datashowntf >= dataview.GLOBALTF:
	check(it.owner == w.globalowner(it, w.datashowntf) and it.study == dataview.GLOBALSTUDY,
		"Move Here makes it global on m15 and above, as if drawn here (Francisco, Dec 27)")
else:
	check(it.owner == w.drawkey(("w", date(2026, 11, 30)), w.datashowntf), "Move Here: of its week, in this time frame")
check(w.drawinginfo(it)[1] == "Drawn on: " + here + " (its week)", "drawn here now, still its week's")
v.undo.undo()
check(it.owner == mainwin.DRAWPFX + "w:2026-11-30:1" and it.study == was, "undone")
it.owner = None

# ---- m1 to m5 share, but a fib or line only when big enough there ----
class Slots:	# a chart whose candles are 4 pixels apart
	def slot(self):
		return 4.0
gs = Slots()
short = {"kind": "line", "p1": [0, 0], "p2": [8, 50]}
check(not dataview.bigenough(short, gs) and not dataview.bigenough({**short, "extend": "across"}, gs),
	"a line over 2 candles doesn't show, extended neither (Dec 27)")
check(dataview.bigenough({**short, "p2": [12, 50]}, gs), "over 3 candles it does")
fib = {"kind": "fib", "p1": [0, 0], "p2": [40, 20], "levels": [0, 0.5, 0.618, 1]}
check(not dataview.bigenough(fib, gs) and dataview.bigenough({**fib, "p2": [40, 60]}, gs),
	"a fib with its levels a pixel or two apart doesn't show; 7 apart it does")
check(dataview.bigenough({"kind": "circle", "p1": [0, 0], "p2": [1, 1]}, gs), "other drawings always do")
check(not dataview.bigenough({"kind": "rect", "rect": [0, 0, 8, 5]}, gs) and dataview.bigenough({"kind": "rect", "rect": [0, 0, 12, 5]}, gs),
	"a box over 3 candles at least")

# ---- grips: a tip each, and drawn bigger under the mouse ----
def painted(img):
	"""the pixels painted in img"""
	a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())
	return int(np.count_nonzero(a[:, 3:img.width() * 4:4]))
check(set(dataview.GRIPTIPS) == set(dataview.GRIPLOOKS), "every grip has a tip")
w.showhot("fit")
check(v.pixitem.hot == "fit", "the grip under the mouse is hot, its tip shown")
w.showhot(None)
check(v.pixitem.hot is None, "and no more when it leaves")

# ---- a shift-click out of all: none only when there are drawings of none ----
w.pickdata(key)
settle()
w.pickstudy(key, None)
settle()
w.clickstudy(key, "london", True)
settle()
shown = w.studiesshown()
check(isinstance(shown, tuple) and "london" not in shown and (dataview.NOSTUDY in shown) == w.hasnostudy(*key),
	"london out of all: the others, none only if it has some: " + str(shown) + " " + str(w.hasnostudy(*key)))
check("none" not in w.studybtn.text() or w.hasnostudy(*key), "the button: " + w.studybtn.text())
img = QImage(w.datageom.L + w.datageom.pw + 120, w.datageom.T + w.datageom.ph + 60, QImage.Format.Format_ARGB32)
for name in dataview.GRIPLOOKS:
	box, shots = [], []
	for hot in (False, True):
		img.fill(0)
		p = QPainter(img)
		dataview.paintgrip(p, w.datageom, name, hot)
		p.end()
		box.append(painted(img))
		shots.append(img.copy())
	if name in dataview.BUTTONS or name in dataview.TITLEKEYS:	# a key of a box: lit, as big
		check(box[1] == box[0] and shots[1] != shots[0], f"button {name} lit when hot: {box}")
	else:
		check(box[1] > box[0], f"grip {name} bigger when hot: {box}")
print("ALL OK")
