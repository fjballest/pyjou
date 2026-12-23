#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_query.py
# Days of candles made to be what queries ask about: on even days Asia
# consolidates, London takes its low and New York then its high; on odd
# days price rises all day. Then the window of View ▸ Queries.
#
import os
import sys
import tempfile
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()

import numpy as np
import m15
import query
import sandbox

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

def path(turns, hours):
	"""the price at hours along turns [(hour, price)]"""
	hs, ps = zip(*turns)
	return np.interp(hours, hs, ps)

UP = [(-6, 100), (-4, 100), (0, 104), (2, 103), (3, 90), (9, 130), (17, 140)]	# Asia 100..104, London below, NY above
DOWN = [(-6, 60), (17, 140)]
rows = []
days = [n for n in range(query.dayn(date(2026, 1, 5)), query.dayn(date(2026, 2, 28))) if (n + 3) % 7 < 5]
for k, n in enumerate(days):
	turns = UP if k % 2 == 0 else DOWN
	base = 1000 * k
	for c in range(92):	# m15 from 18:00 to 17:00
		h0, h1 = -6 + c / 4, -6 + (c + 1) / 4
		o, cl = (float(x) + base for x in path(turns, [h0, h1]))
		hi, lo = max(o, cl) + 0.25, min(o, cl) - 0.25
		wall = n * 86400 + int(h0 * 3600)
		t = wall - m15.nyoffset(wall + 5 * 3600)
		rows.append([t, o, hi, lo, cl])
rows = np.array(rows, dtype=float)
d = tempfile.mkdtemp()
m15.writerows(os.path.join(d, m15.filename("TEST", rows[0][0])), rows)
# m5 from them: each m15 candle in three
low = []
for t, o, hi, lo, cl in rows:
	ps = np.linspace(o, cl, 4)
	for i in range(3):
		a, b = ps[i], ps[i + 1]
		low.append([t + 300 * i, a, max(a, b) + 0.1, min(a, b) - 0.1, b])
m15.writerows(os.path.join(d, m15.filename("TEST", low[0][0], 5)), np.array(low))

j = query.Journal(d)
n = len(days)
up = (n + 1) // 2
def one(text, **kw):
	r = j.run(text, **kw)
	print(r.text())
	return r

r = one("count day")
check(r.rows == [[str(n)]], "count day counts the days")
r = one("share day takes asia.low then asia.high")
check(r.rows[0][0] == f"{100 * up / n:.0f}%", "the days that took Asia's low and then its high")
r = one("share day soups asia.low")
check(r.rows[0][0] == f"{100 * up / n:.0f}%", "a turtle soup: Asia's low taken, back above it, not below again")
r = one("share day soups asia.high")
check(r.rows[0][0] == "0%", "no soup when price goes on past the high")
r = one("share day takes asia.high then asia.low")
check(r.rows[0][0] == "0%", "and none the other way")
r = one("dist day.cond")
got = dict((row[0], row[1]) for row in r.rows)
check(got.get("uptrend") == n, "the days rising are uptrends")
r = one("dist session when day takes asia.low")
got = dict((row[0], row[1]) for row in r.rows)
check(got.get("london") == up and got.get("none") == n - up, "Asia's low goes in London; the other days, never")
r = one("dist hour when day takes asia.high on m5")
check(r.unit == "day" and j.models[5].c.tf == 5, "tf 5 takes the m5 candles")
r = one("list day where day takes asia.low")
check(len(r.periods) == up and all(p.kind == "day" for p in r.periods), "list gives the days")
r = one("dist week.low.day")
check(r.unit == "week", "a week's low: weeks are counted")
r = one("avg day.range by weekday")
check(r.headers[0] == "weekday" and len(r.rows) == 5, "by weekday")
r = one("list day where day takes asia.low")
check(r.summary().startswith(f"on {up} of {n} days"), "a where says how many of how many")
check(one("count day").summary().startswith(f"on {n} days"), "and without one, how many")
r = one("share mon is uptrend in 2026-01")
check(all(p.date().month == 1 for p in r.periods), "in a month")
r = one("dist day.cond by asia.cond")
check(r.chart == "grid", "two things at once make a grid")
r = one("dist session.cond by session")
check(r.unit == "session" and [row[0] for row in r.rows] == ["asia", "london", "nyam", "nypm"], "sessions, any of them, by session")
r = one("count session")
check(r.rows == [[str(4 * n)]], "four sessions a day")
r = one("share session takes prev session.low by session")
check(dict((row[0], row[1]) for row in r.rows)["london"] == f"{100 * up / n:.0f}%", "the session before is the one before it, of any name")
r = one("dist prev day.dir")
check(r.n == n - 1, "the day before: the first day has none, and is left out")
try:
	j.run("dist day.cond wher asia is up")
	check(False, "an error")
