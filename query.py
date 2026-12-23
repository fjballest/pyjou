#
# queries on the candles of a journal: a small language to ask about
# periods (years, months, weeks, days, sessions, hours, windows of time),
# their conditions (trend, consolidation, reversal, retrace: what price did
# in them), their highs
# and lows and when they were made, and what price did after (took the
# Asia low, then its high). A query gives a table: counts, shares,
# distributions or averages, by a key if asked. No widgets here; the
# window is in querywin.py.
#
#	dist week.high.day where mon uptrending
#	dist london.cond where asia consolidating
#	dist day.cond by month in 2025
#	share day consolidating by weekday
#	share day takes asia.low then asia.high on m5
#	share day soups asia.high by weekday on m5
#	dist session when day takes asia.low of days
#
# Times are New York's, as in m15.py: a trading day from 18:00 the day
# before to 17:00, a week from Sunday 18:00 to Friday 17:00.
#
import os
import re
import sys
from datetime import date, timedelta

import numpy as np

import libfiles
import m15
from qparse import KEYWORDS, STATES, STATS, UNITWORDS, Parser, QueryError, fromold, parse
__all__ = ["KEYWORDS", "Parser", "parse"]	# used by others, as query.parse...

DAY = 86400
H = 3600
EPOCH = m15.EPOCH
WEEKDAYS = ["mon", "tue", "wed", "thu", "fri"]
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
# windows of the day, in hours from its midnight (before it, negative)
SESSIONS = {"asia": (-4.0, 0.0), "london": (2.0, 5.0), "nyam": (7.0, 11.5), "nypm": (13.5, 16.0)}
# what is counted when a query names only these
UNITS = ["year", "month", "week", "day"]
# the periods before used for the average range: consolidation is a range
# smaller than a part of it
HISTORY = {"year": 3, "month": 6, "week": 8, "day": 20, "window": 20}
# the macros, as ICTlevels has them by default: :50 to :10 of every hour inside
# the London, NY AM and NY PM killzones, cut at their edges; named by the hour
MACROS = {}
for _a, _b in ((2.0, 5.0), (7.0, 11.5), (13.5, 16.0)):
	for _h in range(int(_a) - 1, int(_b) + 1):
		_s, _e = max(_h + 50 / 60, _a), min(_h + 70 / 60, _b)
		if _s < _e:
			MACROS[f"{_h + 1:02d}:00"] = (_s, _e)
SESSIONORDER = ["asia", "london", "nyam", "nypm"]
CONDS = ["uptrend", "downtrend", "upreversal", "downreversal", "consolidation", "chopping"]
AWAY = ["upaway", "downaway"]	# trending away from the open (Model.away), or "none"
BIG = ["upbig", "downbig"]	# a big trend from the open to awayend (Model.big), or "none"
GROUPS = {"consolidation": ("consolidation", "chopping"), "trendaway": tuple(AWAY), "bigtrend": tuple(BIG), "trend": ("uptrend", "downtrend"), "reversal": ("upreversal", "downreversal"), "up": ("up",), "down": ("down",),
	"inside": ("q1", "q2", "q3", "q4"), "upper": ("q3", "q4"), "lower": ("q1", "q2")}
# the thresholds of the conditions, which conditions.txt can change (CONDHELP)
DEFAULTS = {
	"against": 0.5,		# a reversal: the open this far from the extreme price went to first, as a part of the range
	"back": 0.5,		# a consolidation: the close this far back from the extreme price went to last
	"reverse": 0.67,	# a reversal: the close this far back from it
	"swing": 0.5,		# the swings of a period go at least this part of its range
	"chop": 4,			# chopping: a consolidation with this many swings or more...
	"wicks": 0.55,		# ...and this part of its candles' ranges wicks, at least
	"near": 0.02,		# a reject: coming this near a level, as a part of the average range of a day...
	"bounce": 0.1,		# ...and then going this far away from it, without a close past it
	"awayend": 16,		# trending away: a day is looked at from 09:30 to this hour (New York)...
	"awaystart": 5,		# ...going away at every candle from the one starting this many minutes after it...
	"awayjudas": 0.2,	# ...against its way at most this part of its range from the open (no Judas swing)...
	"awaypull": 0.3,	# ...pulling back at most this much from the extreme made so far...
	"awayback": 0.25,	# ...each candle closing at most this far from the extreme...
	"awaysize": 0.5,	# ...moving at least this part of the average range of those hours of the days before
	"bigend": 16,		# a big trend: a day from 09:30 to this hour, whole...
	"bigjudas": 0.2,	# ...going against its way at most this part of its range from the open...
	"bigpull": 0.4,		# ...pulling back at most this much from the extreme made so far...
	"bigback": 0.25,	# ...closing at most this far from the extreme it ends at...
	"bigsize": 1.0,		# ...with a range at least this many times the average of the days before
	"premarketstart": 7,	# the premarket range: from this hour (New York)...
	"premarketend": 9,	# ...to this one
}
AWAYTF = 5	# the candles trending away is found on, when there are (minutes)
CONDFILE = libfiles.CONDFILE	# in ~/lib/dayjournal, for every journal (Settings ▸ Advanced)
CONDHELP = """# the thresholds of the conditions of queries (View ▸ Queries), as parts of
# the range of the period (its high minus its low), from what price did in it:
# price goes from the open to one extreme (the high or the low it made first),
#	then to the other one, then to the close:
# against: the open this far from the first extreme, and the close not back
#	much, is a reversal (down to the low, then up to the high: upreversal)
# back: the close this far back from the last extreme is a consolidation, and
#	so is against and back at once (back and forth)
# reverse: the close this far back from the last extreme is a reversal the
#	other way (up, then all the way down and most of it back: upreversal)
# none of those: a trend, from the first extreme to the last
# swing: the swings a period has (its swings) go this far
# chop, wicks: a consolidation with chop swings or more, and this part of
#	its candles' ranges wicks (up and down, not bodies), is chopping (and
#	still a consolidation: is consolidation takes both)
# near, bounce: a level is rejected when price comes this near it (or wicks
#	past it), closes back on its side and goes bounce away before any close
#	past it; both as parts of the average range of the days before
# awayend, awaystart, awayjudas, awaypull, awayback, awaysize: a day
#	trends away (upaway or downaway, is trendaway takes both) when from
#	09:30 price moved at least awaysize of the average range of 09:30 to
#	awayend (an hour, New York) of the days before, going away at every
#	5-minute candle from the one starting awaystart minutes after 09:30 (a
#	minute or two of noise at the open is fine, chopping first is not):
#	at most awayjudas the other way from the open (no Judas swing),
#	pullbacks of at most awaypull from the extreme made so far, each
#	candle closing at most awayback from the extreme; what it does after
#	that move doesn't matter. A window of a day (a session) the same from
#	its start; weeks and months, whole
# bigend, bigjudas, bigpull, bigback, bigsize: a day is a big trend
#	(upbig or downbig, is bigtrend takes both) when from 09:30 to bigend,
#	whole, price went at most bigjudas the other way from the open,
#	pulled back at most bigpull from the extreme made so far, closed at
#	most bigback from the extreme it went to, and its range was at least
#	bigsize times the average of the days before (1 is as large)
# premarketstart, premarketend: the hours (New York, 9.5 is 09:30) of the
#	premarket range, the premarket gap: from its low to its high
"""

def defaulttext():
	"""conditions.txt with the defaults, explained"""
	return CONDHELP + "".join(f"{k} = {v:g}\n" for k, v in DEFAULTS.items())

def conditionstext():
	"""the text of conditions.txt, or defaulttext() when there is none or
	it is one of the first queries', whose conditions were others (flat)"""
	text = libfiles.read(CONDFILE)
	if text.strip() == "" or re.search(r"^\s*flat\s*=", text, re.M):
		return defaulttext()
	return text

def parseconditions(text):
	"""the thresholds set in text, name = value lines (# starts a
	comment), DEFAULTS for the others, and the numbers of the lines not
	understood"""
	th, bad = dict(DEFAULTS), []
	for i, line in enumerate(text.splitlines(), 1):
		line = line.split("#")[0].strip()
		if not line:
			continue
		k, eq, v = (x.strip() for x in line.partition("="))
		if eq and k in th and re.fullmatch(r"\d+(\.\d*)?|\.\d+", v):
			th[k] = float(v)
		else:
			bad.append(i)
	return th, bad

def thresholds():
	"""the thresholds of the conditions: DEFAULTS, with those set in conditions.txt"""
	return parseconditions(conditionstext())[0]

