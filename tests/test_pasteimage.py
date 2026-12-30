#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_pasteimage.py
# An image on the clipboard pasted on a data chart: a drawing of it,
# selected, moved and stretched by its corners, saved with the chart's
# drawings and read back; and Copy Image with a chart inset on it.
#
import faulthandler
faulthandler.dump_traceback_later(120, exit=True)
import json
import os
import sys
import tempfile
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()

import numpy as np

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
import sandbox
import m15
import mainwin
import query
from util.drawing import ImageShape, fromdict, pngimage
from PySide6.QtCore import QMimeData, QPointF, QRect, QUrl
from PySide6.QtGui import QColor, QImage

# a journal of 10 trading days of m1 candles (m15 made from them)
days = [n for n in range(query.dayn(date(2026, 3, 2)), query.dayn(date(2026, 3, 16))) if (n + 3) % 7 < 5]
J = tempfile.mkdtemp()
rows = []
for k, n in enumerate(days):
	for c in range(23 * 60):
		wall = n * 86400 + (-6 * 3600) + c * 60
		t = wall - m15.nyoffset(wall + 5 * 3600)
		p = 1000 + 40 * np.sin((k * 1380 + c) / 300.0) + k
		rows.append([t, p, p + 1, p - 1, p + 0.25])
rows = np.array(rows, dtype=float)
m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 1)), rows)
m15.writerows(os.path.join(J, m15.filename("MNQ", rows[0][0], 15)), m15.resample(rows, 15))

def settle():
	for _ in range(5):
		app.processEvents()

mainwin.recentjournals = lambda: [J]
w = mainwin.MainWindow(J)
w.resize(1600, 950)
w.show()
w.setdatamode(True)
last = ("d", m15.Data.daydate(days[-1]))
w.pickdata(last, force=True)
settle()
v, vp = w.view, w.view.viewport()

# a picture copied (a screenshot): Paste puts it on the chart
pic = QImage(200, 120, QImage.Format.Format_RGB32)
pic.fill(QColor("#ff8800"))
QApplication.clipboard().setImage(pic)
check(v.clipimage() is not None and not v.clipdrawings(), "an image on the clipboard")
n = len(v.shapes())
v.setFocus()
at = v.mapToScene(vp.rect().center())
check(v.pastedrawings(at) and len(v.shapes()) == n + 1, "pasted")
it = [s for s in v.shapes() if s.kind == "image"][0]
r = it.mapRectToScene(it.rect())
check(isinstance(it, ImageShape) and it.isSelected() and abs(r.center().x() - at.x()) < 2 and abs(r.width() - 200) < 2,
	"an image drawing, selected, where it was pasted, as large: " + str(r))
w.grab().save(os.path.join(tempfile.gettempdir(), "pasted.png"))
img = v.renderimage()
c = img.pixelColor(int(r.center().x()), int(r.center().y()))
check(c.name() == "#ff8800", "drawn: " + c.name())

# its corner dragged: larger, as it was; moved like the others
start = it.geom()
it.movehandle(2, it.mapToScene(start.bottomRight()) + QPointF(100, 50), start)
r2 = it.mapRectToScene(it.rect())
check(abs(r2.width() - 300) < 2 and abs(r2.height() - 180) < 2 and abs(r2.left() - r.left()) < 1,
	"made larger by a corner, its aspect kept: " + str(r2))
check(len(it.handles()) == 4, "only its corners are handles")
it.setPos(it.pos() + QPointF(-50, 30))
r3 = it.mapRectToScene(it.rect())
check(abs(r3.left() - (r2.left() - 50)) < 1, "moved")

# kept as the text of its PNG, read back
d = it.todict()
check(d["kind"] == "image" and pngimage(d["png"]).pixelColor(5, 5).name() == "#ff8800", "kept as a PNG")
back = fromdict(json.loads(json.dumps(d)))
check(isinstance(back, ImageShape) and abs(back.rect().width() - 300) < 2 and abs(back.rect().height() - 180) < 2, "read back")
check(fromdict({"kind": "image", "rect": [0, 0, 5, 5], "png": "bm90IGEgcG5n"}) is None, "not an image: no drawing")

# saved with the chart, shown again when it is drawn again
v.drawchanged.emit()	# as a drag by hand does
w.savedrawings()
settle()
saved = w.data.readdrawing(*last, w.datashowntf)
check(saved and any(s.get("kind") == "image" for s in saved["shapes"]), "saved with the chart's drawings")
w.showdata(last, force=True)
settle()
again = [s for s in w.view.shapes() if s.kind == "image"]
ra = again[0].mapRectToScene(again[0].rect()) if again else None
check(again and abs(ra.width() - r3.width()) < 3 and abs(ra.left() - r3.left()) < 3, "drawn again in place: " + str(ra))

# zoomed in: as large, its top left corner at the same time and price
g = w.datageom
pos = g.when(ra.left(), ra.top())
cur = w.pendinggeom(g)
span = cur.vt1 - cur.t0
w.setdataview((cur.top, cur.bot, cur.t0 + span * 0.2, cur.vt1 - span * 0.2))
settle()
z = [s for s in w.view.shapes() if s.kind == "image"][0]
rz = z.mapRectToScene(z.rect())
g = w.datageom
at = g.where(*pos)
check(abs(rz.width() - ra.width()) < 1 and abs(rz.height() - ra.height()) < 1, "zoomed: as large " + str(rz))
check(at is not None and abs(rz.left() - at[0]) < 2 and abs(rz.top() - at[1]) < 2, f"pinned at its time and price {at}")
saved2 = w.view.drawingdata()
w.savedrawings()
settle()
kept = [s for s in w.data.readdrawing(*last, w.datashowntf)["shapes"] if s.get("kind") == "image"][0]
check(abs(kept["rect"][2] - ra.width()) < 1, "kept with its size in pixels: " + str(kept["rect"][:4]))

# files copied (with their icons) are not pasted as images
md = QMimeData()
md.setImageData(pic)
md.setUrls([QUrl.fromLocalFile(J)])
QApplication.clipboard().setMimeData(md)
check(v.clipimage() is None, "files copied are no image to paste")

# Copy Image with an HTF graph inset: in the image copied
w.setdatatf(1)
settle()
p = w.mkinset(QRect(40, 60, 400, 360), 60)
settle()
plain = QImage(w.dataimage)
w.drawbar.copyimage()
cp = QApplication.clipboard().image()
diff = sum(cp.pixel(x, y) != plain.pixel(x, y) for x in range(50, 430, 19) for y in range(70, 410, 17))
check(not cp.isNull() and diff > 50, f"Copy Image has the inset ({diff} pixels differ)")
w.close()
print("ALL OK")