except query.QueryError as e:
	check(e.pos == 14, "an error says where it is")
try:
	j.run("dist foo.high")
	check(False, "an error")
except query.QueryError as e:
	check("what is foo" in str(e), "and what is wrong")
# the thresholds in conditions.txt
import libfiles
libfiles.write(query.CONDFILE, query.conditionstext() + "against = 0\nback = 2\n")	# every day a reversal
r = one("dist day.cond")
check("uptrend" not in [row[0] for row in r.rows], "conditions.txt changes what a trend is")
th, bad = query.parseconditions("# x\nagainst = 0.3\nfoo = 1\nback = x\n\nswing=.4\n")
check(th["against"] == 0.3 and th["swing"] == 0.4 and th["back"] == query.DEFAULTS["back"] and bad == [3, 4],
	"conditions parsed, the bad lines said")
libfiles.write(query.CONDFILE, "flat = 0.25\nswing = 0.9\n")
check(query.thresholds() == query.DEFAULTS and "awaypull" in query.conditionstext(), "the first queries' conditions: the defaults")
libfiles.write(query.CONDFILE, "")
# only the days a search leaves
r = j.run("count day", only=({days[0], days[1]}, set()))
check(r.rows == [["2"]], "only the days the list leaves")

# opening gaps and FVGs
m = j.model(15)
g = m.gap("rthog", days[3])
c = m.c
k = int(np.searchsorted(c.wall, days[2] * 86400 + 16.25 * 3600)) - 1
o = int(np.searchsorted(c.wall, days[3] * 86400 + 9.5 * 3600))
check(g is not None and g.more["settle"] == c.c[k] and g.more["open"] == c.o[o] and g.more["dir"] == "up",
	"the rthog: the close at 16:15 the day before to the open at 09:30")
check(abs(g.attr("ce") - (g.low + g.high) / 2) < 1e-9 and g.attr("q4").low == g.attr("uq"), "its ce and quadrants")
check(m.gap("ndog", days[0 + 5]) is None and m.gap("nwog", days[5]) is not None and m.gap("ndog", days[6]) is not None,
	"no ndog on Mondays: that is the nwog")
r = one("dist day.close.rthog")
check(dict((row[0], row[1]) for row in r.rows).get("above") == n - 1, "price above the gap")
r = one("count day where asia.high inside day and not asia.low inside prev day")
check(r.rows == [[str(n)]], "inside a period")
r = one("share nyam touches rthog.ce")
check(r.rows[0][0] == "0%", "the gap's ce is not touched after it is made: price is far above")
g = m.gap("premarket", days[3])
w = m.window(days[3], "pm", 7, 9)
check(g is not None and g.high == w.high().price and g.low == w.low().price and g.e == w.e,
	"the premarket gap: the low to the high of 07:00 to 09:00")
r = one("count day where 09:00-09:30 takes premarket.high")
check(r.rows == [[str(n)]], "its high taken before 09:30, looked for after 09:00: price goes on up")
r = one("count day where day soups premarket.high or day soups premarket.low")
check(r.rows == [["0"]], "no soup of either side: price never comes back")
r = one("list day soups premarket.limit")
check(r.rows == j.run("list day where day soups premarket.high or day soups premarket.low").rows,
	"list day soups x is list day where day soups x; limit is the high or the low")
