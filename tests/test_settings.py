#
# headless tests: QT_QPA_PLATFORM=offscreen python3 tests/test_settings.py
# DayJournal ▸ Settings: the settings of every window, applied at once.
#
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = tempfile.mkdtemp()

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

from PySide6.QtWidgets import QApplication
app = QApplication(sys.argv)
import sandbox
import dataview
import mainwin
import opswin
import settingswin

w = mainwin.MainWindow(None)
check(settingswin.wickwidth() == 3 and dataview.WICK == 3, "the wicks are 3 pixels wide by default")
check(any(w.settingsact in m.menu().actions() for m in w.menuBar().actions() if m.menu()), "Settings… in the menus")
dlg = settingswin.show(w)
check(dlg.isVisible() and dlg.wick.value() == 3, "the window shows them")
dlg.wick.setValue(5)
check(settingswin.wickwidth() == 5 and dataview.WICK == 5 and mainwin.settings().value("wickwidth") in (5, "5"),
	"a wick width set applies at once, and is kept")
dlg.trash.setChecked(not mainwin.trashdropped())
check(mainwin.trashdropped() == dlg.trash.isChecked(), "moving dropped captures to the Trash")
dlg.ask.setChecked(False)
check(mainwin.settings().value("askdelete") in (False, "false"), "asking before deleting")
i = dlg.style.findData("icons")
dlg.style.setCurrentIndex(i)
check(mainwin.settings().value("buttonstyle") == "icons", "the toolbar buttons")
rb = tempfile.mkdtemp()
mainwin.settings().setValue(opswin.RBKEY, rb)
dlg.showroadbook()
check(dlg.rblabel.text() == rb and opswin.roadbook() == rb, "the roadbook of Import Operations")
dlg.wick.setValue(3)
dlg.close()
w.close()
print("ALL OK")
