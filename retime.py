#!/usr/bin/env python3
# retime.py [-n] journal: the drawings of a journal's data charts still
# kept in pixels (before drawings were kept in times and prices) kept in
# times and prices, as the charts show them now. A file is changed only
# when it shows the same on every chart it can be on (see checked); the
# file as it was is kept in m15draw-pixels. -n only says what it would do.
#
import os
import shutil
import sys

import dataview
import m15

BACKDIR = "m15draw-pixels"	# in the journal: the files kept in pixels, as they were
TIMETOL = 1.0	# seconds: a point moved less than that is in the same place
PRICETOL = 1e-6	# of the price range shown
PIXELTOL = 0.01	# pixels, back on the chart it was kept on

def points(data):
	"""the points [x, y] of the shapes of drawing data, in order"""
	got = []
	dataview.movedrawing(data, lambda q: got.append(list(q[:2])) or q)
	return got

def same(a, b, tx, ty):
	"""whether points a and b are the same, within tx across and ty up"""
	return len(a) == len(b) and all(abs(p[0] - q[0]) <= tx and abs(p[1] - q[1]) <= ty for p, q in zip(a, b))

def retimed(data, kind, d, tf, low):
	"""drawing data of the chart of kind d in tf kept in times and
	prices, and why not when it can't be (None, cause)"""
	gs = [dataview.Geom(data, kind, d, tf, low, cont=c) for c in (False, True)]
	if not all(g.ok for g in gs):
		return None, "no candles for it"
	raw = data.readdrawing(kind, d, tf)
	new = [dataview.fitted(raw, g.unzoomed(), tf) for g in gs]
	g = gs[0].unzoomed()
	ty = (g.top - g.bot) * PRICETOL
	if not same(points(new[0]), points(new[1]), TIMETOL, ty):
		return None, "the continuous chart would show it elsewhere"
	back = dataview.onchart(new[0], dataview.framed(raw, g, tf))
	if not same(points(back), points(raw), PIXELTOL, PIXELTOL):
		return None, "it does not go back to its pixels"
	return new[0], None

def retime(dir, dry=False):
	"""the drawings of journal dir kept in pixels kept in times and
	prices: [(file, None or why it was left)]"""
	data = m15.Data(dir)
	low = m15.lowtfs(dir)
	lowdata = m15.Data(dir, low[0]) if low else None
	got = []
	for kind in ("d", "w", "h"):
		for (k, d), tf in data.drawnof(kind):
			raw = data.readdrawing(k, d, tf)
			if not raw or dataview.istimeprice(raw) or not raw.get("shapes"):
				continue
			p = data.drawpath(k, d, tf)
			new, why = retimed(data, k, d, tf, lowdata if m15.needslow(tf) else None)
			got.append((os.path.basename(p), why))
			if why is None and not dry:
				back = os.path.join(dir, BACKDIR)
				os.makedirs(back, exist_ok=True)
				shutil.copy2(p, os.path.join(back, os.path.basename(p)))
				data.savedrawing(k, d, new, tf)
	return got

def main(args):
	dry = args[:1] == ["-n"]
	args = args[1:] if dry else args
	if len(args) != 1 or not os.path.isdir(args[0]):
		print("usage: retime.py [-n] journal", file=sys.stderr)
		return 2
	got = retime(args[0], dry)
	for f, why in got:
		print(f, "left: " + why if why else "would be kept in times" if dry else "kept in times")
	left = sum(1 for _, why in got if why)
	print(f"retime: {len(got) - left} of {len(got)} drawings{' would be' if dry else ''} kept in times and prices")
	return 1 if left else 0

if __name__ == "__main__":
	sys.exit(main(sys.argv[1:]))
