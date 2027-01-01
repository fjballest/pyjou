#
# The actions of the main window, its toolbar and its menus (a part of
# MainWindow, mainwin.py).
#
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import (
	QAction, QActionGroup, QKeySequence, QPalette
)
from PySide6.QtWidgets import (
	QApplication, QComboBox, QMenu, QProxyStyle, QStyle, QStyleOptionToolButton, QToolBar, QToolButton
)
from util.drawbar import STYLES, applystyle, glyph
from util.winlayout import windowmenu
from util.helpwin import addtopics, showguide
from util import keyhelp, look, menufill, tutor
import dataview

import mainwin as M

class UncheckedText(QProxyStyle):
	"""the style of a tool button whose text is drawn as when it is not
	checked: macOS draws a checked one's white (the Multi-TF button)"""
	def drawControl(self, el, opt, p, w=None):
		if el == QStyle.ControlElement.CE_ToolButtonLabel:
			opt = QStyleOptionToolButton(opt)
			opt.state &= ~QStyle.StateFlag.State_On
		super().drawControl(el, opt, p, w)

# what the steps of the tutorials wait for (doc/TUTORIAL.md, @wait check)
TUTORCHECKS = {
	"datamode": lambda w: w.datamode,
	"capturesmode": lambda w: not w.datamode,
	"single": lambda w: not w.multion(),
	"row": lambda w: w.datakey,
	"tf": lambda w: w.datatf,
	"drawings": lambda w: len(w.view.shapes()),
	"study": lambda w: w.studiesshown(),
	"indicators": lambda w: (tuple(w.indon), w.indhidden),
	"notes": lambda w: w.notes.toPlainText(),
	"search": lambda w: w.searchbox.text(),
}

