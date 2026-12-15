#
# A trade of RoadBook's Import Operations window edited here before it is
# imported. RoadBook asks to go to it with edit (link.py): it is shown on
# one chart, in m1 (the multi-TF view is left while editing), with its
# position, and the notes form below the chart holds its notes, not those
# of the day. You draw on it, move its stop and target and write its
# notes. Going to another trade from RoadBook takes this one as it was
# left: the chart saved as it is goes to RoadBook ("edited") with the
# notes, the texts drawn and the stop and target, and what was drawn for
# it is kept here, to find it again when it is gone back to. RoadBook asks
# for the one being edited when it imports ("finish"), and its notes
# written there come here ("notes"). Nothing of it is kept in the journal:
# its drawings are put back as they were before editing, and the view as
# it was, once RoadBook's window is closed (or File ▸ Stop Editing).
#
import copy
import os
import tempfile

from PySide6.QtWidgets import QApplication

import link
import m15
import mainwin as M

def snapshot(win):
	"""the drawings of the data charts of win not saved yet"""
	return {k: copy.deepcopy(v) for k, v in win.pending.items() if k.startswith(M.DRAWPFX)}

def keyof(r):
	"""what tells trade r from the others: its number and its entry"""
	return (r.get("trade"), int(r.get("at") or 0))

class Editing:
	"""the trade of RoadBook edited in window win (a host window)"""
	def __init__(self, win):
		self.win = win
		self.r = None		# the request of the trade edited
		self.base = None	# the drawings before any editing
		self.view = None	# (multitf, datatf) before editing
		self.kept = {}		# {keyof: the drawings changed for it} of those left without done
		self.notes = ""

	def active(self):
		return self.r is not None

	def begin(self, r):
		"""called by gototrade before it goes to r: the one edited is left,
		kept; the view becomes one chart in m1"""
		w = self.win
		if self.r is not None:
			self.leave()
		if self.base is None:
			self.base = snapshot(w)
			self.view = (w.multitf, w.datatf)
		if w.multitf:
			w.setmultitf(False)
		if w.datatf != 1 and w.hasdatatf(1):
			w.datatf = 1
			w.settfs(None, 1)

	def start(self, r):
		"""called by gototrade once it shows r: what was drawn for it before
		comes back, and its notes go to the notes form"""
		w = self.win
		self.r = r
		self.notes = str(r.get("notes") or "")
		kept = self.kept.pop(keyof(r), None)
		if kept:
			w.pending.update(copy.deepcopy(kept))
		w.showeditbar(True, r.get("trade"))
		if not w.bottom.isVisible():
			w.showpanel(w.bottom, w.notespanelact, True, keep=False)
		if w.datakey is not None:
			w.showdata(w.datakey, force=True)	# its notes, and what was kept, shown
		self.shownotes()

	def shownotes(self):
		"""its notes in the notes form of the window"""
		w = self.win
		w.notes.blockSignals(True)
		w.notes.setPlainText(self.notes)
		w.notes.setPlaceholderText(f"the notes of trade #{self.r.get('trade')} for RoadBook" if self.r else "")
		w.notes.blockSignals(False)
		w.notes.setEnabled(True)

	def changed(self):
		"""the drawings changed for it since editing began"""
		base = self.base or {}
		now = snapshot(self.win)
		out = {k: v for k, v in now.items() if k not in base or not M.samedrawing(v, base[k])}
		for k in base:
			if k not in now:
				out[k] = None
		return out

	def putback(self):
		"""the drawings as they were before editing, shown so"""
		w = self.win
		w.view.commitedit()
		w.dropposition()
		w.tradeshown = None
		for _ in range(2):	# again, once what the chart had shown is gone from it
			pend = w.pending
			for k in [k for k in pend if k.startswith(M.DRAWPFX) and k not in (self.base or {})]:
				pend.pop(k)
			pend.update(copy.deepcopy(self.base or {}))
			if w.datamode and w.datakey is not None:
				w.showdata(w.datakey, force=True)
			QApplication.processEvents()
		w.updatetitle()

	def leave(self, send=True):
		"""going to another one: this one, as left, goes to RoadBook (with
		send), what was drawn for it is kept, and the journal's drawings
		put back; what was sent, or None"""
		r = self.r
		w = self.win
		w.view.commitedit()
		state = self.state()
		if send and state is not None:
			link.rbask("edited", state, 10000)
		ch = {k: v for k, v in self.changed().items() if v is not None}
		if ch:
			self.kept[keyof(r)] = ch
		self.r = None
		self.putback()
		return state

	def end(self):
		"""done or cancelled: the journal's drawings and the view back as they were"""
		w = self.win
		self.r = None
		self.putback()
		self.base = None
		w.showeditbar(False)
		w.notes.setPlaceholderText("")
		if self.view is not None:
			multi, tf = self.view
			self.view = None
			if tf != w.datatf:
				w.datatf = tf
				w.settfs(None, tf)
			if multi and not w.multitf:
				w.setmultitf(True)
			elif w.datamode and w.datakey is not None:
				w.showdata(w.datakey, force=True)

	def tradeprices(self):
		"""(stop, target) of its position as left on the chart, or Nones"""
		w = self.win
		g = w.datageom
		label = None
		tr = (self.r or {})
		label = f"{'Long' if tr.get('dir', 1) > 0 else 'Short'}" + (f" #{tr['trade']}" if tr.get("trade") else "")
		data = w.view.drawingdata() or {}
		sh = next((x for x in data.get("shapes", []) if x.get("kind") == "trade" and (x.get("label") or "") == label), None)
		if sh is None or g is None:
			return None, None
		pts = sh["points"]
		return round(g.price(pts[1][1]), 2), round(g.price(pts[2][1]), 2)

	def state(self):
		"""what RoadBook gets of the one edited, as it is now: the chart saved
		as it is, its notes, texts drawn, stop and target; None if none"""
		w, r = self.win, self.r
		if r is None:
			return None
		w.view.commitedit()
		QApplication.processEvents()
		path = os.path.join(tempfile.mkdtemp(prefix="dj-edit-"), f"trade{r.get('trade') or 0}.png")
		if not w.savechart(path) or not os.path.exists(path):
			path = None
		sl, tp = w.reallevel(r.get("at") or 0, *self.tradeprices())	# as RoadBook keeps them
		texts = "\n".join(x for x in (w.drawntexts() or "").split("\n") if x and x not in w.TRADELINES)
		return {"trade": r.get("trade"), "at": r.get("at"), "graph": path, "notes": self.notes.strip(),
			"texts": texts or None, "sl": sl, "tp": tp, "tf": m15.tfname(w.datashowntf)}

	def stop(self):
		"""editing ends: what was drawn for them goes, and the view is put back"""
		self.kept = {}
		self.end()

