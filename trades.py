#
# A trade shown on the data: gone to (from RoadBook), its position drawn,
# edited and moved (a part of MainWindow, mainwin.py).
#
from datetime import date
from PySide6.QtCore import QPointF
import dataview
import m15

import mainwin as M

class TradesMixin:
	"""a trade shown on the data: gone to (from RoadBook), its position drawn, edited and moved"""
	def gototrade(self, r):
		"""show the day of request r (link.parse) zoomed on its time, in the
		data view: with its prices, a trade position added to the chart's
		drawings (not saved until Save, deleted or hidden as any other);
		else lines at its entry and exit"""
		if self.data is None or not len(self.data):
			return False
		import tradeedit
		ed = tradeedit.editing(self)
		if r.get("edit"):	# edited for RoadBook's import window: on one chart, in m1
			tradeedit.of(self).begin(r)
		elif ed is not None:	# another request while editing: what was drawn is kept, the view put back
			ed.leave(send=False)
			ed.end()
		if r.get("multitf") and not self.multitf and not r.get("edit"):
			self.setmultitf(True)
		if not self.datamode:
			self.setdatamode(True)
		if not self.datamode:
			return False
		at = int(r["at"])
		ex = r.get("exitat")
		info = {"tf": None, "mark": True, "at": at * 1000, "exitat": int(ex) * 1000 if ex else None,
			"price": None, "exitprice": None, "sl": None, "tp": None,
			"label": f"{'Long' if r.get('dir', 1) > 0 else 'Short'}" + (f" #{r['trade']}" if r.get("trade") else "")}
		import link
		given = self.datalevel(at, link.given(r))	# the prices RoadBook has for it, if any, at the level of the data
		for src in (() if given else (self.getlow(), self.data)):	# or from the lowest time frame there is
			pr = link.infer(src, r)
			if pr is not None:
				if pr["exitprice"] is not None or pr["sl"] is not None or pr["tp"] is not None:
					info.update(pr, mark=False, dir=1 if r.get("dir", 1) > 0 else -1, points=r.get("out"), profit=None)
				break
		if given:
			info.update(given, mark=False, dir=1 if r.get("dir", 1) > 0 else -1, points=r.get("out"), profit=None)
		if r.get("position") and self.multitf and not info["mark"] and (info["sl"] is None or info["tp"] is None):
			from util import tvops
			dist = tvops.defstop(r.get("instrument") or "", info["price"])	# 20 points for the Nasdaq
			sl, tp = link.defaultstops(self.getlow() or self.data, at, int(ex) if ex else None,
				info["dir"], info["price"], info["exitprice"], dist)	# to be moved on the position
			info["sl"] = info["sl"] if info["sl"] is not None else sl
			info["tp"] = info["tp"] if info["tp"] is not None else tp
		d = m15.dayof(at)
		import studies
		study = studies.cleanlabel(r.get("study")) if not r.get("edit") else ""
		self.datastudy = (("d", d), study) if study else None	# what is drawn for it goes in its study, if it has one
		shown = getattr(self, "tradeshown", None)
		minute = lambda t: int(t) // 60 if t else None	# RoadBook sends its times to the minute
		this = (("d", d), minute(r["at"]), minute(r.get("exitat")))
		same = r.get("capture") and self.multion() and getattr(self, "shownfor", None) == this	# the trade shown, as left
		if not (same and shown is not None):
			self.tradeshown = info	# else the one shown, as moved on its position, stays
		tf = self.datatf if r.get("edit") else getattr(self, "datashowntf", self.datatf)	# edited: m1
		if tf > 60:
			self.setdatatf(15)
			tf = 15
		from dataview import Geom
		import backtest
		g = Geom(self.data, "d", d, tf, self.getlow() if m15.needslow(tf) else None)
		if g.ok:
			if info["exitat"] is None:
				info2 = dict(info, exitat=info["at"] + 3600 * 1000)	# an hour after it, to zoom
			else:
				info2 = info
			if not self.multion():	# the multi-TF view zooms its panes itself (alignpanes); a capture keeps them as left
				self.datazooms[("d", d, tf)] = backtest.tradeview(g, info2)
			if not info["mark"] and not self.multitf:	# a position drawn on the chart
				self.addtradeshape(("d", d), tf, g, info)
				self.tradeshown = None
		key = ("d", d)
		if self.multion():
			if not same:	# else shown already, as it was left
				lowest = min(self.multiwins(), key=lambda x: x[1].datatf)[1]	# the trade is followed in the lowest time frame
				self.dropposition()	# the one of the trade shown before goes
				edit = r.get("position") and not info["mark"]
				if edit:	# its position goes there: the others mark it with lines
					self.tradeedit = (lowest, info.get("label") or "")
				self.indcuts.pop(key, None)
				self.multiweek = None
				self.alignpanes(key, self.multiendof(key), True)
				self.selectpane(lowest)
				if edit:
					self.editposition(lowest, info)
					self.marktrade(info)
			self.shownfor = this
		else:
			self.showdata(key, force=True)
		self.showNormal() if self.isMinimized() else None
		if r.get("focus", True):	# RoadBook's window keeps it while its notes are written there
			self.raise_()
			self.activateWindow()
		if r.get("capture"):	# with pane, only the pane of the trade (m1), else the six
			pane = min(self.multiwins(), key=lambda x: x[1].datatf)[1] if r.get("pane") and self.multion() else None
			return self.savemulti(r["capture"], pane)
		if r.get("edit"):	# edited for RoadBook's import window, then sent back
			tradeedit.of(self).start(r)
		return True

	def datalevel(self, at, prices):
		"""prices {name: price or None} of a trade at UTC time at (s), as
		they were then, at the level of the data (moved as the candles were
		at the changes of contract after it, see rollover.py)"""
		adj = self.data.backadjustment(at) if prices and self.data is not None else 0
		if not adj:
			return prices
		return {k: (v + adj if v is not None else None) for k, v in prices.items()}

	def reallevel(self, at, *prices):
		"""prices of a trade at time at, of the data, as they were then: the
		inverse of datalevel"""
		adj = self.data.backadjustment(at) if self.data is not None else 0
		return tuple(round(v - adj, 2) if v is not None and adj else v for v in prices)

	def liveopswin(self):
		"""the window of Import Operations, while it is open, or None"""
		from shiboken6 import isValid
		ow = getattr(self, "opswin", None)
		return ow if ow is not None and isValid(ow) and ow.isVisible() else None

	def editposition(self, w, info):
		"""draw trade info in pane w of the multi-TF view as a position of
		its drawing, whose stop and target can be moved there (the
		others draw it as it is); see positionmoved"""
		g = w.datageom
		if g is None or w.datakey is None or not g.ok:
			return
		w.tradeshown = None
		w.addtradeshape(w.datakey, w.datashowntf, g.unzoomed(), info)
		self.tradeedit = (w, info.get("label") or "")
		w.showdata(w.datakey, force=True)
		ow = self.liveopswin()
		if ow is not None and info["sl"] is not None and info["tp"] is not None:
			ow.adjusted(*self.reallevel(info["at"] / 1000, info["sl"], info["tp"]))

	TRADELINES = ("IN", "OUT", "in", "out")	# the labels of the lines marktrade draws

	def marktrade(self, info):
		"""lines of the drawings of the panes of the multi-TF view at trade
		info: across at its entry and exit prices, labelled IN and OUT on the
		right, and, in the panes without its position, up and down at its
		entry and exit times; drawings as any other (Clear takes them away,
		as dropposition does). Those of the trade there already go first"""
		from util.drawing import LineShape
		ed = getattr(self, "tradeedit", None)
		for _, w in self.multiwins():
			g = w.datageom
			if g is None or not g.ok or w.datakey is None or not w.view.hasimage():
				continue
			for it in w.view.shapes():	# of the trade, in its study, shown again
				if getattr(it, "kind", "") == "line" and getattr(it, "label", None) in self.TRADELINES and not getattr(it, "owner", None):
					w.view.scene().removeItem(it)
			for at, price, label, col in ((info["at"], info["price"], "IN", "#2962ff"),
					(info.get("exitat"), info.get("exitprice"), "OUT", "#ff6d00")):
				if at is None:
					continue
				x = g.X(g.candlet(at / 1000))	# on its candle
				if price is not None:
					y = g.Y(price)
					w.view.additem(LineShape(QPointF(x, y), QPointF(x + 40, y), col, 1.5, False, "dash", label, None,
						"above", "right", 12, True))
				if ed is None or ed[0] is not w:
					w.view.additem(LineShape(QPointF(x, g.T + 10), QPointF(x, g.T + 60), col, 1.5, False, "dash",
						label, None, "center", "left" if label == "IN" else "right", 12, True))	# IN at the top, OUT at the bottom
			w.drawchanged()

	def dropposition(self):
		"""take the position of the trade shown (editposition) out of the
		drawing it is in, and the lines of marktrade, unless they are in a
		study (the trade's, see studies.py); its stop and target were kept
		by then"""
		ed = getattr(self, "tradeedit", None)
		self.tradeedit = None
		if not ed:
			return
		w, label = ed
		for name in [n for n in self.pending if n.startswith(M.DRAWPFX) and isinstance(self.pending[n], dict)]:
			dr = self.pending[name]
			shapes = [x for x in dr.get("shapes", []) if x.get("study") or not (
				(x.get("kind") == "trade" and (x.get("label") or "") == label)
				or (x.get("kind") == "line" and x.get("label") in self.TRADELINES))]
			if len(shapes) != len(dr.get("shapes", [])):
				kind, d, tf = (name[len(M.DRAWPFX):].split(":") + ["15"])[:3]
				saved = self.data.readdrawing(kind, date.fromisoformat(d), int(tf)) if self.data is not None else None
				dr = dict(dr, shapes=shapes)
				if not shapes and not saved:
					self.pending.pop(name)
				else:
					self.pending[name] = dr
		self.updatetitle()

	def positionmoved(self, w):
		"""the drawing of pane w changed: when it has the position of the
		trade shown, its stop and target are the trade's (its entry and exit
		stay where they are), drawn so in the other panes and told to the
		window of Import Operations"""
		host = w.host or w
		ed = getattr(host, "tradeedit", None)
		tr = getattr(host, "tradeshown", None)
		if not ed or ed[0] is not w or tr is None or w.datageom is None:
			return
		data = w.view.drawingdata() or {}
		sh = next((x for x in data.get("shapes", []) if x.get("kind") == "trade" and (x.get("label") or "") == ed[1]), None)
		if sh is None:	# cleared: nothing else drawn for it (no marks of tradeshown), till another trade
			return
		g = w.datageom
		pts = sh["points"]
		px = 1.5 * (g.top - g.bot) / max(g.ph, 1)	# the prices of a pixel and a half: not moved
		def at(y, was):
			p = g.price(y)
			return was if was is not None and abs(p - was) < px else round(p, 2)
		sl, tp = at(pts[1][1], tr["sl"]), at(pts[2][1], tr["tp"])
		moved = abs(g.price(pts[0][1]) - tr["price"]) >= px
		if (sl, tp) != (tr["sl"], tr["tp"]):
			tr["sl"], tr["tp"] = sl, tp
			for _, x in host.multiwins():
				if x is not w and x.datakey is not None:
					x.showdata(x.datakey, force=True)
		if moved:	# its entry is the trade's: back where it was, with the stop and target as set
			w.addtradeshape(w.datakey, w.datashowntf, g.unzoomed(), tr)
			w.showdata(w.datakey, force=True)
		ow = host.liveopswin()
		if ow is not None:
			ow.adjusted(*host.reallevel(tr["at"] / 1000, sl, tp))

	MINCANDLES = 6	# the candles a position is drawn over at least, its exit dot where it was

	def addtradeshape(self, key, tf, g, info):
		"""add trade info (see gototrade) to the drawing of chart key in tf,
		of geometry g (the whole chart), as a position, replacing one of
		the same trade there (its zones over MINCANDLES candles at least,
		so a fast one is seen); pending until saved"""
		from util.drawing import TradeShape
		def at(ms, price):
			return [round(g.X(g.tx(ms / 1000)), 1), round(g.Y(price), 1)]
		xe = info["exitat"] or info["at"] + 3600 * 1000
		xz = max(xe, info["at"] + self.MINCANDLES * tf * 60 * 1000)	# its zones: wide enough to be seen
		e = at(info["at"], info["price"])
		pts = [e, at(xz, info["sl"] if info["sl"] is not None else info["price"]),
			at(xz, info["tp"] if info["tp"] is not None else info["price"])]
		if info["exitprice"] is not None:
			pts.append(at(xe, info["exitprice"]))
		label = info.get("label") or ""
		name = self.drawkey(key, tf)
		drawing = self.pending[name] if name in self.pending else self.data.readdrawing(*key, tf)
		drawing = dict(dataview.fitted(drawing, g, tf) or {"version": 1, "shapes": [], "space": dataview.TIMEPRICE})
		shapes = [sh for sh in drawing.get("shapes", []) if not (sh.get("kind") == "trade" and sh.get("label") == label)]
		shapes.append(dataview.keptas({"shapes": [TradeShape([QPointF(*q) for q in pts], label).todict()]}, g)["shapes"][0])
		study = self.studyshown()
		if study:
			shapes[-1]["study"] = study
		drawing["shapes"] = shapes
		self.pending[name] = dataview.keptas(drawing, g)
		self.updatetitle()
