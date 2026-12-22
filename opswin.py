#
# File ▸ Import Operations…: the trades of a CSV of TradingView (tvops.py:
# a list of trades, or a history of orders, which has their stops and
# targets too) or Tradovate's Performance.csv, to step through here and send to RoadBook one by one. The
# one selected is shown in the multi-TF view, up to its exit: its position
# in the lowest time frame, where its stop and target can be moved, and
# lines at its entry and exit in the others; you can draw there too. Send
# to RoadBook makes a capture of that view as it is then and sends it to
# RoadBook (link.torb) with the trade, its setup and notes, written here
# as in RoadBook's trade form. What is drawn for a trade, its position
# too, is its study, trade<its number> (studies.py), kept when going to
# another one. The window stays above DayJournal's.
#
import csv
import dataclasses
import json
import os
import tempfile

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
	QAbstractItemView, QComboBox, QDialog, QFileDialog, QGridLayout, QGroupBox, QHBoxLayout,
	QHeaderView, QLabel, QMessageBox, QPlainTextEdit, QPushButton, QSplitter, QTableWidget, QTableWidgetItem,
	QVBoxLayout
)

import link
import studies
from util import tvops
from util.busy import busy

HEADERS = ["#", "Date", "Dir", "In", "Out", "Entry", "Exit", "Stop", "Target", "Points", "Result", "RoadBook"]
STOPCOL, TARGETCOL, PTSCOL, RESCOL = 7, 8, 9, 10
RBCOL = len(HEADERS) - 1
GREEN, RED = QColor("#089981"), QColor("#f23645")
RBKEY = "roadbook"	# the setting: the roadbook the trades go to

def settings():
	from mainwin import settings
	return settings()

def roadbook():
	"""the roadbook the trades go to: the one set here, else RoadBook's last
	one, else ~/u/trade/rb (RoadBook's own default) when it is there"""
	p = str(settings().value(RBKEY, "") or "")
	if p and os.path.isdir(p):
		return p
	p = link.rbdefault()
	if p:
		return p
	for d in ("/u/trade/rb", "~/u/trade/rb"):
		d = os.path.expanduser(d)
		if os.path.isdir(d):
			return d
	return None

def setups(rb):
	"""the names of the setups of roadbook rb (its setups.csv), as RoadBook lists them"""
	try:
		with open(os.path.join(rb, "setups.csv"), encoding="utf-8", newline="") as f:
			names = [(r.get("SETUP") or r.get("setup") or "").strip() for r in csv.DictReader(f, delimiter=";")]
	except (OSError, TypeError, UnicodeDecodeError, csv.Error):
		return []
	return sorted({n for n in names if n}, key=str.lower)