r = one("count days soups asia.limit")
check(r.rows == [[str(up)]], "a soup of either side of Asia: its low, on even days")
r = one("count day takes asia.limit where day takes asia.low")
check(r.rows == [[str(up)]], "a cond after the unit, then where")
r = one("dist session when day takes asia.limit")
got = dict((row[0], row[1]) for row in r.rows)
check(got.get("london") == up, "the first limit taken: London takes the Asia low first")
try:
	j.run("dist asia.limit")
	check(False, "limit as a value")
except query.QueryError as e:
	check("limit" in str(e), "limit is not a value: " + str(e))
r = one("dist premarket.dir")
check(dict((row[0], row[1]) for row in r.rows).get("up") == n, "a premarket up")
r = one("avg day.fvgs")
check(float(r.rows[0][0]) > 10, "FVGs of a day")
r = one("dist nyam.lastfvg.dir")
check(dict((row[0], row[1]) for row in r.rows).get("bull", 0) > 0, "the last FVG and its kind")
r = one("avg nyam.fvgs5")
check(float(r.rows[0][0]) > 0 and 5 in j.models, "FVGs of another time frame")
r = one("share nyam touches nyam.fvg.ce")
check(r.n == n, "and their levels")

# rejects: to a level, or a wick past it, and away without a close past it
def candles(bars):
	t0 = days[0] * 86400 + 3 * 3600
	return query.Model(query.Candles.fromrows(np.array([[t0 + 900 * k - m15.nyoffset(t0 + 5 * 3600), *b]
		for k, b in enumerate(bars)], dtype=float)))
wick = candles([(110, 111, 105, 106), (106, 107, 99, 102), (102, 108, 101, 107), (107, 113, 106, 112)])
check(wick.reject(0, 4, 100, 1, 10) == 1, "a wick through the level, closing back, and away: a reject")
near = candles([(110, 111, 105, 106), (106, 107, 100.5, 102), (102, 108, 101, 107), (107, 113, 106, 112)])
check(near.reject(0, 4, 100, 1, 10) == 1 and near.reject(0, 4, 100, 0.2, 10) is None, "near it is a reject too; farther, not")
through = candles([(110, 111, 105, 106), (106, 107, 98, 99), (99, 108, 98, 107), (107, 113, 106, 112)])
check(through.reject(0, 4, 100, 1, 10) is None, "a close past it is no reject")
nobounce = candles([(110, 111, 105, 106), (106, 107, 99, 102), (102, 105, 101, 104), (104, 106, 103, 105)])
check(nobounce.reject(0, 4, 100, 1, 10) is None, "nor is staying by it")
under = candles([(90, 95, 89, 94), (94, 101, 93, 96), (96, 97, 88, 89)])
check(under.reject(0, 3, 100, 1, 10) == 1, "and from below, a resistance")
z = query.Zone("fvg", 100, 104, 0, 0, wick, dir="bull")
run = query.Run(wick, query.Parser("count day").query())
p = wick.day(days[0])
check(run.fill(p, z, None) == 1, "a bullish FVG is filled when price trades down to its low")
check(query.Run(nobounce, query.Parser("count day").query()).fill(p, query.Zone("fvg", 98, 104, 0, 0, nobounce, dir="bull"), None) is None,
	"and not before")
r = one("share day fills rthog")
check(r.rows[0][0] == "0%", "the gaps up of the rising days are not filled")
r = one("share day rejects asia.high")
check(r.rows[0][0] == f"{100 * up / n:.0f}%", "the Asia high rejected when London falls from it; taken on the rising days")

