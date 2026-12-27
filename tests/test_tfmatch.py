#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_tfmatch.py
# drawings matched across time frames (Francisco, Dec 27): a point is a
# swing of a chart only at the high (low) of a candle not under (over)
# its neighbours'; the magnet puts a point of a higher time frame on the
# first m1 candle making that price; fibs of a lower time frame show on a
# higher one only when their points are swings there too; in the multi-TF
# view a drawing shows on the pane of its time frame, or the nearest.
#
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
from datetime import date

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import m15
import sandbox  # noqa: F401 (settings and sockets of its own)
import dataview

DAY = date(2026, 12, 1)	# a Tuesday
START = int(m15.daystart([m15.Data.dayn(DAY)])[0])
N = 60	# m1 candles: twelve of m5

def m1rows():
	"""m1 candles going up to a high at m1 candle 27 (the 3rd of m5
	candle 5, made again at 28), then down to a low at 41, up after"""
	rows = []
	for k in range(N):
		if k <= 27:
			p = 1000 + k
		elif k <= 41:
			p = 1027 - (k - 27) * 2
		else:
			p = 999 + (k - 41)
		hi = p + 1
		if k == 28:
			hi = 1028	# the same high again, later
		rows.append((START + 60 * k, p, hi, p - 1, p))
	return rows

def journal(rows):
	j, src = tempfile.mkdtemp(), tempfile.mkdtemp()
	path = os.path.join(src, "MNQ.m1.csv")
	with open(path, "w") as f:
		f.write("time,open,high,low,close\n")
		for r in rows:
			f.write("%d,%g,%g,%g,%g\n" % r)
	m15.importfile(j, path)
	return j

j = journal(m1rows())
low = m15.Data(j, 1)
g1 = dataview.Geom(low, "d", DAY, 1, low)
g5 = dataview.Geom(low, "d", DAY, 5, low)
check(g5.shownbars() == N // 5, "twelve m5 candles")

# ---- swings
top = START + 60 * 27 + 30
check(dataview.isswing(g1, top, 1028, "high"), "the m1 high is a swing high on m1")
check(dataview.isswing(g5, top, 1028, "high"), "and on m5")
check(not dataview.isswing(g5, top, 1028, "low"), "not a low")
check(not dataview.isswing(g5, START + 60 * 12, 1013, "high"), "a high on the way up is not one on m5")
check(not dataview.isswing(g1, START + 60 * 12, 1013, "high"), "nor on m1")
check(dataview.isswing(g5, START + 60 * 41 + 30, 998, "low"), "the low is a swing low on m5")
check(not dataview.isswing(g5, START + 60 * 41, 1010, "low"), "but not at another price")
check(g5.swingat(START - 3600, 1000) is None, "no candle there: no swing")
