#
# The view a data chart is drawn with: which times and prices it shows,
# and the room right of its last candle (the margin). Each rule that
# moves or cuts a view is here, in the order they apply, as functions of
# Geoms (dataview.py) and of what the window passes in; no widgets, no
# settings read here. The window keeps the views asked for by hand (its
# datazooms) and asks viewfor which one to draw.
#
# The rules, in order:
#	1. a view kept is cut to the times the chart can move over (one
#	   kept from the continuous view, shown in pages: inlim);
#	2. with none (or none of its times left), a day is shown in the
#	   hours set (Settings ▸ Data View);
#	3. the day or week going on, out of the multi-TF view, ends at its
#	   now, at the same scale, when it would show times past it;
#	4. the margin: the share set by hand, else what the indicators draw
#	   past the last candle; in the multi-TF view and on the day going
#	   on, room after the now as in the panes (multitf.margin).
#
import dataview
import m15

def hoursview(g, hours):
	"""the view of day chart g showing only hours (a, b), from midnight;
	None for all of it"""
	if hours is None or g.kind != "d" or g.periods or not g.ok or tuple(hours) == dataview.trange("d"):
		return None
	p = g.pricesin(*hours)
	return None if p is None else (*p, *hours)

def liveview(g):
	"""the view of chart g, of the day or week going on, moved to end at
	the now (the end of its last candle), at the same scale, so the room
	after it is the margin; None when it ends at the now or before"""
	if not g.ok or g.periods:
		return None
	end = g.lastend()
	if end is None:
		return None
	now = g.tx(end)
	if now >= g.vt1 - 1e-9:
		return None
	t0 = max(g.lim[0], now - (g.vt1 - g.t0))
	if now <= t0:
		return None
	if g.view() is not None:	# zoomed or moved: its prices kept
		return (g.top, g.bot, t0, now)
	p = g.pricesin(t0, now)
	return None if p is None else (*p, t0, now)

def viewfor(mk, kept, hours=None, live=False):
	"""the chart to draw, made by mk(view) (a Geom): with view kept (None:
	the whole day or week), the hours of a day (a, b) shown when none is
	kept, and live for the day or week going on out of the multi-TF view.
	Returns (g, keep, moved): keep is what to keep as the view asked for
	(kept, or cut to the chart: rule 1), moved whether rule 3 moved it"""
	g = mk(kept)
	v = g.inlim(kept) if kept is not None else None
	keep = v
	if v is None:	# none kept, or none of its times left
		v = hoursview(g, hours)
	if v != kept:
		g = mk(v)
	lv = liveview(g) if live else None
	if lv is not None:
		g = mk(lv)
	return g, keep, lv is not None

def marginfor(g, share=None, far=None, room=False):
	"""the margin (in t) of chart g: share of its width set by hand, or
	what the indicators draw past its last candle (far, a UTC time in
	s, or None); with room (the multi-TF view, the day going on) room
	after the now as in the panes"""
	import multitf
	if not g.ok:
		return 0
	if room:
		reach = max(0.0, g.tx(far) + 3 * g.cw - g.vt1) if far is not None else 0.0
		return multitf.margin(share, g.drawnspan(), reach)
	if share is not None:
		return dataview.marginof(share, g.drawnspan())
	if far is not None:
		return min(max(0.0, g.tx(far) + 3 * g.cw - g.vt1), dataview.MAXMARGIN * g.drawnspan())
	return 0

def tfview(was, g, span, at=None):
	"""the view of chart g, in another time frame than chart was, showing
	span of times (candles as wide as was's) ending where was ended, or
	with at, (hours, fx), time hours (see Geom.when) fx across it, as it
	was in was (see anchoredview); None to show all of it, as always"""
	if span is None or not g.ok:
		return None
	v = anchoredview(g, span, at) if at is not None else None
	if v is not None:
		return v
	t1 = min(was.vt1, g.lim[1])
	t0 = max(g.lim[0], t1 - span)
	p = g.pricesin(t0, t1)
	if p is None or t1 - t0 >= g.lim[1] - g.lim[0] - 1e-9:
		return None
	return (*p, t0, t1)

def anchoredview(g, span, at):
	"""the view of chart g showing span of times with at, (hours, fx),
	time hours (see Geom.when) fx across it, kept in the times it can
	show, its prices fit to the candles; None when g doesn't have it"""
	hours, fx = at
	t = g.tat(hours)
	if t is None or not g.ok:
		return None
	w0, w1 = g.lim
	t0 = min(max(g.startat(t, fx, span), w0), max(w0, w1 - span))
	p = g.pricesin(t0, t0 + span)
	return None if p is None else (*p, t0, t0 + span)

def weekview(g, tf):
	"""the view of week chart g in tf from its start: whole in m15 and
	over, else as much of it as has candles as wide as in m15; None for
	the whole week"""
	if tf >= 15 or not g.ok:
		return None
	t0, t1 = dataview.trange("w")
	t1 = min(g.lim[1], t0 + (t1 - t0) * tf / 15)
	p = g.pricesin(t0, t1)
	return None if p is None else (*p, t0, t1)

def islive(data, kind, d):
	"""whether the chart of kind, d is of the day or week going on: the
	last day of data, or the week holding it"""
	from datetime import timedelta
	last = data.last() if data is not None else None
	if last is None or kind not in ("d", "w"):
		return False
	return d == last if kind == "d" else d <= last < d + timedelta(days=7)
