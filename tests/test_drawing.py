#
# headless tests of the drawings: QT_QPA_PLATFORM=offscreen python3 tests/test_drawing.py
#
import json
import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from util import drawbar
from util.drawing import DRAWCOLOR
import journal
import mainwin
from util import viewer
from util import ocrworker
import sandbox
from util.drawing import CircleShape, LineShape, PencilShape, TextShape

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

d = tempfile.mkdtemp()
for i, n in enumerate(["day261012.png", "day261013.png"]):
	img = QImage(1600, 900, QImage.Format.Format_RGB32)
	img.fill(QColor(240, 240 - 40 * i, 230))
	img.save(os.path.join(d, n))
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

app = QApplication(sys.argv)
w = mainwin.MainWindow(d)
w.resize(1500, 950)
w.show()
QTest.qWaitForWindowExposed(w)
v = w.view
vp = v.viewport()
check(w.current.name == "day261013.png" and v.hasimage(), "image shown")
check((v.color, v.width, v.textsize) == ("#000000", 2.0, 14), "the tools start black, 2 px, text 14")
check(w.drawbar.widthbox.currentData() == 2.0 and w.drawbar.sizebox.currentData() == 14.0, "and the bar says so")
mark = lambda: w.items["day261013.png"].text(0).endswith("✎")
check(not mark(), "no mark without notes or drawings")

def drag(a, b):
	QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, a)
	for k in range(1, 6):
		QTest.mouseMove(vp, a + (b - a) * k / 5)
	QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, b)
	app.processEvents()

def kinds():
	return [s.kind for s in v.shapes()]

w.toolacts["arrow"].trigger()
check(v.tool == "arrow", "arrow tool")
drag(QPoint(100, 100), QPoint(400, 250))
check(kinds() == ["arrow"], "an arrow drawn")
a = v.shapes()[0].todict()
p1 = v.mapToScene(QPoint(100, 100))
check(abs(a["p1"][0] - p1.x()) < 1 and abs(a["p1"][1] - p1.y()) < 1, "in image coordinates")
w.toolacts["line"].trigger()
drag(QPoint(500, 300), QPoint(700, 300))
w.toolacts["circle"].trigger()
drag(QPoint(200, 350), QPoint(320, 430))
drag(QPoint(600, 600), QPoint(601, 601))
check(kinds() == ["arrow", "line", "circle"], "a line and a circle; a click draws nothing")
w.setcolor("#1e63d6")
w.toolacts["text"].trigger()
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(800, 150))
t = [s for s in v.shapes() if isinstance(s, TextShape)][0]
check(t.editing() and v.tool == "select", "text box being written")
QTest.keyClicks(vp, "EQH sweep")
QTest.keyClick(vp, Qt.Key.Key_Left)	# in the text, not to the previous image
check(w.current.name == "day261013.png", "arrows move in the text while writing")
v.commitedit()
check(t.toPlainText() == "EQH sweep" and t.color == "#1e63d6" and not t.editing(), "text written in blue")
check(v.undo.count() == 4, "four undo steps: " + str(v.undo.count()))

v.undo.undo()
check(kinds() == ["arrow", "line", "circle"], "undo the text")
v.undo.redo()
check(kinds()[-1] == "text", "redo the text")
v.undo.undo(); v.undo.undo()
check(kinds() == ["arrow", "line"], "undo the circle")
v.undo.redo()
check(kinds() == ["arrow", "line", "circle"], "redo the circle")
v.undo.redo()
check(kinds() == ["arrow", "line", "circle", "text"], "redo the text again")

