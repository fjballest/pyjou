#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_m15.py
# m15 data imported from CSV files that overlap, its days, weeks, profiles
# and sessions, and the chart drawn from it.
#
import numpy as np
import os
import sys
import tempfile
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from datetime import date, datetime, timezone

import m15

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

def csvfile(path, start, n, zipped=False):
	"""n candles from UTC time start, going up then down, with TradingView's extra columns"""
	lines = ["time,open,high,low,close,SHORT,LONG"]
	for k in range(n):
		p = 100 + (k if k < n // 2 else n - k)
		lines.append(f"{start + 900*k},{p},{p + 1.5},{p - 1.25},{p + 0.5},0,0")
	text = "\n".join(lines) + "\n"
	if zipped:
		with zipfile.ZipFile(path, "w") as z:
			z.writestr("MNQ.m15.csv", text)
	else:
		with open(path, "w") as f:
			f.write(text)

d = tempfile.mkdtemp()
src = tempfile.mkdtemp()
# Sunday 15 Nov 2026 18:00 New York (EST) is 23:00 UTC
start = int(datetime(2026, 11, 15, 23, 0, tzinfo=timezone.utc).timestamp())
csvfile(os.path.join(src, "MNQ.m15.csv.zip"), start, 300, zipped=True)
csvfile(os.path.join(src, "MNQ2.csv"), start + 900*200, 200)
data = m15.Data(d)
check(len(data) == 0 and data.symbol is None, "no data at first")
check(data.add(os.path.join(src, "MNQ.m15.csv.zip")) == (300, 0), "a zip imported")
check(os.listdir(d) == ["MNQ-261116.m15.csv.gz"], "kept compressed, named after its first day")
check(data.add(os.path.join(src, "MNQ2.csv")) == (100, 100), "only the candles after the last one are added")
data = m15.Data(d)
check(len(data) == 400 and len(set(data.t.tolist())) == 400, "no duplicates")
check(data.days()[0] == date(2026, 11, 16), "Sunday evening is Monday's")
check(data.weeks() == [date(2026, 11, 16)], "one week")
check(data.walltime(0).hour == 18, "New York time")
p = data.profile("w", date(2026, 11, 16))
check(p and min(v for _, v in p) == 0 and max(v for _, v in p) == 1, "a week profile from 0 to 1")
check(p[0][0] < 0, "the week starts on Sunday evening")
dp = data.profile("d", date(2026, 11, 16))
check(dp and -6 <= dp[0][0] < -5.5, "a day profile in hours, from 18:00 the day before")
s = data.sessions(date(2026, 11, 16))
check([x[0] for x in s] == ["Asia", "London", "NY AM", "NY PM"], "the sessions of a day")
check(all(x[3] >= x[4] for x in s), "with their highs and lows")
wk = data.profile("w", date(2026, 11, 16), upto=date(2026, 11, 16))
check(wk and wk[-1][0] < 1, "a week profile up to the end of Monday")
dt = data.profile("d", date(2026, 11, 16), until=3)
check(dt and dt[-1][0] <= 3, "a day profile up to 03:00")
check(data.end("d", date(2026, 11, 16)) >= 17, "a whole day ends at 17:00 or later")
check(data.readdrawing("d", date(2026, 11, 16)) is None, "nothing drawn at first")
shapes = {"version": 1, "shapes": [{"kind": "line", "p1": [1, 2], "p2": [3, 4], "color": "#e53935", "width": 3.0}]}
data.savedrawing("d", date(2026, 11, 16), shapes)
check(data.readdrawing("d", date(2026, 11, 16)) == shapes and data.drawn("d", date(2026, 11, 16)), "a drawing kept for a day")
data.savedrawing("d", date(2026, 11, 16), {"shapes": []})
check(not data.drawn("d", date(2026, 11, 16)), "and removed when empty")
old = tempfile.mkdtemp()
csvfile(os.path.join(old, "ES.m15.csv"), start, 50)
od = m15.Data(old)
check(len(od) == 50 and os.listdir(old) == ["ES-261116.m15.csv.gz"], "a plain data file is compressed and renamed")
os.rename(os.path.join(old, "ES-261116.m15.csv.gz"), os.path.join(old, "ES.m15.csv.gz"))
check(len(m15.Data(old)) == 50 and os.listdir(old) == ["ES-261116.m15.csv.gz"], "a data file named otherwise is renamed")
# files of limited size: a new one starts when the last one is full
big = tempfile.mkdtemp()
m15.MAXFILE = 2000
bd = m15.Data(big)
bd.add(os.path.join(src, "MNQ.m15.csv.zip"))
files = sorted(os.listdir(big))
check(len(files) > 1 and all(os.path.getsize(os.path.join(big, f)) <= 2600 for f in files), "the data is split in files of limited size")
check(len(m15.Data(big)) == 300 and files[0] == "MNQ-261116.m15.csv.gz", "and read back whole")
n = len(files)
bd.add(os.path.join(src, "MNQ2.csv"))
check(len(m15.Data(big)) == 400 and len(os.listdir(big)) >= n, "more data goes on in the last file or new ones")
m15.MAXFILE = 512 * 1024
check("Asia" in data.summary("d", date(2026, 11, 16)), "a summary of the day")

# m1 candles as a TradingView dump writes them: ; and the UTC time of their close
low = tempfile.mkdtemp()
m1 = os.path.join(src, "MNQ.m1.dump.csv")
with open(m1, "w") as f:
	f.write("time_utc_close;open;high;low;close;volume\n")
	for k in range(60 * 30):	# 30 hours from Sunday 18:00 New York
		t = start + 60 * (k + 1)
		p = 100 + k / 60
		f.write(f"{datetime.fromtimestamp(t, timezone.utc):%Y-%m-%d %H:%M:%S};{p};{p + 1};{p - 1};{p + .5};10\n")
rows = m15.readrows(m1)
check(len(rows) == 1800 and rows[0][0] == start and m15.tfof(rows) == 1, "an m1 dump read, times at the open")
done = m15.importfile(low, m1)
check(done == [(1, 1800, 0), (15, 120, 0)], "m1 imported, and made m15 too")
check(sorted(os.listdir(low)) == ["MNQ-261116.m1.csv.gz", "MNQ-261116.m15.csv.gz"], "kept in files of each time frame")
check(m15.lowtfs(low) == [1], "the lower time frames there")
m1d, m15d = m15.Data(low, 1), m15.Data(low)
r = m15.resample(m1d.rows()[:15], 15)[0]
check(tuple(r) == tuple(m15d.rows()[0]) and r[2] == max(x[2] for x in m1d.rows()[:15]), "the m15 candles made from m1")
w5 = m1d.bars("d", date(2026, 11, 16), 5)
check(len(w5[0]) == 24 * 12 and (w5[0][1] - w5[0][0]) == 300, "a day in m5 from m1")
check(len(m15d.bars("d", date(2026, 11, 16), 60)[0]) == 24, "and in h1 from m15")
check(m15.importfile(low, m1) == [(1, 0, 1800), (15, 0, 120)], "nothing twice")

# an import that starts late leaves a hole; a later one reaching back fills it
hole = tempfile.mkdtemp()
def m1part(name, a, b):
	p = os.path.join(src, name)
	with open(p, "w") as f:
		f.write("time,open,high,low,close\n")
		for k in range(a, b):
			t = start + 60 * k
			f.write(f"{t},{100 + k / 60},{101 + k / 60},{99 + k / 60},{100.5 + k / 60}\n")
	return p
m15.importfile(hole, m1part("a.m1.csv", 0, 600))
m15.importfile(hole, m1part("b.m1.csv", 900, 1800))	# 5 hours missing
check(len(m15.Data(hole, 1)) == 1500, "a late import leaves a hole")
done = m15.importfile(hole, m1part("c.m1.csv", 300, 1800))
lo1, m15h = m15.Data(hole, 1), m15.Data(hole)
check(done[0] == (1, 300, 1200) and len(lo1) == 1800 and np.all(np.diff(lo1.t) == 60),
	"a later one reaching back fills it: " + str(done))
check(len(m15h) == 120 and np.all(np.diff(m15h.t) == 900), "in m15 too")

# Export Data: a zip of CSVs, one for each time frame, read by any
# program, that Import Data takes back whole
m15.writerolls(low, [(start + 3600, -8.5)])
zp = os.path.join(tempfile.mkdtemp(), "low-data.zip")
check(m15.exportzip(low, zp) == [(15, 120), (1, 1800)], "every time frame exported")
with zipfile.ZipFile(zp) as z:
	check(sorted(z.namelist()) == ["MNQ.m1.csv", "MNQ.m15.csv", m15.ROLLFILE], "a CSV each and the rolls")
	lines = z.read("MNQ.m1.csv").decode("utf-8").splitlines()
check(lines[0] == "time,open,high,low,close" and len(lines) == 1801
	and int(lines[1].split(",")[0]) == start, "plain CSV, the time in seconds UTC")
check(m15.csvsin(zp) == ["MNQ.m15.csv", "MNQ.m1.csv"], "the higher time frames first")
back = tempfile.mkdtemp()
done = m15.importfile(back, zp)
check(done == [(15, 120, 0), (1, 1800, 0), (15, 0, 120)], "imported back, member by member: " + str(done))
for tf in (15, 1):
	check(np.array_equal(m15.Data(back, tf).rows(), m15.Data(low, tf).rows()), f"the same {m15.tfname(tf)} candles")
check(m15.importfile(back, zp) == [(15, 0, 120), (1, 0, 1800), (15, 0, 120)], "nothing twice from the zip")
try:
	m15.exportzip(tempfile.mkdtemp(), zp)
	check(False, "a journal without data is not exported")
except ValueError:
	check(zipfile.is_zipfile(zp) and len(m15.csvsin(zp)) == 2, "a journal without data is not exported, the zip left as it was")

# an m1 dump of another feed, whose prices differ from the stored m15 by an
# offset that changes when the contract rolls (here, on Wednesday 18 Nov)
rd, rsrc = tempfile.mkdtemp(), tempfile.mkdtemp()
wed = int(datetime(2026, 11, 17, 23, 0, tzinfo=timezone.utc).timestamp())	# Tue 18:00 NY, Wednesday's start
def px(t):
	return 1000 + ((t - start) // 60) % 50
def feed(t):	# the dump: 8.5 above the m15 up to Tuesday, 5.5 from Wednesday, a bad tick on Wednesday
	return px(t) + (8.5 if t < wed else 5.5)
with open(os.path.join(rsrc, "MNQ.m15.csv"), "w") as f:	# Monday 16 Nov to Thursday 19 Nov, m15
	f.write("time,open,high,low,close\n")
	for k in range(24, 4 * 24 * 4):
		t = start + 900 * k
		f.write(f"{t},{px(t)},{px(t) + 2},{px(t) - 2},{px(t + 840)}\n")
m15.importfile(rd, os.path.join(rsrc, "MNQ.m15.csv"))
dump = os.path.join(rsrc, "MNQ.m1.csv")
with open(dump, "w") as f:	# from Sunday 18:00, before the m15, to Thursday
	f.write("time_utc_close;open;high;low;close;volume\n")
	for k in range(60 * 24 * 4):
		t = start + 60 * k
		hi = feed(t) + 2 + (90 if t == wed + 3600 * 15 else 0)
		f.write(f"{datetime.fromtimestamp(t + 60, timezone.utc):%Y-%m-%d %H:%M:%S};{feed(t)};{hi};{feed(t) - 2};{feed(t)};1\n")
offs = []
m15.importfile(rd, dump, None, offs)
check([(d, o) for d, o in offs] == [(date(2026, 11, 16), -8.5), (date(2026, 11, 18), -5.5)], "an offset for each contract, found where the data overlap")
r1 = m15.Data(rd, 1).rows()
check(r1[0][1] == px(start) and r1[-1][4] == px(int(r1[-1][0])), "the m1 candles moved to match the m15")
rm = m15.Data(rd).rows()
check(rm[0][0] == start and rm[0][1] == px(start) and len(rm) == 4 * 24 * 4, "the m15 made of them, before the stored ones, matches too")
check(m15.rolls(rm, rm) == [(m15.daynos([start])[0], 0.0)], "no offset for the same data")

from PySide6.QtGui import QGuiApplication
app = QGuiApplication([])
import dataview
out = os.path.join(src, "w.png")
img = dataview.render(data, "w", date(2026, 11, 16), out)
check(img is not None and os.path.exists(out), "the week drawn")
check(dataview.render(data, "d", date(2026, 11, 17)) is not None, "a day drawn")
check(dataview.render(data, "d", date(2026, 12, 1)) is None, "nothing for a day without data")
g = dataview.Geom(m15d, "d", date(2026, 11, 16), 1, m1d)
check(g.ok and g.W == 1800 and dataview.render(m15d, "d", date(2026, 11, 16), None, 1, m1d) is not None, "a day drawn in m1, the same size")
old = {"shapes": [{"kind": "line", "p1": [g.L + (dataview.oldwidth("d", 1) - g.L - g.R) / 2, 300], "p2": [g.L, 300]}]}
new = dataview.onchart(dataview.fitted(old, g, 1), g)
check(abs(new["shapes"][0]["p1"][0] - (g.L + g.pw / 2)) < 0.5 and abs(new["shapes"][0]["p1"][1] - 300) < 0.11,
	"drawings of the wider charts of before moved to it")
same = dataview.onchart(dataview.fitted({**old, "width": 1800}, g, 1), g)["shapes"][0]["p1"]
check(abs(same[0] - old["shapes"][0]["p1"][0]) < 0.11, "and not those that say their width")

# other time frames typed as TradingView writes them
for text, tf in (("5", 5), ("45", 45), ("2H", 120), ("4h", 240), ("D", m15.DAILY), ("1W", m15.WEEKLY), ("M", m15.MONTHLY),
		("m15", 15), ("h4", 240), ("3m", 3), ("", None), ("2D", None), ("x", None), ("0", None)):
	check(m15.parsetf(text) == tf, f"time frame {text!r} is {tf}")
check(m15.needslow(5) and m15.needslow(45 + 5) and not m15.needslow(45) and not m15.needslow(120) and not m15.needslow(15),
	"m1 data for time frames under m15 or not made of m15 candles")
