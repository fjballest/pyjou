#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_bookmarks.py
# Bookmarks (Francisco, Jan 1 2027): of a chart of the data (day, week,
# all the data, its time frame and study) or of a capture, in groups and
# subgroups kept in the journal's bookmarks.txt; Bookmarks ▸ Add
# Bookmark… and the form of Bookmarks…, where they are arranged.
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

import bookmarks
from bookmarks import Group, Mark

# ---- the file ----
check(bookmarks.parse("") == [] and bookmarks.load(tempfile.mkdtemp()) == [], "no file: no bookmarks")
text = "# a comment\nICT\n\tFVGs\n\t\tbig = data d 2026-12-02 m5 london\n\tweek = data w 2026-11-30 - -\nloose = capture day261202.png\n"
nodes = bookmarks.parse(text)
want = [Group("ICT", [Group("FVGs", [Mark("big", "data d 2026-12-02 m5 london")]), Mark("week", "data w 2026-11-30 - -")]),
	Mark("loose", "capture day261202.png")]
check(nodes == want, "groups, subgroups and bookmarks read: " + str(nodes))
check(bookmarks.parse(bookmarks.totext(nodes)) == nodes, "written and read back, the same")
check(bookmarks.parsetarget("data d 2026-12-02 m5 ny am") == ("data", "d", date(2026, 12, 2), 5, "ny am"), "a day in m5 with a study")
import m15
check(bookmarks.parsetarget("data h - D -") == ("data", "h", None, m15.DAILY, None), "all the data, in D")
check(bookmarks.parsetarget("query m5 count days where  mon is uptrend") == ("query", 5, "count days where  mon is uptrend"), "a query, in m5")
check(bookmarks.querytarget("count  days\n", 15) == "query m15 count days", "a query on one line")
q = [Mark("x", bookmarks.querytarget("count day where day.close = day.high", 5))]
check(bookmarks.parse(bookmarks.totext(q)) == q, "a query with an = read back whole (it was cut at the last =)")
check(bookmarks.parsetarget("query m5 ") is None and bookmarks.parsetarget("query zz count days") is None, "a query with no text or tf: not understood")
check(bookmarks.parsetarget("capture 2612/day261202.png") == ("capture", "2612/day261202.png"), "a capture")
for bad in ("data d nodate m5 -", "data x 2026-12-02 - -", "data d - m5 -", "data d 2026-12-02 zz -", "nonsense", "capture "):
	check(bookmarks.parsetarget(bad) is None, "not understood: " + bad)
odd = bookmarks.parse("a = something new\n")
check(bookmarks.totext(odd).endswith("a = something new\n"), "a target not understood kept as it was")
check(bookmarks.parse("\t\tdeep = capture x.png\n") == [Mark("deep", "capture x.png")], "too deep at the top: at the top")
check(bookmarks.cleanname(" a = b\tc ") == "a - b c", "a name kept on one line, with no ' = '")
n = []
bookmarks.groupof(n, ("A", "B")).append(Mark("m", "capture x.png"))
bookmarks.groupof(n, ("A",)).append(Mark("k", "capture y.png"))
check(n == [Group("A", [Group("B", [Mark("m", "capture x.png")]), Mark("k", "capture y.png")])], "groups made as needed")
check(bookmarks.grouppaths(n) == [("A",), ("A", "B")], "the paths of the groups")
check(bookmarks.parsepath(" A / B /") == ("A", "B"), "a path typed")

# ---- the app ----
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
from util import ocrworker
ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])	# no OCR of the capture
import mainwin
import sandbox  # noqa: F401 (settings and sockets of its own)
import dataview

def settle():
	for _ in range(15):
		app.processEvents()
		time.sleep(0.02)

# m15 of a week from Monday 30 Nov to Friday 4 Dec, and a capture of Wed 2 Dec
j = tempfile.mkdtemp()
src = tempfile.mkdtemp()
rng = np.random.default_rng(5)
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
img = QImage(400, 300, QImage.Format.Format_RGB32)
img.fill(QColor(240, 240, 230))
img.save(os.path.join(j, "day261202.png"))

w = mainwin.MainWindow(j)
w.resize(1500, 850)
w.show()
settle()
w.hasdatatf = lambda tf: True	# m5 from the m15 candles: no m1 here
asked = []
w.askbookmark = lambda name, paths, path: (asked.append((name, paths, path)), answers.pop(0))[1]
answers = []
check(w.bookmarksmenu.title() == "&Bookmarks" and w.addbookmarkact.shortcut().toString() == "Ctrl+D", "a Bookmarks menu, Add Bookmark… on Ctrl+D")

# a capture
cap = w.journal.find("day261202.png")
w.show_(cap)
settle()
answers.append(("the capture", ("Captures",)))
w.addbookmarkact.trigger()
check(asked[-1][0] == cap.label(), "its name by default, the capture's: " + asked[-1][0])
check(bookmarks.load(j) == [Group("Captures", [Mark("the capture", "capture day261202.png")])], "kept in the journal, in its group")

# a day in m5 with its study london
day = date(2026, 12, 2)
key = ("d", day)
w.setdatamode(True)
settle()
w.datatf = 5
w.pickdata(key)
w.datastudy = (key, "london")
w.showdata(key, force=True)
settle()
answers.append(("london wed", ("ICT", "FVGs")))
w.addbookmark()
check(asked[-1][0] == dataview.datetext(day) + " m5 · london", "its name by default: " + asked[-1][0])
check(asked[-1][1] == [("Captures",)] and asked[-1][2] == ("Captures",), "asked with the groups there, the last one used")
# a week, in m15
w.datastudy = None
w.datatf = 15
w.pickdata(("w", mon))
settle()
answers.append(("the week", ("ICT",)))
w.addbookmark()
# all the data
w.pickdata(("h", w.data.first()))
settle()
answers.append(("all", ()))
w.addbookmark()
answers.append(None)
w.addbookmark()
nodes = bookmarks.load(j)
check([m.name for m in bookmarks.marks(nodes)] == ["the capture", "london wed", "the week", "all"], "four, a cancelled one not")
check(nodes[1] == Group("ICT", [Group("FVGs", [Mark("london wed", "data d 2026-12-02 m5 london")]),
	Mark("the week", "data w 2026-11-30 m15 -")]), "a subgroup made: " + str(nodes[1]))
