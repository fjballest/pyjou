#
# The data view of the main window: data loaded and imported, the charts
# drawn, indicators, strategies, queries and swing times on them (a part
# of MainWindow, mainwin.py).
#
import bisect
import html
from datetime import date, timedelta
import os
import sys
from PySide6.QtCore import QDate, QMimeData, QPointF, QPropertyAnimation, QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import (
	QAction, QCursor, QDesktopServices, QDrag, QPainter, QPalette, QPixmap
)
from PySide6.QtWidgets import (
	QApplication, QFileDialog, QGraphicsOpacityEffect, QLineEdit, QMenu, QMessageBox, QInputDialog, QWidget
)
from capture import savecapture, weekname
from util import gesture, menufill
from util.busy import busy
from util.drawbar import glyph
from shiboken6 import isValid
import m15
from util.upath import samepath
import autofeed
import chartview
import jconf
import named
import indicators
import dataview
import hides
from dataview import ChartItem, Geom, render
import tempfile

import mainwin as M


INDMIME = "application/x-dj-indicators"	# {"on": names, "inputs": {name: inputs}} of a chart's indicators dragged
FLASHMS = 300	# how long the flash of a capture taken lasts
STARTING = "Starting…"	# a data chart not drawn yet: the window has no size (see showdata)
DRAWING = "Drawing…"	# a data chart drawn for another size, covered till drawn again (see viewresizing)
NODATA = "No data: File ▸ Import Data…"

def flash(win):
	"""a white flash over win fading away, as a phone's camera does, to say
	a capture was taken"""
	w = QWidget(win)
	w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
	w.setStyleSheet("background: white")
	w.setGeometry(win.rect())
	fx = QGraphicsOpacityEffect(w)
	w.setGraphicsEffect(fx)
	w.show()
	w.raise_()
	a = QPropertyAnimation(fx, b"opacity", w)
	a.setDuration(FLASHMS)
	a.setStartValue(0.9)
	a.setEndValue(0.0)
	a.finished.connect(w.deleteLater)
	a.start()


def studyname(study):
	"""how study is named on the chart: none for NOSTUDY, several joined by +"""
	return "+".join(dataview.NONECHIP if s == dataview.NOSTUDY else s for s in dataview.studylabels(study))

def studybtntext(study, dest):
	"""the text of the Study button: the study shown (all for all the
	drawings), and, when several are, the one drawn in (dest), if known"""
	text = f"Study: {studyname(study) if study is not None else 'all'}"
	if dest is not None and (study is None or isinstance(study, tuple)):
		text += f" → {studyname(dest)}"
	return text