# select and move the line
w.toolacts["select"].trigger()
line = [s for s in v.shapes() if s.kind == "line"][0]
mid = QPoint(600, 300)
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, mid)
check(line.isSelected() and w.delact.isEnabled(), "click selects the line")
before = line.todict()
drag(mid, QPoint(600, 400))
after = line.todict()
dy = v.mapToScene(QPoint(600, 400)).y() - v.mapToScene(mid).y()
check(abs(after["p1"][1] - before["p1"][1] - dy) < 1.5, "drag moves it")
v.undo.undo()
check(abs(line.todict()["p1"][1] - before["p1"][1]) < 0.1, "undo the move")
v.undo.redo()
# color of the selection
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(600, 400))
w.setcolor("#2e7d32")
check(line.color == "#2e7d32", "recolor the selection")
v.undo.undo()
check(line.color == DRAWCOLOR, "undo the color")
v.setwidth(8.0)
check(line.width == 8.0, "new width for the selection")
# delete
QTest.keyClick(vp, Qt.Key.Key_Delete)
check("line" not in kinds(), "Del deletes the selection")
v.undo.undo()
check("line" in kinds(), "undo the delete")
# the ends of a line selected can be dragged; the corners of a circle too
line.setSelected(True)
end = v.mapFromScene(line.handles()[1])
check(v.handleat(end) == (line, 1), "the handle at the end of the line selected")
img = v.grab().toImage()
c = img.pixelColor(end.x() + 2, end.y() + 2)
check(c.red() > 200 and c.green() > 200 and c.blue() > 200, "the handle is drawn")
start = line.handles()[0]
drag(end, QPoint(760, 200))
h = line.handles()
check(abs(h[1].x() - v.mapToScene(QPoint(760, 200)).x()) < 1 and abs(h[1].y() - v.mapToScene(QPoint(760, 200)).y()) < 1
	and abs(h[0].x() - start.x()) < 0.1 and abs(h[0].y() - start.y()) < 0.1, "dragging it moves that end only")
check(line.isSelected(), "still selected")
v.undo.undo()
check(abs(line.handles()[1].x() - v.mapToScene(end).x()) < 1, "undo the reshape")
v.undo.redo()
check(abs(line.handles()[1].y() - v.mapToScene(QPoint(760, 200)).y()) < 1, "redo it")
end = v.mapFromScene(line.handles()[1])
a = v.mapFromScene(line.handles()[0])
from PySide6.QtGui import QMouseEvent
from PySide6.QtCore import QEvent, QPointF
def move(p, mods):
	app.sendEvent(vp, QMouseEvent(QEvent.Type.MouseMove, QPointF(p), QPointF(vp.mapToGlobal(p)), Qt.MouseButton.NoButton,
		Qt.MouseButton.LeftButton, mods))
QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, end)
move(QPoint(end.x() + 40, a.y() + 15), Qt.KeyboardModifier.ShiftModifier)
QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(end.x() + 40, a.y() + 15))
h = line.handles()
check(abs(h[1].y() - h[0].y()) < 0.1, "with shift the end stays level with the other")
v.undo.undo()
circle = [s for s in v.shapes() if s.kind == "circle"][0]
v.scene().clearSelection()
circle.setSelected(True)
r0 = circle.mapRectToScene(circle.rect())
check(v.handleat(end) is None, "only the handles of what is selected")
check(len(circle.handles()) == 3, "an ellipse has its center and the ends of two radii as points")
br = v.mapFromScene(circle.handles()[1])
drag(br, br + QPoint(50, 30))
r1 = circle.mapRectToScene(circle.rect())
check(abs(r1.center().x() - r0.center().x()) < 0.1 and abs(r1.height() - r0.height()) < 0.1
	and r1.width() > r0.width() + 30, "the end of its radius across changes that radius only")
check(mark(), "drawings put the mark in the list")
v.undo.undo()
v.scene().clearSelection()
# a rectangle: the middle of a side moves just that side; shift keeps a corner level or plumb
from util.drawing import RectShape, LineShape, fromdict
from PySide6.QtCore import QRectF, QTimer
box = RectShape(QRectF(300, 300, 200, 100), "#000000", 2)
v.additem(box)
box.setSelected(True)
right = v.mapFromScene(box.handles()[5])
check(v.handleat(right) == (box, 5), "a handle in the middle of the right side")
drag(right, right + QPoint(80, 40))
r = box.mapRectToScene(box.rect())
check(r.top() == 300 and r.bottom() == 400 and r.left() == 300 and r.right() > 560, "the right side moves, the top and bottom stay")
corner = v.mapFromScene(box.handles()[2])
QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, corner)
move(corner + QPoint(60, 15), Qt.KeyboardModifier.ShiftModifier)
QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, corner + QPoint(60, 15))
r2 = box.mapRectToScene(box.rect())
check(r2.bottom() == 400 and r2.right() > r.right() + 30, "with shift a corner moved mostly across keeps its height")
v.undo.undo(); v.undo.undo()
check(box.mapRectToScene(box.rect()) == QRectF(300, 300, 200, 100), "undo both")
v.scene().removeItem(box)
# a line can extend across the image
sr = v.scene().sceneRect()	# the image's: the view's is moved a moment by a spring back past an edge (overdrag)
hl = LineShape(QPointF(400, 200), QPointF(600, 200), "#000000", 2, extend=True)
v.additem(hl)
e = hl.drawn()
check(abs(min(e.x1(), e.x2()) - sr.left()) < 0.1 and abs(max(e.x1(), e.x2()) - sr.right()) < 0.1 and e.y1() == 200,
	"a horizontal line extended goes from the left edge to the right one")