# what is counted, said, and states after a period
r = one("list days where day uptrending")
check(r.n == n and r.summary().startswith(f"on {n} days"), "list days where day uptrending: the days that are")
r = one("count days where day takes asia.low")
check(r.rows == [[str(up)]], "count days where day takes asia.low")
r = one("share mon up of weeks")
check(r.unit == "week", "of weeks: weeks are counted")
r = one("dist session when day takes asia.low for days")
check(r.unit == "day" and dict((row[0], row[1]) for row in r.rows).get("london") == up, "for is of")
r = one("count days where day not uptrending")
check(r.rows == [["0"]], "not before a state")
check(one("count days where day trending").rows == one("count days where day is trend").rows,
	"a state is what is says")
check(one("count days where day is trending").rows == one("count days where day trending").rows,
	"is before a state reads the same")
check(one("count days where day is not uptrending").rows == [["0"]], "and is not")
for old, new in (("count day takes asia.low", "count days where day takes asia.low"),
		("list day is uptrend in 2026", "list days where day is uptrend in 2026"),
		("count nyam is upreversal by weekday", "count where nyam is upreversal by weekday"),
		("dist (when day takes asia.low).session tf 5", "dist session when day takes asia.low tf 5"),
		("dist x.cond among week", "dist x.cond of weeks"),
		("count days where asia trending", "count days where asia trending")):
	check(query.fromold(old) == new, f"{old} was written {new}")

# macros: :50 to :10 inside the killzones
r = one("count macro tf 5")
check(r.unit == "macro" and r.rows == [[str(n * len(query.MACROS))]], "every macro of every day")
r = one("dist macro.cond by macro tf 5")
check([row[0] for row in r.rows][:3] == ["02:00", "03:00", "04:00"], "by macro, named by their hour")

# names for parts of queries
check(j.define("early := 0700-0900") == "early := 0700-0900" and "early" in j.defs(), "a definition is kept")
r = one("dist early.cond")
check(r.unit == "day" and r.n == n, "and used by its name")
j.define("dipped := london takes asia.low")
r = one("count day where dipped")
check(r.rows == [[str(up)]], "a condition by name")
try:
	j.define("day := 3")
	check(False, "an error")
except query.QueryError:
	check(True, "words of the language can't be names")
check(j.define("dipped :=") == "dipped removed" and "dipped" not in j.defs(), "a definition removed")

# FVGs with their volume imbalances
def bars(rows):
	t0 = days[0] * 86400 + 3 * 3600
	return query.Model(query.Candles.fromrows(np.array([[t0 + 900 * k - m15.nyoffset(t0 + 5 * 3600), *b]
		for k, b in enumerate(rows)], dtype=float)))
vm = bars([(100, 103, 99, 101), (104, 112, 103.5, 111), (113, 118, 112.5, 117)])	# bodies apart: 101 < 104, 111 < 113
z = vm.fvglist(vm.day(days[0]), None)
check(len(z) == 1 and z[0].low == 101 and z[0].high == 113, "an FVG grows to the gaps between the bodies")
plain = bars([(100, 103, 99, 102), (102, 112, 101, 111), (111, 118, 106, 117)])
z = plain.fvglist(plain.day(days[0]), None)
check(len(z) == 1 and z[0].low == 103 and z[0].high == 106, "and without them is high to low")

# each condition, from what price did in the day
shapes = {	# price from the open to its first extreme, then the other one, then the close
	"consolidation": [(-6, 100), (0, 110), (6, 90), (17, 101)],	# up, down, back near the open
	"choppy": [(-6, 100), (-2, 110), (1, 100), (4, 110), (7, 100), (10, 110), (17, 111)],	# from its low to its high
	"downreversal": [(-6, 100), (2, 120), (17, 85)],	# up, then down past the open
	"upretrace": [(-6, 100), (8, 140), (17, 120)],	# up, giving back half: in the middle
	"uptrend": [(-6, 100), (17, 140)],
	"mixed": [(-6, 100), (-2, 97), (10, 110), (17, 107)],	# up, from near its low to near its high
	"late upreversal": [(-6, 100), (-2, 104), (6, 70), (17, 98)],	# up a bit, down all the way, most of it back
	"back and forth": [(-6, 100), (-2, 70), (6, 110), (17, 88)],	# down, up, half back
	"swinging up": [(-6, 100), (0, 150), (3, 124), (6, 150), (9, 124), (12, 150), (17, 149)],	# swings, never back low
}
crows = []
cdays = days[:len(shapes)]
for n, turns in zip(cdays, shapes.values()):
	for c in range(92):
		h0, h1 = -6 + c / 4, -6 + (c + 1) / 4
		o, cl = (float(x) for x in path(turns, [h0, h1]))
		wall = n * 86400 + int(h0 * 3600)
		crows.append([wall - m15.nyoffset(wall + 5 * 3600), o, max(o, cl), min(o, cl), cl])
