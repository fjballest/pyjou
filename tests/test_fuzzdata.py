#
# headless tests: python3 tests/test_fuzzdata.py [seed [steps]]
# Random imports into a journal's data store (m15.Data.add): candles after,
# before and inside those kept, overlapping or not, replacing or not,
# with files made small so they are many. After each one the store must
# hold what a dict of candles by time says, no time in two files, and
# each file named after its first day. With no seed, a few seeds run.
# Also, the case it found: candles before the first ones, written with
# those into files, the last one named as the next file, which it lost.
#
import os
import random
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import m15

SEEDS = 30
STEPS = 40
T0 = 1767290400	# 2026-01-01 18:00 UTC
SIZES = [1500, 3000, 6000]	# small files: a day or two of m15 each

ok = True
def check(c, what):
	global ok
	if not c:
		print("FAIL " + what, flush=True)
	ok = ok and c
	return c

def candles(start, n, tf, r):
	ts = start + np.arange(n) * tf * 60
	px = np.round(np.array([r.uniform(100, 200) for _ in range(n)]), 2)
	return np.column_stack([ts, px, px + 1, px - 1, px])

def problems(d, tf, want):
	"""what is wrong with the store of journal d, holding want"""
	got = m15.Data(d, tf)
	raw = [(p, m15.readrows(p)) for p in got.files]
	times = np.concatenate([a[:, 0] for _, a in raw]) if raw else np.zeros(0)
	bad = []
	if len(got) != len(want) or not np.allclose(got.rows(), want):
		bad.append(f"has {len(got)} candles, not {len(want)}")
	if len(times) != len(np.unique(times)):
		bad.append("a time in two files")
	bad += [f"{os.path.basename(p)} is not named after its first day" for p, a in raw
		if os.path.basename(p) != m15.filename("X", a[0][0], tf)]
	return bad

def run(seed, steps, tf):
	r = random.Random(seed)
	d = tempfile.mkdtemp()
	m15.MAXFILE = m15.MAXLOW = r.choice(SIZES)
	model = {}	# time: candle
	data = m15.Data(d, tf)
	per = 86400 // (tf * 60)
	for i in range(steps):
		start = T0 + (r.randrange(40 * per)) * tf * 60
		rows = candles(start, r.randrange(1, 400), tf, r)
		rep = r.random() < 0.3
		data.add("X.csv", rows, "X", replace=rep)
		for row in rows:
			if rep or row[0] not in model:
				model[row[0]] = tuple(row)
		bad = problems(d, tf, np.array(sorted(model.values())))
		if not check(not bad, f"seed {seed} tf {tf} step {i}, {len(rows)} from {start}, replace {rep}: {bad}"):
			return
		if r.random() < 0.5:	# as read again by another window
			data = m15.Data(d, tf)

def beforefirst():
	"""candles before the first, rewritten with the first file's: the
	last file they make starts the day the second file does"""
	r = random.Random(1)
	d = tempfile.mkdtemp()
	m15.MAXFILE = 3000
	data = m15.Data(d)
	data.add("X.csv", candles(T0 + 86400 * 10 + 3600 * 12, 300, 15, r), "X")
	two = m15.Data(d)
	before = candles(T0 + 86400 * 7 + 3600 * 12, 10, 15, r)
	n = len(two)
	two.add("X.csv", before, "X")
	check(len(m15.Data(d)) == n + len(before), f"candles before the first kept with all the others: {len(m15.Data(d))} of {n + len(before)}")

beforefirst()
args = [int(a) for a in sys.argv[1:]]
if args:
	for tf in (15, 1):
		run(args[0], args[1] if len(args) > 1 else STEPS, tf)
else:
	for s in range(SEEDS):
		run(s, STEPS, 15 if s % 2 else 1)
print("ALL OK" if ok else "FAILED", flush=True)
sys.exit(0 if ok else 1)
