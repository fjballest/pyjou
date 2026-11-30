#
# File ▸ Import Operations…: the trades of a CSV of TradingView (tvops.py:
# a list of trades, or a history of orders, which has their stops and
# targets too), to step through here and pick those for RoadBook. Each one
# gone to is shown in the multi-TF view, up to its exit, drawn as its
# position; Send Checked to RoadBook makes a capture of that view of each
# one checked and sends them to RoadBook (link.torb), which adds them with
# their captures as their graphs. The window stays above DayJournal's.
#
import dataclasses
import json
import os
import tempfile

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (
	QAbstractItemView, QApplication, QComboBox, QDialog, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox,
	QProgressDialog, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout
)

import link
import tvops

HEADERS = ["", "#", "Date", "Dir", "In", "Out", "Entry", "Exit", "Stop", "Target", "Points", "Result", "RoadBook"]
RBCOL = len(HEADERS) - 1
GREEN, RED = QColor("#089981"), QColor("#f23645")

def settings():
	from mainwin import settings
	return settings()

class OpsWindow(QDialog):
	def __init__(self, win, path, ops, bad=None):
		super().__init__(win)
		self.win, self.ops, self.path = win, ops, path
		self.known = [None] * len(ops)	# the trade of RoadBook each one is, when it has it
		self.setWindowTitle(f"Import Operations — {os.path.basename(path)}")
		self.setWindowFlag(Qt.WindowType.Tool, True)	# above DayJournal's windows, full screen too
		self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
		self.resize(1060, 560)
		top = QVBoxLayout(self)
		what = "orders" if tvops.kind(path) == "orders" else "trades"
		info = QLabel(f"{len(ops)} trades in {os.path.basename(path)}, a list of {what}"
			+ (f" ({len(bad)} left out: {bad[0]}{'…' if len(bad) > 1 else ''})" if bad else "")
			+ ". Going to one shows it in the multi-TF view; check those you want (Space), and Send Checked "
			"to RoadBook adds them there, each with a capture of that view as it is then.")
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
		self.zonebox.setToolTip("the time zone of the TradingView account the file was exported from"
			+ ("; picked as the one where the prices are in the candles" if zone is not None else ""))
		self.zonebox.currentIndexChanged.connect(lambda _: self.refill())
		opts.addWidget(self.zonebox)
		opts.addSpacing(16)
		opts.addWidget(QLabel("Setup:"))
		self.setupbox = QComboBox()
		self.setupbox.setEditable(True)
		last = settings().value("opssetups", []) or []
		self.setupbox.addItems([""] + ([last] if isinstance(last, str) else list(last)))
		self.setupbox.setMinimumWidth(160)
		self.setupbox.setToolTip("the setup in RoadBook of the trades sent (it can be changed there later)")
		opts.addWidget(self.setupbox)
		opts.addStretch(1)
		top.addLayout(opts)

		self.table = QTableWidget(0, len(HEADERS))
		self.table.setHorizontalHeaderLabels(HEADERS)
		self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
		self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
		self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
		self.table.verticalHeader().setVisible(False)
		self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
		self.table.horizontalHeader().setStretchLastSection(True)
		self.table.currentCellChanged.connect(lambda row, col, prow, pcol: self.went(row) if row != prow else None)
		self.table.itemChanged.connect(lambda _: self.counts())
		top.addWidget(self.table, 1)
		QShortcut(QKeySequence(Qt.Key.Key_Space), self.table, self.togglecurrent)

		btns = QHBoxLayout()
		prev, nxt = QPushButton("◀ Previous"), QPushButton("Next ▶")
		prev.clicked.connect(lambda: self.step(-1))
		nxt.clicked.connect(lambda: self.step(1))
		allbtn, nonebtn = QPushButton("Check All"), QPushButton("Check None")
		allbtn.clicked.connect(lambda: self.checkall(True))
		nonebtn.clicked.connect(lambda: self.checkall(False))
		self.sendbtn = QPushButton("Send Checked to RoadBook")
		self.sendbtn.clicked.connect(self.send)
		self.sendbtn.setDefault(True)
		close = QPushButton("Close")
		close.clicked.connect(self.close)
		for b in (prev, nxt, allbtn, nonebtn):
			btns.addWidget(b)
		btns.addStretch(1)
		self.status = QLabel("")
		btns.addWidget(self.status)
		btns.addWidget(self.sendbtn)
		btns.addWidget(close)
		top.addLayout(btns)
		self.refill()

	def zone(self):
		return self.zonebox.currentData() or ""

	def local(self, o):
		"""operation o with its times local ones (this computer's)"""
		z = self.zone()
		return dataclasses.replace(o, at=tvops.tolocal(o.at, z), exitat=tvops.tolocal(o.exitat, z) if o.exitat else None)

	def refill(self):
		"""the table again, asking RoadBook which ones it has (when it is running)"""
		got = link.rbknown([tvops.todict(self.local(o)) for o in self.ops]) if self.ops else None
		self.known = got if isinstance(got, list) and len(got) == len(self.ops) else [None] * len(self.ops)
		self.rbrunning = got is not None
		self.fill()

	def fill(self):
		checked = {o.number for o, on in zip(self.ops, self.checks()) if on} if self.table.rowCount() else set()
		row = max(self.table.currentRow(), 0)
		self.table.blockSignals(True)
		self.table.setRowCount(len(self.ops))
		for i, o in enumerate(self.ops):
			lo = self.local(o)
			have = self.known[i]
			pts = o.points()
			cells = ["", str(o.number), f"{lo.at:%a %d %b %Y}", "Long" if o.dir > 0 else "Short",
				f"{lo.at:%H:%M}", f"{lo.exitat:%H:%M}" if lo.exitat else "", f"{o.price:g}",
				f"{o.exitprice:g}" if o.exitprice is not None else "",
				f"{o.stop:g}" if o.stop is not None else "", f"{o.target:g}" if o.target is not None else "",
				f"{pts:+g}" if pts is not None else "", f"{o.pnl:+.2f}" if o.pnl is not None else "",
				f"trade {have}" if have else ("" if self.rbrunning else "?")]
			for k, text in enumerate(cells):
				it = QTableWidgetItem(text)
				if k == 0:
					it.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
					it.setCheckState(Qt.CheckState.Checked if o.number in checked and not have else Qt.CheckState.Unchecked)
					if have:
						it.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
						it.setToolTip("RoadBook has it already")
				if k == RBCOL and not self.rbrunning:
					it.setToolTip("RoadBook is not running: it is told which ones it has when it is")
				if 1 <= k <= 11 and k not in (2, 3):
					it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
				if k in (10, 11) and pts:
					it.setForeground(GREEN if (o.pnl if o.pnl is not None else pts) > 0 else RED)
				self.table.setItem(i, k, it)
		self.table.blockSignals(False)
		if self.ops:
			self.table.setCurrentCell(min(row, len(self.ops) - 1), 1)
		self.counts()

	def checks(self):
		return [self.table.item(i, 0) is not None and self.table.item(i, 0).checkState() == Qt.CheckState.Checked
			for i in range(self.table.rowCount())]

	def counts(self):
		self.status.setText(f"{sum(self.checks())} checked")

	def togglecurrent(self):
		it = self.table.item(self.table.currentRow(), 0)
		if it is not None and it.flags() & Qt.ItemFlag.ItemIsUserCheckable:
			it.setCheckState(Qt.CheckState.Unchecked if it.checkState() == Qt.CheckState.Checked else Qt.CheckState.Checked)
		self.counts()

	def checkall(self, on):
		for i in range(self.table.rowCount()):
			it = self.table.item(i, 0)
			if it.flags() & Qt.ItemFlag.ItemIsUserCheckable:
				it.setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
		self.counts()

	def step(self, n):
		row = self.table.currentRow() + n
		if 0 <= row < self.table.rowCount():
			self.table.setCurrentCell(row, max(self.table.currentColumn(), 1))
		self.table.setFocus()

	def request(self, o, **more):
		"""the request (as link.parse makes them) that shows operation o"""
		lo = self.local(o)
		at = int(lo.at.timestamp())
		ex = int(lo.exitat.timestamp()) if lo.exitat else None
		name = tvops.root(o.symbol)
		r = {"instrument": name, "names": [o.symbol.split(":")[-1]], "at": at, "exitat": ex, "dir": o.dir,
			"trade": o.number, "out": o.points(), "price": o.price, "exitprice": o.exitprice,
			"sl": o.stop, "tpprice": o.target, "multitf": True, "position": True, **more}
		return link.parse(json.dumps(r))

	def pickroadbook(self):
		"""RoadBook isn't running: the roadbook to start it with, asked for
		(its last one, "" to let it pick, or another chosen); None to cancel"""
		if link.rbcommand() is None:
			QMessageBox.warning(self, "Import Operations", "RoadBook is not running, and it is not installed where it can be started from here.")
			return None
		last = link.rbdefault()
		mb = QMessageBox(self)
		mb.setWindowTitle("Import Operations")
		mb.setIcon(QMessageBox.Icon.Question)
		mb.setText("RoadBook is not running. Start it to add the trades checked " +
			(f"to {os.path.basename(last)}?" if last else "to its roadbook?"))
		if last:
			mb.setInformativeText(last)
		start = mb.addButton("Start RoadBook", QMessageBox.ButtonRole.AcceptRole)
		other = mb.addButton("Other Roadbook…", QMessageBox.ButtonRole.ActionRole)
		mb.addButton(QMessageBox.StandardButton.Cancel)
		mb.setDefaultButton(start)
		mb.exec()
		if mb.clickedButton() is start:
			return last or ""
		if mb.clickedButton() is other:
			d = QFileDialog.getExistingDirectory(self, "Roadbook to add the trades to",
				os.path.dirname(last) if last else os.path.expanduser("~"))
			return d or None
		return None

	def hideEvent(self, e):
		"""closed: the position of the trade shown leaves the chart's drawing
		(it was only there to set its stop and target)"""
		w = self.win
		if getattr(w, "tradeedit", None):
			w.dropposition()
			w.tradeshown = None
			for _, x in (w.multiwins() if w.multion() else []):
				x.tradeshown = None
				if x.datakey is not None:
					x.showdata(x.datakey, force=True)
		super().hideEvent(e)

	def adjusted(self, stop, target):
		"""the stop and target of the trade shown were set (or moved on its
		position, in the multi-TF view): those of the operation selected"""
		row = self.table.currentRow()
		if not 0 <= row < len(self.ops):
			return
		o = self.ops[row]
		o.stop, o.target = stop, target
		for k, v in ((8, o.stop), (9, o.target)):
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
		"""operation row was gone to: shown in the multi-TF view"""
		self.counts()
		if 0 <= row < len(self.ops):
			if not self.show1(self.ops[row]):
				self.status.setText(f"No journal with data of {tvops.root(self.ops[row].symbol)}")

	def send(self):
		"""make the capture of each one checked and send them to RoadBook"""
		rows = [i for i, on in enumerate(self.checks()) if on]
		if not rows:
			QMessageBox.information(self, "Import Operations", "Check the trades to send first (Space checks the one selected).")
			return
		roadbook = None
		if not link.rbup():
			roadbook = self.pickroadbook()
			if roadbook is None:
				return
		setup = self.setupbox.currentText().strip()
		if setup:
			last = [setup] + [self.setupbox.itemText(i) for i in range(1, self.setupbox.count()) if self.setupbox.itemText(i) != setup]
			settings().setValue("opssetups", last[:10])
		tmp = tempfile.mkdtemp(prefix="dj-ops-")
		prog = QProgressDialog("Making the captures…", "Stop", 0, len(rows), self)
		prog.setWindowModality(Qt.WindowModality.WindowModal)
		prog.setMinimumDuration(0)
		items, why = [], None
		QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
		try:
			for n, i in enumerate(rows):
				if prog.wasCanceled():
					break
				prog.setValue(n)
				o = self.ops[i]
				prog.setLabelText(f"Trade {o.number}, {self.local(o).at:%d %b %H:%M}…")
				QApplication.processEvents()
				path = os.path.join(tmp, f"op{o.number}.png")
				if not self.show1(o, capture=path) or not os.path.exists(path):
					why = f"No capture of trade {o.number}: is there a journal with data of {tvops.root(o.symbol)} that day?"
					break
				items.append(dict(tvops.todict(self.local(o)), graph=path))
			prog.setValue(len(rows))
		finally:
			QApplication.restoreOverrideCursor()
			prog.close()
		if why:
			QMessageBox.warning(self, "Import Operations", why + "\n\nNothing was sent.")
			return
		if not items:
			return
		res = link.torb(items, setup or None, roadbook or None)
		if res.get("error"):
			QMessageBox.warning(self, "Import Operations", res["error"])
			return
		if res.get("started"):
			self.status.setText(f"RoadBook started, to add {len(items)} trades")
			return
		added, known = res.get("added") or [], res.get("known") or []
		num = {n: k for n, k in added + known}
		for i, o in enumerate(self.ops):
			if o.number in num:
				self.known[i] = num[o.number]
		self.rbrunning = True
		self.fill()
		msg = f"{len(added)} trades added to RoadBook" + (f", {len(known)} it had already" if known else "")
		msg += ", and saved" if res.get("saved") else (": save them there" if added else "")
		self.status.setText(msg)

def importoperations(win, path=None):
	"""File ▸ Import Operations… (path, a CSV dropped, or one asked for):
	the window to pick its trades; None when there are none"""
	from PySide6.QtWidgets import QFileDialog
	if path is None:
		path, _ = QFileDialog.getOpenFileName(win, "Import Operations", os.path.expanduser("~/Downloads"),
			"TradingView list of trades or history of orders (*.csv);;All files (*)")
		if not path:
			return None
	try:
		ops, bad = tvops.read(path)
	except (OSError, ValueError, UnicodeDecodeError) as e:
		QMessageBox.warning(win, "Import Operations", f"Can't read {os.path.basename(path)}: {e}")
		return None
	if not ops:
		QMessageBox.information(win, "Import Operations", f"No trades in {os.path.basename(path)}.")
		return None
	w = OpsWindow(win, path, ops, bad)
	w.show()
	w.raise_()
	win.opswin = w
	return w