cm = query.Model(query.Candles.fromrows(np.array(crows)))
got = [cm.cond(cm.day(n)) for n in cdays]
print(got)
want = ["consolidation", "uptrend", "downreversal", "consolidation", "uptrend", "uptrend", "upreversal",
	"consolidation", "uptrend"]
check(got == want, "the conditions from what price did: " + ", ".join(shapes))
check(cm.swings(cm.day(cdays[1])) >= 4 and cm.swings(cm.day(cdays[4])) == 1, "swings counts the back and forth")
# chopping: a consolidation swinging across its range, its candles mostly wicks
turns = [(-6, 105), (-4, 100), (-1, 110), (2, 100), (5, 110), (8, 100), (11, 110), (14, 100), (17, 105)]
for wicky, expect in ((True, "chopping"), (False, "consolidation")):
	rows = []
	for c in range(92):
		h0, h1 = -6 + c / 4, -6 + (c + 1) / 4
		o, cl = (float(x) for x in path(turns, [h0, h1]))
		wall = cdays[0] * 86400 + int(h0 * 3600)
		w = 3 * abs(cl - o) + 0.5 if wicky else 0
		rows.append([wall - m15.nyoffset(wall + 5 * 3600), o, max(o, cl) + w, min(o, cl) - w, cl])
	ch = query.Model(query.Candles.fromrows(np.array(rows)))
	p = ch.day(cdays[0])
	check(ch.cond(p) == expect and query.Run.matches(ch.cond(p), "consolidation"),
		f"swinging in a range with {'' if wicky else 'no '}long wicks: {expect}, a consolidation too")

# trending away from 09:30: on 5-minute candles, from the one at 09:35 on, one way, no Judas
# swing, small pullbacks, each candle near the extreme, moving half the range of the days
# before or more (20 here), whatever it does after
def awayof(turns, upto=17.0):
	"""Model.away of a day of turns after 12 days of range 20, from their m1 candles up to upto"""
	normal = [(-6, 100), (9.5, 100), (12, 120), (16, 100), (17, 100)]
	m1 = []
	for k, n in enumerate(days[:13]):
		last = k == 12
		for c in range(int(((upto if last else 17) + 6) * 60)):
			h0, h1 = -6 + c / 60, -6 + (c + 1) / 60
			o, cl = (float(x) for x in path(turns if last else normal, [h0, h1]))
			wall = n * 86400 + int(round(h0 * 3600))
			m1.append([wall - m15.nyoffset(wall + 5 * 3600), o, max(o, cl), min(o, cl), cl])
	m1 = np.array(m1)
	ch = query.Model(query.Candles.fromrows(m15.resample(m1, 15)),
		loader=lambda tf: query.Candles.fromrows(m15.resample(m1, tf), tf))
	return ch.away(ch.day(days[12]))