vl = LineShape(QPointF(500, 300), QPointF(500, 400), "#000000", 2, extend=True)
v.additem(vl)
e = vl.drawn()
check(abs(min(e.y1(), e.y2()) - sr.top()) < 0.1 and abs(max(e.y1(), e.y2()) - sr.bottom()) < 0.1, "a vertical one from top to bottom")
vl.setPos(100, 0)
check(abs(vl.mapToScene(vl.drawn().p1()).x() - 600) < 0.1 and vl.boundingRect().height() >= sr.height(), "moved, it still spans the image")
dd = hl.todict()
check(dd.get("extend") == "across" and fromdict(dd).extend == "across", "kept when saved")
check(fromdict(dict(dd, extend=True)).extend == "across", "extend saved as true (older files) is across")
check(LineShape(QPointF(0, 0), QPointF(5, 5), "#000000", 2, extend="bad").extend == "", "an unknown extend is none")
# before goes left (up for a vertical line), after right (down), whichever its first point
for p1, p2 in ((QPointF(400, 200), QPointF(600, 200)), (QPointF(600, 200), QPointF(400, 200))):
	bl = LineShape(p1, p2, "#000000", 2, extend="before")
	v.additem(bl)
	e = bl.drawn()
	check(abs(min(e.x1(), e.x2()) - sr.left()) < 0.1 and max(e.x1(), e.x2()) == 600, "before: to the left edge only")
	bl.setprops({"extend": "after"})
	e = bl.drawn()
	check(min(e.x1(), e.x2()) == 400 and abs(max(e.x1(), e.x2()) - sr.right()) < 0.1, "after: to the right edge only")
	v.scene().removeItem(bl)
for p1, p2 in ((QPointF(500, 300), QPointF(500, 400)), (QPointF(500, 400), QPointF(500, 300))):
	bl = LineShape(p1, p2, "#000000", 2, extend="before")
	v.additem(bl)
	e = bl.drawn()
	check(abs(min(e.y1(), e.y2()) - sr.top()) < 0.1 and max(e.y1(), e.y2()) == 400, "before: a vertical one up to the top")
	bl.setprops({"extend": "after"})
	e = bl.drawn()
	check(min(e.y1(), e.y2()) == 300 and abs(max(e.y1(), e.y2()) - sr.bottom()) < 0.1, "after: down to the bottom")
	v.scene().removeItem(bl)
# End Extension Here: an extended line or fib stops at a point past its points
from PySide6.QtWidgets import QMenu
from util.drawing import FibShape
import dataview
sl = LineShape(QPointF(400, 250), QPointF(600, 250), "#000000", 2, extend="across")
v.additem(sl)
check(sl.stopat(QPointF(500, 250)) is None, "no stop between its points")
m = QMenu()
check(v.endmenu(m, sl, QPointF(700, 250)) and [a.text() for a in m.actions()] == ["End Extension Here"],
	"past them, its menu ends it there")
m.actions()[0].trigger()
e = sl.drawn()
check(abs(min(e.x1(), e.x2()) - sr.left()) < 0.1 and abs(max(e.x1(), e.x2()) - 700) < 0.1,
	"it stops there, and still goes to the other edge")
