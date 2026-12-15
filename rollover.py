#
# A change of contract of a continuous future (NQ1! from December to
# March) in a journal's data: the candles before it are moved by the
# difference between the contracts (back-adjusted, as TradingView's
# charts do with B-ADJ), so the data goes on with no jump, and so is
# everything kept with their prices: the drawings on the data charts and
# the profiles adjusted by hand. The rolls are kept (m15.readrolls) for
# the charts to mark them and for the prices of the trades before them.
#
import copy
import os
import re
from datetime import date

import m15
import query
from dataview import Geom, movedrawing, oldwidth

DRAWNAME = re.compile(r"([a-z])(\d{6})(?:-(\w+))?$")	# d261117, d261117-m5
PROFNAME = re.compile(r"([a-z])(\d{6})\.prof$")

def backadjust(dir, t, delta):
	"""move by delta the prices of what journal dir keeps before UTC time
	t (s), the first candle of a new contract, once: whether it was moved
	(not when that roll was already)"""
	rolls = m15.readrolls(dir)
	if not delta or any(rt == t for rt, _ in rolls):
		return False
	tfs = [15] + m15.lowtfs(dir)
	old = datas(dir, tfs)
	drawn = [(p, dr, geom(old, k, d, tf)) for p, dr, k, d, tf in drawings(old[15])]
	profs = [(p, pts, geom(old, k, d, 15)) for p, pts, k, d in profiles(old[15])]
	m15.writerolls(dir, rolls + [(t, delta)])	# first: never moved twice
	for tf in tfs:
		for p, rows in m15.storeof(dir, tf):
			before = rows[:, 0] < t
			if before.any():
				rows[before, 1:] += delta
				m15.writerows(p, rows)
	new = datas(dir, tfs)
	for p, dr, g1 in drawn:
		k, d, tf = chartof(p)
		g2 = geom(new, k, d, tf)
		if g1 is not None and g2 is not None:
			new[15].savedrawing(k, d, moved(dr, g1, g2, t, delta), tf)
	for p, pts, g in profs:
		if g is not None:
			k, d, _ = chartof(p)
			new[15].adjust(k, d, [(x, v + delta if g.utcat(x) < t else v) for x, v in pts])
	moves = os.path.join(dir, query.MOVEFILE)	# found again from the candles moved
	if os.path.exists(moves):
		os.remove(moves)
	return True

def datas(dir, tfs):
	"""{tf: m15.Data} of journal dir"""
	return {tf: m15.Data(dir, tf) for tf in tfs}

def geom(ds, kind, d, tf):
	"""the whole chart of day or week d in tf, of datas ds, or None"""
	low = min(ds)
	g = Geom(ds[15], kind, d, tf, ds[low] if low < 15 else None)
	return g if g.ok else None

def chartof(path):
	"""(kind, date, tf) of a drawing or profile file"""
	m = DRAWNAME.match(os.path.basename(path).removesuffix(".drw").removesuffix(".prof"))
	d = date(2000 + int(m.group(2)[:2]), int(m.group(2)[2:4]), int(m.group(2)[4:]))
	return m.group(1), d, (m15.parsetf(m.group(3)) if m.group(3) else 15)

def drawings(data):
	"""[(path, drawing, kind, date, tf)] of what is drawn on the charts of data"""
	out = []
	for n in sorted(data.drawnames()):
		if DRAWNAME.match(n) is None:
			continue
		k, d, tf = chartof(n)
		dr = data.readdrawing(k, d, tf) if tf is not None else None
		if dr and dr.get("shapes"):
			out.append((data.drawpath(k, d, tf), dr, k, d, tf))
	return out

def profiles(data):
	"""[(path, points, kind, date)] of the profiles adjusted by hand"""
	dd = os.path.join(data.dir, m15.DRAWDIR)
	out = []
	for n in sorted(os.listdir(dd)) if os.path.isdir(dd) else []:
		if PROFNAME.match(n):
			k, d, _ = chartof(n)
			pts = data.adjusted(k, d)
			if pts:
				out.append((os.path.join(dd, n), pts, k, d))
	return out

def moved(dr, g1, g2, t, delta):
	"""drawing dr of chart g1 on chart g2, the same chart with the candles
	before t moved by delta: each shape moved with the candles of its first
	point, so a level drawn over the roll stays level"""
	g = g1
	if "width" not in dr and oldwidth(g1.kind, g1.tf) != g1.W:	# kept on a wider chart (see dataview.widened)
		g = copy.copy(g1)
		g.W = oldwidth(g1.kind, g1.tf)
		g.pw = g.W - g.L - g.R
	shapes = []
	for sh in dr["shapes"]:
		x = firstx(sh)
		dp = delta if x is not None and g.utcat(g.t(x)) < t else 0
		mp = lambda q, dp=dp: [q[0], round(g2.Y(g1.price(q[1]) + dp), 1)]
		shapes += movedrawing({"shapes": [sh]}, mp)["shapes"]
	return {**dr, "shapes": shapes}

def firstx(sh):
	"""the x of the first point of shape sh (see viewer.drawingdata)"""
	for k in ("p1", "pos"):
		if k in sh:
			return sh[k][0]
	if sh.get("points"):
		return sh["points"][0][0]
	if "rect" in sh:
		return sh["rect"][0]
	return None