class OpsWindow(QDialog):
	def __init__(self, win, path, ops, bad=None):
		super().__init__(win)
		paths = path if isinstance(path, list) else [path]	# the list of trades, and those adding to it
		path = paths[0]
		self.win, self.ops, self.path = win, ops, path
		self.known = [None] * len(ops)	# the trade of RoadBook each one is, when it has it
		self.notes = {}		# {number: (setup, notes)} written for each one
		self.shown = None	# the number of the one whose form is shown
		names = " + ".join(os.path.basename(p) for p in paths)
		self.setWindowTitle(f"Import Operations — {names}")
		self.setWindowFlag(Qt.WindowType.Tool, True)	# above DayJournal's windows, full screen too
		self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
		self.resize(1060, 640)
		top = QVBoxLayout(self)
		what = {"orders": "a list of orders", "tradovate": "Tradovate's trades"}.get(tvops.kind(path), "a list of trades")
		first = sum(o.stopfrom == "first" for o in ops)
		last = sum(o.stopfrom == "last" for o in ops)
		info = QLabel(f"{len(ops)} trades in {names}, {what}"
			+ (f" ({len(bad)} left out: {bad[0]}{'…' if len(bad) > 1 else ''})" if bad else "")
			+ (f"; {first} with the stop they were entered with" if first else "")
			+ (f"; {last} with their last stop, maybe moved" if last else "")
			+ ". The one selected is shown in the multi-TF view: move its stop and target on its position "
			"(m1) and draw what you like there, write its notes, and Send to RoadBook adds it with a capture "
			"of that view as it is then.")
		info.setWordWrap(True)
		top.addWidget(info)
		opts = QHBoxLayout()
		opts.addWidget(QLabel("Times in:"))
		self.zonebox = QComboBox()
		for z in tvops.ZONES:
			self.zonebox.addItem(z or "this computer's time zone", z)
		zone = None
		data = win.getlow() if win.data is not None else None
		if data is None:
			data = win.data
		if ops and data is not None:
			zone = tvops.guesszone(ops, data)
		if zone is not None:
			self.zonebox.setCurrentIndex(tvops.ZONES.index(zone))
		self.zonebox.setToolTip("the time zone of the account the file was exported from"
			+ ("; picked as the one where the prices are in the candles" if zone is not None else ""))
		self.zonebox.currentIndexChanged.connect(lambda _: self.refill())
		opts.addWidget(self.zonebox)
		opts.addSpacing(16)
		opts.addWidget(QLabel("Type:"))
		self.typebox = QComboBox()
		for k, name in tvops.TYPES.items():
			self.typebox.addItem(f"{k} {name}", k)
		self.typebox.setCurrentIndex(max(self.typebox.findData(ops[0].ttype() if ops else "D"), 0))
		self.typebox.setToolTip("the type of the trades sent to RoadBook: paper trading is demo, "
			"Tradovate's trades real, by default")
		opts.addWidget(self.typebox)
		opts.addSpacing(16)
		opts.addWidget(QLabel("Roadbook:"))
		self.rblabel = QLabel("")
		self.rblabel.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
		opts.addWidget(self.rblabel, 1)
		change = QPushButton("Change…")
		change.setToolTip("the roadbook the trades go to (kept for the next times)")
		change.clicked.connect(self.changeroadbook)
		opts.addWidget(change)
		top.addLayout(opts)

		split = QSplitter(Qt.Orientation.Vertical)
		self.table = QTableWidget(0, len(HEADERS))
		self.table.setHorizontalHeaderLabels(HEADERS)
		self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
		self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
		self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
		self.table.verticalHeader().setVisible(False)
		self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
		self.table.horizontalHeader().setStretchLastSection(True)
		self.table.currentCellChanged.connect(lambda row, col, prow, pcol: self.went(row) if row != prow else None)
		split.addWidget(self.table)
		# the form of the one selected, as RoadBook's trade form asks for them
		box = QGroupBox("Trade")
		form = QGridLayout(box)	# the notes take the room left, width and height (a QFormLayout keeps them small on macOS)
		self.setupbox = QComboBox()
		self.setupbox.setEditable(True)
		self.setupbox.setMinimumWidth(220)
		self.setupbox.setToolTip("its setup in RoadBook: those of the roadbook, or a new one")
		form.addWidget(QLabel("Setup"), 0, 0)
		form.addWidget(self.setupbox, 0, 1, Qt.AlignmentFlag.AlignLeft)
		self.notesbox = QPlainTextEdit()
		self.notesbox.setPlaceholderText("your notes")
		notes = QLabel("Notes")
		form.addWidget(notes, 1, 0, Qt.AlignmentFlag.AlignTop)
		form.addWidget(self.notesbox, 1, 1)
		form.setColumnStretch(1, 1)
		form.setRowStretch(1, 1)
		split.addWidget(box)
		split.setStretchFactor(0, 3)
		split.setStretchFactor(1, 2)
		top.addWidget(split, 1)

		btns = QHBoxLayout()
		prev, nxt = QPushButton("◀ Previous"), QPushButton("Next ▶")
		prev.clicked.connect(lambda: self.step(-1))
		nxt.clicked.connect(lambda: self.step(1))
		self.sendbtn = QPushButton("Send to RoadBook")
		self.sendbtn.setToolTip("add the trade selected to RoadBook, with a capture of the multi-TF view as it is now")
		self.sendbtn.clicked.connect(self.send)
		self.sendbtn.setDefault(True)
		capbtn = QPushButton("Take Capture")
		capbtn.setToolTip("add the multi-TF view as it is now to the captures of its day (as the camera of the toolbar)")
		capbtn.clicked.connect(self.takecapture)
		close = QPushButton("Close")
		close.clicked.connect(self.close)
		for b in (prev, nxt):
			btns.addWidget(b)
		btns.addStretch(1)
		self.status = QLabel("")
		btns.addWidget(self.status)
		btns.addWidget(capbtn)
		btns.addWidget(self.sendbtn)
		btns.addWidget(close)
		top.addLayout(btns)
		self.setroadbook(roadbook())
		self.refill()

	def zone(self):
		return self.zonebox.currentData() or ""

	def local(self, o):
		"""operation o with its times local ones (this computer's)"""
		z = self.zone()
		return dataclasses.replace(o, at=tvops.tolocal(o.at, z), exitat=tvops.tolocal(o.exitat, z) if o.exitat else None)

	def setroadbook(self, rb, isopen=False):
		"""the trades go to roadbook rb (a folder, or None): its setups
		offered; isopen when it is the one RoadBook has open"""
		self.rb = rb
		self.rblabel.setText((rb or "RoadBook's own") + (" (open in RoadBook)" if isopen else ""))
		self.rblabel.setToolTip(rb or "the one RoadBook opens")
		text = self.setupbox.currentText()
		self.setupbox.blockSignals(True)
		self.setupbox.clear()
		self.setupbox.addItems([""] + (setups(rb) if rb else []))
		self.setupbox.setCurrentText(text)
		self.setupbox.blockSignals(False)

	def changeroadbook(self):
		d = QFileDialog.getExistingDirectory(self, "Roadbook to add the trades to",
			self.rb or os.path.expanduser("~"))
		if d:
			settings().setValue(RBKEY, d)
			self.setroadbook(d)

	def refill(self):
		"""the table again, asking RoadBook which ones it has (when it is running)"""
		opened = []
		got = link.rbknown([tvops.todict(self.local(o)) for o in self.ops], opened)
		if opened and opened[0] != self.rb:	# RoadBook running: the trades go to the roadbook it has open
			self.setroadbook(opened[0], True)
		self.known = got if isinstance(got, list) and len(got) == len(self.ops) else [None] * len(self.ops)
		self.rbrunning = got is not None
		self.fill()

	def fill(self):
		row = max(self.table.currentRow(), 0)
		self.table.blockSignals(True)
		self.table.setRowCount(len(self.ops))
		for i, o in enumerate(self.ops):
			lo = self.local(o)
			have = self.known[i]
			pts = o.points()
			cells = [str(o.number), f"{lo.at:%a %d %b %Y}", "Long" if o.dir > 0 else "Short",
				f"{lo.at:%H:%M}", f"{lo.exitat:%H:%M}" if lo.exitat else "", f"{o.price:g}",
				f"{o.exitprice:g}" if o.exitprice is not None else "",
				f"{o.stop:g}" if o.stop is not None else "", f"{o.target:g}" if o.target is not None else "",
				f"{pts:+g}" if pts is not None else "", f"{o.pnl:+.2f}" if o.pnl is not None else "",
				f"trade {have}" if have else ("" if self.rbrunning else "?")]
			for k, text in enumerate(cells):
				it = QTableWidgetItem(text)
				if k == RBCOL:
					it.setToolTip("RoadBook has it already" if have else
						"" if self.rbrunning else "RoadBook is not running: it is told which ones it has when it is")
				if k <= RESCOL and k not in (1, 2):
					it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
				if k in (PTSCOL, RESCOL) and pts:
					it.setForeground(GREEN if (o.pnl if o.pnl is not None else pts) > 0 else RED)
				self.table.setItem(i, k, it)
		self.table.blockSignals(False)
		if self.ops:
			self.table.setCurrentCell(min(row, len(self.ops) - 1), max(self.table.currentColumn(), 0))
			if self.shown is None:
				self.went(self.table.currentRow())
		self.counts()

	def counts(self):
		row = self.table.currentRow()
		have = self.known[row] if 0 <= row < len(self.known) else None
		self.sendbtn.setEnabled(0 <= row < len(self.ops) and not have)
		self.sendbtn.setToolTip(f"RoadBook has it already, as trade {have}" if have else
			"add the trade selected to RoadBook, with a capture of the multi-TF view as it is now")

	def step(self, n):
		row = self.table.currentRow() + n
		if 0 <= row < self.table.rowCount():
			self.table.setCurrentCell(row, max(self.table.currentColumn(), 0))
		self.table.setFocus()

	def request(self, o, **more):
		"""the request (as link.parse makes them) that shows operation o"""
		lo = self.local(o)
		at = int(lo.at.timestamp())
		ex = int(lo.exitat.timestamp()) if lo.exitat else None
		name = tvops.root(o.symbol)
		r = {"instrument": name, "names": [o.symbol.split(":")[-1]], "at": at, "exitat": ex, "dir": o.dir,
			"trade": o.number, "out": o.points(), "price": o.price, "exitprice": o.exitprice,
			"sl": o.stop, "tpprice": o.target, "multitf": True, "position": True,
			"study": studies.tradestudy(o.number), **more}
		return link.parse(json.dumps(r))

	def keepform(self):
		"""keep the setup and notes written for the one shown"""
		if self.shown is not None:
			self.notes[self.shown] = (self.setupbox.currentText().strip(), self.notesbox.toPlainText().strip())

	def showform(self, o):
		self.keepform()
		self.shown = o.number
		setup, notes = self.notes.get(o.number, (self.lastsetup(), ""))
		self.setupbox.setCurrentText(setup)
		self.notesbox.setPlainText(notes)

	def lastsetup(self):
		"""the setup of the one sent last, for the next ones"""
		return str(settings().value("opssetup", "") or "")

	def adjusted(self, stop, target):
		"""the stop and target of the trade shown were set (or moved on its
		position, in the multi-TF view): those of the operation selected"""
		row = self.table.currentRow()
		if not 0 <= row < len(self.ops):
			return
		o = self.ops[row]
		o.stop, o.target = stop, target
		for k, v in ((STOPCOL, o.stop), (TARGETCOL, o.target)):
			it = self.table.item(row, k)
			if it is not None:
				it.setText(f"{v:g}")

	def show1(self, o, **more):
		"""show operation o in the multi-TF view (more as for request): whether it was"""
		from mainwin import gotorequest
		ok = gotorequest(self.request(o, **more), self.win)
		self.raise_()	# above the window that showed it
		return ok

	def went(self, row):
		"""operation row was gone to: shown in the multi-TF view, with its form"""
		self.counts()
		if 0 <= row < len(self.ops):
			self.showform(self.ops[row])
			if not self.show1(self.ops[row]):
				self.status.setText(f"No journal with data of {tvops.root(self.ops[row].symbol)}")

	def takecapture(self):
		"""the multi-TF view as it is, added to the captures (mainwin.takecapture)"""
		name = self.win.takecapture()
		self.raise_()
		if name:
			self.status.setText(f"Added {name} to the captures")
		return name

	def startroadbook(self):
		"""RoadBook isn't running: the roadbook to start it with ("" for its
		own), after asking; None to cancel"""
		if link.rbcommand() is None:
			QMessageBox.warning(self, "Import Operations", "RoadBook is not running, and it is not installed where it can be started from here.")
			return None
		mb = QMessageBox(self)
		mb.setWindowTitle("Import Operations")
		mb.setIcon(QMessageBox.Icon.Question)
		mb.setText("RoadBook is not running. Start it to add the trade " +
			(f"to {os.path.basename(self.rb)}?" if self.rb else "to its roadbook?"))
		if self.rb:
			mb.setInformativeText(self.rb)
		start = mb.addButton("Start RoadBook", QMessageBox.ButtonRole.AcceptRole)
		other = mb.addButton("Other Roadbook…", QMessageBox.ButtonRole.ActionRole)
		mb.addButton(QMessageBox.StandardButton.Cancel)
		mb.setDefaultButton(start)
		mb.exec()
		if mb.clickedButton() is other:
			self.changeroadbook()
			return self.rb or None
		return (self.rb or "") if mb.clickedButton() is start else None

	def send(self):
		"""make the capture of the one selected, as the multi-TF view is now,
		and send it to RoadBook with its setup and notes"""
		row = self.table.currentRow()
		if not 0 <= row < len(self.ops) or self.known[row]:
			return
		o = self.ops[row]
		self.keepform()
		setup, notes = self.notes.get(o.number, ("", ""))
		start = None
		opened = []
		if link.rbknown([], opened) is not None:	# running: to the roadbook it has open now
			if opened and opened[0] != self.rb:
				self.setroadbook(opened[0], True)
		else:
			start = self.startroadbook()
			if start is None:
				return
		path = os.path.join(tempfile.mkdtemp(prefix="dj-ops-"), f"op{o.number}.png")
		with busy():
			if self.shown == o.number and self.win.multion() and self.win.multiend:	# shown: the view as it is now
				ok = self.win.savemulti(path) and os.path.exists(path)
				self.raise_()
			else:
				ok = self.show1(o, capture=path) and os.path.exists(path)
		if not ok:
			QMessageBox.warning(self, "Import Operations", f"No capture of trade {o.number}: is there a journal with data of "
				f"{tvops.root(o.symbol)} that day?\n\nNothing was sent.")
			return
		if setup:
			settings().setValue("opssetup", setup)
		item = dict(tvops.todict(self.local(o)), type=self.typebox.currentData(), graph=path, setup=setup or None, notes=notes or None,
			texts=self.win.drawntexts() or None)	# for RoadBook's AutoFeatures, with the notes
		with busy():
			res = link.torb([item], setup or None, self.rb)
		if res.get("error"):
			QMessageBox.warning(self, "Import Operations", res["error"])
			return
		added, known = res.get("added") or [], res.get("known") or []
		num = {n: k for n, k in added + known}
		if o.number in num:
			self.known[row] = num[o.number]
		self.rbrunning = True
		self.fill()
		self.status.setText((f"Trade {o.number} added to RoadBook as trade {self.known[row]}" if added else
			f"RoadBook had trade {o.number} already") + (", and saved" if res.get("saved") else (": save it there" if added else "")))

	def hideEvent(self, e):
		"""closed: the position of the trade shown leaves the chart's drawing
		(it was only there to set its stop and target), unless it is in
		the trade's study"""
		w = self.win
		if getattr(w, "tradeedit", None):
			w.dropposition()
			w.tradeshown = None
			for _, x in (w.multiwins() if w.multion() else []):
				x.tradeshown = None
				if x.datakey is not None:
					x.showdata(x.datakey, force=True)
		super().hideEvent(e)


