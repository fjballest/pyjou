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
from util.upath import IGNOREDEFAULT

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

# the look of the candles and the frame around the plot
from PySide6.QtGui import QColor
check(dataview.FRAME and dataview.EDGE == 1 and dataview.UP == QColor("#2b9a4d") and dataview.EDGECOLOR == QColor("black"),
	"by default: a frame, 1 pixel black borders, the up candles green")
def look(key, v):
	w = dlg.look[key]
	if hasattr(w, "setcolor"):
		w.setcolor(v)
		w.picked.emit()
	elif hasattr(w, "setChecked"):
		w.setChecked(v)
	else:
		w.setValue(v)
look("upcolor", "#0000ff")
look("downcolor", "#ff0000")
look("wickcolor", "#00ff00")
look("edgewidth", 0)
look("chartframe", False)
check(dataview.UP == QColor("#0000ff") and dataview.DOWN == QColor("#ff0000") and dataview.WICKCOLOR == QColor("#00ff00")
	and dataview.EDGE == 0 and not dataview.FRAME, "set, they apply at once")
check(settingswin.lookvalue("upcolor") == "#0000ff" and settingswin.lookvalue("chartframe") is False, "and are kept")
mainwin.settings().setValue("edgewidth", "junk")
check(settingswin.lookvalue("edgewidth") == 1, "a bad value is the default")
dlg.resetlook()
check(dataview.UP == QColor("#2b9a4d") and dataview.FRAME and dataview.EDGE == 1 and dlg.look["edgewidth"].value() == 1
	and dlg.look["upcolor"].color == "#2b9a4d", "Default Look puts them back")
# the indicators' normal text and the bars they run on
from pine import draw
import indicators
check(dlg.textsize.value() == settingswin.TEXTDEFAULT and draw.textpx("normal") == settingswin.TEXTDEFAULT,
	"the indicators' normal text, 12 px by default")
dlg.textsize.setValue(16)
check(draw.textpx("normal") == 16 and draw.textpx("large") > 16 > draw.textpx("small") and draw.textpx(9) == 9,
	"set, it applies at once, the other sizes going with it")
check(settingswin.indtextsize() == 16, "and is kept")
dlg.textsize.setValue(settingswin.TEXTDEFAULT)
import pine
check(dlg.bars.value() == pine.NBARS == 5000 and indicators.nbars("FVGs") == 5000, "the indicators run on 5000 bars")
check(indicators.nbars("NDOGs") == indicators.nbars("NWOGs") == 20000 and dlg.longnames.text() == "NDOGs, NWOGs",
	"but for the gaps of weeks ago, on 20000")
dlg.bars.setValue(3000)
dlg.longnames.setText("NDOGs, FVGs")
dlg.longnames.editingFinished.emit()
dlg.longbars.setValue(10000)
job = indicators.Job(None, None, None, 15, 0, [("FVGs", "", 1, {}), ("NWOGs", "", 2, {})])
check(indicators.nbars("NWOGs") == 3000 and job.bars == {"FVGs": 10000, "NWOGs": 3000}, "as many as set, for those named")
dlg.bars.setValue(pine.NBARS)
dlg.longnames.setText("NDOGs, NWOGs")
dlg.longnames.editingFinished.emit()
dlg.longbars.setValue(indicators.LONGBARS)
# Advanced: the conditions and the aliases, text files for every journal
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QGroupBox, QMessageBox, QPlainTextEdit, QPushButton
import libfiles
import query
adv = next(g for g in dlg.findChildren(QGroupBox) if g.title() == "Advanced")
check([b.text() for b in adv.findChildren(QPushButton)] == ["Conditions…", "Aliases…"], "Advanced edits conditions and aliases")
said = []
QMessageBox.information = staticmethod(lambda *a, **k: said.append(a[2]))
def edit(text):
	ed = w.textdlg.findChild(QPlainTextEdit)
	edit.shown = ed.toPlainText()
	ed.setPlainText(text)
	w.textdlg.accept()
QTimer.singleShot(200, lambda: edit("awaypull = 0.5\nfoo = 1\n"))
adv.findChildren(QPushButton)[0].click()
check("awaypull = 0.3" in edit.shown and "# the thresholds" in edit.shown, "the defaults, explained, when there are none")
check(query.thresholds()["awaypull"] == 0.5 and libfiles.read(query.CONDFILE).startswith("awaypull") and said
	and "2" in said[0], "saved for the next query, the bad line said")
QTimer.singleShot(200, lambda: edit("news: NFP, CPI\n"))
settingswin.editaliases(w)
check(libfiles.read(libfiles.ALIASFILE) == "news: NFP, CPI\n", "aliases saved")
libfiles.write(query.CONDFILE, "")
libfiles.write(libfiles.ALIASFILE, "")

# Open Recent leaves out the journals whose names match the patterns set
top = tempfile.mkdtemp()
istemp = mainwin.istemp
mainwin.istemp = lambda p: False	# (the journals here are all in temporary folders)
names = ("DayJournalNQ", "DayJournalNQ.backup", "DayJournalNQ-before-roll-261215", "nq.tmp", "DayJournalNQ.candles-2026-12-18")
for n in names:
	os.mkdir(os.path.join(top, n))
	mainwin.addrecent(os.path.join(top, n))
def shown():
	w.fillrecent()
	return [a.text().split()[0] for a in w.recentmenu.actions() if a.text()]
check(shown()[:1] == ["DayJournalNQ"] and not set(names[1:]) & set(shown()),
	"backups, temporary journals and copies saved before a change hidden by default")
dlg.ignore.setText("*.backup")
dlg.ignore.editingFinished.emit()
check(mainwin.recentignore() == ["*.backup"] and "DayJournalNQ.backup" not in shown()
	and "nq.tmp" in shown(), "the names hidden set")
dlg.ignore.setText("")
dlg.ignore.editingFinished.emit()
check(mainwin.recentignore() == [] and set(names) <= set(shown()), "empty, none hidden")
[b for b in dlg.findChildren(QPushButton) if b.text() == "Default Names"][0].click()
check(dlg.ignore.text() == IGNOREDEFAULT and shown()[:1] == ["DayJournalNQ"] and "nq.tmp" not in shown(),
	"Default Names hides them again")
mainwin.istemp = istemp
dlg.close()
w.close()
print("ALL OK")