away = {
	"upaway": [(-6, 100), (9.5, 100), (11, 120), (11.5, 116), (16, 140), (17, 139)],
	"downaway": [(-6, 140), (9.5, 140), (11, 120), (11.5, 124), (16, 100), (17, 101)],
	"upaway, then a deep pullback": [(-6, 100), (9.5, 100), (11, 130), (12.5, 110), (16, 140), (17, 140)],
	"upaway, then given back": [(-6, 100), (9.5, 100), (13, 140), (16, 105), (17, 105)],
	"upaway, after a minute of noise": [(-6, 100), (9.5, 100), (9.517, 99.5), (9.6, 106), (16, 160), (17, 160)],
	"judas first": [(-6, 100), (9.5, 100), (9.75, 96), (16, 140), (17, 140)],
	"a small move": [(-6, 100), (9.5, 100), (10, 104), (10.25, 100), (17, 100)],
	"chopping first, trending later": [(-6, 100), (9.5, 100), (9.75, 104), (10, 96), (10.25, 104), (10.5, 96),
		(10.75, 100), (16, 160), (17, 160)],
}
for name, turns in away.items():
	v = awayof(turns)
	expect = name.split(",")[0] if name.split(",")[0] in query.AWAY else "none"
	check(v == expect and query.Run.matches(v, "trendaway") == (expect in query.AWAY), f"{name}: {expect}")
# a big trend: the whole of 09:30 to 16:00 one way, its range at least the average one
def bigof(turns):
	normal = [(-6, 100), (9.5, 100), (12, 120), (16, 100), (17, 100)]
	rows = []
	for k, n in enumerate(days[:13]):
		for c in range(92):
			h0, h1 = -6 + c / 4, -6 + (c + 1) / 4
			o, cl = (float(x) for x in path(turns if k == 12 else normal, [h0, h1]))
			wall = n * 86400 + int(h0 * 3600)
			rows.append([wall - m15.nyoffset(wall + 5 * 3600), o, max(o, cl), min(o, cl), cl])
	ch = query.Model(query.Candles.fromrows(np.array(rows)))
	return ch.big(ch.day(days[12]))
for name, expect in (("upaway", "upbig"), ("downaway", "downbig"), ("upaway, then given back", "none"),
		("chopping first, trending later", "upbig")):
	v = bigof(away[name])
	check(v == expect and query.Run.matches(v, "bigtrend") == (expect in query.BIG), f"big trend, {name}: {expect} ({v})")
check(awayof(away["upaway"], 10.75) == "upaway", "a day going on: up to now")
check(awayof(away["upaway"], 9.75) == "none", "not yet a large move: none so far")

# the condition of each day, found once and kept in moves.txt
md = tempfile.mkdtemp()
crows = np.array(crows)
mv = query.daymoves(md, crows[:-4])	# the last day not over yet
live = mv.pop(query.daydate(cdays[-1]), None)
check(sorted(mv) == [query.daydate(n) for n in cdays[:-1]] and [v[0] for v in mv.values()] == want[:-1],
	"the days over, with their conditions")
check(live in (None, ("upaway",), ("downaway",)) and query.daydate(cdays[-1]).isoformat() not in open(os.path.join(md, query.MOVEFILE)).read(),
	"the day going on only if it trends away so far, not kept")
calls = []
was = query.Model.cond
query.Model.cond = lambda self, p: calls.append(p) or was(self, p)
mv = query.daymoves(md, crows)
check(len(calls) == 1 and mv[query.daydate(cdays[-1])][0] == want[-1], "kept: only the day added is found")
check(query.daymoves(md, None) == mv and len(calls) == 1, "and read back from moves.txt")
libfiles.write(query.CONDFILE, "against = 0.5\nback = 0.9\n")
calls.clear()
query.daymoves(md, crows)
check(len(calls) == len(cdays), "found again when the thresholds change")
query.Model.cond = was

# the window, from the gear
from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
from mainwin import MainWindow
win = MainWindow()
win.openjournal(d)
win.resize(1100, 700)
win.show()
app.processEvents()
check(win.queryact in win.toolsmenu.actions(), "Queries is in the gear's menu")
win.queryact.trigger()
app.processEvents()
qw = win.querywin
check(qw is not None and qw.saved.count() == len(__import__("querywin").EXAMPLES), "it opens, with examples")
qw.edit.setEditText("dist session when day takes asia.low")
qw.run()
app.processEvents()
check(qw.res is not None and qw.table.rowCount() == len(qw.res.rows) and not qw.error.isVisible(), "a query shows its table")
img = qw.chart.grab().toImage()
blue = sum(1 for x in range(0, img.width(), 3) for y in range(0, img.height(), 3)
	if img.pixelColor(x, y).blue() > 180 and img.pixelColor(x, y).red() < 100)