class DataModeMixin:
	"""the data view of the main window: data loaded and imported, the charts drawn, indicators, strategies, queries and swing times on them"""
	# ---- the data view ----
	def loaddata(self):
		"""read the m15 data of the journal, if it has any"""
		grid = self.multion()
		self.droppanes()	# made again on the new data
		try:
			self.data = m15.Data(self.journal.dir) if self.journal else None
		except (OSError, ValueError) as x:
			self.data = None
			self.statusBar().showMessage(f"Can't read the m15 data: {x}", 5000)
		self.lowdata = None
		self.findmoves()
		low = m15.lowtfs(self.journal.dir) if self.journal else []
		tfs = [t for t in m15.TFS if t >= 15 or (low and t >= low[0] and t % low[0] == 0)]
		if self.datatf not in tfs and not self.hasdatatf(self.datatf):
			self.datatf = 15
		self.settfs(tfs, self.datatf)
		self.datapanel.fill(self.data)
		self.dataact.setEnabled(self.journal is not None)
		if self.datamode:
			keys = self.datapanel.keys()
			self.pickdata(self.datakey if self.datakey in keys else (keys[-1] if keys else None), force=True)
			if grid:
				self.showgrid(True)

	def findmoves(self):
		"""the condition of each day of the data (query.daymoves: trend,
		consolidation, chopping…), kept in the journal's moves.txt; days
		added are found once, and tag their day"""
		self.moves = {}
		if self.host is not None or self.data is None or not len(self.data) or self.journal is None:
			return
		import query
		try:
			low = self.getlow()	# the 5-minute candles trending away is found on
			fine = (low.rows(), low.tf) if low is not None else None
			self.moves = query.daymoves(self.journal.dir, self.data.rows(), fine)
		except (OSError, ValueError, query.QueryError) as x:
			self.statusBar().showMessage(f"Can't find the conditions of the days: {x}", 5000)

	def getlow(self):
		"""the data of the lowest time frame under m15, read now if not yet"""
		if self.host is not None and self.lowdata is None:	# a pane: its window's
			self.lowdata = self.host.getlow()
		if self.lowdata is None and self.journal is not None:
			low = m15.lowtfs(self.journal.dir)
			if low:
				try:
					with busy():
						self.lowdata = m15.Data(self.journal.dir, low[0])
				except (OSError, ValueError) as x:
					self.statusBar().showMessage(f"Can't read the {m15.tfname(low[0])} data: {x}", 5000)
		return self.lowdata

	def settfs(self, tfs, tf):
		"""the time frames to pick (None keeps them), and tf picked, on the
		toolbar and in View ▸ Time Frame"""
		if tfs is not None:
			self.tftfs = list(tfs)
		tfs = list(getattr(self, "tftfs", None) or [])
		if tf and tf not in tfs:	# one typed (Other…), shown in its place
			tfs = sorted(tfs + [tf])
		self.tfcombo.blockSignals(True)
		self.tfcombo.clear()
		self.tfmenu.clear()
		for t in tfs:
			self.tfcombo.addItem(m15.tfname(t), t)
			a = self.tfmenu.addAction(m15.tfname(t))
			a.setCheckable(True)
			a.setData(t)
			a.triggered.connect(lambda _=False, t=t: self.setdatatf(t, "middle"))
		self.tfcombo.addItem("Other…", 0)
		self.tfmenu.addSeparator()
		self.tfmenu.addAction("Other…").triggered.connect(lambda: self.setdatatf(0, "middle"))
		i = self.tfcombo.findData(tf)
		if i >= 0:
			self.tfcombo.setCurrentIndex(i)
		self.tfcombo.blockSignals(False)
		for a in self.tfmenu.actions():
			a.setChecked(a.data() == tf)

	def tfaction(self, parent):
		"""the time frame of the chart shown, as an action whose menu picks
		another, first in the tools at the mouse (see DrawBar.frontfn); None
		off the data view"""
		if not self.datamode or self.datakey is None:
			return None
		host = self.host or self
		cur = self.datashowntf
		q = self.view.viewport().mapFromGlobal(QCursor.pos())
		at = self.tfanchor(self.view.mapToScene(q))	# where the mouse is, as the tools come up there
		m = QMenu(parent)
		a = QAction(m15.tfname(cur), parent)
		a.setToolTip("the time frame of the chart: pick another (or turn the wheel on it)")
		a.setMenu(m)
		for t in sorted(set(getattr(host, "tftfs", None) or []) | {cur}):
			x = m.addAction(m15.tfname(t))
			x.setCheckable(True)
			x.setChecked(t == cur)
			x.triggered.connect(lambda _=False, t=t, at=at: self.picktf(t, at))
		return a

	def picktf(self, tf, keep=None):
		"""the chart shown to time frame tf: a pane's, in the multi-TF view;
		keep as setdatatf's"""
		host = self.host or self
		if host.multion():
			host.setpanetf(self, tf, keep)
		else:
			self.setdatatf(tf, keep)

	def typedtf(self, text):
		"""the chart at the keys to the time frame typed there (15m, 1d):
		as picked in the tools at the mouse, the time under it kept. A
		number alone is minutes; d, w are days and weeks, M months"""
		bar = (self.host or self).statusBar()
		tf = m15.parsetf(text[:-1] + text[-1].upper() if text[-1] in "dw" else text)
		if not self.datamode or self.datakey is None:
			bar.showMessage("A time frame typed changes a chart of the data view", 3000)
			return
		if tf is None or not self.hasdatatf(tf):
			bar.showMessage(f"“{text}” is not a time frame there is data for", 3000)
			return
		q = self.view.viewport().mapFromGlobal(QCursor.pos())
		self.picktf(tf, self.tfanchor(self.view.mapToScene(q)))

	def tfanchor(self, q=None):
		"""(hours, fx): the time (see Geom.when) a change of time frame keeps
		in place and how far across the view it is: at scene point q of
		the chart, else in its middle; None off a data chart"""
		g = self.datageom
		if not self.datamode or g is None or not g.ok or g.periods or self.datakey is None:
			return None
		if q is not None and g.inplot(q.x(), q.y()) == "c":
			t = min(max(g.t(q.x()), g.t0), g.vt1)
		else:	# as drawn, the night squeezed
			t = g.unshown((g.shown(g.t0) + g.shown(g.vt1)) / 2)
		span = g.drawnspan()
		fx = (g.shown(t) - g.shown(g.t0)) / span if span > 0 else 0.5
		return g.when(g.X(t), g.T)[0], fx

	def setdatatf(self, tf, keep=None):
		"""draw the charts of the data view in time frame tf; in the
		multi-TF view, the chart of the pane selected. keep, the time the
		new view has where the old one had it: "middle", that of its
		middle (picked on the menus), (hours, fx) of tfanchor (the mouse's,
		picked at it), None to end it where it ended"""
		if not tf:	# Other…: typed as TradingView writes them
			tf = self.asktf()
			if tf is None:
				self.settfs(None, (getattr(self, "selected", self) if self.multion() else self).datatf)
				return
		if self.multion():
			return self.setpanetf(getattr(self, "selected", self), tf, keep)
		if tf == self.datatf:
			return
		if self.adjuster is not None:
			self.adjuster.finish(False)
		at = self.tfanchor() if keep == "middle" else keep
		span = self.keptspan(tf)
		was = self.datageom
		self.datatf = tf
		self.settfs(None, tf)
		if self.datamode and span is not None:	# as wide candles, ending where it ended
			kind, d = self.datakey
			width, height = self.datasize(kind, tf)
			g = Geom(self.data, kind, d, tf, self.getlow() if m15.needslow(tf) else None, None, 0, width, self.continuous(), self.contn, height)
			g.squeezenights()	# as it is drawn: the mouse's time where the mouse is
			v = chartview.tfview(was, g, span, at)
			if v is not None:	# else all of it, as always
				self.datazooms[(kind, d, tf)] = v
		if self.datamode:
			self.showdata(self.datakey, force=True)

	def keptspan(self, tf):
		"""the times the chart shown shows in time frame tf with candles as
		wide as now, as Settings ▸ Charts keeps them on a change of time
		frame (paged or continuous, under a day); None to show it as always"""
		import settingswin
		g = self.datageom
		old = getattr(self, "datashowntf", None)
		if (not settingswin.keepcandles() or not self.datamode or self.datakey is None or g is None or not g.ok
				or g.periods or not old or tf >= m15.DAILY):
			return None
		return (g.vt1 - g.t0) * tf / old

	def asktf(self, title="Time Frame"):
		"""a time frame typed as TradingView writes them (5, 45, 2H, D), with
		data to draw it: minutes, or None"""
		while True:
			text, ok = QInputDialog.getText(self, title,
				"Time frame, as in TradingView (minutes: 2, 45, 90; hours: 2H; D, W, M):")
			if not ok:
				return None
			tf = m15.parsetf(text)
			if tf is not None and self.hasdatatf(tf):
				return tf
			QMessageBox.information(self, title, f"“{text}” is not a time frame there is data for: "
				"a number of minutes, of hours (2H), or D, W, M. Under m15, or not a multiple of m15, "
				"it takes the m1 (or lower time frame) data.")

	def drawkey(self, k, tf=None):
		"""the name of the drawing of data chart k in pending"""
		return M.DRAWPFX + f"{k[0]}:{k[1].isoformat()}:{tf or self.datatf}"

	def addchart(self):
		"""add the chart of the data view, as drawn in its time frame, to the
		captures, with its drawing (which can still be edited there); its
		name, or None"""
		k = self.datakey if self.datamode else None
		if k is None or self.journal is None or not self.datapath or not self.view.hasimage():
			QMessageBox.information(self, "Add Chart as Capture", "Show a day or week of the data first.")
			return
		self.view.commitedit()
		for w in [self] + self.insetwins():
			if w.datapending:	# the indicators as they are for this chart (and those inset)
				with busy():
					w.redrawdata(wait=True)
		kind, d = k
		week = kind == "w"
		day = weekname(d) if week else d
		shown = self.dayinview() if week else None
		if shown is not None:	# a week zoomed into a day: a capture of the day
			day, week = shown, False
		htf = kind == "h" or (self.datageom is not None and self.datageom.periods)	# a chart of days, weeks or months
		if htf and self.datageom is not None and self.datageom.periods:	# named on the first day it shows
			day = dataview.firstday(self.datageom) or day
			week = False
		self.journal.load()
		name = self.journal.newname(day, week, htf=htf)
		if name is None:
			QMessageBox.warning(self, "Add Chart as Capture", f"No names left for {day:%d %b %Y}")
			return
		try:
			savecapture(self.journal, self.chartfile(), name, facts=self.chartfacts())
			drawing = self.view.drawingdata()	# with those of the charts it shares, as its own
			if drawing:
				drawing = {**drawing, "shapes": [{k: v for k, v in sh.items() if k != "owner"} for sh in drawing["shapes"]]}
			cut = [{k: v for k, v in h.items() if k != "study"} for h in self.shownhides(*k, self.datashowntf) if h["hidden"]]
			drawing = hides.withhides(drawing, cut)	# its parts hidden, so Drawings to Data reads its time axis
			if drawing:
				self.journal.savedrawing(self.journal.find(name), drawing)
		except OSError as x:
			QMessageBox.warning(self, "Add Chart as Capture", f"Can't add it: {x}")
			return
		self.applysearch()
		self.startocr()
		self.statusBar().showMessage(f"Added {name} to the captures", 5000)
		flash(self.window())
		return name

	def dayinview(self):
		"""the trading day in the middle of the chart's view when it shows
		no more than a day's candles (DAYEND - DAYSTART hours), else None"""
		g = self.datageom
		if g is None or not g.ok or g.periods:
			return None
		cur = self.pendinggeom(g)
		if len(cur.inview()) * self.datashowntf > (m15.DAYEND - m15.DAYSTART) * 60:
			return None
		return m15.dayof(cur.utcof((cur.t0 + cur.vt1) / 2))

	def drawntexts(self):
		"""the texts of the drawings of the multi-TF view (or of the chart):
		text boxes, labels, and the names of fib sets (OTE), one per line,
		for RoadBook's AutoFeatures"""
		from util.drawing import FIBSETS
		from util import drawbar
		host = self.host or self
		sets = {tuple(round(x, 4) for x in v): n for n, v in FIBSETS.items()}
		try:
			for n, v in drawbar.savedfibs().items():
				sets.setdefault(tuple(round(x, 4) for x in v.get("levels", ())), n)
		except Exception as e:
			print("dj: the fib levels saved:", e, file=sys.stderr)
		texts = []
		wins = [w for _, w in host.multiwins()] if host.multion() else [self]
		for w in wins:
			for it in w.view.shapes():
				d = it.todict() if hasattr(it, "todict") else {}
				if d.get("kind") == "trade":
					continue
				for k in ("text", "label"):
					t = str(d.get(k) or "").strip()
					if t:
						texts.append(t)
				if d.get("kind") == "fib":
					n = sets.get(tuple(round(x, 4) for x in d.get("levels", ())))
					if n:
						texts.append(n)
		return "\n".join(dict.fromkeys(texts))

	def takecapture(self):
		"""the camera: the multi-TF view as it is (its six panes, with what is
		drawn on them and the indicators run) added to the captures of its
		day, or, with one chart, that chart (addchart); the name, or None"""
		host = self.host or self
		if not host.multion():
			return host.addchart()
		k = host.datakey
		if k is None or host.journal is None:
			QMessageBox.information(host, "Take Capture", "Show a day of the data first.")
			return None
		path = os.path.join(tempfile.mkdtemp(prefix="dj-capture-"), "multitf.png")
		with busy():
			ok = host.savemulti(path)
		kind, d = k
		day = m15.dayof(host.multiend - 1) if host.multiend else d
		host.journal.load()
		name = host.journal.newname(day, False) if ok else None
		if name is None:
			QMessageBox.warning(host, "Take Capture", "Can't take it" if not ok else f"No names left for {day:%d %b %Y}")
			return None
		try:
			savecapture(host.journal, path, name)
		except OSError as x:
			QMessageBox.warning(host, "Take Capture", f"Can't add it: {x}")
			return None
		host.applysearch()
		host.startocr()
		host.statusBar().showMessage(f"Added {name} to the captures", 5000)
		flash(host)
		return name

	def choosedata(self):
		"""File ▸ Import Data…: with shift held, the file's candles replace
		those kept from its first one on (see importdata)"""
		if self.journal is None:
			return
		replace = M.shiftheld()
		what = "Import Data, Updating the Data Kept" if replace else "Import Data"
		path, _ = QFileDialog.getOpenFileName(self, what, os.path.expanduser("~"),
			"CSV or zip (*.csv *.zip);;All files (*)")
		if path:
			self.importdata([path], replace)

	def exportdata(self):
		"""File ▸ Export Data…: the journal's candles in a zip file the user
		picks (m15.exportzip)"""
		if self.journal is None:
			return
		name = os.path.basename(os.path.normpath(self.journal.dir)) + "-data"
		path = self.askzip("Export Data", name)
		if not path:
			return
		self.statusBar().showMessage(f"Exporting the data to {os.path.basename(path)}…")
		QApplication.processEvents()
		try:
			with busy():
				done = m15.exportzip(self.journal.dir, path)
		except (OSError, ValueError) as x:
			self.statusBar().clearMessage()
			QMessageBox.warning(self, "Export Data", f"Can't export the data to {os.path.basename(path)}: {x}")
			return
		self.statusBar().showMessage(", ".join(f"{n} {m15.tfname(tf)} candles" for tf, n in done)
			+ f" exported to {os.path.basename(path)}", 8000)

	def downloaddata(self):
		"""File ▸ Download m1 from TradingView…: the last m1 candles of the
		journal's market added to its data where missing; the symbol asked
		for is kept in the journal (jconf.py) for the next time and for the
		downloads made by themselves (autofeed.py)"""
		if self.journal is None:
			return
		from PySide6.QtWidgets import QInputDialog
		conf = M.journalconf(self.journal.dir)
		sym, ok = QInputDialog.getText(self, "Download m1 from TradingView",
			"TradingView symbol (EXCHANGE:SYMBOL, 1! the continuous future):", QLineEdit.EchoMode.Normal,
			conf["tvsymbol"])
		sym = sym.strip().upper()
		if not ok or not sym:
			return
		self.statusBar().showMessage(f"Downloading m1 of {sym} from TradingView…")
		QApplication.processEvents()
		try:
			with busy():
				done = autofeed.fetch(self.journal.dir, sym, conf["symbol"], wait=False)
		except (OSError, ValueError) as x:
			self.statusBar().clearMessage()
			QMessageBox.warning(self, "Download m1 from TradingView", f"Can't download {sym}: {x}")
			return
		if sym != conf["tvsymbol"] or not jconf.exists(self.journal.dir):
			try:
				jconf.update(self.journal.dir, tvsymbol=sym)
			except OSError:
				pass
		self.dataarrived(done, sym, [w for w in QApplication.topLevelWidgets() if isinstance(w, M.MainWindow)
			and w.host is None and w.journal is not None and samepath(w.journal.dir, self.journal.dir)])
		if self.data is not None and len(self.data) and not self.datamode:
			self.setdatamode(True)

	def feedstarted(self, dir, sym):
		if self.journal is not None and samepath(self.journal.dir, dir):
			self.statusBar().showMessage(f"Downloading m1 of {sym} from TradingView…", 5000)

	def feeddone(self, dir, done, err):
		"""the m1 of journal dir downloaded by itself (autofeed.py)"""
		if self.journal is None or self.journal.dir != dir or not isValid(self):
			return
		if err:
			self.statusBar().showMessage(f"Can't download m1 from TradingView: {err}", 8000)
			return
		self.dataarrived(done, M.journalconf(dir)["tvsymbol"], [self])

	def dataarrived(self, done, sym, wins):
		"""candles of TradingView's sym added to the data ([(tf, added,
		skipped)]): read again in windows wins, on its journal"""
		added = sum(a for _, a, _ in done)
		msg = f"m1 of {sym} from TradingView: " + (", ".join(f"{a} {m15.tfname(tf)} candles added" for tf, a, _ in done)
			if added else "the data is up to date")
		for w in wins:
			rolled = w.data is not None and w.data.rolls != m15.readrolls(w.journal.dir)
			if rolled:	# the candles before a change of contract were moved: so are the views kept of them
				w.datazooms.clear()
			if added or rolled:
				w.view.commitedit()
				w.loaddata()
			w.statusBar().showMessage(msg + ("; the prices before the change of contract moved to join it" if rolled else ""), 8000)

	def importoperations(self, path=None):
		"""File ▸ Import Operations… (path, a CSV dropped): the window to pick its trades for RoadBook"""
		import opswin
		if self.host is not None:	# dropped on a pane of the multi-TF view: the window it is in shows them
			return self.host.importoperations(path)
		if self.journal is None:
			return None
		return opswin.importoperations(self, path)

	def importdata(self, paths, replace=False):
		"""add the candles of the files at paths to the journal's data; with
		replace, those kept already are updated with the files' too, from
		the first candle of each file on, not only the gaps filled"""
		if self.journal is None:
			return
		from util import tvops
		trades = [p for p in paths if tvops.ispositions(p)]	# lists of trades or orders: Import Operations
		gs = tvops.groups(trades)	# each with the files adding to it
		if trades and not gs:
			QMessageBox.information(self, "Import Operations", "No list of trades in "
				+ ", ".join(os.path.basename(p) for p in trades)
				+ ". An activity log or an Orders.csv only adds the stops of the trades of one: drop them together.")
		for g in gs:
			self.importoperations(g)
		paths = [p for p in paths if p not in trades]
		if not paths:
			return
		if self.data is None:
			self.data = m15.Data(self.journal.dir)
		msgs = []
		for p in paths:
			self.statusBar().showMessage(f"Importing {os.path.basename(p)}…")
			QApplication.processEvents()
			try:
				offs = []
				with busy():
					done = m15.importfile(self.journal.dir, p, self.data, offs, replace)
			except (OSError, ValueError) as x:
				QMessageBox.warning(self, "Import Data", f"Can't import {os.path.basename(p)}: {x}")
				continue
			what = "added or updated" if replace else "added"
			msgs.append(f"{os.path.basename(p)}: " + ", ".join(f"{added} {m15.tfname(tf)} candles {what}"
				+ (f" ({skipped} already there)" if skipped else "") for tf, added, skipped in done)
				+ ("; prices moved " + ", ".join(f"{o:+g} from {d:%-d %b %Y}" for d, o in offs) + " to match the data there" if offs else ""))
		self.loaddata()
		if msgs:
			self.statusBar().showMessage("; ".join(msgs), 8000)
			if self.data is not None and len(self.data):
				self.setdatamode(True)
				keys = self.datapanel.keys()
				self.pickdata(keys[-1] if keys else None, force=True)

	def datafor(self, e):
		"""the data row for capture e: its day, or its week"""
		keys = self.datapanel.keys()
		if not keys:
			return None
		if e is None:
			return keys[-1]
		if e.htf:	# all the data
			k = next((k for k in keys if k[0] == "h"), None)
			if k is not None:
				return k
		if e.week:
			k = ("w", e.weekmonday())
			if k in keys:
				return k
		elif ("d", e.day) in keys:
			return ("d", e.day)
		d = e.weekmonday() if e.week else e.day
		days = [k for k in keys if k[0] == ("w" if e.week else "d")] or keys
		return min(days, key=lambda k: abs((k[1] - d).days))

	def capturefor(self, key):
		"""the capture for data row key: the week profile of its week, or the
		capture of its day, or the nearest one"""
		if self.journal is None or not self.shown or key is None:
			return None
		kind, d = key
		if kind == "h":	# the HTF captures
			l = [e for e in self.shown if e.htf]
		elif kind == "w":
			l = [e for e in self.shown if e.week and e.weekmonday() == d]
		else:
			l = [e for e in self.shown if not e.week and not e.htf and e.day == d]
		return l[0] if l else self.journal.nearest(d, self.shown)

	def setdatamode(self, on):
		"""show the data view, at the day or week of the capture shown, or
		go back to the captures at the day or week shown"""
		on = bool(on) and self.journal is not None
		self.dataact.setText("&Capture View" if on else "&Data View")
		self.tfcomboact.setVisible(on)
		self.contact.setVisible(on)
		self.multitfact.setVisible(on)
		self.captureact.setVisible(on)
		self.todataact.setVisible(not on)
		self.earlieract.setEnabled(on)
		self.lateract.setEnabled(on)
		self.studyact.setEnabled(on)
		self.studycapact.setEnabled(on)
		self.allstudycapact.setEnabled(on)
		self.studybtnact.setVisible(on)
		if hasattr(self, "indbtnact"):
			self.indbtnact.setVisible(on)
		self.tfmenu.setEnabled(on)
		self.dataact.setIconText("Captures" if on else "Data")
		self.dataact.setIcon(glyph("captures" if on else "data", self.palette().color(QPalette.ColorRole.ButtonText)))
		self.dataact.setToolTip("back to the captures, on this day or week" if on
			else "the weeks and days of the m15 data, drawn from the candles with their profiles")
		if on == self.datamode:
			return
		if on:
			if self.adjuster is not None:
				self.adjuster.finish(False)
			self.savenotes()
			self.view.commitedit()
			back = self.current
			self.datamode = True
			self.showlayoutname()	# the Multi-TF button, once in the data view
			self.view.datalike = False	# the chart's own scrolls (see dataaxis)
			self.current = None	# no notes or drawings are saved for the data
			self.capturekey = back.name if back else None
			self.leftstack.setCurrentIndex(1)
			self.markcalendar()
			self.pickdata(self.datafor(back), force=True)
			if self.multitf:
				self.showgrid(True)
		else:
			if self.adjuster is not None:
				self.adjuster.finish(False)
			self.savenotes()
			self.showgrid(False)
			self.dropinsets()
			self.datanoteskey = None	# the notes shown now are a capture's
			self.datamode = False
			self.showlayoutname()
			self.view.datalike = True
			self.view.pricefn = None
			self.view.addedfn = None
			self.view.setsnap(None)
			self.leftstack.setCurrentIndex(0)
			self.markcalendar()
			e = self.capturefor(self.datakey)
			if e is None and getattr(self, "capturekey", None) and self.journal:
				e = self.journal.find(self.capturekey)
			self.show_(e, force=True)

	def pickdata(self, key, force=False):
		"""show data row key picked by hand: a day or week coming from the
		other (or from none) in its time frame of Settings ▸ Data View,
		unless the window was opened with one (keeptf), and a week in m15
		or less from its start"""
		kind = key[0] if key is not None else None
		if kind in ("d", "w") and self.host is None and not self.multion():
			was = self.datakey[0] if self.datakey is not None else None
			if kind != was and not getattr(self, "keeptf", False):
				import settingswin
				tf = settingswin.defaulttf(kind)
				if tf != self.datatf and self.hasdatatf(tf):
					self.datatf = tf
					self.settfs(None, tf)
			if kind == "w" and key != self.datakey and self.datatf <= 15:
				self.weekstart(key[1], self.datatf)
		self.showdata(key, force)
		self.aligninsets()

	def weekstart(self, d, tf):
		"""the week of Monday d shown from its start in tf: whole in m15,
		as much of it as has candles as wide as those in lower ones"""
		key = ("w", d, tf)
		self.datazooms.pop(key, None)
		if tf >= 15 or self.data is None:
			return
		width, height = self.datasize("w", tf)
		g = Geom(self.data, "w", d, tf, self.getlow() if m15.needslow(tf) else None, None, 0, width,
			self.continuous(), self.contn, height)
		v = chartview.weekview(g, tf)
		if v is not None:
			self.datazooms[key] = v

	def showhours(self, key, tf, h0, h1):
		"""the chart of day key shown in tf from hour h0 to h1 (from
		midnight, under 0 the day before), its prices fitted to them"""
		kind, d = key
		width, height = self.datasize(kind, tf)
		g = Geom(self.data, kind, d, tf, self.getlow() if m15.needslow(tf) else None, None, 0, width,
			self.continuous(), self.contn, height)
		h0, h1 = max(h0, g.lim[0]), min(h1, g.lim[1])
		p = g.pricesin(h0, h1) if g.ok and h1 > h0 else None
		if p is None:
			return
		self.datazooms[(kind, d, tf)] = (*p, h0, h1)
		self.showdata(key, force=True)

	def redrawlater(self):
		"""a gesture on the chart is over: the chart shown as asked meanwhile
		(see showdata)"""
		r, self.redrawn = self.redrawn, None
		if r is not None and isValid(self):
			self.showdata(*r)

	def showdata(self, key, force=False):
		"""show the chart of data row key, drawn from its candles"""
		if not self.datamode:
			return
		if self.adjuster is not None and key != self.datakey:
			self.adjuster.finish(False)	# leaving the chart drops the adjusting
		self.dayagain = (not force and key == self.datakey and self.multion() and key is not None and key[0] == "d"
			and getattr(self, "multiweek", None) is not None)	# the day shown, picked when its week is: the day, now
		if key == self.datakey and not force and self.view.hasimage() and not self.dayagain:
			self.datapanel.select(key)
			return
		if self.view.keepsimage():	# a gesture is changing its drawings: drawn once it ends (redrawlater)
			self.redrawn = (key, force)
			return
		if key != self.datakey:
			self.savenotes()
		self.datakey = key
		self.datanoteskey = None
		self.notes.blockSignals(True)
		self.notes.setPlainText("")
		self.notes.blockSignals(False)
		self.tagslabel.setText("<b>Data:</b> drawn from the candles, in New York time; the profile, sessions and summary from m15")
		if key is None or self.data is None:
			self.view.setnotice(NODATA)
			self.titlelabel.setText(NODATA)
			self.updateactions()
			return
		kind, d = key
		tf = self.datatf
		if kind == "h" and tf not in m15.PERIODS:	# all the data: weeks, unless days or months are picked
			tf = m15.WEEKLY
		if self.host is None and (not self.isVisible() or self.datasize(kind, tf)[0] is None):	# drawn at its size once shown
			self.view.setnotice(STARTING, busy=True)
			self.titlelabel.setText(STARTING)
			self.updateactions()
			return
		low = self.getlow() if m15.needslow(tf) else None
		path = os.path.join(self.datadir, f"{kind}{d:%Y%m%d}-{m15.tfname(tf)}.png")
		if self.renderdata(kind, d, path, tf, low) is None and m15.needslow(tf):
			self.statusBar().showMessage(f"No {m15.tfname(tf)} data for this {'day' if kind == 'd' else 'week'}: "
				"drawn in m15", 5000)
			tf = 15
			path = os.path.join(self.datadir, f"{kind}{d:%Y%m%d}-m15.png")
			self.renderdata(kind, d, path, tf, None)
		self.datapath = path
		self.datashowntf = tf
		g = self.datageom
		if g is not None:
			drawing = self.chartdrawing(kind, d, tf, g.unzoomed())
		else:
			drawing = self.data.readdrawing(kind, d, tf)	# in times and prices, and no chart to put it on: none
			drawing, self.datashared = self.studypart(None if dataview.istimeprice(drawing) else drawing), {}
		study = self.studiesshown()
		img = getattr(self, "dataimage", None)
		self.view.setimage(path, self.fromcanon(drawing), path + "#" + studyname(study) if study is not None else None,	# its undo, the study's
			QPixmap.fromImage(img) if img is not None else None)
		self.putchartitem()
		self.titlelabel.setText((f"Data {m15.tfname(tf)}: Week {dataview.weektext(d)}" if kind == "w"
			else f"Data {m15.tfname(tf)}: all the data (HTF)" if kind == "h"
			else f"Data {m15.tfname(tf)}: {dataview.datetext(d)}") + (f" · study {studyname(study)}" if study is not None else ""))
		self.titlelabel.setToolTip("drawn from the m15 candles, in New York time; its drawings are kept in the "
			f"journal's {m15.DRAWDIR} folder")
		news = self.journal.news if self.journal else None
		lines = [f"{day:%a %d} {int(h):02d}:{int(h % 1 * 60):02d} {n}" for day, h, n in
			([(d, h, n) for h, n in news.chart(d)] if kind == "d" else news.inweek(d, True))] if news and kind != "h" else []
		tags = self.dataentry(kind, d).tags
		links = " ".join(f'<a href="{html.escape(t)}" style="text-decoration:none">{html.escape(t)}</a>' for t in tags)
		self.tagslabel.setText((f"<b>Tags:</b> {links}<br>" if tags else "") + (f"<b>News:</b> {html.escape(', '.join(lines))}<br>" if lines else "")
			+ html.escape(self.data.summary(kind, d)))
		self.notes.blockSignals(True)
		self.datanoteskey = key
		self.notes.setPlainText(self.pending.get(self.noteskey(), self.data.readnotes(kind, d)))
		import tradeedit
		if tradeedit.editing(self) is not None:	# the notes of the trade edited instead
			self.notes.setPlainText(tradeedit.editing(self).notes)
		self.notes.blockSignals(False)
		self.notes.setEnabled(True)
		self.datapanel.select(key)
		(self.host or self).followstudy(self)
		if self.host is None:
			self.showstudybtn()
		if kind != "h":
			self.calendar.blockSignals(True)
			self.calendar.setSelectedDate(QDate(d.year, d.month, d.day))
			self.calendar.blockSignals(False)
		self.updateactions()
		self.moved()
		(self.host or self).multititles()	# a pane scrolled past its now says where it goes
		if not getattr(self, "datapending", True):
			self.prefetchnear()

	def datasize(self, kind, tf):
		"""(width, height) of the data charts: the view's, so they are
		shown with its pixels; (None, None) while it has no size yet"""
		vp = self.view.maximumViewportSize()
		if vp.width() < 120 or vp.height() < 100:
			return None, None
		return vp.width(), vp.height()

	def startdata(self):
		"""the data chart put off till the window had its size (see
		showdata) drawn now, if it can be: whether it was"""
		if not self.datamode or self.datakey is None or self.view.notice is None or self.view.notice[0] != STARTING:
			return False
		self.showdata(self.datakey, force=True)
		return True

	def viewresizing(self):
		"""the view is changing size: the data chart, drawn for the size it
		had, is covered by a notice, not shown stretched, till it is drawn
		again once the size stops changing (viewresized)"""
		if self.datamode and self.view.hasimage() and self.view.notice is None and not gesture.router().active(self.view):
			self.view.cover(DRAWING)
		self.resizetimer.start()

	def viewresized(self):
		"""the view changed size: the data chart is drawn again to fill it"""
		if not self.datamode or self.datakey is None:
			return
		if self.startdata():
			return
		if not self.view.hasimage():
			return
		g = self.datageom
		kind, tf = self.datakey[0], getattr(self, "datashowntf", self.datatf)
		w, h = self.datasize(kind, tf)
		if g is None or w is None or (min(max(w, 300), dataview.MAXW) == g.W and min(max(h, 300), 2000) == g.H):
			if self.view.notice is not None and self.view.notice[0] == DRAWING:
				self.view.cover(None)	# drawn for this size already
			return
		self.showdata(self.datakey, force=True)

	def chartgeom(self, kind, d, tf, low):
		"""(g, mk, keep, live): the Geom the chart of day or week d in tf
		is drawn on (as zoomed, its indicators' cut in g.cut, no margin
		yet), mk(view, margin) making others of it, the view to keep for
		it and whether it was moved to end at its now (see chartview.viewfor)"""
		kept = self.datazooms.get((kind, d, tf))
		width, height = self.datasize(kind, tf)
		cont = self.continuous()
		def mk(view, margin=0):
			g = Geom(self.data, kind, d, tf, low, view, margin, width, cont, self.contn, height)
			g.squeezenights()
			return g
		alone = self.host is None and not self.multion()	# not a pane of the multi-TF view
		import settingswin
		g, keep, live = chartview.viewfor(mk, kept, settingswin.daywindow() if alone else None,
			alone and chartview.islive(self.data, kind, d))
		g.cut = self.indcuts.get((kind, d)) if hasattr(self, "indcuts") else None
		return g, mk, keep, live

	def followednow(self, g):
		"""the UTC time (s) the candles of chart g end at in a pane of the
		multi-TF view (its now, multinow; None out of it): scrolled by
		hand past it to later times, the last candle in view, with the indicators'
		cut when it wasn't moved left by hand (the grip moved left stops
		only the indicators)"""
		now = self.multinow()
		end = g.lastend() if now is not None and g.ok and getattr(self, "scrolledpast", False) else None
		if end is None or end <= now or g.vt1 < g.tx(now) + g.cw / 2:	# not past it by a candle
			return now
		if g.cut is None or g.cut >= now:
			g.cut = end
		return end

	def chartfile(self):
		"""the file of the data chart shown (datapath), written now: a
		chart is drawn on every scroll and kept in memory (dataimage),
		which is much faster than saving it each time; with the charts
		inset on it (see insets.py) as they are shown"""
		if not self.insetwins():
			self.dataimage.save(self.datapath)
			return self.datapath
		path = self.datapath[:-len(".png")] + "-insets.png"
		self.insetsimage(self.dataimage).save(path)
		return path

	def renderdata(self, kind, d, path, tf, low, wait=False):
		"""draw the chart of day or week d in tf at path, as zoomed, with or
		without its profile as the drawings are shown or not; its Geom
		goes in datageom. The indicators are drawn as their last runs of the
		chart while the runs for it are made in the background (and it is
		drawn again when they are done, see indicatorsdone), or as they are
		run now with wait"""
		g, mk, keep, live = self.chartgeom(kind, d, tf, low)
		kept = self.datazooms.get((kind, d, tf))
		if keep != kept:	# cut to the times there are (one kept from the continuous view)
			if keep is None:
				self.datazooms.pop((kind, d, tf), None)
			else:
				self.datazooms[(kind, d, tf)] = keep
		view = g.view()
		upto = self.followednow(g)
		cut = g.cut
		width, height = self.datasize(kind, tf)
		cont = self.continuous()
		self.dataoverlay = None
		self.datapending = False
		if g.ok and self.shownind(tf):
			moving = getattr(self, "datamoving", False) and not wait
			self.dataoverlay, self.datapending, bad = indicators.overlay(self.data, self.getlow, g, tf, wait=wait, run=not moving,
				names=self.shownind(tf))
			if bad and not self.datapending:
				self.statusBar().showMessage("; ".join(bad), 10000)
		tr = getattr(self, "tradeshown", None)
		if getattr(self.host or self, "tradeedit", None):	# its position and lines are drawings (marktrade)
			tr = None
		if tr is not None and tr["tf"] in (tf, None) and g.ok:	# a trade of the Strategy Tester, drawn as a position
			import backtest
			import link
			ov, paint = self.dataoverlay, (link.markpainter(tr) if tr.get("mark") else backtest.tradepainter(tr))
			def both(p, geom, ov=ov, paint=paint):
				if ov is not None:
					ov(p, geom)
				paint(p, geom)
			both.reach = getattr(ov, "reach", None)
			both.last = getattr(ov, "last", None)
			self.dataoverlay = both
		far = getattr(self.dataoverlay, "reach", None)
		last = getattr(self.dataoverlay, "last", None)
		if far is not None and cut is not None and last is not None and g.ok and g.lastend() is not None:
			far += max(0, (g.lastend() - tf * 60) * 1000 - last)	# drawn past the last candle shown (see pine.draw.Mapper)
		margin = chartview.marginfor(g, self.marginshare(), far / 1000 if far is not None else None,
			room=(self.host or self).multion() or live)
		if margin:
			g = mk(view, margin)
			g.cut = cut
		g.hides = hides.hiddentimes(self.shownhides(kind, d, tf), g)
		img = render(self.data, kind, d, None, tf, low, view, self.profileshown(),	# not saved: kept in dataimage
			self.journal.news if self.journal else None, self.dataoverlay, margin, width, cut, cont, self.contn, height,
			sessions=not (self.host is not None and tf >= 60),	# too small to tell in the h1 and h4 panes
			upto=upto, geom=g, dpr=self.view.devicePixelRatioF())
		if self.host is not None and tf >= 60:
			g.sessions = False
		g.upto = upto
		self.datageom = g if img is not None else None
		self.dataimage = img	# the chart of path, saved only when a capture needs the file (see chartfile)
		self.view.pricefn = (lambda y: self.datageom.price(y) if self.datageom is not None else None)
		self.view.axesfn = self.chartaxes
		self.view.plotfn = self.chartplot
		self.view.roomfn = self.chartroom
		self.view.crossfn = self.crossohlc
		self.view.crossxfn = self.crossmiddle
		self.view.shadefn = self.lowershade
		self.view.addedfn = self.newdrawn	# in the study drawn in
		self.view.setsnap(self.snapohlc)
		self.view.overfn = self.overgrips
		self.view.renderfn = self.insetsimage	# Copy Image with the charts inset
		return img

	def crossohlc(self, p):
		"""the prices of the candle under the crosshair at p, in the title
		over those of the last one (see dataview.ohlctag)"""
		g = self.datageom
		if g is None or not self.datamode or not g.ok:
			return []
		import dataview
		return dataview.ohlctag(g, p.x())

	def crossmiddle(self, x):
		"""the x of the crosshair's vertical for the mouse at x: the middle
		of the candle under it with the setting on (see settingswin.crosscandle)"""
		g = self.datageom
		if g is None or not self.datamode or not g.ok:
			return x
		import settingswin
		m = g.middleat(x) if settingswin.crosscandle() else None
		return x if m is None else m

	def snapohlc(self, p):
		"""the open, high, low or close of the candle nearest to p, for the
		magnet of the drawings (see ImageView.setsnap)"""
		g = self.datageom
		if g is None or not self.datamode or not g.ok:
			return None
		q = g.snap(p.x(), p.y(), self.getlow() if g.tf < m15.DAILY else None)
		return QPointF(*q) if q is not None else None

	def overgrips(self, p):
		"""the grips of the data chart over the crosshair's tags, so they
		are always seen (see ImageView.overfn)"""
		g = self.datageom
		if g is None or not self.datamode or not g.ok:
			return
		import dataview
		hot = getattr(self.view.pixitem, "hot", None)
		p.setRenderHint(QPainter.RenderHint.Antialiasing)
		for name in dataview.GRIPLOOKS:
			dataview.paintgrip(p, g, name, name == hot)

	def chartplot(self):
		"""the plot of the data chart shown, where the candles are drawn
		(and lines extended end), or None"""
		g = self.datageom
		if g is None or not self.datamode or not g.ok:
			return None
		return QRectF(g.L, g.T, g.pw, g.ph)

	def chartroom(self):
		"""the x where the room past the last candle of the data chart shown
		starts (see Geom.roomx), or None"""
		g = self.datageom
		if g is None or not self.datamode or not g.ok:
			return None
		return g.roomx()

	def chartaxes(self):
		"""the price and time axes of the data chart shown, for the tags of
		its positions on them: (x where the price axis starts, y where the
		time axis starts, fn(x) the date and time there: Wed 26-12-09 07:37), or None"""
		g = self.datageom
		if g is None or not self.datamode or not g.ok:
			return None
		def timeat(x):
			if not g.L <= x <= g.L + g.pw:
				return ""
			if g.periods:	# the date of the day, week or month there
				return dataview.perioddate(g, g.t(x))
			m = int(round(g.when(x, g.T)[0] * 60))	# minutes since day 1, New York's clock
			d, m = date.fromordinal(m // 1440), m % 1440
			return f"{dataview.datetext(d)} {m // 60:02d}:{m % 60:02d}"
		return g.L + g.pw, g.T + g.ph, timeat

	def fillindicators(self):
		"""the Indicators menu: the scripts imported, on or off, and how to import more"""
		m = self.indmenu
		menufill.clear(m)
		on = set(self.indfor())
		have = indicators.scripts()
		if have:
			a = m.addAction("&Show Indicators")
			a.setCheckable(True)
			a.setChecked(self.isindshown())
			a.toggled.connect(self.setindshown)
			m.addAction("&Reload Indicators", self.reloadindicators)
			m.addSeparator()
		for name, _ in have:
			a = m.addAction(name)
			a.setCheckable(True)
			a.setChecked(name in on)
			a.toggled.connect(lambda checked, n=name: self.setindicator(n, checked))
		if not have:
			a = m.addAction("No indicators yet")
			a.setEnabled(False)
		else:
			m.addSeparator()
			self.addsetactions(m)
			self.addnamedsets(m)
		m.addSeparator()
		if have:
			st = m.addMenu("&Settings")
			for name, _ in have:
				st.addAction(name + "…", lambda n=name: self.indicatorinputs(n))
		m.addAction("&Import Indicators…", self.importindicators)
		own = [name for name, _ in have if indicators.imported(name)]
		if own:
			rm = m.addMenu("&Remove")
			for name in own:
				rm.addAction(name, lambda n=name: self.removeindicator(n))
		m.addAction("Indicator Fol&ders…", lambda: indicators.foldersdialog(self) and self.indicatorschanged())
		m.addAction("Show Indicators &Folder", lambda: (os.makedirs(indicators.DIR, exist_ok=True),
			QDesktopServices.openUrl(QUrl.fromLocalFile(indicators.DIR))))

	def indicatorinputs(self, name, accept=None):
		"""edit the inputs of indicator name, as TradingView does"""
		g = self.datageom if self.datamode else None
		with busy():
			specs, title = indicators.inputsof(name, self.data, self.getlow, g, self.datashowntf if g else 15)
		if not specs and g is None:
			QMessageBox.information(self, "Indicator Settings", "Show a day or week of the data first.")
			return
		# the chart follows the inputs while they are edited
		if indicators.inputsdialog(self, name, specs, title, accept, preview=self.indicatorschanged, tf=self.charttf()):
			self.indicatorschanged()

	def setsessions(self, on):
		"""draw the session rectangles on the data charts or not, in every window"""
		M.settings().setValue("datasessions", bool(on))
		dataview.SHOWSESSIONS = bool(on)
		for w in QApplication.topLevelWidgets():
			if isinstance(w, M.MainWindow):
				w.sessionsact.setChecked(bool(on))
				if w.datamode and w.datakey is not None:
					w.showdata(w.datakey, force=True)

	def filtered(self):
		"""the data the search leaves in the list: (day numbers of its days,
		day numbers of the Mondays of its weeks), or None without a search"""
		m = self.datapanel.match if self.data is not None else None
		if m is None:
			return None
		days = {self.data.dayn(d) for d in self.data.days() if m("d", d)}
		weeks = {self.data.dayn(w) for w in self.data.weeks() if m("w", w)}
		return days, weeks

	def strategytester(self):
		"""the window to run Pine strategies on the data"""
		if self.data is None or not len(self.data):
			QMessageBox.information(self, "Strategy Tester", "There is no data: File ▸ Import Data…")
			return
		import backtest
		w = getattr(self, "testerwin", None)
		if w is not None and isValid(w) and w.data is self.data:
			w.fill()
			w.show()
			w.raise_()
			return
		self.testerwin = backtest.TesterWindow(self)
		self.testerwin.show()

	def queries(self):
		"""the window to ask the data with queries"""
		if self.data is None or not len(self.data):
			QMessageBox.information(self, "Queries", "There is no data: File ▸ Import Data…")
			return
		import querywin
		w = getattr(self, "querywin", None)
		if w is None or not isValid(w) or w.dir != self.journal.dir:
			w = self.querywin = querywin.QueryWindow(self)
		w.show()
		w.raise_()
		return w

	def runquery(self, text, tf):
		"""the Queries window, running query text in tf (a bookmark's)"""
		w = self.queries()
		if w is None:
			return False
		w.ask(text, tf)
		return True

	def swingtimes(self):
		"""the window of the times swings and retracements started"""
		if self.data is None or not len(self.data):
			QMessageBox.information(self, "Swing Times", "There is no data: File ▸ Import Data…")
			return
		import patterns
		w = getattr(self, "swingwin", None)
		if w is not None and isValid(w) and w.data is self.data:
			w.compute()
			w.show()
			w.raise_()
			return
		with busy():
			self.swingwin = patterns.PatternsWindow(self.data, self)
		self.swingwin.show()

	def setprofilelines(self, on):
		"""draw the profile lines on the data charts or not, in every window"""
		M.settings().setValue("dataprofile", bool(on))
		dataview.SHOWPROFILE = bool(on)
		for w in QApplication.topLevelWidgets():
			if isinstance(w, M.MainWindow):
				w.profileact.setChecked(bool(on))
				if w.datamode and w.datakey is not None:
					w.showdata(w.datakey, force=True)

	def profileshown(self):
		"""whether the data chart draws its profile: with the drawings, when Profile Lines is on"""
		return dataview.SHOWPROFILE and not self.view.hidden

	def windowind(self):
		"""the indicators on in this window, of those there are; those that
		appear (imported, or in a folder added) are on as they are by default"""
		have = {n for n, _ in indicators.scripts()}
		known = getattr(self, "indknown", None)
		if known is not None:
			new = [n for n in indicators.enabled() if n in have and n not in known and n not in self.indon]
			self.indon += new
		self.indknown = have
		return [n for n in self.indon if n in have]

	def charttf(self):
		"""the time frame of the chart shown (minutes), or the one picked"""
		return getattr(self, "datashowntf", None) or self.datatf

	def indfor(self, tf=None):
		"""the indicators on for the charts of tf (that of the chart shown
		by default): its own set (see indicators.hasown), else this window's"""
		tf = self.charttf() if tf is None else tf
		if indicators.hasown(tf):
			return indicators.tfenabled(tf)
		return self.windowind()

	def setindicator(self, name, on):
		"""turn indicator name on or off for the charts of this time frame,
		when it has a set of its own, else in this window (and so for the
		windows opened next); the indicators are shown again if hidden"""
		tf = self.charttf()
		if indicators.hasown(tf):
			names = [n for n in indicators.tfenabled(tf) if n != name] + ([name] if on else [])
			indicators.settfenabled(tf, names)
		else:
			self.indon = [n for n in self.indon if n != name] + ([name] if on else [])
			indicators.setenabled(self.indon)
		self.indicatorsshown()

	def indicatorsshown(self):
		"""the indicators on changed: shown (again, if hidden)"""
		if not self.isindshown():
			self.setindshown(True)
		elif self.datamode and self.datakey is not None:
			self.showdata(self.datakey, force=True)

	def isindshown(self):
		return not (self.host or self).indhidden

	def shownind(self, tf=None):
		"""the indicators drawn in this window on the charts of tf: those on
		(see indfor), none while they are all hidden (Show Indicators off)
		in it and its multi-TF panes"""
		return self.indfor(tf) if self.isindshown() else []

	def addsetactions(self, m):
		"""to menu m, the actions on the sets of the time frames: this
		one's own (Use for m15), borrowed (Copy from), or for all"""
		tf = self.charttf()
		name = m15.tfname(tf)
		if indicators.hasown(tf):
			m.addAction(f"{name} Uses the Common Set", lambda tf=tf: self.ownset(tf, False))
		else:
			a = m.addAction(f"Use for {name}", lambda tf=tf: self.ownset(tf, True))
			a.setToolTip(f"What is on and its inputs, as on this chart, for the {name} charts only")
		others = [t for t in indicators.ownsets() if t != tf]
		if others:
			cp = m.addMenu("Copy from")
			for t in others:
				cp.addAction(m15.tfname(t), lambda t=t, tf=tf: self.copyset(t, tf))
		m.addAction("Use for All Time Frames", lambda tf=tf: self.allsets(tf))

	def currentset(self, tf):
		"""(names on, {name: inputs}) of the charts of tf as this window shows them"""
		if indicators.hasown(tf):
			return indicators.setof(tf)
		return self.windowind(), {n: indicators.inputs(n) for n, _ in indicators.scripts()}

	def dragindicators(self):
		"""drag the indicators of the chart shown, with their inputs, to
		another chart or window (the key in its title, see takeindicators)"""
		md = QMimeData()
		md.setData(INDMIME, indicators.settext(*self.currentset(self.charttf())).encode())
		d = QDrag(self.view)
		d.setMimeData(md)
		d.setPixmap(glyph("ind", self.palette().color(QPalette.ColorRole.ButtonText)).pixmap(32, 32))
		d.exec(Qt.DropAction.CopyAction)

	def takesindicators(self, md):
		"""whether mime data md is indicators dragged here: a data chart
		shown takes them"""
		return md.hasFormat(INDMIME) and self.datamode and self.datakey is not None

	def takeindicators(self, raw):
		"""the indicators dragged here (see dragindicators), raw the bytes
		of their INDMIME, shown on this chart with their inputs (see useset)"""
		try:
			names, values = indicators.parseset(raw.decode("utf-8", "replace"))
		except ValueError as x:
			self.statusBar().showMessage(f"Indicators dropped: can't read them: {x}", 5000)
			return
		self.useset(names, values)

	def useset(self, names, values):
		"""names on with inputs values on this chart: as the common set of
		this window when those are the common inputs and its time frame has
		no set of its own, else as the set of its time frame"""
		have = [n for n, _ in indicators.scripts()]
		names = [n for n in names if n in have]
		tf = self.charttf()
		common = all(values.get(n, {}) == indicators.inputs(n) for n in have)
		if common and not indicators.hasown(tf):
			self.indon = names
			indicators.setenabled(names)
		else:
			indicators.assign(tf, names, {n: values.get(n, {}) for n in have})
		if not self.isindshown():
			self.setindshown(True)
		self.indicatorschanged()
		shown = ", ".join(names) if names else "none"
		self.statusBar().showMessage(f"Indicators on the {m15.tfname(tf)} charts: {shown}", 5000)

	# ---- sets of indicators saved under a name (indicators.saveset, named.py) ----
	def indsetname(self):
		"""the name of the set saved that the chart shows, "" if none"""
		have = [n for n, _ in indicators.scripts()]
		names, values = self.currentset(self.charttf())
		now = (set(names), {n: values.get(n, {}) for n in have})
		for name in indicators.savedsets():
			try:
				on, vs = indicators.loadset(name)
			except ValueError:
				continue
			if (set(on) & set(have), {n: vs.get(n, {}) for n in have}) == now:
				return name
		return ""

	def indsetchanged(self):
		"""the set last picked or saved in this window (self.indsetlast),
		when the chart no longer shows it as saved (an indicator turned on
		or off, or a setting changed since), else None"""
		last = getattr(self, "indsetlast", None)
		if last is None or last not in indicators.savedsets() or self.indsetname() == last:
			return None
		return last

	def addnamedsets(self, m):
		"""to menu m, the Named Sets submenu: those saved, to pick one, rename
		or delete it, and Save As… for the one the chart shows; its title
		names the one last picked, with * when changed since"""
		changed = self.indsetchanged()
		sm = m.addMenu(f"Named Sets: {changed} *" if changed else "Named Sets")
		sm.setToolTip("the indicators on and their settings, saved under a name")
		sm.aboutToShow.connect(lambda: self.fillindsets(sm))

	def fillindsets(self, m):
		"""the menu of the named sets (see named.fillmenu), with Save for the
		one last picked when it changed since"""
		cur = self.indsetname()
		changed = self.indsetchanged()
		named.fillmenu(m, indicators.savedsets(), self.useindset, self.delindset, self.saveindset, cur or changed or "",
			checked=cur, rename=self.renameindset, field=False)
		if changed:
			first = m.actions()[0] if m.actions() else None
			a = QAction(f"Save {changed}", m)
			a.setToolTip(f"{changed} as the chart shows it now: its indicators and their settings")
			a.triggered.connect(lambda: self.saveindset(changed))
			m.insertAction(first, a)
			m.insertSeparator(first)

	def useindset(self, name):
		try:
			names, values = indicators.loadset(name)
		except ValueError as x:
			QMessageBox.warning(self, "Named Sets", f"DayJournal: can't read the set of indicators {name}: {x}")
			return
		self.useset(names, values)
		self.indsetlast = name

	def saveindset(self, name):
		"""the indicators of the chart, with their inputs, saved as name"""
		names, values = self.currentset(self.charttf())
		# the other charts showing it as saved show it as saved now; those changed since keep their changes
		others = [w for w in self.indsetusers(name) if w is not self and w.indsetchanged() is None]
		try:
			name = self.indsetlast = indicators.saveset(name, names, values)
		except (OSError, ValueError) as x:
			QMessageBox.warning(self, "Named Sets", f"DayJournal: can't save the set of indicators {name}: {x}")
			return
		for w in others:
			w.useset(names, values)

	def indsetusers(self, name):
		"""the windows and multi-TF panes whose set last picked or saved is name"""
		out = []
		for w in QApplication.topLevelWidgets():
			if isinstance(w, M.MainWindow) and isValid(w):
				out += [x for x in [w] + list(w.panes.values()) if getattr(x, "indsetlast", None) == name]
		return out

	def delindset(self, name):
		try:
			named.remove(indicators.setsdir(), name)
		except OSError as x:
			QMessageBox.warning(self, "Named Sets", f"DayJournal: can't delete the set of indicators {name}: {x}")

	def renameindset(self, name):
		"""ask for another name for set name"""
		new, ok = QInputDialog.getText(self, "Named Sets", f"New name for {name}:", text=name)
		new = new.strip()
		if not ok or not new or new == name:
			return
		try:
			new = named.rename(indicators.setsdir(), name, new)
		except (OSError, ValueError) as x:
			QMessageBox.warning(self, "Named Sets", f"DayJournal: can't rename the set of indicators {name}: {x}")
			return
		if getattr(self, "indsetlast", None) == name:
			self.indsetlast = new

	def indkeypopup(self, at):
		"""the menu of the indicators of this chart at global point at (the
		key in its title)"""
		m = getattr(self, "indkeymenu", None)
		if m is None:
			m = self.indkeymenu = M.IndMenu(self, self)
		m.popup(at)

	def ownset(self, tf, on):
		"""tf gets a set of its own, as its charts show now, or uses the common one again"""
		if on:
			indicators.assign(tf, *self.currentset(tf))
		else:
			indicators.drop(tf)
		self.indicatorschanged()

	def copyset(self, src, tf):
		"""the set of time frame src becomes tf's own"""
		indicators.assign(tf, *indicators.setof(src))
		self.indicatorschanged()

	def allsets(self, tf):
		"""the set of the charts of tf becomes the common one, and no time frame keeps its own"""
		names, values = self.currentset(tf)
		indicators.assign(None, names, values)
		self.indon = list(names)
		self.indicatorschanged()

	def setindshown(self, on):
		"""show or hide all the indicators of this window and of the panes
		of its multi-TF view, keeping which ones are on"""
		w = self.host or self
		if w.indhidden == (not on):
			return
		w.indhidden = not on
		for x in [w] + list(w.panes.values()) + w.insetwins():
			if x.datamode and x.datakey is not None:
				x.showdata(x.datakey, force=True)
		menufill.changed()

	def indicatorschanged(self):
		"""draw the data charts again with the indicators on now (and their
		inputs), in every window and in the panes of their multi-TF views"""
		self.redrawall()
		menufill.changed()

	def clearindcache(self):
		"""DayJournal ▸ Clear Indicator Cache: the runs kept forgotten, made again"""
		indicators.reload(getattr(self.data, "dir", None))
		self.indicatorschanged()
		self.statusBar().showMessage("Indicator cache cleared: they are run again", 5000)

	def reloadindicators(self):
		"""run the indicators again, read from their files (edited since)"""
		indicators.reload(getattr(self.data, "dir", None))
		self.indicatorschanged()
		self.statusBar().showMessage("Indicators read again from their files", 5000)

	def importindicators(self):
		paths, _ = QFileDialog.getOpenFileNames(self, "Import Indicators", os.path.expanduser("~"),
			"Pine scripts (*.txt *.pine);;All files (*)")
		if not paths:
			return
		try:
			names = indicators.importfiles(paths)
		except OSError as x:
			QMessageBox.warning(self, "Import Indicators", f"Can't import them: {x}")
			return
		self.statusBar().showMessage(f"Imported {', '.join(names)}", 5000)
		self.indon = list(dict.fromkeys(self.indon + names))	# on here
		self.indicatorschanged()

	def removeindicator(self, name):
		if QMessageBox.question(self, "Remove Indicator", f"Remove {name} from the indicators?") != QMessageBox.StandardButton.Yes:
			return
		try:
			indicators.remove(name)
		except OSError as x:
			QMessageBox.warning(self, "Remove Indicator", f"Can't remove it: {x}")
			return
		self.indicatorschanged()

	def datahidden(self, hidden):
		"""the drawings were hidden or shown: the profile of the chart too"""
		if not self.datamode or self.datakey is None or self.datageom is None or self.datapath is None:
			return
		self.redrawdata()

	def redrawdata(self, wait=False):
		"""draw the data chart shown again, where it is (the drawings stay)"""
		if not self.datamode or self.datakey is None or self.datageom is None or self.datapath is None:
			return
		kind, d = self.datakey
		tf = self.datashowntf
		was = self.datageom.margin
		if self.renderdata(kind, d, self.datapath, tf, self.getlow() if m15.needslow(tf) else None, wait) is not None and self.view.pixitem is not None:
			pix = QPixmap.fromImage(self.dataimage)
			if self.datageom.margin != was or pix.size() != self.view.pixitem.pixmap().size():
				self.showdata(self.datakey, force=True)	# the drawings are put where they go now, the view fits it
				return
			self.view.pixitem.setPixmap(pix)
			self.putchartitem()

	def indicatorsdone(self):
		"""runs of the indicators were made: the chart drawn again if it
		waited for them, and when it has them all, those of the days next
		to it run"""
		if getattr(self, "datapending", False) and isValid(self):
			self.redrawdata()
			if not self.datapending:
				self.prefetchnear()

	def prefetchnear(self):
		"""the indicators of the days before and after the one shown run
		in the background, for when they are shown (see indicators.prefetch)"""
		key, tf = self.datakey, getattr(self, "datashowntf", None)
		if not self.datamode or key is None or key[0] != "d" or tf is None or not self.shownind(tf):
			return
		days = self.data.days()
		k = bisect.bisect_left(days, key[1])
		low = self.getlow() if m15.needslow(tf) else None
		for n in (k - 1, k + 1):
			if 0 <= n < len(days) and days[n] != key[1]:
				g = self.chartgeom("d", days[n], tf, low)[0]
				if g.ok:
					indicators.prefetch(self.data, low, g, tf, self.shownind(tf))

	def putchartitem(self):
		"""the image of the data chart shown as a ChartItem (see it), with
		the pixels of the screen, so the view shows it as it is"""
		old, g = self.view.pixitem, self.datageom
		if old is None or g is None or self.datakey is None:
			return
		pix = old.pixmap()	# read from its file: one pixel of the screen each
		pix.setDevicePixelRatio(self.view.devicePixelRatioF())
		args = (g, self.data, *self.datakey, self.datashowntf,
			self.profileshown(), self.journal.news if self.journal else None)
		it = old if isinstance(old, ChartItem) else ChartItem(pix, args)
		it.setPixmap(pix)
		it.args = args
		it.overlay = self.dataoverlay
		it.cuts = self.chartcuts()
		if it is not old:
			it.setZValue(old.zValue())
			sc = self.view.scene()
			sc.removeItem(old)
			sc.addItem(it)
			self.view.pixitem = it
		self.view.scene().setSceneRect(it.boundingRect())
		if self.view.mode == "fit":
			self.view.fit(keep=True)
		it.update()

	def wheelzone(self, g, q):
		"""what a scroll at scene point q of the chart of g does: "p" scale
		the prices (on the price axis, or by the left or right edge), "t"
		the times (on the time axis, or by the top or bottom edge), "s"
		scroll (elsewhere), None off the chart; shift makes it zoom, "z"
		(see datawheel)"""
		where = g.inplot(q.x(), q.y())
		if where != "c":
			return where
		bx, by = dataview.edgebands(g, self.view.transform().m11() or 1)
		dl, dr = q.x() - g.L, g.L + g.pw - q.x()
		dt, db = q.y() - g.T, g.T + g.ph - q.y()
		side, edge = min(dl, dr) / bx, min(dt, db) / by
		if min(side, edge) < 1:
			return "p" if side <= edge else "t"
		return "s"

	def datazoom(self, factor, at=None):
		"""zoom the data chart by factor on both axes around viewport point
		at (the center without it), keeping its axes in the window; factor
		None shows all of it again. True when taken"""
		g = self.datageom
		if not self.datamode or g is None or self.datakey is None or self.adjuster is not None or not self.view.hasimage():
			return False
		if self.view.mode != "fit":
			self.view.fit()
		if at is None:
			q = QPointF(g.L + g.pw / 2, g.T + g.ph / 2)
		else:
			q = self.view.mapToScene(at)
			q = QPointF(min(max(q.x(), g.L), g.L + g.pw), min(max(q.y(), g.T), g.T + g.ph))
		cur = self.pendinggeom(g)	# where it is in the view being made (see dataaxis)
		v = None if factor is None else cur.zoomedat(cur.t(q.x()), cur.price(q.y()), 1 / factor)
		self.setdataview(v)
		return True

	def continuous(self):
		"""whether the data charts are continuous (see contact) instead of pages"""
		if self.host is not None or self.multion():	# the panes of the multi-TF view always are
			return True
		return M.settings().value("datacontinuous", False) in (True, "true", "1")

	def setconticon(self):
		on = self.contact.isChecked()
		self.contact.setIcon(glyph("strip" if on else "page", self.palette().color(QPalette.ColorRole.ButtonText)))
		self.contact.setIconText("Continuous" if on else "Page")

	def togglecont(self):
		"""switch the data charts between pages and continuous, in every window"""
		on = self.contact.isChecked()
		M.settings().setValue("datacontinuous", on)
		for w in QApplication.topLevelWidgets():
			if isinstance(w, M.MainWindow):
				w.contact.setChecked(on)
				w.setconticon()
		self.redrawall()
