#
# A trade of RoadBook's Import Operations window edited here before it is
# imported: RoadBook asks to go to it with edit (link.py), and it is shown
# in the multi-TF view, its position in the m1 pane, with a small window to
# write its notes. You draw on its charts and move its stop and target;
# Done Editing saves the pane selected (m1, unless another one is picked)
# and sends it, with the notes, the texts drawn and the stop and target,
# back to RoadBook ("edited"), which checks the trade for importing there.
# Nothing of it is kept in the journal: the drawings are put back as they
# were before, when done or cancelled.
#
import copy
import os
import tempfile

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout

import link
import m15
import mainwin as M

class TradeEdit(QDialog):
	def __init__(self, win):
		super().__init__(win)
		self.win, self.r, self.snap = win, None, None
		self.setWindowFlag(Qt.WindowType.Tool, True)	# above DayJournal's windows, full screen too
		self.resize(420, 260)
		top = QVBoxLayout(self)
		self.info = QLabel("")
		self.info.setWordWrap(True)
		top.addWidget(self.info)
		top.addWidget(QLabel("Notes"))
		self.notes = QPlainTextEdit()
		self.notes.setToolTip("the notes of the trade in RoadBook (not kept in the journal)")
		top.addWidget(self.notes, 1)
		btns = QHBoxLayout()
		self.status = QLabel("")
		btns.addWidget(self.status, 1)
		cancel = QPushButton("Cancel")
		cancel.setToolTip("leave it as it was in RoadBook's window; what was drawn goes")
		cancel.clicked.connect(self.cancel)
		self.donebtn = QPushButton("Done Editing")
		self.donebtn.setDefault(True)
		self.donebtn.setToolTip("send its capture (the pane selected) and notes to RoadBook's import "
			"window, where it is checked for importing; what was drawn goes from the journal")
		self.donebtn.clicked.connect(self.done_)
		btns.addWidget(cancel)
		btns.addWidget(self.donebtn)
		top.addLayout(btns)

	def start(self, r):
		"""edit trade r (a goto request with edit), dropping one edited before"""
		if self.r is not None:
			self.restore()
		self.r = r
		self.snap = r.get("snap") if r.get("snap") is not None else snapshot(self.win)
		n = r.get("trade")
		self.setWindowTitle(f"Edit Trade #{n} for RoadBook" if n else "Edit Trade for RoadBook")
		self.info.setText("Draw on its charts and move its stop and target on its position; write its "
			"notes here. Done Editing sends the pane selected (m1 unless you pick another) and the notes "
			"to RoadBook's import window. Nothing of it stays in the journal.")
		self.notes.setPlainText(str(r.get("notes") or ""))
		self.status.setText("")
		self.show()
		self.raise_()

	def restore(self):
		"""the drawings of the journal back as they were before editing"""
		w = self.win
		w.dropposition()
		w.tradeshown = None
		for x in (w.panes.values() if w.multion() else []):
			x.view.commitedit()
		for _ in range(2):	# again, once what the panes had shown is gone from them
			pend = w.pending
			for k in [k for k in pend if k.startswith(M.DRAWPFX) and k not in (self.snap or {})]:
				pend.pop(k)
			pend.update(self.snap or {})
			for _, x in (w.multiwins() if w.multion() else []):
				x.tradeshown = None
				if x.datakey is not None:
					x.showdata(x.datakey, force=True)
			QApplication.processEvents()
		w.updatetitle()
		self.r = self.snap = None

	def cancel(self):
		self.close()

	def closeEvent(self, e):
		if self.r is not None:
			self.restore()
		super().closeEvent(e)

	def done_(self):
		"""send the capture and notes of the trade to RoadBook, then leave it"""
		w, r = self.win, self.r
		if r is None or not w.multion():
			self.close()
			return
		pane = w.selected if getattr(w, "selected", None) in [x for _, x in w.multiwins()] else w
		path = os.path.join(tempfile.mkdtemp(prefix="dj-edit-"), f"trade{r.get('trade') or 0}.png")
		if not w.savemulti(path, pane) or not os.path.exists(path):
			QMessageBox.warning(self, "Done Editing", "The pane selected could not be saved.")
			return
		tr = getattr(w, "tradeshown", None) or {}
		texts = "\n".join(x for x in (w.drawntexts() or "").split("\n") if x not in w.TRADELINES)	# not its IN and OUT
		args = {"trade": r.get("trade"), "at": r.get("at"), "graph": path,
			"notes": self.notes.toPlainText().strip(), "texts": texts or None,
			"sl": tr.get("sl"), "tp": tr.get("tp"), "tf": m15.tfname(pane.datatf)}
		got = link.rbask("edited", args)
		if not isinstance(got, dict) or got.get("error"):
			why = got.get("error") if isinstance(got, dict) else "RoadBook is not running, or did not answer."
			QMessageBox.warning(self, "Done Editing", why)
			return
		self.close()

def snapshot(win):
	"""the drawings of the data charts of win not saved yet"""
	return {k: copy.deepcopy(v) for k, v in win.pending.items() if k.startswith(M.DRAWPFX)}

def start(win, r):
	"""edit trade r in window win (the host of the multi-TF view)"""
	w = win.host or win
	ed = getattr(w, "rbedit", None)
	if ed is None:
		ed = w.rbedit = TradeEdit(w)
	ed.start(r)
	return ed