def of(win):
	"""the editing of window win (its host)"""
	w = win.host or win
	ed = getattr(w, "rbedit", None)
	if ed is None:
		ed = w.rbedit = Editing(w)
	return ed

def request(verb, args):
	"""RoadBook's notes (the notes written there for the one edited) or
	finish (the one edited, as it is, in the answer, editing ended with
	end): the answer"""
	from PySide6.QtWidgets import QApplication
	eds = [w.rbedit for w in QApplication.topLevelWidgets() if isinstance(w, M.MainWindow)
		and getattr(w, "rbedit", None) is not None and w.rbedit.active()]
	if verb == "notes":
		k = (args.get("trade"), int(args.get("at") or 0))
		for ed in eds:
			if keyof(ed.r) == k:
				ed.notes = str(args.get("notes") or "")
				ed.shownotes()
				return {"ok": True}
		return {"ok": False}
	if verb == "finish":
		state = eds[0].state() if eds else None
		if args.get("end"):
			for w in [w for w in QApplication.topLevelWidgets() if isinstance(w, M.MainWindow)
					and getattr(w, "rbedit", None) is not None and (w.rbedit.active() or w.rbedit.base is not None)]:
				w.rbedit.stop()
		return {"edited": state}
	return "failed"

def editing(win):
	"""the editing of win, when a trade is edited there, or None"""
	ed = getattr(win.host or win, "rbedit", None)
	return ed if ed is not None and ed.active() else None
