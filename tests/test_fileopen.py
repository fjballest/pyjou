#
# headless tests of files macOS asks DayJournal to open (Open With, the
# Dock, the Share menu): QT_QPA_PLATFORM=offscreen python3 tests/test_fileopen.py
#
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()

from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer
from PySide6.QtGui import QColor, QFileOpenEvent, QImage
from PySide6.QtWidgets import QApplication

import mainwin
from util import ocrworker
from util.fileopen import Opener
import sandbox  # noqa: F401

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

def wait(ms):
	loop = QEventLoop()
	QTimer.singleShot(ms, loop.quit)
	loop.exec()

ocrworker.ocrcommand = lambda: (sys.executable, ["-c", "import sys\nfor l in sys.stdin: pass"])
app = QApplication.instance() or QApplication([])
src = tempfile.mkdtemp()
shots = []
for n in ("a.png", "b.png"):
	img = QImage(400, 200, QImage.Format.Format_RGB32)
	img.fill(QColor(240, 240, 230))
	img.save(os.path.join(src, n))
	shots.append(os.path.join(src, n))
other = os.path.join(src, "notes.txt")
open(other, "w").write("x")

# the opener gathers the files of one request
got = []
op = Opener(app, got.append)
for p in shots + [shots[0], "/no/such/file.png"]:
	QCoreApplication.sendEvent(app, QFileOpenEvent(p))
check(got == [], "nothing handed over at once")
wait(500)
check(got == [shots], "the files of a request handed over together, once each")

# the window in front adds the images as captures
j = tempfile.mkdtemp()
w = mainwin.MainWindow(j)
w.show()
added = []
w.addcaptures = lambda paths, trash=False: added.append(paths)
mainwin.openedfiles(shots + [other])
check(added == [shots], "images opened become captures of the journal")
mainwin.openedfiles([other])
check(len(added) == 1, "other files are left alone")
# a click on the Dock icon (reopen: the app made active) shows a window
from PySide6.QtCore import QEvent, Qt
class Active:
	def type(self):
		return QEvent.Type.ApplicationStateChange
app.applicationState = lambda: Qt.ApplicationState.ApplicationActive	# what Qt says then
clicks = []
op2 = Opener(app, got.append, lambda: clicks.append(1))
check(op2.eventFilter(app, Active()) is False, "the activation goes on")
wait(50)
check(clicks and set(clicks) == {1}, "and calls reopen")
w.showMinimized()
wait(50)
mainwin.reopened()
wait(50)
check(w.isVisible() and not w.isMinimized(), "a window minimized comes back when none is shown")
others = len([x for x in app.topLevelWidgets() if isinstance(x, mainwin.MainWindow)])
mainwin.reopened()
check(len([x for x in app.topLevelWidgets() if isinstance(x, mainwin.MainWindow)]) == others,
	"and nothing changes when one is shown")
del app.applicationState
# files that went to the helper (the same app on macOS) reach DayJournal
import link
srv = link.serve(app, lambda r: None)
from util import applink
import threading
def ask(verb, args):
	out = []
	t = threading.Thread(target=lambda: out.append(applink.ask(link.SERVER, verb, args, 3000)))
	t.start()
	while t.is_alive():
		wait(20)
	return out[0]
got2 = ask("show", None)
check(isinstance(got2, dict) and got2.get("pid") == os.getpid(), "show answers with the process, to activate it")
added.clear()
check(ask("files", {"paths": shots}) == "ok", "the helper hands over the files")
wait(100)
check(added == [shots], "and they become captures")

# the Share menu's shortcut, as bin/mkshare makes it
import plistlib
from util import sharemenu
wf = sharemenu.workflow("dayjournal3")
check(plistlib.loads(plistlib.dumps(wf, fmt=plistlib.FMT_BINARY)) == wf, "the shortcut is a plist")
run = wf["WFWorkflowActions"][0]["WFWorkflowActionParameters"]["Script"]
check("open -a 'dayjournal3'" in run and wf["WFWorkflowTypes"] == ["ActionExtension"],
	"it opens what is shared with the app, from the Share Sheet")
mk = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bin", "mkshare")).read()
check(sharemenu.SCRIPT in mk, "the same script as bin/mkshare")
print("done")
