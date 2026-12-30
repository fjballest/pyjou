#
# made up candles, for a journal that is no one's: the practice journal of
# the tutorials (practice.py) and the screenshots of the manual
# (doc/mkshots.py). m1 candles of a random walk, wilder in the London and
# New York sessions, and the m15 made from them; the same every time.
#
import os

import numpy as np

import m15
import query

SEED = 2026
SYMBOL = "MNQ"
PRICE = 21000.0	# where it starts
DAYMIN = 23 * 60	# m1 candles of a day: 18:00 to 17:00 New York
VOL = ((-6, 0.6), (3, 1.3), (8, 1.0), (9.5, 2.6), (11, 1.4), (13.5, 1.8), (16, 0.8))	# (hour, how far a candle goes): Asia, London, NY

def utcof(n, hours):
	"""the UTC time (s) of day number n at hours, New York time"""
	wall = n * 86400 + int(hours * 3600)
	return wall - m15.nyoffset(wall + 5 * 3600)

def candles(start, end, seed=SEED):
	"""(days, rows): the day numbers Monday to Friday from date start up
	to end (not included), and their m1 candles, (time, o, h, l, c) rows"""
	rnd = np.random.default_rng(seed)
	hours = -6 + np.arange(DAYMIN) / 60
	vol = np.interp(hours, *zip(*VOL))
	days = [n for n in range(query.dayn(start), query.dayn(end)) if (n + 3) % 7 < 5]
	rows = []
	p = PRICE
	trend = 0.0
	for n in days:
		trend = 0.7 * trend + rnd.normal(0, 0.6) + (PRICE - p) / 3000	# some days go one way, around PRICE
		moves = (rnd.normal(trend * 0.03, 1, DAYMIN) + 0.2 * np.sin(np.arange(DAYMIN) / 40)) * vol * 3
		c = p + np.cumsum(moves)
		o = np.concatenate(([p], c[:-1]))
		h = np.maximum(o, c) + np.abs(rnd.normal(0, 1.5, DAYMIN)) * vol
		l = np.minimum(o, c) - np.abs(rnd.normal(0, 1.5, DAYMIN)) * vol
		t = np.array([utcof(n, x) for x in hours])
		rows.append(np.column_stack((t, *(np.round(x * 4) / 4 for x in (o, h, l, c)))))
		p = float(c[-1])
	return days, np.concatenate(rows)

def write(dir, start, end, seed=SEED):
	"""the candles of start to end (see candles) in journal dir, as its m1
	and m15 data; (days, rows)"""
	days, rows = candles(start, end, seed)
	m15.writerows(os.path.join(dir, m15.filename(SYMBOL, rows[0][0], 1)), rows)
	m15.writerows(os.path.join(dir, m15.filename(SYMBOL, rows[0][0], 15)), m15.resample(rows, 15))
	return days, rows
