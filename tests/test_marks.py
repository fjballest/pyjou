#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_marks.py
# the marks of the rows drawn on or with notes (✎ ¶) in the label of the
# closed weeks, months and years holding them, in the list of captures and
# in that of the data
#
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()
from datetime import date, datetime, timezone

from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication, QStyleOptionViewItem

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

app = QApplication(sys.argv)
import mainwin
import sandbox
import m15
from util import ocrworker
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])

j = tempfile.mkdtemp()
img = QImage(400, 225, QImage.Format.Format_RGB32)
img.fill(QColor(240, 240, 230))
for n in ("day261013", "day261014", "day261014b", "day261110"):
	img.save(os.path.join(j, n + ".png"))
start = int(datetime(2026, 11, 1, 23, 0, tzinfo=timezone.utc).timestamp())	# Sunday 1 Nov 18:00 New York
src = tempfile.mkdtemp()
with open(os.path.join(src, "MNQ.m15.csv"), "w", encoding="utf-8") as f:
	f.write("time,open,high,low,close\n")
	for k in range(96 * 7 * 2):
		p = 1000 + (k % 40)
		f.write(f"{start + 900 * k},{p},{p + 2},{p - 2},{p + 1}\n")
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))

w = mainwin.MainWindow(j)
w.show()
app.processEvents()

def label(it):
	"""the label of row it as its list draws it"""
	tree = it.treeWidget()
	opt = QStyleOptionViewItem()
	tree.itemDelegate().initStyleOption(opt, tree.indexFromItem(it))
	return opt.text

def isplain(it):
	return not any(c in label(it) for c in mainwin.EDITMARKS)

def setall(groups, open):
	for g in groups.values():
		g.setExpanded(open)

def writenotes(name, text):
	e = w.journal.find(name)
	w.journal.savenotes(e, text)
	w.refreshitem(e)

# the list of captures
year, month = w.groups[("y", 2026)], w.items["day261013.png"].parent().parent()
week, other = w.items["day261013.png"].parent(), w.items["day261110.png"].parent()
setall(w.groups, False)
check(all(isplain(g) for g in w.groups.values()), "no marks without notes or drawings")
writenotes("day261014b.png", "swept the high")	# in a row of two captures
check(all(label(g).endswith("  ✎") for g in (week, month, year)), "closed, its week, month and year marked")
check(isplain(other) and isplain(other.parent()), "not the others")
setall(w.groups, True)
check(all(isplain(g) for g in w.groups.values()), "open, none is: its row shows it")
week.setExpanded(False)
check(label(week).endswith("  ✎") and isplain(month), "only the closed one, in an open month")
w.applysearch()	# the list filled again
setall(w.groups, False)
check(label(w.groups[("y", 2026)]).endswith("  ✎"), "marked in a list filled again")
writenotes("day261014.png", "both")
check(label(w.groups[("y", 2026)]).count("✎") == 1, "one mark for several")
writenotes("day261014.png", "")
check(not isplain(w.groups[("y", 2026)]), "still marked when one of two in a row loses its notes")
writenotes("day261014b.png", "")
check(isplain(w.groups[("y", 2026)]), "none when the last one goes")

# that of the data
w.setdatamode(True)
p = w.datapanel
mon, tue = date(2026, 11, 2), date(2026, 11, 3)
wk, mo = p.rows[("w", mon)], p.groups[("m", 2026, 11)]
shape = {"kind": "line", "p1": [10, 10], "p2": [50, 50]}
w.data.savedrawing("d", tue, {"version": 1, "shapes": [shape]})
w.data.savenotes("d", mon, "gap up")
p.mark()
setall(p.groups, False)
check(label(wk).endswith("  ✎  ¶") and label(mo).endswith("  ✎  ¶"), "a closed week and month of the data, with both marks")
check(isplain(p.rows[("w", date(2026, 11, 9))]), "not another week")
setall(p.groups, True)
check(isplain(wk) and isplain(mo), "none of them open")
w.data.savedrawing("w", mon, {"version": 1, "shapes": [shape]})
p.mark()
check(label(wk).endswith("  ✎") and "¶" not in label(wk), "an open week drawn on shows its own mark")
wk.setExpanded(False)
check(label(wk).count("✎") == 1 and label(wk).endswith("  ¶"), "closed, its own once and those in it")
print("all ok")