check(nodes[2].target.startswith("data h - "), "all the data with no day (its first one changes): " + nodes[2].target)

# the menu lists them, a submenu a group (made again as windows come
# and go: fetched again after each)
def menuacts():
	w.fillbookmarks(w.bookmarksmenu)
	return {a.text(): a for a in w.bookmarksmenu.actions()}
acts = menuacts()
check({"Captures", "ICT", "all"} <= set(acts), "the menu: " + str(list(acts)))
sub = {a.text(): a for a in acts["ICT"].menu().actions()}
check(set(sub) == {"FVGs", "the week"}, "a group's submenu: " + str(list(sub)))

# going to them
sub["FVGs"].menu().actions()[0].trigger()
settle()
check(w.datakey == key and w.datashowntf == 5 and w.studyshown() == "london", "the day, in m5, its study: "
	+ str((w.datakey, w.datashowntf, w.studyshown())))
menuacts()["Captures"].menu().actions()[0].trigger()
settle()
check(not w.datamode and w.current is not None and w.current.name == "day261202.png", "the capture, out of the data view")
{a.text(): a for a in menuacts()["ICT"].menu().actions()}["the week"].trigger()
settle()
check(w.datamode and w.datakey == ("w", mon) and w.datashowntf == 15 and w.studyshown() is None, "the week, in m15")
check(not w.gotobookmark("data d 2027-03-03 m5 -"), "a day not in the data: not shown")
check(not w.gotobookmark("capture gone.png") and w.datamode, "a capture not there: not shown")

# a query, bookmarked from the Queries window, run again from its bookmark
qw = w.queries()
qw.edit.setEditText("list days where asia trending")
qw.tfbox.setCurrentIndex(qw.tfbox.findData(15))
answers.append(("days", ("Queries",)))
qw.bookmark()
check(asked[-1][0] == "list days where asia trending", "named by its text: " + asked[-1][0])
check(bookmarks.groupof(bookmarks.load(j), ("Queries",)) == [Mark("days", "query m15 list days where asia trending")], "kept, with its tf, m15 (the data has only m15)")
qw.close()
qw.edit.setEditText("")
qw.tfbox.setCurrentIndex(qw.tfbox.findData(5))
check(w.gotobookmark("query m15 list days where asia trending"), "its bookmark picked")
settle()
check(qw.isVisible() and qw.edit.currentText() == "list days where asia trending" and qw.tfbox.currentData() == 15, "the Queries window again, with it, in m15")
check(qw.res is not None and qw.error.isHidden(), "and run: " + qw.error.text())
qw.close()
f0 = bookmarks.load(j)
bookmarks.save(j, [n for n in f0 if not (isinstance(n, Group) and n.name == "Queries")])

# ---- the form: arranged, renamed, removed ----
f = w.viewbookmarks()
settle()
check(f.isVisible() and f.windowFlags() & Qt.WindowType.WindowStaysOnTopHint, "a form, on top")
paths = [f.path(it) for it in f.items()]
check(("ICT", "FVGs", "london wed") in paths and ("all",) in paths, "its rows: " + str(paths))
row = {f.path(it): it for it in f.items()}
f.clicked(row[("Captures", "the capture")], 0)
settle()
check(not w.datamode and w.current.name == "day261202.png", "a click shows it")
f.newgroup(("ICT",))
settle()
check(("ICT", "New Group") in bookmarks.grouppaths(bookmarks.load(j)), "a new subgroup, kept")
# a drag is a move of rows in the tree: done as the drop leaves it
row = {f.path(it): it for it in f.items()}
it = row[("all",)]
f.tree.invisibleRootItem().removeChild(it)
row[("ICT", "New Group")].addChild(it)
f.tree.moved.emit()
check(bookmarks.groupof(bookmarks.load(j), ("ICT", "New Group")) == [Mark("all", nodes[2].target)], "moved into it, kept")
row = {f.path(it): it for it in f.items()}
row[("ICT", "New Group")].setText(0, "HTF")
check(("ICT", "HTF") in bookmarks.grouppaths(bookmarks.load(j)), "renamed, kept")
row = {f.path(it): it for it in f.items()}
row[("ICT", "HTF")].setText(0, "  ")
check(("ICT", "New Group") in bookmarks.grouppaths(bookmarks.load(j)), "a name rubbed out: a name again")
w.askremovegroup = lambda name, n: False
f.fill()
row = {f.path(it): it for it in f.items()}
f.remove(row[("ICT",)])
check(len(bookmarks.marks(bookmarks.load(j))) == 4, "a group removed only if said so")
w.askremovegroup = lambda name, n: True
f.remove(row[("ICT",)])
check([m.name for m in bookmarks.marks(bookmarks.load(j))] == ["the capture"], "removed, with what was in it")
w.fillbookmarks(w.bookmarksmenu)
check([a.text() for a in w.bookmarksmenu.actions()][3:] == ["Captures"], "the menu follows")

# a form already open is brought up, filled again
check(w.viewbookmarks() is f, "asked again: the same form")
f.close()
settle()
check(w.viewbookmarks() is not f, "closed and asked again: a new one")
print("ALL OK")
