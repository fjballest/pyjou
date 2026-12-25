#
# keeps the tests away from the user's settings (the recent journals, the
# panels shown, the custom fib levels, the indicators on) and data (the
# journals, the indicators imported, the news fetched): on macOS QSettings and
# QStandardPaths ignore HOME and XDG_*, so the tests use files and folders
# of their own. Every test that makes windows imports it before making them.
#
import os
import tempfile

from PySide6.QtCore import QSettings, QStandardPaths

from util import drawbar
import mainwin

DIR = tempfile.mkdtemp()
from util import appconf
appconf.LIBDIR = DIR	# not the user's ~/lib

class Copied(set):
	"""every settings file: as copied from the native settings already"""
	def __contains__(self, path):
		return True

appconf._moved = Copied()	# a new settings file never takes the user's native ones (macOS keeps them by app, not HOME)

def ini(name):
	return lambda: QSettings(os.path.join(DIR, name + ".ini"), QSettings.Format.IniFormat)

mainwin.settings = ini("DayJournal")
drawbar.fibsettings = ini("drawing")

class Paths:
	"""QStandardPaths, with the writable locations in DIR"""
	StandardLocation = QStandardPaths.StandardLocation

	@staticmethod
	def writableLocation(loc):
		d = os.path.join(DIR, "paths", str(int(loc.value)))
		os.makedirs(d, exist_ok=True)
		return d

	def __getattr__(self, name):
		return getattr(QStandardPaths, name)

mainwin.QStandardPaths = Paths

# no journals found where the user keeps them (/u/trade, ~/u/trade, the
# documents): a window opened with none would open the user's
import journal
journal.UDIRS = ()
journal.documents = lambda: os.path.join(DIR, "Documents")

# the indicators run in a thread: their processes would start these
# scripts again, which aren't under if __name__ == "__main__" (see
# test_indworker.py for the processes)
import indicators
indicators.PROCESSES = False
import link

# sockets of their own: a test never takes the ones of the DayJournal and
# RoadBook running here, nor sends them anything
link.SERVER = f"DayJournal-goto-test{os.getpid()}"
link.RBSERVER = f"RoadBook-ops-test{os.getpid()}"
import autofeed
autofeed.ENABLED = False	# no downloads from TradingView by themselves
autofeed.APART = False	# and those of the tests (with tvfeed.bars made up) in their process
import yahoofeed

def noyahoo(symbol, minutes=1):
	raise OSError("Yahoo: no downloads in the tests")

yahoofeed.bars = noyahoo	# a test that wants Yahoo's makes them up
