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

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import m15
import mainwin
import sandbox  # noqa: F401 (settings and sockets of its own)
import dataview
from util import drawbar, drawing
from util.drawing import RectShape, TextShape
from util.viewer import haslook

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

# ---- a day with no studies draws with none, as before ----
g = shown()
a = draw(g, 3)
check(not getattr(a, "study", None) and not w.chartstudies(*key), "no studies on the day: drawn with none")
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
check(c.study == "nyam", "the next ones go there too, near london's or not")
v.undo.undo()
settle()

# ---- scrolled to london's: drawn there ----
w.showhours(key, 15, 2, 4.5)
settle()
check(w.drawstudy() == "london", "scrolled to london's drawings only: drawn in london")
w.datazooms.clear()
w.showdata(key, force=True)
settle()
check(w.drawstudy() == "london", "both in view again: it stays")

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
check(t.editing() and not t.textCursor().hasSelection(), "a click on it selected writes in it, where clicked")
cr = t.caretrect()
check(cr.width() > 0 and cr.height() > 0 and t.boundingRect().contains(cr.center()), "its caret is drawn, in it: " + str(cr))
c = t.textCursor()
c.movePosition(c.MoveOperation.End)
t.setTextCursor(c)
end = t.caretrect()
c.movePosition(c.MoveOperation.Start)
t.setTextCursor(c)
check(t.caretrect().x() < end.x(), "at the start left of at the end")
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
print("ALL OK")