check(sl.endlabel() is False and sl.extended(), "still extended")
v.setstops(sl, sl.stopat(QPointF(300, 260)), "End extension")
e = sl.drawn()
check(abs(min(e.x1(), e.x2()) - 300) < 0.1 and abs(max(e.x1(), e.x2()) - 700) < 0.1, "one stop on each side, on the line")
v.setstops(sl, sl.stopat(QPointF(650, 250)), "End extension")
check(len(sl.stops) == 2 and abs(max(sl.drawn().x1(), sl.drawn().x2()) - 650) < 0.1, "a new one replaces that of its side")
sd = sl.todict()
check(sd["stops"] == [[300.0, 250.0], [650.0, 250.0]] and fromdict(sd).todict() == sd, "kept when saved")
sl.setPos(10, 0)
check(sl.todict()["stops"][1] == [660.0, 250.0], "moved with it")
sl.setPos(0, 0)
check(dataview.timespan(sd) == (300.0, 650.0) and dataview.timespan(dict(sd, stops=[[650, 250]])) == (-math.inf, 650),
	"its times end at its stops")
check(dataview.movedrawing({"shapes": [sd]}, lambda q: [q[0] + 1, q[1]])["shapes"][0]["stops"] == [[301.0, 250.0], [651.0, 250.0]],
	"its stops move to other charts with its points")
check(viewer.movedrawing({"shapes": [sd]}, 5, 0)["shapes"][0]["stops"][0] == [305.0, 250.0], "and when cropped")
check(dataview.timespan(dict(sd, extend="after")) == (400, 650), "after: only the stops after it")
m = QMenu()
v.endmenu(m, sl, QPointF(500, 250))
check([a.text() for a in m.actions()] == ["Extend Fully Again"], "between its points, it can go to the edges again")
m.actions()[0].trigger()
check(not sl.stops and abs(max(sl.drawn().x1(), sl.drawn().x2()) - sr.right()) < 0.1, "and does")
v.undo.undo()
check(len(sl.stops) == 2, "undo puts the stops back")
v.scene().removeItem(sl)
check(LineShape(QPointF(400, 250), QPointF(600, 250), "#000000", 2).stopat(QPointF(700, 250)) is None,
	"no stop on a line not extended")
fb = FibShape(QPointF(400, 300), QPointF(500, 400), [0, 1], "#000000", 1, extend=True)
v.additem(fb)
full = fb.xs()[1]
check(fb.stopat(QPointF(450, 350)) is None, "a fib stops only past its points")
v.setstops(fb, fb.stopat(QPointF(700, 350)), "End extension")
check(abs(fb.xs()[1] - 700) < 0.1 and full > 700 and fromdict(fb.todict()).stops, "a fib extended stops there, kept")
v.undo.undo()
check(fb.xs()[1] == full, "undo takes it to the edge again")
v.scene().removeItem(fb)
check("extend" not in LineShape(QPointF(0, 0), QPointF(5, 5), "#000000", 2).todict(), "not saved when off")
hl.edit = v.editshape
QTimer.singleShot(100, lambda: (v.shapedlg.extend.setCurrentIndex(v.shapedlg.extend.findData("")), v.shapedlg.accept()))
v.editshape(hl)
w.activateWindow()
QTest.qWaitForWindowActive(w)	# the form took it
check(not hl.extend and hl.drawn() == hl.line(), "the line form turns it off")
v.undo.undo()
check(hl.extend == "across", "undo turns it on again")
# a label by an edge of a line extended
hl.setprops({"label": "PDH", "align": "left", "valign": "center"})
lr = hl.mapRectToScene(hl.labelrect())
e = hl.drawn()
check(abs(lr.left() - sr.left() - 3) < 0.1 and abs(lr.center().y() - 200) < 0.1, "Left: by the left edge, across the line")
check(abs(min(hl.mapToScene(e.p1()).x(), hl.mapToScene(e.p2()).x()) - sr.left()) < 0.1
	and abs(max(hl.mapToScene(e.p1()).x(), hl.mapToScene(e.p2()).x()) - sr.right()) < 0.1, "the line edge to edge (not painted under it)")
