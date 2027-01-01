#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_datayears.py
# the list of the data in year groups, holding its months, that open
# and close as those of the list of captures
#
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()
from datetime import date, datetime, timezone

from PySide6.QtWidgets import QApplication

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

app = QApplication(sys.argv)
import mainwin
import sandbox
import dataview
import m15

j = tempfile.mkdtemp()
start = int(datetime(2026, 11, 29, 23, 0, tzinfo=timezone.utc).timestamp())	# Sunday 29 Nov 18:00 New York
src = tempfile.mkdtemp()
with open(os.path.join(src, "MNQ.m15.csv"), "w", encoding="utf-8") as f:
	f.write("time,open,high,low,close\n")
	for k in range(96 * 7 * 8):	# to late January 2027
		p = 1000 + (k % 40)
		f.write(f"{start + 900 * k},{p},{p + 2},{p - 2},{p + 1}\n")
m15.importfile(j, os.path.join(src, "MNQ.m15.csv"))

w = mainwin.MainWindow(j)
w.show()
w.setdatamode(True)
app.processEvents()
p = w.datapanel
y6, y7 = p.groups[("y", 2026)], p.groups[("y", 2027)]
check(y6.parent() is None and y7.parent() is None, "a year a top group")
check(p.groups[("m", 2026, 12)].parent() is y6 and p.groups[("m", 2027, 1)].parent() is y7,
	"its months in it")
check(y7.text(0).startswith("2027") and p.groups[("m", 2027, 1)].text(0).startswith("January   ("),
	"labelled as in the list of captures")
check(y7.isExpanded() and p.groups[("m", 2027, 1)].isExpanded() and not y6.isExpanded(),
	"the last year open, the one before closed")
p.collapseto("m")
check(y6.isExpanded() and y7.isExpanded() and not p.groups[("m", 2026, 12)].isExpanded(),
	"collapsed to months: the years open")
p.toggleall()
check(p.allcollapsed(), "all closed, those of the row shown too")
p.clicked(y6, 0)
app.processEvents()
cur = p.tree.currentItem()
key = cur.data(0, dataview.KEYROLE) if cur is not None else None
y6 = p.groups[("y", 2026)]	# the pick may have filled the list again
check(y6.isExpanded() and p.groups[("m", 2026, 12)].isExpanded() and key == ("w", date(2026, 11, 30)),
	f"a closed year: open, at its first week ({key})")
p.clicked(p.groups[("y", 2026)], 0)
check(not p.groups[("y", 2026)].isExpanded(), "a click on an open year closes it")
print("all ok")