def zigzag(h, l, t):
	"""the turns of the zigzag of candles h, l whose moves are at least t
	(as in patterns.py): [(index, +1 a high / -1 a low)]"""
	out = []
	if not len(h):
		return out
	d = 0
	hi, hix, lo, lox = h[0], 0, l[0], 0
	for i in range(1, len(h)):
		if d >= 0 and h[i] > hi:
			hi, hix = h[i], i
		if d <= 0 and l[i] < lo:
			lo, lox = l[i], i
		if d >= 0 and hi - l[i] >= t and (d == 1 or hix < i):
			out.append((hix, 1))
			d, lo, lox = -1, l[i], i
		elif d <= 0 and h[i] - lo >= t and (d == -1 or lox < i):
			out.append((lox, -1))
			d, hi, hix = 1, h[i], i
	return out

# --- the candles ---

class Candles:
	"""the candles of time frame tf of a journal: arrays t (UTC), wall (New
	York's clock), o, h, l, c, and dayno, each candle's trading day"""
	def __init__(self, dir, tf=15):
		self.tf = tf
		base = basetf(dir, tf)
		d = m15.Data(dir, base)
		rows = d.rows()
		if tf != base and len(rows):
			rows = m15.resample(rows, tf)
		self.symbol = d.symbol
		self.set(rows)

	def set(self, rows):
		a = np.asarray(rows, dtype=float).reshape(-1, 5)
		self.t = a[:, 0].astype(np.int64)
		self.o, self.h, self.l, self.c = a[:, 1], a[:, 2], a[:, 3], a[:, 4]
		self.wall = self.t + m15.nyoffsets(self.t) if len(self.t) else self.t
		self.dayno = (self.wall - m15.DAYSTART * H) // DAY
		ns = np.unique(self.dayno)
		self.days = [int(n) for n in ns if (int(n) + 3) % 7 < 5]	# Monday to Friday
		self.dayindex = {n: k for k, n in enumerate(self.days)}

	@classmethod
	def fromrows(cls, rows, tf=15):
		c = cls.__new__(cls)
		c.tf, c.symbol = tf, None
		c.set(rows)
		return c

def basetf(dir, tf):
	"""the time frame kept in the journal that makes candles of tf"""
	have = sorted(set(m15.lowtfs(dir)) | {15})
	ok = [x for x in have if x <= tf and tf % x == 0]
	if not ok:
		raise QueryError(f"no data to make {m15.tfname(tf)} candles: there is {', '.join(m15.tfname(x) for x in have)}")
	return max(ok)

def daydate(n):
	return EPOCH + timedelta(days=int(n))

def dayn(d):
	return (d - EPOCH).days

# --- periods and values ---