hl.setprops({"align": "right", "valign": "above"})
lr = hl.mapRectToScene(hl.labelrect())
check(abs(lr.right() - sr.right() + 3) < 0.1 and lr.bottom() < 200, "Right, Above: by the right edge, above the line")
vl.setprops({"label": "open", "valign": "below", "align": "center"})
lr = vl.mapRectToScene(vl.labelrect())
check(abs(lr.bottom() - sr.bottom() + 3) < 0.1, "a vertical line: Below puts it by the bottom")
vl.setprops({"valign": "above", "align": "right"})
lr = vl.mapRectToScene(vl.labelrect())
x = vl.mapToScene(vl.line().p1()).x()
check(abs(lr.top() - sr.top() - 3) < 0.1 and lr.left() > x, "Above, Right: by the top, right of it")
vl.edit = v.editshape
names = []
QTimer.singleShot(100, lambda: (names.extend(v.shapedlg.valign.itemText(i) for i in range(3)), v.shapedlg.reject()))
v.editshape(vl)
w.activateWindow()
QTest.qWaitForWindowActive(w)
check(names == ["Top", "Center", "Bottom"], "its form says Top and Bottom")
hl.setprops({"align": "center"})
check(hl.mapRectToScene(hl.labelrect()).center().x() == 500, "Center: in the middle of its points, as before")
# drawings selected are copied with the copy key and pasted under the mouse
v.scene().clearSelection()
hl.setSelected(True)
n = len(v.shapes())
old = set(v.shapes())
v.setFocus()
QTest.keyClick(vp, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
md = QApplication.clipboard().mimeData()
check(md.hasFormat(viewer.DRAWMIME), "copied")
at = QPointF(700, 600)
check(v.pastedrawings(at) and len(v.shapes()) == n + 1, "pasted")
new = (set(v.shapes()) - old).pop()
check(new.isSelected() and not hl.isSelected() and new.extend and new.label == "PDH"
	and abs(new.mapToScene(new.line().center()).y() - 600) < 25, "a copy, selected, where the mouse is")
v.undo.undo()
check(len(v.shapes()) == n, "undo the paste")
QTest.keyClick(vp, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
check(len(v.shapes()) == n + 1, "the paste key pastes")
v.undo.undo()
QApplication.clipboard().clear()
v.scene().removeItem(hl); v.scene().removeItem(vl)
# a click on the image deselects; drag on it pans, not moves
QTest.mouseClick(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(1000, 700))
check(not v.scene().selectedItems(), "clicking the image deselects")

# shift keeps lines horizontal or vertical
S = Qt.KeyboardModifier.ShiftModifier
for tool, b, flat in (("line", QPoint(830, 230), "y"), ("arrow", QPoint(760, 420), "x")):
	w.toolacts[tool].trigger()
	a0 = QPoint(700, 200)
	old = set(v.shapes())
	QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, a0)
	QTest.mouseMove(vp, b)
	QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, S, b)
	s = [x for x in v.shapes() if x not in old][0].todict()
	i = 1 if flat == "y" else 0
	check(s["kind"] == tool and s["p1"][i] == s["p2"][i] and s["p1"][1 - i] != s["p2"][1 - i],
		f"shift keeps the {tool} {'horizontal' if flat == 'y' else 'vertical'}")
	v.undo.undo()
w.toolacts["line"].trigger()
old = set(v.shapes())
QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(700, 200))
QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(830, 230))
s = [x for x in v.shapes() if x not in old][0].todict()
check(s["p1"][1] != s["p2"][1], "without shift any slope")
v.undo.undo()
check(sorted(kinds()) == ["arrow", "circle", "line", "text"], "test lines undone")

# free hand
w.toolacts["pencil"].trigger()
QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(900, 500))
for k in range(40):
	QTest.mouseMove(vp, QPoint(900 + 5 * k, 500 + round(30 * __import__("math").sin(k / 4))))
QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(1095, 500))
pen = [s for s in v.shapes() if s.kind == "pencil"]
check(len(pen) == 1 and len(pen[0].points) > 20, "a free hand stroke")
v.undo.undo()
check("pencil" not in kinds(), "undo the stroke")
v.undo.redo()
check("pencil" in kinds(), "redo the stroke")
w.toolacts["select"].trigger()

# saved only when asked
QTest.qWait(300)
p = journal.capturepath(d, "day261013" + journal.DRAWEXT)
check(not os.path.exists(p) and w.windowTitle().endswith("(unsaved)") and w.saveact.isEnabled(),
	"unsaved drawings in the title")
w.step(-1)
w.step(1)
check(len(v.shapes()) == 5 and not os.path.exists(p) and "(unsaved)" in w.windowTitle(),
	"unsaved drawings kept when going to another image and back")
