#
# the practice journal of the tutorials (Help ▸ Tutorials, util/tutor.py):
# made up m1 candles of the last weeks (sample.py), in a journal of its
# own in a temporary directory, so the lessons can be followed without
# touching a real journal. Being temporary, it is never a recent journal nor the one
# DayJournal starts with; it is made again once the system removes it.
#
import os
import tempfile
from datetime import date, timedelta

import jconf
import sample

LABEL = "Open the Practice Journal"
NAME = "DayJournalPractice"
WEEKS = 3	# of candles, up to yesterday

dir = None	# where it is made: in the temporary directory by default

def where():
	return dir or os.path.join(tempfile.gettempdir(), NAME)

def make(today=None):
	"""the practice journal, made if there is none; its directory"""
	d = where()
	if jconf.exists(d):
		return d
	os.makedirs(d, exist_ok=True)
	jconf.save(d, {"name": "Practice", "symbol": sample.SYMBOL, "tvsymbol": "", "auto": False})
	end = today or date.today()
	sample.write(d, end - timedelta(weeks=WEEKS), end)
	return d

def isin(win):
	"""whether win is on the practice journal"""
	j = getattr(win, "journal", None)
	return j is not None and os.path.realpath(j.dir) == os.path.realpath(where())

windows = []	# the practice windows open

def show(win):
	"""a window on the practice journal, in the data view, next to win;
	the window. It is made as New Window makes one, so it is not kept as a
	window to open at start, but with its list and notes"""
	import mainwin as M
	w = M.MainWindow(make())
	w.child = True	# never the main one, nor kept at quit
	w.setAttribute(M.Qt.WidgetAttribute.WA_DeleteOnClose)
	windows.append(w)
	w.destroyed.connect(lambda _=None, w=w: windows.remove(w) if w in windows else None)
	if win is not None:
		w.resize(win.size())
		w.move(win.pos() + M.QPoint(40, 40))
	w.show()
	if not w.datamode:
		w.setdatamode(True)
	return w