class Period:
	"""a span of time: kind (year, month, week, day or window), key (the
	year, (year, month), Monday's or the day's number, or (day, name, a, b)
	for a window of hours a to b of a day), its wall times [s, e)"""
	def __init__(self, model, kind, key, s, e, name):
		self.m, self.kind, self.key, self.s, self.e, self.name = model, kind, key, s, e, name
		c = model.c
		self.i, self.j = (int(x) for x in np.searchsorted(c.wall, [s, e]))

	def __repr__(self):
		return self.label()

	def __eq__(self, o):
		return isinstance(o, Period) and (self.kind, self.key) == (o.kind, o.key)

	def __hash__(self):
		return hash((self.kind, self.key))

	def empty(self):
		return self.j <= self.i

	def firstday(self):
		return daydate((self.s - m15.DAYSTART * H) // DAY)

	def label(self):
		if self.kind == "year":
			return str(self.key)
		if self.kind == "month":
			return f"{self.key[0]}-{self.key[1]:02d}"
		if self.kind == "week":
			return f"week {daydate(self.key):%y-%m-%d}"
		if self.kind == "day":
			return f"{daydate(self.key):%a %y-%m-%d}"
		return f"{self.name} {daydate(self.key[0]):%a %y-%m-%d}"

	def date(self):
		"""the trading day it is, or starts with"""
		return daydate(self.key) if self.kind in ("day", "week") else (
			daydate(self.key[0]) if self.kind in ("window", "session", "macro") else self.firstday())

	# what it is made of
	def open(self):
		return None if self.empty() else float(self.m.c.o[self.i])

	def close(self):
		return None if self.empty() else float(self.m.c.c[self.j - 1])

	def high(self):
		if self.empty():
			return None
		k = self.i + int(self.m.c.h[self.i:self.j].argmax())
		return Extreme(float(self.m.c.h[k]), k, self.m)

	def low(self):
		if self.empty():
			return None
		k = self.i + int(self.m.c.l[self.i:self.j].argmin())
		return Extreme(float(self.m.c.l[k]), k, self.m)

	def range(self):
		if self.empty():
			return None
		return float(self.m.c.h[self.i:self.j].max() - self.m.c.l[self.i:self.j].min())

	def quarter(self, f):
		if self.empty():
			return None
		lo, hi = float(self.m.c.l[self.i:self.j].min()), float(self.m.c.h[self.i:self.j].max())
		return lo + f * (hi - lo)

	def mid(self):
		if self.empty():
			return None
		return float(self.m.c.h[self.i:self.j].max() + self.m.c.l[self.i:self.j].min()) / 2

	def dir(self):
		if self.empty():
			return None
		return "up" if self.close() >= self.open() else "down"

	def cond(self):
		return self.m.cond(self)

	def swings(self):
		return self.m.swings(self)

	def away(self):
		return self.m.away(self)

	def big(self):
		return self.m.big(self)

	def rel(self):
		"""its range as a part of the average range of the periods of its kind before"""
		a = self.m.avgrange(self)
		r = self.m.rangeof(self)
		return r / a if a and r is not None else None

	def move(self):
		"""close minus open"""
		return None if self.empty() else self.close() - self.open()

	def time(self):
		return Time(self.i, self.m) if not self.empty() else None

ATTRS = {"open": Period.open, "close": Period.close, "high": Period.high, "low": Period.low,
	"range": Period.range, "mid": Period.mid, "dir": Period.dir, "cond": Period.cond, "move": Period.move, "ce": Period.mid,
	"away": Period.away, "big": Period.big,
	"dq": lambda p: p.quarter(0.25), "uq": lambda p: p.quarter(0.75),
	"swings": Period.swings, "rel": Period.rel, "start": Period.time}

class Hour(int):
	"""an hour of the day, in the order of the trading day (18 first)"""
	def order(self):
		return (self - 18) % 24

class Clock(str):
	"""a time of the day, HH:MM, in the order of the trading day"""
	def order(self):
		h, m = self.split(":")
		return ((int(h) - 18) % 24) * 60 + int(m)

class Time:
	"""when something happened: the candle k"""
	def __init__(self, k, model):
		self.k, self.m = k, model

	def wall(self):
		return int(self.m.c.wall[self.k])

	def dayno(self):
		return int(self.m.c.dayno[self.k])

	def hours(self):
		"""hours from the midnight of its trading day: -6 is 18:00 the day before"""
		return (self.wall() - self.dayno() * DAY) / H

	def attr(self, name):
		w = self.wall()
		if name == "hour":
			return Hour((w % DAY) // H)
		if name == "time":
			return Clock(f"{(w % DAY) // H:02d}:{(w % H) // 60:02d}")
		if name == "day":
			return WEEKDAYS[(self.dayno() + 3) % 7] if (self.dayno() + 3) % 7 < 5 else "sun"
		if name == "session":
			h = self.hours()
			return next((s for s, (a, b) in SESSIONS.items() if a <= h < b), "other")
		if name == "date":
			return f"{daydate(self.dayno()):%y-%m-%d}"
		if name == "minute":
			return (w % H) // 60
		raise QueryError(f"a time has no {name}: it has hour, time, day, session, date")

	def __repr__(self):
		return f"{self.attr('date')} {self.attr('time')}"

class Extreme(Time):
	"""a high or a low: its price, and when it was made"""
	def __init__(self, price, k, model):
		super().__init__(k, model)
		self.price = price

	def __repr__(self):
		return m15.price(self.price)

def num(v):
	"""v as a number, or None"""
	if isinstance(v, Extreme):
		return v.price
	if isinstance(v, bool):
		return float(v)
	if isinstance(v, (int, float, np.integer, np.floating)):
		return float(v)
	return None

def show(v):
	"""v as a table writes it"""
	if v is None:
		return "none"
	if isinstance(v, Extreme):
		return m15.price(v.price)
	if isinstance(v, Zone):
		return repr(v)
	if isinstance(v, float):
		return m15.price(round(v, 2))
	return str(v)

class Zone:
	"""a range of prices: an opening gap (rthog, ndog, nwog), the premarket
	range, an FVG, or a
	quadrant of one; s and e, the wall times it is from (e, when it was
	made: what takes it is looked for after)"""
	def __init__(self, kind, low, high, s, e, model, **more):
		self.kind, self.low, self.high, self.s, self.e, self.m = kind, float(low), float(high), s, e, model
		self.more = more

	def __repr__(self):
		return f"{m15.price(self.low)}–{m15.price(self.high)}"

	def at(self, f):
		return self.low + f * (self.high - self.low)

	def quadrant(self, k):
		a, b = self.at((k - 1) / 4), self.at(k / 4)
		return Zone(f"{self.kind} q{k}", a, b, self.s, self.e, self.m)

	def where(self, x):
		"""where price x is: above, q4 (the top quarter)…q1, or below"""
		if x is None:
			return None
		if x > self.high:
			return "above"
		if x < self.low:
			return "below"
		if self.high <= self.low:
			return "q2"
		return f"q{min(4, int((x - self.low) / (self.high - self.low) * 4) + 1)}"

	def attr(self, a):
		if a == "high":
			return self.high
		if a == "low":
			return self.low
		if a in ("ce", "mid"):
			return self.at(0.5)
		if a == "dq":
			return self.at(0.25)
		if a == "uq":
			return self.at(0.75)
		if a in ("size", "range"):
			return self.high - self.low
		if a in ("q1", "q2", "q3", "q4"):
			return self.quadrant(int(a[1]))
		if a in self.more:
			return self.more[a]
		if a == "start":
			k = int(np.searchsorted(self.m.c.wall, self.e)) - 1
			return Time(max(0, k), self.m)
		raise QueryError(f"a {self.kind} has no {a}: it has high, low, ce, dq, uq, q1…q4, size, start"
			+ "".join(", " + k for k in self.more))

GAPS = ("rthog", "ndog", "nwog", "premarket")
RTHCLOSE, RTHOPEN = 16.25, 9.5	# the settlement and the open of the regular session, hours of the day
FVGRE = re.compile(r"(last)?(bull|bear)?fvg(s)?(?:_?(m?\d+|h\d+))?$")

def fvgname(a):
	"""(last, kind, count, tf) of an fvg attribute, or None: fvg, bullfvg,
	lastbearfvg, fvg5, fvgh1, fvgs15 (how many)"""
	m = FVGRE.match(a)
	if not m:
		return None
	tf = m.group(4)
	if tf:
		tf = int(tf[1:]) * 60 if tf[0] == "h" else int(tf.lstrip("m"))
	return bool(m.group(1)), m.group(2), bool(m.group(3)), tf

def goneaway(o, h, l, c, need, limits, start):
	"""whether the candles h, l, c from open o went away from it up to one
	of them, going away at every candle from the one at index start on
	(not chopping first, to move later), with a range of need or more:
	"up" or "down", the way of the longest such stretch, else None. Going
	away is, with limits (judas, pull, back) as parts of the range so far:
	at most judas the other way from the open (no Judas swing), pullbacks
	from the extreme made so far of at most pull, the candle closing at
	most back from the extreme"""
	judas, pull, back = limits
	best, way = -1, None
	for name, s in (("up", 1), ("down", -1)):
		hh, ll, cc, oo = (h, l, c, o) if s > 0 else (-l, -h, -c, -o)	# down: the same, upside down
		hi, lo = np.maximum.accumulate(hh), np.minimum.accumulate(ll)
		r = hi - lo
		pb = np.maximum.accumulate(np.concatenate(([0.0], hi[:-1] - ll[1:])))
		shape = (r > 0) & (cc >= oo) & ((oo - lo) <= judas * r) & (pb <= pull * r) & ((hi - cc) <= back * r)
		shape[:start] = True
		ok = np.logical_and.accumulate(shape) & (r >= need)	# going away at each candle from start on: no chop first
		ok[:start] = False
		k = np.flatnonzero(ok)
		if len(k) and k[-1] > best:
			best, way = k[-1], name
	return way

# --- the model: periods of the candles and their conditions ---

class Model:
	def __init__(self, candles, th=None, loader=None):
		self.c = candles
		self.th = th or dict(DEFAULTS)
		self.conds = {}
		self.lists = {}
		self.ranges = {}
		self.gaps = {}
		self.fvgs = {}
		self.loader = loader	# the candles of another time frame: loader(tf)
		self.awayfine = None	# the model of AWAYTF candles (awaymodel)

	def candles(self, tf):
		if tf is None or tf == self.c.tf:
			return self.c
		if self.loader is None:
			raise QueryError(f"no {m15.tfname(tf)} candles here")
		return self.loader(tf)

	def fine(self):
		"""candles of 15 minutes or less, where the opening gaps are found"""
		return self.c if self.c.tf <= 15 else self.candles(15)

	# opening gaps, as ICTlevels finds them
	def gap(self, kind, n):
		"""the opening gap kind of trading day n (of the week of n, for
		nwog), or None: rthog from the close at 16:15 of the day before to
		the open at 09:30; ndog from the close before 17:00 the day before to
		the open at 18:00 (none on Mondays: that is the nwog); nwog from
		Friday's close to the open of the week; premarket from the low to
		the high of the hours premarketstart to premarketend"""
		if kind == "nwog":
			n = n - (n + 3) % 7
		key = (kind, n)
		if key not in self.gaps:
			self.gaps[key] = self.findgap(kind, n)
		return self.gaps[key]

	def findgap(self, kind, n):
		if kind == "premarket":
			return self.premarket(n)
		c = self.fine()
		i = c.dayindex.get(n)
		if kind == "nwog" and i is None:	# the week's first day with candles
			i = next((c.dayindex[x] for x in range(n, n + 5) if x in c.dayindex), None)
			if i is None:
				return None
			n = c.days[i]
		if i is None or i == 0:
			return None
		prev = c.days[i - 1]
		monday = (n + 3) % 7 == 0 or n - prev > 1
		if kind == "ndog" and monday:
			return None
		if kind == "nwog" and not monday:
			return None
		if kind == "rthog":
			end, start = prev * DAY + RTHCLOSE * H, n * DAY + RTHOPEN * H
		else:
			end, start = prev * DAY + m15.DAYEND * H, n * DAY + m15.DAYSTART * H
		k = int(np.searchsorted(c.wall, end)) - 1	# the last candle before the close
		o = int(np.searchsorted(c.wall, start))	# the first after the open
		if k < 0 or o >= len(c.wall) or c.dayno[k] != prev or c.dayno[o] != n:
			return None
		settle, op = float(c.c[k]), float(c.o[o])
		e = int(c.wall[o])
		return Zone(kind, min(settle, op), max(settle, op), int(c.wall[k]), e, self,
			settle=settle, open=op, dir="up" if op >= settle else "down")

	def premarket(self, n):
		"""the premarket range of day n as a gap, or None"""
		p = self.window(n, "premarket", self.th["premarketstart"], self.th["premarketend"])
		hi, lo = p.high(), p.low()
		if hi is None or lo is None:
			return None
		c = self.c
		op, cl = float(c.o[p.i]), float(c.c[p.j - 1])
		return Zone("premarket", lo.price, hi.price, p.s, p.e, self,
			open=op, close=cl, dir="up" if cl >= op else "down")

	# fair value gaps
	def fvglist(self, p, tf, kind=None):
		"""the FVGs made in period p on candles of tf: [Zone], in order; a
		bullish one is a third candle whose low is above the high of the
		first, a bearish one the other way, each with the volume imbalances
		next to it (gaps between bodies)"""
		c = self.candles(tf)
		key = (p.kind, p.key, c.tf)
		if key not in self.fvgs:
			i, j = (int(x) for x in np.searchsorted(c.wall, [p.s, p.e]))
			out = []
			if j - i >= 3:
				o, h, l, cl = c.o[i:j], c.h[i:j], c.l[i:j], c.c[i:j]
				btop, bbot = np.maximum(o, cl), np.minimum(o, cl)	# the bodies
				up = np.flatnonzero(l[2:] > h[:-2])
				dn = np.flatnonzero(h[2:] < l[:-2])
				for k, bull in sorted([(k, True) for k in up] + [(k, False) for k in dn]):
					k3 = i + k + 2
					e = int(c.wall[k3]) + c.tf * 60
					# with the volume imbalances, as the FVGs indicator: a gap between the
					# bodies of the first two candles or of the last two makes it larger
					if bull:
						lo, hi = h[k], l[k + 2]
						if btop[k] < bbot[k + 1]:
							lo = btop[k]
						if bbot[k + 2] > btop[k + 1]:
							hi = bbot[k + 2]
						out.append(Zone("fvg", lo, hi, int(c.wall[i + k]), e, self, dir="bull"))
					else:
						lo, hi = h[k + 2], l[k]
						if bbot[k] > btop[k + 1]:
							hi = bbot[k]
						if btop[k + 2] < bbot[k + 1]:
							lo = btop[k + 2]
						out.append(Zone("fvg", lo, hi, int(c.wall[i + k]), e, self, dir="bear"))
			self.fvgs[key] = out
		lst = self.fvgs[key]
		return [z for z in lst if kind is None or z.more["dir"] == kind]

	# the periods
	def day(self, n):
		return Period(self, "day", n, n * DAY + m15.DAYSTART * H, n * DAY + m15.DAYEND * H, "day")

	def week(self, monday):
		return Period(self, "week", monday, monday * DAY + m15.DAYSTART * H, (monday + 4) * DAY + m15.DAYEND * H, "week")

	def month(self, y, mo):
		first = dayn(date(y, mo, 1))
		last = dayn(date(y + mo // 12, mo % 12 + 1, 1)) - 1
		return Period(self, "month", (y, mo), first * DAY + m15.DAYSTART * H, last * DAY + m15.DAYEND * H, "month")

	def year(self, y):
		first, last = dayn(date(y, 1, 1)), dayn(date(y, 12, 31))
		return Period(self, "year", y, first * DAY + m15.DAYSTART * H, last * DAY + m15.DAYEND * H, "year")

	def window(self, n, name, a, b, kind="window"):
		return Period(self, kind, (n, name, a, b), int(n * DAY + a * H), int(n * DAY + b * H), name)

	def session(self, n, name):
		"""the session name of day n, as one of the sessions in a row (prev
		session is the one before it, whatever its name)"""
		a, b = SESSIONS[name]
		return self.window(n, name, a, b, "session")

	def macro(self, n, name):
		"""the macro name (its hour, 09:00 for 08:50-09:10) of day n"""
		a, b = MACROS[name]
		return self.window(n, name, a, b, "macro")

	def periods(self, kind):
		"""every period of kind (year, month, week, day, session) with candles, in order"""
		if kind not in self.lists:
			days = self.c.days
			if kind == "day":
				out = [self.day(n) for n in days]
			elif kind == "week":
				out = [self.week(n) for n in sorted({n - (n + 3) % 7 for n in days})]
			elif kind == "month":
				out = [self.month(*k) for k in sorted({(daydate(n).year, daydate(n).month) for n in days})]
			elif kind == "year":
				out = [self.year(y) for y in sorted({daydate(n).year for n in days})]
			elif kind == "session":
				out = [self.session(n, s) for n in days for s in SESSIONORDER]
			elif kind == "macro":
				out = [self.macro(n, s) for n in days for s in MACROS]
			else:
				raise QueryError(f"no periods {kind}")
			self.lists[kind] = out
		return self.lists[kind]

	def shift(self, p, k):
		"""the period k after p (before, when k < 0), or None"""
		if p.kind == "window":
			n, name, a, b = p.key
			i = self.c.dayindex.get(n)
			if i is None or not 0 <= i + k < len(self.c.days):
				return None
			return self.window(self.c.days[i + k], name, a, b)
		lst = self.periods(p.kind)
		idx = self.index(p)
		if idx is None or not 0 <= idx + k < len(lst):
			return None
		return lst[idx + k]

	def index(self, p):
		key = ("index", p.kind)
		if key not in self.lists:
			self.lists[key] = {q.key: i for i, q in enumerate(self.periods(p.kind))}
		return self.lists[key].get(p.key)

	def containing(self, p, kind):
		"""the period of kind holding p"""
		d = p.date()
		if kind == "day":
			return self.day(dayn(d))
		if kind == "week":
			n = dayn(d)
			return self.week(n - (n + 3) % 7)
		if kind == "month":
			return self.month(d.year, d.month)
		if kind == "year":
			return self.year(d.year)
		raise QueryError(f"no {kind} holds a {p.kind}")

	# conditions
	def avgrange(self, p):
		"""the average range of the periods of p's kind before it"""
		n = HISTORY.get(p.kind, 20)
		rs = []
		q = self.window(*p.key) if p.kind in ("session", "macro") else p	# the same session, the days before
		for _ in range(n * 2):
			q = self.shift(q, -1)
			if q is None:
				break
			r = self.rangeof(q)
			if r:
				rs.append(r)
			if len(rs) == n:
				break
		return sum(rs) / len(rs) if len(rs) >= max(2, n // 2) else None

	def rangeof(self, p):
		k = (p.kind, p.key)
		if k not in self.ranges:
			self.ranges[k] = p.range()
		return self.ranges[k]

	def cond(self, p):
		"""the condition of period p, from what price did in it (see
		findcond), or None without candles"""
		k = (p.kind, p.key)
		if k not in self.conds:
			self.conds[k] = self.findcond(p)
		return self.conds[k]

	def swings(self, p):
		"""how many swings of at least th["swing"] of the range price made in p"""
		r = self.rangeof(p)
		if not r:
			return 0 if r is not None else None
		c = self.c
		return len(zigzag(c.h[p.i:p.j], c.l[p.i:p.j], self.th["swing"] * r))

	def findcond(self, p):
		"""the condition of p from its open, high, low and close and the order
		of its high and low: price goes from the open against the way it
		ends (to its first extreme), across the range (to the last one), and
		back some (to the close). With a, the part of the range from the open
		to the first extreme, and b, back from the last one to the close:
		consolidation: a >= against and b >= back (back and forth);
		reversal: a >= against, the way of the move across the range
			(down to the low first, then up: upreversal);
		reversal the other way: b >= reverse (up first, then down and
			most of it back up: upreversal);
		consolidation: b >= back (closing in the middle); either one is
			chopping when it chops (see chopping);
		trend: none of those, the way of the move across the range"""
		th = self.th
		r = self.rangeof(p)
		if r is None:
			return None
		if r <= 0:
			return "consolidation"
		o, c = p.open(), p.close()
		hi, lo = p.high(), p.low()
		up = lo.k < hi.k if lo.k != hi.k else c >= o	# low first: the move across the range goes up
		if up:
			a, b = (o - lo.price) / r, (hi.price - c) / r
		else:
			a, b = (hi.price - o) / r, (c - lo.price) / r
		way, other = ("up", "down") if up else ("down", "up")
		if (a >= th["against"] and b >= th["back"]) or (a < th["against"] and b < th["reverse"] and b >= th["back"]):
			return "chopping" if self.chopping(p) else "consolidation"
		if a >= th["against"]:
			return way + "reversal"
		if b >= th["reverse"]:
			return other + "reversal"
		return way + "trend"

	def away(self, p):
		"""whether price trended away from the start of p, and which way:
		upaway, downaway or none; None without candles. A day is looked at
		from 09:30 to th["awayend"], and so is a window of a day (a session,
		09:30-11:00) from its start to its end: it trends away when from its
		start, up to any candle (what it did after may be anything; a day
		going on, up to now), price moved at least awaysize of the average
		range of the same hours of the days before, and was going away
		already at each candle from the one starting awaystart minutes
		after the start (a day chopping first and trending later is not
		one), on candles of AWAYTF minutes when there are: it went at most
		awayjudas of its range the other way from the open (no Judas
		swing), each pullback from the extreme made so far was at most
		awaypull of it, and the candle closed at most awayback from the
		extreme. Other periods (weeks, months...) are looked at whole"""
		th = {k: self.th.get(k, DEFAULTS[k]) for k in DEFAULTS if k.startswith("away")}
		if p.kind == "day":
			p = self.window(p.key, "away", RTHOPEN, th["awayend"])
		if p.empty():
			return None
		if p.kind in ("window", "session", "macro"):
			return self.awaymodel(p).windowaway(p, th)
		way = self.whole(p, "away", th)
		return way + "away" if way else "none"

	def big(self, p):
		"""whether p was a big trend, and which way: upbig, downbig or none;
		None without candles. A day is looked at from 09:30 to th["bigend"],
		whole: from the open price went at most bigjudas of its range the
		other way (no Judas swing), each pullback from the extreme made so
		far was at most bigpull of it, it closed at most bigback from the
		extreme it went to, and its range was at least bigsize times the
		average range of the same hours of the days before (as trending
		away was first)"""
		th = {k: self.th.get(k, DEFAULTS[k]) for k in DEFAULTS if k.startswith("big")}
		if p.kind == "day":
			p = self.window(p.key, "big", RTHOPEN, th["bigend"])
		if p.empty():
			return None
		way = self.whole(p, "big", th)
		return way + "big" if way else "none"

	def whole(self, p, pfx, th):
		"""up, down or None: whether the candles of p from its start to its
		end went away from its open, with the thresholds pfx+judas, pull,
		back and size of th"""
		c = self.c
		k = p.j - p.i - 1
		a = self.avgrange(p)
		if a is None:
			return None	# too few days before to tell a big move
		limits = (th[pfx + "judas"], th[pfx + "pull"], th[pfx + "back"])
		return goneaway(float(c.o[p.i]), c.h[p.i:p.j], c.l[p.i:p.j], c.c[p.i:p.j], th[pfx + "size"] * a, limits, k)

	def awaymodel(self, p):
		"""the model on AWAYTF candles where window p trending away is
		found: this one when it has them, or those can't be made or have
		none in p"""
		if self.c.tf == AWAYTF or self.loader is None:
			return self
		if self.awayfine is None:
			try:
				c = self.loader(AWAYTF)
			except (QueryError, OSError, ValueError):
				c = None
			self.awayfine = Model(c, self.th, self.loader) if c is not None and len(c.t) else self
		if self.awayfine is not self and self.awayfine.window(*p.key, p.kind).empty():
			return self
		return self.awayfine

	def windowaway(self, p, th):
		"""Model.away of window p (of another model, of the same hours)"""
		p = self.window(*p.key, p.kind)
		c = self.c
		start = int(th["awaystart"] // c.tf)
		a = self.avgrange(p)
		if a is None:
			return "none"	# too few days before to tell a big move
		limits = (th["awayjudas"], th["awaypull"], th["awayback"])
		way = goneaway(float(c.o[p.i]), c.h[p.i:p.j], c.l[p.i:p.j], c.c[p.i:p.j], th["awaysize"] * a, limits, start)
		return way + "away" if way else "none"

	def chopping(self, p):
		"""whether consolidation p chops: many swings across its range, its
		candles mostly wicks, up and down"""
		c = self.c
		h, l = c.h[p.i:p.j], c.l[p.i:p.j]
		ranges = float((h - l).sum())
		if not ranges or self.swings(p) < self.th.get("chop", DEFAULTS["chop"]):
			return False
		bodies = float(np.abs(c.o[p.i:p.j] - c.c[p.i:p.j]).sum())
		return 1 - bodies / ranges >= self.th.get("wicks", DEFAULTS["wicks"])

	def soup(self, i, j, side, level):
		"""a turtle soup of level in [i, j): price takes it (above, side 1,
		or below, -1), a candle then closes back on the other side, and
		price does not go past the extreme of that take again before j.
		The candle that closed back, or None"""
		k = self.first(i, j, side, level)
		if k is None:
			return None
		c = self.c
		back = self.first(k, j, -side, level, close=True)	# the close back, maybe on the candle that took it
		if back is None:
			return None
		if side > 0:
			ext = c.h[k:back + 1].max()
			ok = back + 1 >= j or c.h[back + 1:j].max() <= ext
		else:
			ext = c.l[k:back + 1].min()
			ok = back + 1 >= j or c.l[back + 1:j].min() >= ext
		return back if ok else None

	def reject(self, i, j, level, near, bounce):
		"""price comes to level in [i, j) from the side it is on at i,
		within near of it or wicking past, with no close past it, and then
		goes bounce away from it before any close past it: the candle that
		came to it, or None"""
		if j <= i or level is None:
			return None
		c = self.c
		ref = c.c[i - 1] if i > 0 else c.o[i]
		if ref == level:
			ref = c.o[i]
		side = 1 if ref > level else -1	# above it: a support tested from above
		if side > 0:
			at = np.flatnonzero(c.l[i:j] <= level + near)
			past = np.flatnonzero(c.c[i:j] < level)
			away = c.h[i:j] >= level + bounce
		else:
			at = np.flatnonzero(c.h[i:j] >= level - near)
			past = np.flatnonzero(c.c[i:j] > level)
			away = c.l[i:j] <= level - bounce
		if not len(at):
			return None
		k = int(at[0])
		end = int(past[0]) if len(past) else j - i	# the first close past it ends the reject
		if end <= k:
			return None
		go = np.flatnonzero(away[k + 1:end])
		return i + k if len(go) else None

	def dayrange(self, p):
		"""the average range of the days before p's"""
		if p.kind == "day":
			d = p
		elif p.j > p.i:
			d = self.day(int(self.c.dayno[p.i]))
		else:
			return None
		return self.avgrange(d) or self.rangeof(d)

	def first(self, i, j, side, level, close=False):
		"""the first candle in [i, j) going above (side 1) or below (-1)
		level (closing past it, with close), or trading at it (side 0), or None"""
		if j <= i or level is None:
			return None
		c = self.c
		if side == 0:
			a = (c.l[i:j] <= level) & (c.h[i:j] >= level)
		elif close:
			a = c.c[i:j] > level if side > 0 else c.c[i:j] < level
		else:
			a = c.h[i:j] > level if side > 0 else c.l[i:j] < level
		k = np.flatnonzero(a)
		return i + int(k[0]) if len(k) else None

# the language is read by qparse.py

# --- running a query ---

def wordsof(node, out=None):
	"""the period names in a tree"""
	out = set() if out is None else out
	if isinstance(node, tuple):
		if node[0] == "name":
			out.add(node[1])
		if node[0] == "window":
			out.add("window")
		for x in (node[1:] if isinstance(node[0], str) else node):	# a step of a then starts with its period
			wordsof(x, out)
	elif isinstance(node, list):
		for x in node:
			wordsof(x, out)
	return out

def unitof(q):
	"""what the query counts: year, month, week or day, from the periods it
	names: the smallest of them, a day for sessions, a week for weekdays"""
	if q["unit"] is not None:
		return q["unit"]
	words = wordsof([q["what"], q["where"]] + q["by"])
	if "macro" in words:
		return "macro"
	if "session" in words:
		return "session"
	if "nwog" in words and not words & ({"day", "rthog", "ndog", "premarket", "window", "hour"} | set(SESSIONS)):
		return "week" if not words & {"month", "year"} else ("month" if "month" in words else "year")
	if words & (set(SESSIONS) | {"window", "hour", "rthog", "ndog", "premarket"}):
		# a session named as mon.asia keeps to the week
		if "day" in words or not words & set(WEEKDAYS):
			return "day"
	for u in ("day", "week", "month", "year"):
		if u in words or (u == "week" and words & set(WEEKDAYS)):
			if u == "day" and words & set(WEEKDAYS) and "week" in words:
				return "week"
			return u
	return "day"

class Run:
	"""a query run on a Model; only, (day numbers, Monday day numbers) of
	the days and weeks to count, as a search in the list leaves them"""
	def __init__(self, model, q, only=None):
		self.m = model
		self.q = q
		self.only = only
		self.unit = unitof(q)

	def kept(self, p):
		if self.only is None:
			return True
		days, weeks = self.only
		if p.kind == "week":
			return p.key in weeks
		if p.kind in ("day", "window", "session", "macro"):
			return p.date() and dayn(p.date()) in days
		a, b = (p.s - m15.DAYSTART * H) // DAY, (p.e - m15.DAYSTART * H) // DAY
		return any(a <= n <= b for n in days)

	def units(self):
		ps = self.m.periods(self.unit)
		span = self.q["in"]
		if span is None:
			return ps
		if span[0] == "last":
			_, n, u = span
			end = daydate(self.m.c.days[-1]) if self.m.c.days else date.today()
			days = {"day": n, "week": 7 * n, "month": 31 * n, "year": 366 * n}[u]
			if u == "day":	# trading days
				return ps[-n:] if self.unit == "day" else [p for p in ps if p.date() > end - timedelta(days=n * 7 // 5 + 2)]
			start = end - timedelta(days=days)
			return [p for p in ps if p.date() > start]
		_, a, b = span
		return [p for p in ps if a <= p.date() <= b]

	# periods
	def period(self, base, u):
		"""the period base names for the unit u, or None"""
		m = self.m
		if base[0] == "rel":
			p = self.period(base[2], u)
			return m.shift(p, base[1]) if p is not None else None
		if base[0] == "window":
			_, name, a, b = base
			d = self.dayof(u, name)
			return m.window(d, name, a, b) if d is not None else None
		name = base[1]
		if name in GAPS:
			if name == "nwog" and u.kind in ("week", "month", "year"):
				return m.gap(name, (u if u.kind == "week" else m.containing(u, "week")).key)
			return m.gap(name, self.dayof(u, name))
		if name == "session":
			if u.kind == "session":
				return u
			raise QueryError("which session? Name it (asia, london, nyam, nypm), or count sessions")
		if name == "macro":
			if u.kind == "macro":
				return u
			raise QueryError("which macro? Count macros (any macro: count macro), or say 08:50-09:10")
		if name in UNITS:
			if name == u.kind:
				return u
			if u.kind in ("window", "session", "macro") or UNITS.index(name) < UNITS.index(u.kind):
				return m.containing(u, name)
			raise QueryError(f"which {name} of the {u.kind}? Name it, as mon or asia, or count {name}s")
		if name in WEEKDAYS:
			wk = u if u.kind == "week" else m.containing(u, "week")
			return m.day(wk.key + WEEKDAYS.index(name))
		if name in SESSIONS:
			d = self.dayof(u, name)
			a, b = SESSIONS[name]
			return m.window(d, name, a, b) if d is not None else None
		if name in MONTHS:
			y = u.date().year
			return m.month(y, MONTHS.index(name) + 1)
		m_ = re.fullmatch(r"h(\d{1,2})", name)
		if m_:
			h = int(m_.group(1))
			a = h - 24 if h >= 18 else h
			return m.window(self.dayof(u, name), name, a, a + 1)
		raise QueryError(f"what is {name}? A period is year, month, week, day, session, macro, mon…fri, asia, london, nyam, nypm, "
			"h9 (an hour) or 08:30-10:00")

	def dayof(self, u, name):
		if u.kind == "day":
			return u.key
		if u.kind in ("window", "session", "macro"):
			return u.key[0]
		if u.kind == "week" and name == "nwog":
			return u.key
		raise QueryError(f"{name} of which day? Count days, or say mon.{name}")

	def node(self, n, u, scope=None):
		"""the value of expression n for unit u"""
		t = n[0]
		if t == "num":
			return n[1]
		if t == "bin":
			a, b = num(self.node(n[2], u)), num(self.node(n[3], u))
			if a is None or b is None:
				return None
			op = n[1]
			if op == "/" and b == 0:
				return None
			return {"+": a + b, "-": a - b, "*": a * b, "/": a / b if b else None}[op]
		if t == "path":
			return self.path(n, u)
		if t == "when":
			tm = self.happened(n[1], u)
			return self.attrs(tm, n[2], u) if tm is not None else None
		raise QueryError("a value was expected")

	def path(self, n, u, periodok=True):
		_, base, attrs = n
		if base[0] == "name" and base[1] not in UNITS + ["session", "macro"] + WEEKDAYS + list(SESSIONS) + MONTHS + list(GAPS) \
				and not re.fullmatch(r"h\d{1,2}", base[1]):
			raise QueryError(f"what is {base[1]}? A period is year, month, week, day, session, macro, mon…fri, asia, london, nyam, nypm, "
				"h9 (an hour) or 08:30-10:00")
		v = self.period(base, u)
		rest = list(attrs)
		# a.b.c: periods inside periods, then what they are
		while v is not None and rest and isinstance(v, Period) and rest[0] not in ATTRS and not fvgname(rest[0]):
			v = self.period(("name", rest.pop(0)), v)
		if v is None:
			return None
		return self.attrs(v, rest, u)

	def attrs(self, v, names, u=None):
		for a in names:
			if v is None:
				return None
			if a == "limit":
				raise QueryError("limit is the high or the low, for what happened or a condition: day soups asia.limit")
			if a in GAPS and not isinstance(v, (Period, Zone)) and num(v) is not None:
				g = self.m.gap(a, self.dayof(u, a)) if u is not None else None	# where the price is, in the gap
				v = g.where(num(v)) if g is not None else None
				continue
			if isinstance(v, Zone):
				v = v.attr(a)
				continue
			if isinstance(v, Period) and fvgname(a):
				last, kind, count, tf = fvgname(a)
				lst = self.m.fvglist(v, tf, kind)
				v = len(lst) if count else ((lst[-1] if last else lst[0]) if lst else None)
				continue
			if isinstance(v, Period):
				if a not in ATTRS:
					raise QueryError(f"a period has no {a}: it has {', '.join(ATTRS)}")
				v = ATTRS[a](v)
			elif isinstance(v, Time):
				if a == "price" and isinstance(v, Extreme):
					v = v.price
				else:
					v = v.attr(a)
			else:
				raise QueryError(f"{show(v)} has no {a}")
		return v

	# conditions
	def cond(self, n, u):
		t = n[0]
		if t == "and":
			return self.cond(n[1], u) and self.cond(n[2], u)
		if t == "or":
			return self.cond(n[1], u) or self.cond(n[2], u)
		if t == "not":
			return not self.cond(n[1], u)
		if t == "is":
			_, a, val, neg = n
			v = self.node(a, u)
			if isinstance(v, Period) and val in ("up", "down"):
				v = v.dir()
			elif isinstance(v, Period) and val in AWAY + ["trendaway"]:
				v = v.away()
			elif isinstance(v, Period) and val in BIG + ["bigtrend"]:
				v = v.big()
			elif isinstance(v, Period):
				v = v.cond()
			if v is None:
				return False
			ok = self.matches(v, val)
			return ok != neg
		if t == "cmp":
			_, op, a, b = n
			x, y = self.node(a, u), self.node(b, u)
			if num(x) is not None and num(y) is not None:
				x, y = num(x), num(y)
			elif isinstance(x, Time) and isinstance(y, Time):
				x, y = x.k, y.k
			if x is None or y is None:
				return False
			try:
				return {">": x > y, "<": x < y, ">=": x >= y, "<=": x <= y, "==": x == y, "!=": x != y}[op]
			except TypeError:
				raise QueryError(f"can't compare {show(x)} and {show(y)}")
		if t == "seq":
			return self.seq(n, u) is not None
		if t == "inside":
			x, z = num(self.node(n[1], u)), self.node(n[2], u)
			if isinstance(z, Period):
				r = z.high(), z.low()
				z = None if r[0] is None else Zone(z.name, r[1].price, r[0].price, z.s, z.e, self.m)
			if x is None or z is None:
				return False
			if not isinstance(z, Zone):
				raise QueryError("inside what? a period, a gap, an FVG or a quadrant: inside rthog.q4")
			return z.low <= x <= z.high
		if t == "true":
			v = self.node(n[1], u)
			if isinstance(v, Period):
				return not v.empty()
			return bool(v) and v is not None
		raise QueryError("a condition was expected")

	@staticmethod
	def matches(v, val):
		s = str(v).lower()
		if val in GROUPS:
			return s in GROUPS[val]
		if isinstance(v, (int, float)) and re.fullmatch(r"\d+(\.\d+)?", val):
			return float(v) == float(val)
		return s == val

	def happened(self, n, u):
		"""the time of events n, or of the first of an or of them (a
		limit: the high or the low), or None"""
		if n[0] == "or":
			ts = [t for t in (self.happened(n[1], u), self.happened(n[2], u)) if t is not None]
			return min(ts, key=lambda t: t.k) if ts else None
		return self.seq(n, u)

	def seq(self, n, u):
		"""the time of the last of the events of n, each after the one
		before, or None if one of them did not happen"""
		after = None
		for scope, verb, target, close in n[1]:
			p = self.path(scope, u) if scope is not None else u
			if not isinstance(p, Period):
				raise QueryError("what takes a level is a period: day takes asia.low")
			lv = self.node(target, u)
			if verb == "fills":
				k = self.fill(p, lv, after)
				if k is None:
					return None
				after = k
				continue
			level = num(lv)
			if level is None:
				return None
			side = 0
			if verb in ("takes", "soups"):
				last = target[2][-1] if target[0] == "path" and target[2] else None
				if last not in ("high", "low"):
					raise QueryError(f"{verb} is for a high or a low (day {verb} asia.low); "
						"for other levels say above or below")
				side = 1 if last == "high" else -1
			elif verb in ("touches", "rejects"):
				side = 0
			else:
				side = 1 if verb == "above" else -1
			i = p.i
			src = self.source(target, u)	# what is taken is looked for after the period it comes from
			if src is not None and src.e > p.s:
				i = max(i, int(np.searchsorted(self.m.c.wall, src.e)))
			if after is not None:
				i = max(i, after + 1)
			if verb == "soups":
				k = self.m.soup(i, p.j, side, level)
			elif verb == "rejects":
				r = self.m.dayrange(p)
				if not r:
					return None
				th = self.m.th
				k = self.m.reject(i, p.j, level, th["near"] * r, th["bounce"] * r)
			else:
				k = self.m.first(i, p.j, side, level, close)
			if k is None:
				return None
			after = k
		return Time(after, self.m)

	def fill(self, p, z, after):
		"""the candle of p that fills zone z (after candle after): trades
		to its far side, the low of a gap up or a bullish FVG, the high of a
		gap down or a bearish one; a quadrant from the side price is on"""
		if z is None:
			return None
		if not isinstance(z, Zone):
			raise QueryError("fills is for a gap or an FVG, or a quarter of one: nyam fills rthog, day fills nyam.fvg5")
		c = self.m.c
		i = max(p.i, int(np.searchsorted(c.wall, z.e)))
		if after is not None:
			i = max(i, after + 1)
		if i >= p.j:
			return None
		d = z.more.get("dir")
		if d is None:	# a quarter: from where price is
			ref = c.c[i - 1] if i > 0 else c.o[i]
			d = "up" if ref >= z.attr("ce") else "down"
		if d in ("up", "bull"):
			return self.m.first(i, p.j, -1, z.low + 1e-9) if c.l[i:p.j].min() <= z.low else None
		return self.m.first(i, p.j, 1, z.high - 1e-9) if c.h[i:p.j].max() >= z.high else None

	def source(self, n, u):
		"""the period a level comes from (asia for asia.low), or None"""
		if n[0] != "path":
			return None
		if n[2] and n[2][-1] in ("high", "low", "ce", "mid", "dq", "uq", "open", "close", "settle"):
			v = self.path(("path", n[1], n[2][:-1]), u)	# what the level is of
			return v if isinstance(v, (Period, Zone)) else None
		return None

	def keyof(self, k, u):
		if k[0] == "key":
			d = u.date()
			name = k[1]
			if name == "weekday":
				return d.strftime("%a") if u.kind in ("day", "window", "session", "macro") else None
			if name in ("session", "macro"):
				return u.name if u.kind in ("window", "session", "macro") else None
			if name == "month":
				return f"{d:%Y-%m}"
			if name == "monthname":
				return d.strftime("%b")
			if name == "year":
				return str(d.year)
			if name == "quarter":
				return f"{d.year} Q{(d.month - 1) // 3 + 1}"
			if name == "hour":
				raise QueryError("by hour of what? say by day.high.hour, or hour when …")
		v = self.node(k, u)
		if isinstance(v, Period):
			v = v.cond()
		return v if isinstance(v, Clock) or (isinstance(v, (int, float)) and not isinstance(v, bool)) else show(v)

	def run(self):
		q = self.q
		stat = q["stat"]
		rows = []	# (unit, keys, value)
		self.total = 0	# the periods with candles, before the list's search and where
		for u in self.units():
			if u.empty():
				continue
			self.total += 1
			if not self.kept(u):
				continue
			if q["where"] is not None and not self.cond(q["where"], u):
				continue
			keys = tuple(self.keyof(k, u) for k in q["by"])
			if any(k is None for k in keys):
				continue
			if stat == "share":
				v = self.cond(q["what"], u)
			elif stat in ("count", "list"):
				v = u
			else:
				w = q["what"]
				v = self.node(w, u)
				if isinstance(v, Period):
					v = v.cond() if stat == "dist" else v.range()
				if v is None and w[0] == "path" and w[2] and w[2][-1] in ("cond", "dir", "away", "big"):
					continue	# a period with no candles (a holiday) has no condition: left out
			rows.append((u, keys, v))
		return Result(self, rows)

class Result:
	"""what a query gives: a table (headers, rows) and what its chart is"""
	def __init__(self, run, rows):
		self.run = run
		self.q = run.q
		self.unit = run.unit
		self.items = rows
		self.n = len(rows)
		self.periods = [u for u, _, _ in rows]
		self.pct = self.q["stat"] in ("dist", "share")	# the chart's values are percents
		self.make()

	def make(self):
		q, rows = self.q, self.items
		stat = q["stat"]
		nk = len(q["by"])
		self.chart = "bars"
		if stat == "list":
			self.headers = [self.unit] + [label(k) for k in q["by"]]
			self.rows = [[u.label()] + [show(k) for k in keys] for u, keys, _ in rows]
			self.chart = None
			return
		groups = {}
		for u, keys, v in rows:
			groups.setdefault(keys, []).append(v)
		order = sorted(groups, key=sortkey)
		if stat == "dist":
			vals = [v for _, _, v in rows]
			numeric = all(isinstance(v, (int, float, np.integer)) and not isinstance(v, bool) for v in vals if v is not None)
			isfloat = numeric and any(isinstance(v, float) and v != int(v) for v in vals if v is not None)
			if isfloat:
				edges = bins([v for v in vals if v is not None])
				binof = lambda v: None if v is None else binlabel(edges, v)
				cats = [binlabel(edges, e) for e in edges[:-1]]
			else:
				binof = lambda v: None if v is None else (v if numeric or isinstance(v, Clock) else show(v))
				cats = sorted({binof(v) for v in vals if v is not None}, key=catkey)
			if any(v is None for v in vals):
				cats.append("none")
			self.cats = [show(c) for c in cats]
			if nk == 0:
				counts = countof([binof(v) for v in vals], cats)
				tot = sum(counts)
				self.headers = [label(q["what"]), self.unit + "s", "%"]
				self.rows = [[show(c), n, pct(n, tot)] for c, n in zip(cats, counts)]
				self.series = {"": [100 * n / tot if tot else 0 for n in counts]}
			else:	# a row a key, a column a value: shares in the row
				self.headers = [" / ".join(label(k) for k in q["by"])] + self.cats + [self.unit + "s"]
				self.rows, self.series = [], {}
				for k in order:
					counts = countof([binof(v) for v in groups[k]], cats)
					tot = sum(counts)
					self.rows.append([" ".join(show(x) for x in k)] + [pct(n, tot) for n in counts] + [tot])
					self.series[" ".join(show(x) for x in k)] = [100 * n / tot if tot else 0 for n in counts]
				self.chart = "grid"
			return
		if stat in ("count", "share") or stat in ("avg", "median", "min", "max", "sum"):
			if stat == "share":
				f = lambda vs: (100 * sum(1 for v in vs if v) / len(vs)) if vs else None
				name = "% " + label(q["what"])
			elif stat == "count":
				f = len
				name = self.unit + "s"
			else:
				fn = {"avg": np.mean, "median": np.median, "min": np.min, "max": np.max, "sum": np.sum}[stat]
				def f(vs):
					xs = [num(v) if not isinstance(v, Time) or isinstance(v, Extreme) else v.hours() for v in vs]
					xs = [x for x in xs if x is not None]
					return float(fn(xs)) if xs else None
				name = f"{stat} {label(q['what'])}"
			if nk == 0:
				v = f(groups.get((), []))
				self.headers = [name] if stat == "count" else [name, self.unit + "s"]
				self.rows = [[fmt(stat, v)] + ([] if stat == "count" else [self.n])]
				self.series = {"": [v or 0]}
				self.cats = [name]
				self.chart = None
			else:
				k1 = sorted({k[0] for k in order}, key=sortkey)
				k2 = sorted({k[1] for k in order}, key=sortkey) if nk == 2 else [None]
				self.cats = [show(x) for x in k1]
				self.headers = [label(q["by"][0])] + ([name, self.unit + "s"] if nk == 1 else [show(x) for x in k2])
				self.rows, self.series = [], {}
				if nk == 1:
					vals = [f(groups[(a,)]) for a in k1]
					self.rows = [[show(a), fmt(stat, v), len(groups[(a,)])]
						for a, v in zip(k1, vals)]
					self.series = {"": [v or 0 for v in vals]}
				else:
					for a in k1:
						vals = [f(groups[(a, b)]) if (a, b) in groups else None for b in k2]
						self.rows.append([show(a)] + [fmt(stat, v) for v in vals])
					self.series = {show(b): [f(groups[(a, b)]) or 0 if (a, b) in groups else 0 for a in k1] for b in k2}
					self.chart = "grid"
			return
		raise QueryError(f"no {stat}")

	def text(self):
		"""the table as text, for a terminal"""
		rows = [[str(x) for x in r] for r in [self.headers] + self.rows]
		w = [max(len(r[i]) for r in rows) for i in range(len(self.headers))]
		out = ["  ".join(c.rjust(w[i]) if i else c.ljust(w[i]) for i, c in enumerate(r)) for r in rows]
		out.insert(1, "  ".join("-" * x for x in w))
		return "\n".join(out) + f"\n\n{self.summary()}"

	def summary(self):
		c = self.run.m.c
		tf = m15.tfname(c.tf)
		tot = getattr(self.run, "total", self.n)
		if not self.periods:
			return f"no {self.unit}s of {tot} ({tf})" if tot else f"no {self.unit}s ({tf})"
		of = f" of {tot}" if tot != self.n else ""
		return f"on {self.n}{of} {self.unit}{'s' if self.n != 1 or of else ''}, {self.periods[0].date():%y-%m-%d} to " \
			f"{self.periods[-1].date():%y-%m-%d} ({tf})"

def fmt(stat, v):
	if v is None:
		return "–"
	if stat == "share":
		return f"{v:.0f}%"
	return show(round(v, 2) if isinstance(v, float) else v)

def countof(xs, cats):
	out = [0] * len(cats)
	idx = {c: i for i, c in enumerate(cats)}
	for x in xs:
		x = "none" if x is None else x
		if x in idx:
			out[idx[x]] += 1
	return out

def pct(n, tot):
	return f"{100 * n / tot:.0f}%" if tot else "–"

ORDER = {w: i for i, w in enumerate(WEEKDAYS + ["sun"])}
ORDER.update({c: 10 + i for i, c in enumerate(CONDS + AWAY + BIG)})
ORDER.update({s: 30 + i for i, s in enumerate(list(SESSIONS) + ["other"])})
ORDER.update({d.lower(): 40 + i for i, d in enumerate(["Mon", "Tue", "Wed", "Thu", "Fri"])})
ORDER.update({m: 50 + i for i, m in enumerate(MONTHS)})
ORDER.update({"up": 70, "down": 71, "none": 99})

def catkey(c):
	if isinstance(c, (Hour, Clock)):
		return (0, c.order(), "")
	if isinstance(c, (int, float)):
		return (0, c, "")
	s = str(c).lower()
	return (1, ORDER.get(s, 80), s)

def sortkey(k):
	return tuple(catkey(x) for x in k) if isinstance(k, tuple) else catkey(k)

def bins(xs, n=10):
	lo, hi = min(xs), max(xs)
	if hi <= lo:
		return [lo, lo + 1]
	step = niceround((hi - lo) / n)
	a = np.floor(lo / step) * step
	edges = [a]
	while edges[-1] <= hi:
		edges.append(edges[-1] + step)
	return edges

def niceround(x):
	e = 10 ** np.floor(np.log10(x))
	for f in (1, 2, 2.5, 5, 10):
		if x <= f * e:
			return f * e
	return 10 * e

def binlabel(edges, v):
	k = max(0, min(len(edges) - 2, int(np.searchsorted(edges, v, "right")) - 1))
	return f"{m15.price(edges[k])}–{m15.price(edges[k + 1])}"

def label(n):
	"""an expression as the query wrote it, roughly"""
	if n is None:
		return ""
	t = n[0]
	if t == "key":
		return n[1]
	if t == "num":
		return show(n[1])
	if t == "path":
		return ".".join([baselabel(n[1])] + n[2])
	if t == "when":
		return ".".join(n[2]) + " when " + label(n[1])
	if t == "bin":
		return f"{label(n[2])} {n[1]} {label(n[3])}"
	if t == "is":
		return f"{label(n[1])} is {'not ' if n[3] else ''}{n[2]}"
	if t == "cmp":
		return f"{label(n[2])} {n[1]} {label(n[3])}"
	if t == "seq":
		return " then ".join(f"{verbs(s)} {label(x)}" for s in [n[1]] for (_, v, x, c) in s for verbs in
			[lambda s, v=v, c=c: ("closes " if c else "") + v])
	if t in ("and", "or"):
		return f"{label(n[1])} {t} {label(n[2])}"
	if t == "not":
		return "not " + label(n[1])
	if t == "true":
		return label(n[1])
	return t

def baselabel(b):
	if b[0] == "name":
		return b[1]
	if b[0] == "window":
		return b[1]
	if b[0] == "rel":
		return ("prev " if b[1] < 0 else "next ") + baselabel(b[2])
	return "?"

# --- the whole thing ---

DEFFILE = "definitions.txt"
DEFRE = re.compile(r"^\s*([A-Za-z_]\w*)\s*:=\s*(.*?)\s*$")

def readdefs(dir):
	"""the names defined in the journal's definitions.txt: {name: text}"""
	out = {}
	try:
		with open(os.path.join(dir, DEFFILE), encoding="utf-8") as f:
			for line in f:
				m = DEFRE.match(line.split("#")[0])
				if m and m.group(2):
					out[m.group(1)] = fromold(m.group(2))
	except OSError:
		pass
	return out

def writedefs(dir, defs):
	with open(os.path.join(dir, DEFFILE), "w", encoding="utf-8") as f:
		f.write("# names for parts of queries (View ▸ Queries): name := what it stands for\n")
		for k, v in defs.items():
			f.write(f"{k} := {v}\n")

def reserved():
	"""the words a definition can't take as its name"""
	return (set(STATS) | KEYWORDS | set(UNITS) | {"session", "macro", "prev", "next", "weekday", "monthname",
		"quarter", "hour"} | set(UNITWORDS) | set(STATES) | set(WEEKDAYS) | set(MONTHS) | set(SESSIONS) | set(CONDS) | set(AWAY) | set(BIG) | set(GROUPS)
		| set(GAPS) | set(ATTRS) | {"limit", "q1", "q2", "q3", "q4", "ce", "dq", "uq", "size", "settle", "time", "date", "day"})

def expand(text, defs, depth=0):
	"""text with each name defined replaced by what it stands for, in
	parentheses when that is more than one word; names after a dot are
	attributes and stay"""
	if not defs or depth > 10:
		return text

	def sub(m):
		v = defs.get(m.group(1))
		if v is None:
			return m.group(0)
		v = expand(v, defs, depth + 1)
		return f"({v})" if re.search(r"\s", v) else v
	return re.sub(r"(?<![\w.:])([A-Za-z_]\w*)(?![\w:])", sub, text)

MOVEFILE = "moves.txt"	# the conditions of each day, found once (see daymoves)
MOVESVERSION = 5	# bump when how a condition is found changes, so moves.txt is found again

def daymoves(dir, rows, fine=None):
	"""{date: (condition, ...)} of the trading days of the m15 candles rows
	of journal dir: the condition of the day and, when it trended away
	from 09:30, upaway or downaway. Those kept in its moves.txt, and those
	not there yet found now and added to it (a day once it is over: a
	later day has candles, or its own reach its end); the day going on
	only when it trends away so far, not kept. Found again when the
	thresholds of the conditions change. fine are candles of a lower time
	frame, (rows, tf), for trending away"""
	th = thresholds()
	sig = f"# v{MOVESVERSION} " + " ".join(f"{k}={v:g}" for k, v in th.items())
	p = os.path.join(dir, MOVEFILE)
	kept = {}
	try:
		with open(p, encoding="utf-8") as f:
			lines = f.read().splitlines()
		if lines and lines[0] == sig:
			for line in lines[1:]:
				a = line.split()
				if len(a) >= 2:
					try:
						kept[date.fromisoformat(a[0])] = tuple(a[1:])
					except ValueError:
						pass
	except OSError:
		pass
	if rows is None or not len(rows):
		return kept
	c = Candles.fromrows(rows)
	if not c.days:
		return kept
	todo = [n for n in c.days if daydate(n) not in kept]
	if not todo:
		return kept
	loader = None
	if fine is not None and len(fine[0]) and AWAYTF % fine[1] == 0:
		loader = lambda tf: Candles.fromrows(m15.resample(fine[0], tf), tf)
	m = Model(c, th, loader)
	last = c.days[-1]
	lastend = int(c.wall[-1]) + 15 * 60
	new, live = {}, {}
	for n in todo:
		if n == last and lastend < n * DAY + m15.DAYEND * H:	# still going on: not kept, trending away so far
			p1 = m.day(n)
			live[daydate(n)] = tuple(a for a in (m.away(p1), m.big(p1)) if a in AWAY + BIG)
			if not live[daydate(n)]:
				del live[daydate(n)]
			continue
		p1 = m.day(n)
		v = m.cond(p1)
		if v is not None:
			new[daydate(n)] = (v,) + tuple(a for a in (m.away(p1), m.big(p1)) if a in AWAY + BIG)
	if new:
		kept.update(new)
		try:
			with open(p, "w", encoding="utf-8") as f:
				f.write(sig + "\n" + "".join(f"{d.isoformat()} {' '.join(v)}\n" for d, v in sorted(kept.items())))
		except OSError:
			pass
	return {**kept, **live}

class Journal:
	"""the models of a journal's candles, by time frame, made once"""
	def __init__(self, dir):
		self.dir = dir
		self.models = {}

	def defs(self):
		return readdefs(self.dir)

	def define(self, text):
		"""if text is a definition, name := text (or name := to remove it),
		keep it in definitions.txt and say what was done; else None"""
		m = DEFRE.match(text)
		if not m:
			return None
		name, body = m.group(1), m.group(2)
		if name in reserved():
			raise QueryError(f"{name} is a word of the language: pick another name", 0)
		defs = self.defs()
		if not body:
			if defs.pop(name, None) is None:
				return f"{name} was not defined"
			writedefs(self.dir, defs)
			return f"{name} removed"
		if re.search(rf"(?<![\w.:]){re.escape(name)}(?![\w:])", expand(body, defs)):
			raise QueryError(f"{name} can't stand for something with {name} in it", 0)
		defs[name] = body
		writedefs(self.dir, defs)
		return f"{name} := {body}"

	def model(self, tf):
		th = thresholds()
		m = self.models.get(tf)
		if m is None or m.th != th:
			c = m.c if m is not None else Candles(self.dir, tf)
			if not len(c.t):
				raise QueryError(f"no {m15.tfname(tf)} data in the journal")
			m = self.models[tf] = Model(c, th, self.candles)
		return m

	def candles(self, tf):
		"""the candles of tf, made once"""
		m = self.models.get(tf)
		if m is not None:
			return m.c
		c = Candles(self.dir, tf)
		self.models[tf] = Model(c, thresholds(), self.candles)
		return c

	def run(self, text, tf=15, only=None):
		q = parse(expand(text, self.defs()))
		m = self.model(q["tf"] or tf)
		return Run(m, q, only).run()

def main(argv):
	import argparse
	ap = argparse.ArgumentParser(description="ask the m15 data of a journal: python3 query.py journal 'query'")
	ap.add_argument("journal")
	ap.add_argument("query", nargs="+")
	a = ap.parse_args(argv)
	j = Journal(a.journal)
	for text in a.query:
		print(f"> {text}")
		try:
			said = j.define(text)
			if said is not None:
				print(said)
				print()
				continue
			print(j.run(text).text())
		except QueryError as e:
			if e.pos is not None:
				print(" " * (e.pos + 2) + "^")
			print("error:", e)
		print()

if __name__ == "__main__":
	main(sys.argv[1:])