w.reload()
check(len(v.shapes()) == 5 and v.undo.canUndo(), "reload keeps them, and their undo")
v.undo.clear()
w.drawchanged()
w.saveact.trigger()
check(os.path.exists(p) and "(unsaved)" not in w.windowTitle() and not w.saveact.isEnabled(), "save")
saved = json.load(open(p))
check(sorted(s["kind"] for s in saved["shapes"]) == ["arrow", "circle", "line", "pencil", "text"], "saved next to the image")
check([s["text"] for s in saved["shapes"] if s["kind"] == "text"] == ["EQH sweep"], "with the text")
w.grab().save(os.path.join(sys.argv[1] if len(sys.argv) > 1 else d, "drawing.png"))

# away and back
w.step(-1)
check(w.current.name == "day261012.png" and kinds() == [] and v.undo.count() == 0, "another image has its own drawings")
w.step(1)
check(sorted(kinds()) == ["arrow", "circle", "line", "pencil", "text"] and v.undo.count() == 0, "drawings read back")
check(sorted(type(s).__name__ for s in v.shapes()) == sorted(x.__name__ for x in (LineShape, LineShape, CircleShape, PencilShape, TextShape)),
	"as the shapes they were")
# the text boxes are searched
w.searchbox.setText("sweep")
QTest.qWait(400)
check([e.name for e in w.shown] == ["day261013.png"], "search finds the text in a drawing")
w.searchbox.setText("")
QTest.qWait(400)
# undoing back to what was saved is not unsaved
t = [s for s in v.shapes() if isinstance(s, TextShape)][0]
t.setSelected(True)
v.deleteselected()
check("(unsaved)" in w.windowTitle(), "a change is unsaved")
v.undo.undo()
check("(unsaved)" not in w.windowTitle(), "undoing it is not")
# editing a text box
t = [s for s in v.shapes() if isinstance(s, TextShape)][0]
was = t.toPlainText()
t.startedit()
check(t.textCursor().position() == len(was) and not t.textCursor().hasSelection(), "writing starts at its end, nothing selected")
QTest.keyClicks(vp, " liquidity")
v.commitedit()
check(t.toPlainText() == was + " liquidity" and v.undo.count() == 1, "edit a text box")
# the bug: Qt drew its dashed focus frame inside the blue one while writing
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QGraphicsTextItem, QStyle, QStyleOptionGraphicsItem
states = []
qtpaint = QGraphicsTextItem.paint
QGraphicsTextItem.paint = lambda self, p, o, wd=None: (states.append(o.state), qtpaint(self, p, o, wd))
t.startedit()
img = QImage(400, 200, QImage.Format.Format_RGB32)
qp = QPainter(img)
o = QStyleOptionGraphicsItem()
o.state = QStyle.StateFlag.State_Selected | QStyle.StateFlag.State_HasFocus
t.paint(qp, o, None)
qp.end()
QGraphicsTextItem.paint = qtpaint
check(t.editing() and states and not states[-1] & (QStyle.StateFlag.State_HasFocus | QStyle.StateFlag.State_Selected),
	"a text box being written: Qt draws no frame of its own, only the blue one")
v.commitedit()
v.undo.undo()
check(t.toPlainText() == "EQH sweep", "undo the edit")
# emptying a text box deletes it
t.startedit()
for _ in t.toPlainText():
	QTest.keyClick(vp, Qt.Key.Key_Backspace)
v.commitedit()
check("text" not in kinds(), "an emptied text box goes")
v.undo.undo()
check("text" in kinds(), "and comes back with undo")
# removing everything removes the file
v.scene().clearSelection()
for s in v.shapes():
	s.setSelected(True)
v.deleteselected()
w.step(-1)
check(os.path.exists(p), "leaving the image doesn't save")
# quitting asks
asked = []
from PySide6.QtCore import QTimer as _QT
from PySide6.QtWidgets import QApplication as _QA
seen = []
def look():
	box = _QA.activeModalWidget()
	if box is not None:
		seen.extend(b.text() for b in box.buttons())
		box.button(mainwin.QMessageBox.StandardButton.Cancel).click()