class ActionsMixin:
	"""the actions of the main window, its toolbar and its menus"""
	# ---- building ----
	def mkaction(self, text, fn, icon=None, shortcut=None, tip=None):
		"""an action doing fn, its icon the glyph of kind icon"""
		a = QAction(text, self)
		if icon is not None:
			a.setIcon(glyph(icon, self.palette().color(QPalette.ColorRole.ButtonText)))
		if shortcut:
			a.setShortcut(QKeySequence(shortcut))
		if tip:
			a.setToolTip(tip)
			a.setStatusTip(tip)
		a.triggered.connect(lambda _=False: fn())
		return a

	def mkactions(self):
		self.newjournalact = self.mkaction("New &Journal…", self.newjournal, None, None,
			"make a journal in a folder, for an instrument of the list or another, with the TradingView symbol "
			"its m1 candles are downloaded from")
		self.openact = self.mkaction("&Open Journal…", self.choosejournal, "open",
			QKeySequence.StandardKey.Open, "open a journal directory")
		self.saveact = self.mkaction("&Save", self.savedrawings, "save",
			QKeySequence.StandardKey.Save, "save the drawings and notes written")
		self.saveact.setIconText("Save")
		self.saveasact = self.mkaction("Save &As…", self.saveas, None, None,
			"save a copy of the journal, to use on another machine: a folder, or zip files to send")
		self.aliasact = self.mkaction("&Aliases…", self.editaliases, None, None,
			"words a search word also finds, like news: NFP, PPI, CPI")
		self.saveact.setEnabled(False)
		self.addact = self.mkaction("&Add Capture…", self.choosecaptures, None, "Ctrl+I",
			"add a capture to the journal; you can also drop it on the window")
		self.reloadact = self.mkaction("&Reload", self.reload, "reload",
			QKeySequence.StandardKey.Refresh, "look for new images and notes")
		self.prevact = self.mkaction("Previous", lambda: self.step(-1), "back",
			"PgUp", "the previous image (PgUp)")
		self.nextact = self.mkaction("Next", lambda: self.step(1), "forward",
			"PgDown", "the next image (PgDown)")
		self.weekact = self.mkaction("Week", self.toggleweek, "week",
			"Ctrl+W", "switch between a day and the profile of its week")
		self.todayact = self.mkaction("Last", lambda: self.jump(True), "last",
			"Ctrl+End", "the last image")
		self.firstact = self.mkaction("First", lambda: self.jump(False), "first",
			"Ctrl+Home", "the first image")
		self.fitact = self.mkaction("Fit", lambda: self.datazoom(None) or self.view.fit(), None, "Ctrl+0", "fit the image in the window")
		self.realact = self.mkaction("Real Size", lambda: self.view.realsize(), None, "Ctrl+1", "show the image at its size")
		self.zoominact = self.mkaction("Zoom +", lambda: self.view.zoom(1.25), None,
			QKeySequence.StandardKey.ZoomIn, "zoom in")
		self.zoomoutact = self.mkaction("Zoom −", lambda: self.view.zoom(0.8), None,
			QKeySequence.StandardKey.ZoomOut, "zoom out")
		fg = self.palette().color(QPalette.ColorRole.ButtonText)
		for a, kind in ((self.fitact, "fit"), (self.realact, "realsize"), (self.zoominact, "zoomin"), (self.zoomoutact, "zoomout")):
			a.setIcon(glyph(kind, fg))
		self.osviewact = self.mkaction("Open in Preview", self.osview, None, "Ctrl+Shift+O",
			"open the image with the system viewer")
		self.retagact = self.mkaction("Read Tags Again", self.retag, None, "Ctrl+T",
			"read the text of this image again to make its tags")
		self.retagallact = self.mkaction("Read All Tags Again", self.retagall, None, None,
			"read the text of every image again")
		self.findact = self.mkaction("&Search", self.find,
			None, QKeySequence.StandardKey.Find, "search the tags and notes")
		self.notesact = self.mkaction("Edit &Notes", self.editnotes, None, "Ctrl+N",
			"write notes for this image")
		self.listact = self.mkaction("Show &List", lambda: self.showpanel(self.left, self.listact), None,
			"Ctrl+Shift+L", "show or hide the list of images, the search and the calendar")
		self.notespanelact = self.mkaction("Show N&otes", lambda: self.showpanel(self.bottom, self.notespanelact),
			None, "Ctrl+Shift+N", "show or hide the tags and notes under the image")
		for a, text in ((self.listact, "List"), (self.notespanelact, "Notes")):
			a.setCheckable(True)
			a.setChecked(True)
			a.setIconText(text)
		self.newwinact = self.mkaction("&New Window", self.newwindow, None, "Ctrl+Alt+N",
			"open another window on this journal and image, to browse it or open another journal")
		self.newwinact.setIcon(glyph("dup", self.palette().color(QPalette.ColorRole.ButtonText)))
		self.newwinact.setIconText("Window")
		self.syncact = self.mkaction("S&ync with Other Windows", self.syncchanged, None, None,
			"move with the main window (and the other synced ones) to the day or week shown, "
			"and show their crosshair here")
		self.syncact.setCheckable(True)
		self.syncact.setIconText("Sync")
		self.syncact.setVisible(False)	# only in the windows made with New Window
		self.contact = self.mkaction("&Continuous Data", self.togglecont, None, None,
			"page: scrolling past the start or end of a day or week goes to the one before or after; "
			"continuous: the chart moves on over the candles before and after, as a window on all the data")
		self.contact.setCheckable(True)
		self.contact.setChecked(self.continuous())
		self.setconticon()
		self.multitfact = self.mkaction("&Multi-TF View", lambda: self.setmultitf(self.multitfact.isChecked()), None, "Ctrl+Shift+T",
			"show h4, h1, m15, m1, m5 and m3 at once, all up to the same time: the exit of a trade from RoadBook, "
			"the cut set with the grip at the top of a chart, or the end of the day; "
			"its arrow picks a layout saved, or saves this one under a name (* when changed since)")
		self.multitfact.setCheckable(True)
		self.multitfact.setChecked(self.multitf)
		self.multitfact.setIconText("Multi-TF")
		self.multitfact.setVisible(False)	# in the data view
		self.earlieract = self.mkaction("Multi-TF &Earlier", lambda: self.multistep(-1), None, "Ctrl+Alt+Left",
			"move the end of the multi-TF view five minutes back")
		self.lateract = self.mkaction("Multi-TF &Later", lambda: self.multistep(1), None, "Ctrl+Alt+Right",
			"move the end of the multi-TF view five minutes on")
		self.exportselact = self.mkaction("&Export Selected…", lambda: self.export(False), None, "Ctrl+E",
			"save the capture selected, or those of the week, month or year selected, as PNGs with their drawings in a zip file; "
			"in the data view, a PNG of each study of the row shown")
		self.exportallact = self.mkaction("Export &All…", lambda: self.export(True), None, "Ctrl+Shift+E",
			"save the captures shown, as the search and the Days and Weeks boxes leave them, as PNGs with their drawings in a zip file; "
			"in the data view, a PNG of each study of the rows of the list")
		self.scaleact = self.mkaction("Scale &Panel…", self.scalepanel, None, "Ctrl+Shift+S",
			"scale one of two charts of a capture vertically, so its price levels match the other one")
		self.cropact = self.mkaction("Cro&p Panel…", self.croppanel, None, "Ctrl+Alt+C",
			"cut the capture shown to a rectangle dragged on it, its drawings kept where they are on the charts")
		self.studyact = self.mkaction("Stud&y…", self.askstudy, None, "Ctrl+Alt+L",
			"put the drawings selected on the data chart in a study (london, nyam, trade12…), or, with none selected, "
			"show one study of the chart, or all its drawings")
		self.studyact.setEnabled(False)	# in the data view
		self.capstudiesact = self.mkaction("Captures to Studies…", self.capturestudies, None, None,
			"put the drawings of the captures of the days in the list on their data, each as a study: "
			"london, nyam, nypm… by their order in the day, or the capture's title")
		self.studiesact = self.mkaction("Studies…", self.viewstudies, None, None,
			"every study with objects, by month and week, in a form that stays on top: "
			"a click shows a study or an object, ✕ removes it")
		self.globalact = self.mkaction("Drawings to Global…", self.drawingstoglobal, None, None,
			"move the drawings made on m15 and above before the global study into it, kept by week "
			"and shown with every study (a copy of the drawings folder is kept)")
		self.studycapact = self.mkaction("Study to Capture", self.studytocapture, None, None,
			"add a capture of the study shown, in its time frame, titled as the study")
		self.allstudycapact = self.mkaction("All Studies to Captures…", self.studiestocaptures, None, None,
			"add a capture of every study of the days, weeks and HTF in the list, but those with one already")
		for a in (self.studycapact, self.allstudycapact):
			a.setEnabled(False)	# in the data view
		self.selallact = self.mkaction("Select &All Drawings", self.selectalldrawings, None, "Ctrl+A",
			"select every drawing in view on the chart or capture shown (in the multi-TF view, of the pane last used)")
		self.matchact = self.mkaction("&Match Week…", self.matchweek, None, "Ctrl+Shift+M",
			"compare the week profile shown, a week in progress, with the same days of the other weeks, and list the closest")
		self.resetprofact = self.mkaction("Find the Data Profile Again", self.resetprofile, None, None,
			"forget the profile adjusted by hand for the day or week of the data shown")
		self.matchdayact = self.mkaction("Match &Day…", self.matchday, None, "Ctrl+Shift+Y",
			"compare the day shown (a capture's day or a day of the data), up to a time, with the other days of the m15 data, and list the closest")
		self.adjustact = self.mkaction("Adjust P&rofile…", self.adjustprofile, None, "Ctrl+Shift+R",
			"draw the profile of the week shown on its capture, or of the day or week of the data on its chart, "
			"to move its points, add or remove some")
		import settingswin
		settingswin.apply()	# the candles' wicks as set
		self.settingsact = self.mkaction("Se&ttings…", lambda: settingswin.show(self), None, QKeySequence.StandardKey.Preferences,
			"the settings of DayJournal for every window: candle wicks, toolbar, captures, roadbook, indicator folders")
		self.settingsact.setMenuRole(QAction.MenuRole.PreferencesRole)
		self.clearcacheact = self.mkaction("Clear Indicator Cache", lambda: self.clearindcache(), None, None,
			"forget the indicator runs kept in the journal (its indcache folder), so they are all made again")
		self.clearcacheact.setMenuRole(QAction.MenuRole.NoRole)	# in File: macOS put one in its app menu for each window
		self.quitact = self.mkaction("&Quit", lambda: M.quitall(), None, QKeySequence.StandardKey.Quit)
		self.quitact.setMenuRole(QAction.MenuRole.QuitRole)
		# cut, copy and paste captures in the list, between journals too
		self.cutact = self.mkaction("Cu&t", lambda: self.clipcapture(True), None,
			QKeySequence.StandardKey.Cut, "cut this capture, to paste it in another journal")
		self.copyact = self.mkaction("&Copy", lambda: self.clipcapture(False), None,
			QKeySequence.StandardKey.Copy, "copy this capture, to paste it in this or another journal")
		self.pasteact = self.mkaction("&Paste", self.pastecapture, None,
			QKeySequence.StandardKey.Paste, "paste the capture cut or copied here, keeping its date")
		self.delcapact = self.mkaction("&Delete Capture…", self.deletecapture, None, None,
			"delete this capture, with its notes and drawings (Del in the list)")
		# Del in the list, or with the mouse on it: the menu entry has no
		# shortcut, so Del on the image deletes the drawings selected there
		self.dellistact = QAction("Delete Capture", self)
		self.dellistact.setShortcuts([QKeySequence(Qt.Key.Key_Delete), QKeySequence(Qt.Key.Key_Backspace)])
		self.dellistact.triggered.connect(lambda: self.delpressed(False))
		self.trashact = self.mkaction("&Move Dropped Captures to Trash", lambda: M.settings().setValue("trashdropped",
			self.trashact.isChecked()), None, None,
			"move the image files dragged into the journal to the Trash once their copy is safe on disk")
		self.trashact.setCheckable(True)
		self.trashact.setChecked(M.trashdropped())
		self.askdelact = self.mkaction("As&k Before Deleting", lambda: M.settings().setValue("askdelete",
			self.askdelact.isChecked()), None, None, "ask before deleting a capture")
		self.askdelact.setCheckable(True)
		self.sessionsact = self.mkaction("&Session Rectangles", lambda: self.setsessions(self.sessionsact.isChecked()), None, None,
			"Draw the Asia, London, NY AM and NY PM sessions of the days of the data as rectangles")
		self.sessionsact.setCheckable(True)
		dataview.SHOWSESSIONS = M.settings().value("datasessions", True) not in (False, "false")
		self.sessionsact.setChecked(dataview.SHOWSESSIONS)
		self.profileact = self.mkaction("&Profile Lines", lambda: self.setprofilelines(self.profileact.isChecked()), None, None,
			"Draw the profile lines (the ones adjusted) on the data charts; the drawings are shown or hidden on their own")
		self.profileact.setCheckable(True)
		dataview.SHOWPROFILE = M.settings().value("dataprofile", True) not in (False, "false")
		self.profileact.setChecked(dataview.SHOWPROFILE)
		self.swingact = self.mkaction("S&wing Times…", self.swingtimes, None, None,
			"the times of the day, the hours of the week and the days of the month when swings and retracements "
			"started, from the data")
		self.testeract = self.mkaction("Strategy &Tester…", self.strategytester, None, None,
			"run a Pine strategy on the data and see its trades, as TradingView's Strategy Tester")
		self.queryact = self.mkaction("&Queries…", self.queries, None, None,
			"ask the data in a few words: the conditions of days, weeks and sessions, their highs and lows, "
			"what was taken after, as a table and a chart")
		self.newsact = self.mkaction("Update &News Dates", self.updatenews, None, None,
			"read the FOMC, CPI, PPI and NFP dates scheduled from the Federal Reserve's and the BLS's calendars")
		self.importdataact = self.mkaction("Import &Data…", self.choosedata, None, None,
			"add the candles of a CSV exported from TradingView (or a zip with it), in m15 or a lower time frame "
			"(m1 also makes m15), to the journal's data; only those after the last one kept or before the first are added, "
			"and gaps filled.\nShift-click (or shift while dropping a file): the file's candles also update "
			"those kept, from its first candle on")
		self.exportdataact = self.mkaction("Export Da&ta…", self.exportdata, None, None,
			"save the journal's candles, every time frame kept (m15, m1), as CSV files "
			"(time,open,high,low,close, the time in seconds UTC) in a zip file: any program reads them, "
			"and Import Data takes the zip back")
		self.importdataact.setIconText("Import")
		self.importdataact.setIcon(glyph("import", self.palette().color(QPalette.ColorRole.ButtonText)))
		self.tvdataact = self.mkaction("Download m&1 from TradingView…", self.downloaddata, None, None,
			"get the last m1 candles of the journal's market from TradingView (about three or four trading days) "
			"and add those missing to the data, as Import Data does: run it every day or two to keep the data complete")
		self.opsact = self.mkaction("Import &Operations…", self.importoperations, None, None,
			"step through the trades of a list of trades or a history of orders exported from TradingView, in the "
			"multi-TF view, and send those you pick to RoadBook, each with a capture of that view")
		self.addchartact = self.mkaction("Add Chart as &Capture", self.addchart, None, "Ctrl+Shift+K",
			"add the chart of the data view, in its time frame and with its drawings, to the captures of its day or week")
		self.captureact = self.mkaction("Take Ca&pture", self.takecapture, None, "Ctrl+Alt+K",
			"add what the data view shows to the captures of its day: the six panes of the multi-TF view as they are, "
			"or the chart, as Add Chart as Capture")
		self.captureact.setIcon(glyph("camera", self.palette().color(QPalette.ColorRole.ButtonText)))
		self.captureact.setIconText("Capture")
		self.captureact.setVisible(False)	# in the data view
		self.todataact = self.mkaction("Drawings to D&ata", self.todata, None, "Ctrl+Alt+D",
			"show the data of this capture's day in the time frame and hours it shows, with what is drawn on it "
			"(read from the capture's header and axes), not saved yet")
		self.todataact.setIcon(glyph("todata", self.palette().color(QPalette.ColorRole.ButtonText)))
		self.todataact.setIconText("To Data")
		self.dataact = self.mkaction("&Data View", lambda: self.setdatamode(not self.datamode), None,
			"Ctrl+Shift+D", "switch between the captures and the weeks and days of the m15 data, "
			"drawn from the candles with their profiles")
		self.dataact.setIconText("Data")
		self.dataact.setIcon(glyph("data", self.palette().color(QPalette.ColorRole.ButtonText)))
		self.recentmenu = QMenu("Open &Recent", self)
		self.keepfilled(self.recentmenu, self.fillrecent)

	def mktoolbar(self):
		tb = QToolBar("Journal", self)
		tb.setObjectName("journaltoolbar")
		tb.setMovable(False)
		tb.setIconSize(QSize(18, 18))
		tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
		# while a trade of RoadBook's import is edited (tradeedit.py)
		self.stopeditact = QAction("Stop Editing for RoadBook", self)
		self.stopeditact.setToolTip("leave the trades of RoadBook's import window: what was drawn for them goes "
			"and the view is put back (closing that window does it too)")
		self.stopeditact.triggered.connect(self.stopediting)
		self.stopeditact.setEnabled(False)
		# first, so they don't end up hidden under » when the window is narrow
		tb.addAction(self.listact)
		tb.addAction(self.notespanelact)
		tb.addSeparator()
		ob = QToolButton(tb)
		ob.setDefaultAction(self.openact)
		self.openact.setIconText("Open")
		ob.setMenu(self.recentmenu)
		ob.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
		ob.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
		tb.addWidget(ob)
		tb.addAction(self.saveact)
		tb.addAction(self.reloadact)
		tb.addAction(self.importdataact)
		nb = QToolButton(tb)	# with a menu of time frames, in the data view
		nb.setDefaultAction(self.newwinact)
		self.newwinmenu = QMenu(nb)
		self.newwinmenu.aboutToShow.connect(self.filltfwindows)
		nb.setMenu(self.newwinmenu)
		nb.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
		nb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
		tb.addWidget(nb)
		tb.addAction(self.syncact)
		tb.addSeparator()
		for a in (self.firstact, self.prevact, self.nextact, self.todayact, self.weekact, self.dataact):
			tb.addAction(a)
		self.tfcombo = QComboBox(tb)
		self.tfcombo.setToolTip("the time frame of the data charts; a lower one than m15 takes data of it "
			"(File ▸ Import Data… with an m1 CSV)")
		self.tfcombo.setFocusPolicy(Qt.FocusPolicy.NoFocus)
		self.tfcombo.activated.connect(lambda i: self.setdatatf(self.tfcombo.itemData(i), "middle"))
		self.tfcomboact = tb.addWidget(self.tfcombo)
		self.tfcomboact.setVisible(False)	# in the data view
		tb.addAction(self.contact)
		self.contact.setVisible(False)	# in the data view
		self.layoutsbtn = QToolButton(tb)	# Multi-TF, its arrow the layouts saved, as the draw bar's
		self.layoutsbtn.setDefaultAction(self.multitfact)
		self.layoutsbtn.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
		self.layoutsbtn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
		style = UncheckedText()
		style.setParent(self.layoutsbtn)
		self.layoutsbtn.setStyle(style)	# its text black when on, too
		self.layoutsmenu = QMenu(self.layoutsbtn)
		self.layoutsmenu.aboutToShow.connect(lambda: self.filllayouts(self.layoutsmenu))
		self.layoutsbtn.setMenu(self.layoutsmenu)
		self.layoutsact = tb.addWidget(self.layoutsbtn)
		self.layoutsact.setVisible(False)	# in the data view
		self.studybtn = QToolButton(tb)	# the studies of the chart, in the data view
		self.studybtn.setToolTip("the studies of the chart: show one or all its drawings, start one, "
			"or put the drawings selected in one")
		self.studybtn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
		self.studybtn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
		self.studymenu = QMenu(self.studybtn)
		self.studymenu.aboutToShow.connect(lambda: self.fillstudies(self.studymenu))
		self.studybtn.setMenu(self.studymenu)
		self.studybtn.setText("Study: all")
		self.studybtnact = tb.addWidget(self.studybtn)
		self.studybtnact.setVisible(False)	# in the data view
		tb.addAction(self.captureact)
		tb.addAction(self.todataact)	# in its place, on the captures
		tb.addSeparator()
		for a in (self.fitact, self.realact, self.zoominact, self.zoomoutact):
			tb.addAction(a)
		tb.addSeparator()
		self.toolsmenu = QMenu("Tools", self)	# the gear: the tools on the data and the profiles
		for a in (self.swingact, self.testeract, self.queryact, self.matchdayact, self.matchact):
			self.toolsmenu.addAction(a)
		self.toolsmenu.addSeparator()
		self.toolsmenu.addAction(self.scaleact)	# on the captures
		self.toolsmenu.addAction(self.cropact)
		self.toolsmenu.addSeparator()
		self.toolsmenu.addAction(self.tvdataact)
		self.toolsact = QAction(glyph("gear", self.palette().color(QPalette.ColorRole.ButtonText)), "Tools", self)
		self.toolsact.setToolTip("Swing Times, Strategy Tester, Queries, Match Day, Match Week, Scale Panel, Crop Panel "
			"and Download m1 from TradingView")
		self.toolsact.setMenu(self.toolsmenu)
		tb.addAction(self.toolsact)
		w = tb.widgetForAction(self.toolsact)
		if w is not None:
			w.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
		self.journaltb = tb
		look.toolbar(tb)
		self.addToolBar(tb)
		self.setbuttonstyle(self.buttonstyle())

	def showeditbar(self, on, trade=None):
		"""a trade of RoadBook is edited (on), number trade, or no longer"""
		self.stopeditact.setEnabled(on)
		if on:
			self.statusBar().showMessage(f"Editing trade #{trade} of RoadBook's import: going to another one there "
				"takes it as it is now", 10000)

	def stopediting(self):
		"""File ▸ Stop Editing for RoadBook"""
		import tradeedit
		ed = getattr(self.host or self, "rbedit", None)
		if ed is not None and (ed.active() or ed.base is not None):
			ed.stop()

	@staticmethod
	def buttonstyle():
		"""how the toolbars show their buttons: "both" (icons and text), "icons" or "text" """
		st = M.settings().value("buttonstyle", "both")
		return st if st in ("both", "icons", "text") else "both"

	def setbuttonstyle(self, style, save=False):
		"""show the buttons of the toolbars with icons and text, icons only or text only"""
		if save:	# every window
			M.settings().setValue("buttonstyle", style)
			for w in QApplication.topLevelWidgets():
				if isinstance(w, M.MainWindow) and w is not self:
					w.setbuttonstyle(style)
		applystyle(self.journaltb, style, (self.toolsact,))
		self.drawbar.setbuttonstyle(style)
		if getattr(self, "indbtn", None) is not None:	# Ind, a button of its own
			self.indbtn.setToolButtonStyle(STYLES.get(style, STYLES["both"]))
		for a in getattr(self, "styleacts", {}).values():
			a.setChecked(a.data() == style)

	def keepfilled(self, m, fill):
		"""menu m of the menu bar filled by fill as what it lists changes, not
		as it opens (util/menufill); a pane's or an inset's are hidden: left empty"""
		if self.host is None:
			menufill.keepfilled(m, fill)

	def mkmenus(self):
		mb = self.menuBar()
		f = mb.addMenu("&File")
		f.aboutToShow.connect(lambda: self.trashact.setChecked(M.trashdropped()))
		f.addAction(self.newwinact)
		f.addAction(self.syncact)
		f.addAction(self.newjournalact)
		f.addAction(self.openact)
		f.addMenu(self.recentmenu)
		f.addAction(self.saveact)
		f.addAction(self.saveasact)
		f.addAction(self.stopeditact)	# while trades of RoadBook are edited
		f.addAction(self.addact)
		f.addAction(self.trashact)
		f.addAction(self.importdataact)
		f.addAction(self.tvdataact)
		f.addAction(self.opsact)
		f.addAction(self.newsact)
		f.addAction(self.addchartact)
		f.addAction(self.captureact)
		f.addAction(self.todataact)
		f.addAction(self.reloadact)
		f.addSeparator()
		f.addAction(self.exportselact)
		f.addAction(self.exportallact)
		f.addAction(self.exportdataact)
		f.addSeparator()
		f.addAction(self.settingsact)
		f.addAction(self.clearcacheact)
		f.addAction(self.quitact)
		e = mb.addMenu("&Edit")
		e.addAction(self.undoact)
		e.addAction(self.redoact)
		e.addAction(self.delact)
		e.addAction(self.selallact)
		e.addSeparator()
		e.addAction(self.delcapact)
		e.addAction(self.askdelact)
		e.addAction(self.copyimgact)
		e.addAction(self.looksact)
		e.addAction(self.scaleact)
		e.addAction(self.cropact)
		e.addAction(self.studyact)
		e.addAction(self.studycapact)
		e.addAction(self.allstudycapact)
		e.addAction(self.capstudiesact)
		e.addAction(self.globalact)
		e.addAction(self.matchact)
		e.addAction(self.matchdayact)
		e.addAction(self.adjustact)
		e.addAction(self.resetprofact)
		e.aboutToShow.connect(lambda: (self.updateclipacts(),
			self.askdelact.setChecked(M.settings().value("askdelete", True) not in (False, "false"))))
		e.addSeparator()
		e.addAction(self.findact)
		e.addAction(self.aliasact)
		e.addAction(self.notesact)
		e.addSeparator()
		e.addAction(self.retagact)
		e.addAction(self.retagallact)
		g = mb.addMenu("&Go")
		for a in (self.firstact, self.prevact, self.nextact, self.todayact, self.weekact):
			g.addAction(a)
		self.bookmarkmenu(mb)
		v = mb.addMenu("&View")
		v.addAction(self.listact)
		v.addAction(self.notespanelact)
		v.addAction(self.dataact)
		self.tfmenu = v.addMenu("&Time Frame")
		self.tfmenu.setEnabled(False)	# in the data view
		v.addAction(self.multitfact)
		self.layoutmenu_ = v.addMenu("Multi-TF &Layout")
		self.layoutmenu_.setToolTip("the charts of the multi-TF view: add, remove and move them, and their columns or rows")
		self.keepfilled(self.layoutmenu_, lambda: self.layoutmenu(self.layoutmenu_))
		v.addAction(self.earlieract)
		v.addAction(self.lateract)
		self.indmenu = v.addMenu("&Indicators")
		self.keepfilled(self.indmenu, self.fillindicators)
		v.addAction(self.studiesact)
		v.addAction(self.sessionsact)
		v.addAction(self.profileact)
		v.addAction(self.swingact)
		v.addAction(self.testeract)
		v.addAction(self.queryact)
		v.addSeparator()
		bm = v.addMenu("Tool&bar")
		grp = QActionGroup(self)
		self.styleacts = {}
		for st, text in (("both", "Icons and Text"), ("icons", "Icons Only"), ("text", "Text Only")):
			a = bm.addAction(text)
			a.setCheckable(True)
			a.setData(st)
			a.setChecked(st == self.buttonstyle())
			grp.addAction(a)
			a.triggered.connect(lambda _=False, st=st: self.setbuttonstyle(st, save=True))
			self.styleacts[st] = a
		v.addSeparator()
		for a in (self.fitact, self.realact, self.zoominact, self.zoomoutact):
			v.addAction(a)
		v.addSeparator()
		tools = v.addMenu("&Draw")
		for a in self.toolacts.values():
			tools.addAction(a)
		v.addSeparator()
		v.addAction(self.osviewact)
		wm = windowmenu(self, self.mainwindow)
		self.winsetmenu = QMenu("Window &Configurations", wm)
		self.winsetmenu.setToolTip("go back to windows saved as they were (where, and what each showed), or save those open")
		self.keepfilled(self.winsetmenu, lambda: self.fillwinsets(self.winsetmenu))
		wm.insertMenu(wm.actions()[2], self.winsetmenu)
		wm.insertSeparator(wm.actions()[3])
		mb.addMenu(wm)
		h = mb.addMenu("&Help")
		guide = h.addAction("DayJournal &User Guide")
		guide.setShortcut(QKeySequence.StandardKey.HelpContents)
		guide.triggered.connect(lambda: showguide("DayJournal", self))
		addtopics(h, "DayJournal")
		import practice
		tutor.addmenu(h, self, TUTORCHECKS, practice)
		keyhelp.install(self, self.view, h)
		about = h.addAction("&About DayJournal")
		about.setMenuRole(QAction.MenuRole.AboutRole)
		about.triggered.connect(self.about)
		if self.host is None:
			menufill.watchbar(mb)
