#
# DayJournal: browse a directory of day and week chart snapshots
#
#	python3 dj.py [journaldir]
#
# With --ocr it is the OCR process the window starts (see util/ocrworker.py);
# with --feed, a download from TradingView (autofeed.py). It starts
# TradeBar, the app in the menu bar that downloads the data (tradebar.py),
# unless it downloads itself (Settings ▸ Downloads). Other programs ask
# it to show a trade, and TradeBar tells it of the data downloaded, on its
# socket (link.py, util/applink.py).
#
import os
import sys

OCRFLAG = "--ocr"

def main():
	import multiprocessing
	multiprocessing.freeze_support()	# the indicators' processes (indworker.py), in the app built
	if "--feed" in sys.argv:	# a download from TradingView (autofeed.py), with no window
		import autofeed
		autofeed.serve(sys.argv)
		return
	if OCRFLAG in sys.argv:
		# before importing Qt, so torch loads without PySide's import hook
		from util import ocr
		ocr.serve()
		return
	from util import ocrworker
	ocrworker.SCRIPT = os.path.abspath(__file__)
	from PySide6.QtWidgets import QApplication
	from mainwin import MainWindow
	app = QApplication(sys.argv)
	app.setApplicationName("DayJournal")
	app.setOrganizationName("pyjou")
	import link
	args = [a for a in sys.argv[1:] if not a.startswith("-")]
	w = MainWindow(args[0] if args else None)
	w.show()
	import winsets
	if not args:	# the windows of the configuration in use when it quit
		w.reopenwinset()
	winsets.watchquit(app)
	import mainwin
	app.gotoserver = link.serve(app, lambda r: mainwin.gotorequest(r, w), mainwin.bgrequest)
	from util.fileopen import Opener
	app.opener = Opener(app, mainwin.openedfiles, mainwin.reopened)	# Open With, the Dock, the Share menu
	import autofeed
	if autofeed.ENABLED and not autofeed.here():
		import tradebar
		tradebar.ensure()
	code = app.exec()
	finish()
	os._exit(code)

def finish():
	"""what quitting leaves done before the process ends: the indicators'
	thread stopped and the settings written. The process then ends at once
	(os._exit): PySide's own clean up at exit deletes again widgets Qt had
	already deleted with their windows, and crashed on macOS"""
	try:
		import indicators
		indicators.shutdown()
	except Exception as e:
		print("dj: stopping the indicators:", e, file=sys.stderr)
	try:
		import mainwin
		mainwin.settings().sync()
	except Exception as e:
		print("dj: writing the settings:", e, file=sys.stderr)
	sys.stdout.flush()
	sys.stderr.flush()

if __name__ == "__main__":
	main()