_QT.singleShot(300, look)
r = mainwin.asksave(w, "Unsaved", "x", mainwin.verbof("quitting"))
check(r == mainwin.QMessageBox.StandardButton.Cancel and "Save && Quit" in seen and "Quit Without Saving" in seen,
	"asking before quitting offers Save & Quit: " + str(seen))
realask = mainwin.asksave
mainwin.asksave = lambda *a, **k: asked.append(a[2]) or answers.pop(0)
answers = [mainwin.QMessageBox.StandardButton.Cancel]
w.close()
check(w.isVisible() and asked and "not saved" in asked[0], "quitting with unsaved drawings asks, cancel stays")
answers = [mainwin.QMessageBox.StandardButton.Save]
w.close()
check(not w.isVisible() and not os.path.exists(p), "save on quit; no drawings, no file")
# the crosshair follows the mouse on the image, but not while drawing
w = mainwin.MainWindow(d)
w.resize(1500, 950)
w.show()
QTest.qWaitForWindowExposed(w)
v, vp = w.view, w.view.viewport()
v.setcrosshair(True)
w.toolacts["select"].trigger()
QTest.mouseMove(vp, QPoint(300, 200))
app.processEvents()
c = v.mapToScene(QPoint(300, 200))
check(v.cross is not None and abs(v.cross.x() - c.x()) < 1 and abs(v.cross.y() - c.y()) < 1, "the crosshair is at the mouse")
check(vp.cursor().shape() == Qt.CursorShape.CrossCursor, "a cross cursor")
img = vp.grab().toImage()
check(img.pixelColor(300, 40) != img.pixelColor(310, 40) or img.pixelColor(300, 41) != img.pixelColor(310, 41)
	or img.pixelColor(300, 43) != img.pixelColor(310, 43), "its vertical line is drawn")
vp.grab().save(os.path.join(sys.argv[1] if len(sys.argv) > 1 else d, "crosshair.png"))
w.toolacts["line"].trigger()
QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(300, 200))
QTest.mouseMove(vp, QPoint(400, 260))
check(v.cross is None, "no crosshair while drawing")
QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(400, 260))
QTest.mouseMove(vp, QPoint(420, 270))
check(v.cross is not None, "back after drawing")
w.toolacts["select"].trigger()
v.setFocus()
QTest.keyClick(vp, Qt.Key.Key_X)
check(v.crosshair and not hasattr(w.drawbar, "crossact"), "the crosshair is always on: no Cross button, and X does nothing")
# Hide hides every drawing, Show brings them back
drawn = v.shapes()
check(drawn and all(it.isVisible() for it in drawn) and w.drawbar.hideact.text() == "Hide", "drawings shown")
drawn[0].setSelected(True)
w.drawbar.hideact.trigger()
check(not any(it.isVisible() for it in drawn) and not v.scene().selectedItems() and w.drawbar.hideact.text() == "Show",
	"Hide hides them, unselected, and the button says Show")
check(v.drawingdata() is not None and len(v.drawingdata()["shapes"]) == len(drawn), "they are kept")
QTest.keyClick(vp, Qt.Key.Key_H)
check(all(it.isVisible() for it in drawn) and w.drawbar.hideact.text() == "Hide", "H shows them again")
QTest.keyClick(vp, Qt.Key.Key_H)
w.toolacts["line"].trigger()
QTest.mousePress(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(500, 300))
QTest.mouseMove(vp, QPoint(600, 300))
QTest.mouseRelease(vp, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(600, 300))
check(not v.hidden and all(it.isVisible() for it in v.shapes()) and len(v.shapes()) == len(drawn) + 1, "drawing shows them again")
v.undo.undo()
w.toolacts["select"].trigger()
# copying the image, with its drawings, to the clipboard
QApplication.clipboard().clear()
w.copyimgact.trigger()
ci = QApplication.clipboard().image()
pm = QImage(w.journal.path(w.current))
check(not ci.isNull() and ci.size() == pm.size(), "the image copied at its size")
q = v.mapToScene(QPoint(350, 230))
check(any(ci.pixelColor(int(q.x()) + dx, int(q.y()) + dy) != pm.pixelColor(int(q.x()) + dx, int(q.y()) + dy)
	for dx in range(-3, 4) for dy in range(-3, 4)), "with its drawings")
QApplication.clipboard().clear()
w.pending = {}	# the line drawn, not to be saved
w.close()
print("ALL OK")