def importoperations(win, path=None):
	"""File ▸ Import Operations… (path, a CSV dropped, a list of them that
	go together, see tvops.groups, or those asked for): the window to pick
	its trades; None when there are none"""
	from PySide6.QtWidgets import QFileDialog
	if path is None:
		got, _ = QFileDialog.getOpenFileNames(win, "Import Operations", os.path.expanduser("~/Downloads"),
			"TradingView list of trades or orders and activity log, Tradovate trades and orders (*.csv);;All files (*)")
		gs = tvops.groups(got)
		if got and not gs:
			QMessageBox.information(win, "Import Operations", "No list of trades in "
				+ ", ".join(os.path.basename(p) for p in got)
				+ ". An activity log or an Orders.csv only adds the stops of the trades of one: pick them together.")
		w = None
		for g in gs:
			w = importoperations(win, g)
		return w
	paths = path if isinstance(path, list) else [path]
	try:
		ops, bad, _ = tvops.readall(paths)
	except (OSError, ValueError, UnicodeDecodeError) as e:
		QMessageBox.warning(win, "Import Operations", f"Can't read {os.path.basename(paths[0])}: {e}")
		return None
	if not ops:
		QMessageBox.information(win, "Import Operations", f"No trades in {os.path.basename(paths[0])}.")
		return None
	w = OpsWindow(win, paths, ops, bad)
	w.show()
	w.raise_()
	win.opswin = w
	return w