check(blue > 20, "and its chart")
qw.grab().save(os.path.join(d, "queries.png"))
qw.edit.setEditText("dist day.cond by weekday")
qw.run()
app.processEvents()
qw.grab().save(os.path.join(d, "queries-grid.png"))
print("window", os.path.join(d, "queries.png"))
qw.edit.setEditText("dist day.cond whre")
qw.run()
check(qw.error.isVisible() and "expected" in qw.error.text(), "a wrong query says why")
import querywin
querywin.writequeries(d, [("asia", "share day takes asia.low then asia.high")])
qw.fillsaved()
check(qw.saved.count() == 1 and querywin.readqueries(d) == [("asia", "share day takes asia.low then asia.high")],
	"queries saved in the journal")
check(qw.tfbox.itemText(1) == "m2", "m2 is a time frame of the window")
le = qw.edit.lineEdit()
le.setText("")
le.setFocus()
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt
QTest.keyClicks(le, "dist day.c")
app.processEvents()
check(qw.words.completionCount() >= 2 and qw.words.popup().isVisible(), "the line offers words as they are typed")
qw.complete("cond")
le.setText("dist day.cond wher")
le.setCursorPosition(len(le.text()))
qw.words.popup().hide()
QTest.keyClick(le, Qt.Key.Key_Tab)
check(le.text() == "dist day.cond where", "Tab completes the only word there is")
le.setText("dist day.cond where asia is up")
le.setCursorPosition(len(le.text()))
QTest.keyClick(le, Qt.Key.Key_Tab)
check(qw.words.popup().isVisible() and le.text().endswith(" up"), "and offers them when there are more (up, upreversal…)")
QTest.keyClick(le, Qt.Key.Key_Tab)
check(qw.words.popup().isVisible() and le.text() == "dist day.cond where asia is up", "Tab again with none picked leaves them offered")
pop = qw.words.popup()
QTest.keyClick(pop, Qt.Key.Key_Down)
picked = pop.currentIndex().data()
QTest.keyClick(le, Qt.Key.Key_Tab)
check(not pop.isVisible() and le.text() == "dist day.cond where asia is " + picked, "Tab takes the one picked")
le.setText("dist day.cond where asia is up")
le.setText("list day where day ")
le.setCursorPosition(len(le.text()))
QTest.keyClicks(le, "t")
app.processEvents()
QTest.keyClick(le, Qt.Key.Key_Tab)
check(le.text() == "list day where day t" and qw.words.popup().isVisible(), "a t offers takes, trend… and completes none")
qw.words.popup().hide()
le.setText("dist day.cond")
check(le.text() == "dist day.cond", "and puts the one picked in place")
QTest.keyClicks(le, " whe")
qw.complete("where")
check(le.text() == "dist day.cond where", "keywords too")
qw.words.popup().hide()
shown = len(win.shown)
win.searchbox.setText("? count week")
app.processEvents()
check(win.searchbox.styleSheet() == "", "a ? in the search box is no wrong search")
win.searchbox.returnPressed.emit()
app.processEvents()
check(qw.edit.currentText() == "count week" and qw.res is not None and qw.res.unit == "week" and len(win.shown) == shown,
	"it runs as a query, leaving the list as it was")
win.searchbox.clear()
qw.edit.setEditText("list day where day takes asia.low")
qw.run()
qw.showperiod(0)
app.processEvents()
check(win.datamode and win.datakey == ("d", qw.res.periods[0].date()), "a day of a list shows in the data view")

# the examples offered are of the language
import querywin
for name, text in querywin.EXAMPLES:
	query.parse(text)
check(True, "the examples of the window read")
