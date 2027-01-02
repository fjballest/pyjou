# DayJournal design

This is a map of the source for someone about to change it. The
[user manual](MANUAL.md) says what the program does; this says where and
how. DayJournal is written in Python with PySide6 (Qt 6), like
RoadBook, with which it shares the code in `util/`, and uses easyocr for
the OCR. The app is `dayjournal3.app` on macOS.

## The pieces

![The modules and who calls whom](img/dj-modules.svg)

| File | What is in it |
|------|---------------|
| `dj.py` | `main`: starts the window, or the OCR process with `--ocr` |
| `mainwin.py` | `MainWindow`: the window, its widgets, journals opened, windows in sync, and the helpers its parts share (as `M.name`, `import mainwin as M`) |
| `actions.py` | `ActionsMixin`, a part of `MainWindow`: its actions, toolbar and menus |
| `datamode.py` | `DataModeMixin`: the data view, data loaded and imported, the charts drawn, indicators, the strategy tester, queries and swing times |
| `datanav.py` | `DataNavMixin`: moving about a data chart: its view, axes, the margin and cut grips, panning and stepping |
| `chartdraw.py` | `ChartDrawMixin`: the drawings of the data charts, as kept whatever the zoom, and shared with the lower time frames |
| `studies.py` | `StudiesMixin`: the studies of the data charts, drawings labelled to show apart (sessions, trades), picked by the chips of the data list |
| `capture.py` facts | `withfacts`/`readfacts`: what a chart image shows (`chartfacts`, `multifacts` in `panes.py`: symbol, day, tf, trades, marks) kept in a PNG text (`FACTSKEY`), read by `guess`, `captureheader` and RoadBook's `graphocr.djfacts`; `tests/test_owncaptures.py` reads our own charts back with the OCR |
| `studybrowse.py` | `StudyBrowseMixin`, `StudyBrowser`: Browse Objects… on a study's chip and View ▸ Studies…, a form on top listing studies and objects (`objectnodes`, `studynodes`): a click shows one (`showobject`, `selectobject`), ✕ removes it (`removeobject`) |
| `bookmarks.py` | the bookmarks file: `Mark`, `Group`, `parse`/`totext`, `load`/`save`, targets (`datatarget`, `capturetarget`, `querytarget`, `parsetarget`), `groupof` |
| `bookmarkwin.py` | `BookmarksMixin`, `BookmarkBrowser`, `BookmarkDialog`: the Bookmarks menu (`bookmarkmenu`, `fillbookmarks`), Add Bookmark… (`addbookmark`, `bookmarkhere`), going to one (`gotobookmark`), the form to arrange them |
| `globalstudies.py` | `GlobalStudiesMixin`: the global studies, what is drawn on m15 and above, kept by week or month, their chips on week and month rows (show, hide, rename, combine, remove, keep by month or week) |
| `hides.py` | `HidesMixin`: parts of a data chart hidden (Hide Portion), cut out of its drawing |
| `winsets.py` | `WinSetsMixin`: window configurations, the windows open saved under a name and gone back to |
| `panes.py` | `PanesMixin`: the multi-TF view, its panes made, laid out, kept in sync and captured |
| `insets.py` | `InsetsMixin`: Graph In Graph, charts of higher time frames inset on a data chart (Insert HTF Graph), made as panes are (`mkhosted`), kept in sync and drawn into its captures |
| `trades.py` | `TradesMixin`: a trade gone to (from RoadBook or Import Operations), its position drawn, edited and moved |
| `captures.py` | `CapturesMixin`: the captures' drawings, dragging, adding, cut and paste, export, delete and rename |
| `capturelist.py` | `CaptureListMixin`: the list of captures, search, groups, calendar, tags, week matching, notes and OCR |
| `journal.py` | `Journal` and `Entry`: the directory and its month folders (`monthdir`, `tidy`), names and dates, notes, drawings, the tags cache. No widgets |
| `libfiles.py` | the text files of settings for every journal in `~/lib/dayjournal`, edited in Settings ▸ Advanced: `conditions.txt` and `aliases.txt`; `adopt` moves those a journal kept, and what a copy carries in its `lib` folder |
| `saveas.py` | File ▸ Save As…: `save`, a copy of the journal as a folder or as zips of at most a size (`parts`), with what it needs from `~/lib/dayjournal` in its `lib` folder (`writelib`), the indicator runs and backups left out (`SKIPRE`); `SaveAsDialog` |
| `tags.py` | `cleantags`: from OCR text to tags |
| `util/ocr.py` | `readboxes` and `readimage` with easyocr, and `serve`, the loop of the OCR process (shared with RoadBook) |
| `util/ocrworker.py` | `OCRWorker`: runs the OCR process (`SCRIPT` with `--ocr`) with `QProcess` and reads its answers |
| `capture.py` | adding a capture: `guess` (its date from the OCR, its file name and date), `CaptureDialog`, `savecapture` |
| `search.py` | `Search`: parses and evaluates search expressions |
| `util/viewer.py` | `ImageView`: a `QGraphicsView` with the image, the zoom and the drawing tools |
| `util/drawing.py` | the shapes (`LineShape`, `PencilShape`, `CircleShape`, `RectShape`, `ImageShape` (a picture pasted, kept as its PNG), `TextShape`, `FibShape`), the fib level sets, their JSON form, the undo commands and `History` (the undo of each image, kept while the app runs) |
| `weekprof.py` | `profile`: the swings of a week found in its week profile's image; `Profiles`, their cache |
| `weekedit.py` | `ProfileEditor`: adjusting a week profile on its image, with event filters on the view |
| `m15.py` | `Data`: the m15 candles of the journal, imported from CSV and kept in files of at most `MAXFILE` bytes named after their first day (`storeof`, `Data.write`), their trading days and weeks in New York time, profiles and sessions; `exportzip` writes them all, a CSV for each time frame, in a zip that `importfile` takes back (`csvsin`). No widgets |
| `dataview.py` | `Geom` (where a chart puts times and prices), `render` (the chart of a day or week from the candles) and `DataPanel`, the list of the data view; `MainWindow.setdatamode` and `showdata` switch to it |
| `multitf.py` | the multi-TF view: `LAYOUT` (the time frames by column, the hours each shows and the days its continuous chart has each way), `view` (the data row and view of a time frame's pane up to a UTC time) and `dayend`; the panes are `MainWindow`s of their own, made and put in place by `MainWindow.mkpanes`, `showgrid` and `alignpanes` |
| `autofeed.py` | the m1 of TradingView downloaded by itself (at the start and every hour, only with the setting `feedhere`, `here()`; else TradeBar does it), and the news when `newsdue` (`updatenews`): `Feed` runs `fetch` in a thread, which starts `dj.py --feed dir tvsymbol symbol` (`command`, `apart`; `serve` in that process answers a line of JSON) so the window's Python is not kept busy by the download and merge; `locked` holds `~/lib/dayjournal/download.lock` (flock, msvcrt on Windows) so one download or news update writes at a time, among processes |
| `tradebar.py` | TradeBar, a program of its own (`tradebar.app`, second bundle of `dj.spec`, macOS only, `LSUIElement`: no Dock icon): `Helper`, a `QSystemTrayIcon` listening on socket `tradebar` (feed, news, quit); hourly `autofeed.fetch` of the recent journals with auto set, `autofeed.updatenews` when `newsdue`; tells DayJournal `data`/`news` on its socket (`tell`, `link.serve` `TOLD`, `mainwin.bgrequest`); opens DayJournal and RoadBook (`openapp`). DayJournal starts it (`ensure`) unless `autofeed.here()` |
| `rollover.py` | a change of contract of a continuous future: `backadjust(dir, t, delta)` moves, once, everything kept from before UTC time t by delta (the candles of every time frame, the drawings, each shape with the candles of its first point, and the profiles adjusted by hand), drops `moves.txt` and records the roll in `rolls.txt`; `autofeed.get` calls it for each roll `tvfeed.rollsof` finds between the raw and back-adjusted (B-ADJ) download. `dataview.paintrolls` marks them (purple R); `TradesMixin.datalevel`/`reallevel` move a trade's prices to the data's level and back |
| `util/drawbar.py` | `DrawBar`: the toolbar for an `ImageView` (the tools and detach, color, width, undo, redo, delete, copy and the eye of Hide as icons drawn by `glyph`, which also draws the magnifiers of the zoom and the gear), `applystyle` (View ▸ Toolbar), and `IndMenu`, the Ind menu of the data view |
| `news.py` | `News`: the FOMC, CPI, PPI and NFP days, built in and fetched, and the holidays, reckoned from their rules and fetched |
| `indicators.py` | the Pine scripts imported and found in other folders, which are on, their inputs, the background `Runner` and its cache of runs, `overlay` (what they draw on a chart), the settings dialog |
| `indworker.py` | the processes the runs of the indicators are made in: `run` reads the journal's data once per process and runs a chart's scripts; no Qt |
| `util/tvops.py` | the trades of TradingView's CSVs: `read` (a list of trades, or a history of orders, `fromorders`, with their stops and targets), `kind`, `guesszone`, `todict` and `fromdict`; the same file is in RoadBook, where `totrade` makes its trades |
| `settingswin.py` | `SettingsDialog`, DayJournal ▸ Settings: the global settings (the candles' look and the frame of the plot drawn by `ChartItem`, `CANDLELOOK`, applied as `dataview` values by `apply`; toolbar, captures, roadbook, indicator folders), each applied when changed |
| `tradeedit.py` | `Editing`: a trade of RoadBook's import window edited here (goto with `edit`) on one m1 chart, its notes in the notes form; leaving it for another sends it as it is (`edited`) and keeps its drawings; answers RoadBook's `notes` and `finish`; the drawings and view put back as they were |
| `opswin.py` | `OpsWindow`, File ▸ Import Operations: the trades of a CSV, shown in the multi-TF view as they are gone to, with a form for setup (the roadbook's `setups.csv`) and notes; the one selected sent to RoadBook with its capture (`link.torb`), to the roadbook of the setting `roadbook` (`opswin.roadbook`) |
| `pine/` | the Pine interpreter: `parse.py`, `compile.py` (to Python), `runtime.py` (series, built-ins, drawing objects), `feed.py` (bars of every time frame from the journal's data), `draw.py` (a run painted on a chart), `strategy.py` (the broker of strategies) |
| `patterns.py` | when swings and retracements start (`byday`, `byweek`, `bymonth`), `PatternsWindow` (View ▸ Swing Times) and the macro times set in an indicator's source (`MacrosDialog`, `withmacros`) |
| `query.py` | the language of View ▸ Queries: `Candles` (the data in a time frame, resampled from the lowest kept), `Model` (periods, their conditions from what price did in them (`findcond`, from the open, the high and the low in their order and the close, with the thresholds of `conditions.txt`; `zigzag` for the swings), macros (`MACROS`, the killzone :50–:10 ones of ICTlevels), `first`, where price goes past or touches a level, `reject`, where it comes to a level and bounces, `gap`, the RTHOG, NDOG and NWOG as ICTlevels finds them, and `fvglist`, the FVGs of a period in any time frame, with their volume imbalances), `Zone` (a range of prices: a gap, an FVG or a quarter of one), `Run` (a query on each period counted) and `Result` (its table and chart); `expand` puts in the names of `definitions.txt` (`Journal.define` keeps them); `python3 query.py journal query` |
| `qparse.py` | the language of queries read: `tokens` and `Parser`, a recursive descent into the tuples `query.Run` evaluates |
| `link.py` | requests of other programs to show a time (RoadBook's Journal button): `serve` answers `goto` requests on the local socket `dayjournal3` (`util/applink.py`; RoadBook starts DayJournal first when it is not running), `journalfor` finds the recent journal with data of the instrument, `infer` finds the entry, exit, stop and target prices in the candles from the trade's points (`given` takes the ones RoadBook sends instead, when it has them), `MainWindow.addtradeshape` keeps the trade as a `trade` drawing not yet saved, and `markpainter` draws the entry and exit when there are none (`backtest.tradepainter` draws the position otherwise); `mainwin.gotorequest` picks or opens the window and `MainWindow.gototrade` shows the day |
| `querywin.py` | `QueryWindow` (View ▸ Queries and the gear): the query, the saved ones (`queries.txt`), the table and `Chart` (bars, or a grid of shares); a `QCompleter` offers the words of the language as they are typed |
| `backtest.py` | `backtest` (a strategy run on the data), `Report` (its trades and figures) and `TesterWindow` (View ▸ Strategy Tester) |
| `tests/` | headless tests; the OCR is faked |
| `sample.py` | made up candles: the tutorials' practice journal (`practice.py`) and the screenshots' sample |
| `practice.py` | the practice journal of Help ▸ Tutorials (`util/tutor.py`, `doc/TUTORIAL.md`) |
| `doc/mkshots.py` | the screenshots of the README and the manual, taken again from a sample journal it makes up (`sample.write` of `sample.py`, a random walk, as the tutorials' practice journal; `sampleindicators`); `SHOTS` names each one and what takes it |
| `dj.spec` | pyinstaller spec: `dayjournal3.app` on macOS |

`util/` holds the code shared with RoadBook: the same files in both apps,
which must stay the same (`util/README.md` has the rules; `util/check`, run
by `tests/test_util.py`, says when they differ). The apps import them as
the package `util`. What differs goes in the app, through the hooks the
shared files offer, never as an edit for one app.

| `util/` file | What |
|------|------|
| `appconf.py` | settings and data in plain text files in `~/lib` |
| `upath.py` | paths shown as `/u/...`, compared and listed once |
| `applink.py` | the two apps talking: one line per request on a local socket |
| `ocr.py`, `ocrworker.py` | OCR in a process of its own |
| `viewer.py`, `drawing.py`, `drawbar.py` | the image view, the shapes and the drawing toolbar |
| `winlayout.py`, `helpwin.py`, `tvops.py` | the Window menu, the user guide, TradingView's trades |
| `busy.py` | the busy cursor: `busy()` around work that holds the app, `Busy` for work in the background (the OCR); the only code that sets it |

## Talking to RoadBook

`util/applink.py`: a request is one line, a verb and its arguments as a
JSON object (`goto {"instrument": "NASDAQ", "at": ...}`); the answer is one
line, `ok`, `failed` or a JSON object. Each app listens on a socket named
after it (`applink.DJ` is `dayjournal3`, `applink.RB` is `rb3`) and every
app answers `ping`. DayJournal answers `goto`, `notes` and `finish` (`link.serve`); RoadBook
answers `known`, `import`, `open`, `edited` and `notes` (a trade of its import window
edited here, `tradeedit.py`; `goto` with `edit` starts it). When the app asked is not running it
is started (`applink.command`: `open -a rb3` on macOS) and asked once it
listens (`applink.start`, `applink.call`); nothing goes on command lines.

## Data on disk

Everything is in the journal directory, so it can be copied, backed up or
synced as a whole. Journals are looked for as `DayJournal*` in
`journal.tradedirs()`: `/u/trade`, or `~/u/trade`, and when there is no `u`
directory (`UDIRS`), `trade` in the system's documents directory
(`QStandardPaths`) and the documents directory itself. `tradedir()` is where
**Open** starts when there is no journal yet. The recent journals
(`recentjournals`, `addrecent` in `mainwin.py`) leave out the ones in
temporary directories (`istemp`, `TEMPDIRS`), and keep each place once
(`uniqpaths`, symbolic links resolved with `realpath`), shown as `/u/...`
instead of `$HOME/u/...` when both are the same directory (`showpath`).
`upath.py` (the same file as RoadBook's) has these helpers; every path
shown goes through `showpath`, and `Journal` keeps its directory that way.
Journal directories are compared with `samepath`.

Settings live in plain text files in `~/lib`, never in Qt's native place
(a binary plist on macOS) or in dot files. `appconf.py` (the same file in
RoadBook and DayJournal) gives them: `~/lib/roadbook` (RoadBook's, one file of `[section]`s),
`~/lib/dayjournal/settings` (QSettings' ini format, a `name = value` line
each), `~/lib/drawing` for the drawing tools of both, and `~/lib/dayjournal/`
for DayJournal's own data (news fetched, indicators imported). The first
time a settings file is used it takes what Qt had kept natively, so
nothing is lost; old data folders are moved in the same way.

| File | Written by | Contents |
|------|-----------|----------|
| `YYMM/dayYYMMDD[x].png`, `YYMM/dayYYMMDDweekprof.png`, `YYMM/htfYYMMDD[x].png` | you | the images, in the folder of their month (`journal.monthdir`, `capturepath`; `journal.tidy` moves those in the journal itself, as before 4.8, when it loads); those named by a title (`htfTITLE.png`) stay in the journal's own; DayJournal never changes them |
| `<image>.txt` | `Journal.savenotes` | the notes, plain UTF-8 text, next to the image |
| `<image>.drw` | `Journal.savedrawing` | the drawings, JSON (below), next to the image |
| `tags.txt` | `Journal.savecache` | a line `name<TAB>mtime` per image, then a line `<TAB>confidence<TAB>text` per piece of text read (`.pyjou-tags.json` before 3.45, read once and removed) |
| `weekprof.json` | `Profiles.save` | a line per image (`.pyjou-weekprof.json` before 3.45): `{name: {"mtime", "geom": {"px": [[x, y]...], "start", "days", "x0", "x1"}, "points": [[t, v]...], "adjusted"}}`: the profile of each week profile image, in the image and in the week |
| `journal.txt` | `jconf.save` | the journal's settings, `name = value` lines (`journal.json` before 3.45, rewritten when read) |
| `bookmarks.txt` | `bookmarks.save` | the bookmarks, in groups: a group a line, what is in it one tab in; a bookmark `name = data kind day tf study` `name = capture file` or `name = query tf text` (`bookmarks.parsetarget`) |
| `~/lib/dayjournal/aliases.txt` | you, or `Journal.savealiases`, Settings ▸ Advanced | search aliases, `word: alias, alias` per line, `#` comments, for every journal (`libfiles.py`; `libfiles.adopt` moves a journal's own, as before 4.8) |
| `~/lib/dayjournal/conditions.txt` | you, or Settings ▸ Advanced | the thresholds of the conditions of queries, `name = value` lines (`query.CONDHELP`), for every journal, moved in the same way |
| `moves.txt` | `query.daymoves` | the conditions of each day of the data: a line with the thresholds, then `YYYY-MM-DD cond [upaway\|downaway]` |
| `lib/` | `saveas.writelib` (File ▸ Save As…) | in a copy only: `conditions.txt`, `aliases.txt`, `news.txt`, `holidays.txt`, `indicators/` (scripts, `configs/`) and `settings` (the `indicators/` settings but their folders), each taken by `libfiles.adopt` into `~/lib/dayjournal` when there is none there, else left |
| `rolls.txt` | `m15.writerolls` (`rollover.backadjust`) | the changes of contract the data was back-adjusted at: `YYYY-MM-DD HH:MM delta` (UTC, the first candle of the new contract; what the older prices were moved by) per line, `#` comments |

All writes go to a temporary file first and then `os.replace` it, so a
crash never leaves half a file. An empty notes or drawing file is removed
instead of written.

The tags cache keeps the raw OCR text, not the tags, so changing the rules
in `tags.py` takes effect at once without reading the images again. An
image is read again when its modification time changes.

![A journal on disk, the settings and the app data folder](img/dj-disk.svg)

A drawing file:

```json
{"version": 1, "shapes": [
  {"kind": "arrow", "p1": [1167.4, 1307.5], "p2": [1494.3, 1097.3], "color": "#e53935", "width": 3.0},
  {"kind": "circle", "rect": [1400.9, 1004.0, 233.5, 140.1], "color": "#e53935", "width": 3.0},
  {"kind": "pencil", "points": [[10, 20], [12, 24]], "color": "#2e7d32", "width": 3.0},
  {"kind": "text", "pos": [800, 150], "text": "EQH sweep", "color": "#1e63d6", "size": 22}
]}
```

Coordinates are image pixels, so the drawing does not depend on the zoom.
`line` is like `arrow`. A `trade` (`drawing.TradeShape`) has `points`: the
entry, the stop, the target and, when it has one, the exit (`label` is its
name, "Long #7" for a trade from RoadBook); the view's `pricefn` turns its
heights into prices on a data chart for its tags. Unknown kinds are skipped
when reading.

## Names and dates

`journal.parsename` turns a file name into an `Entry` (date, week profile or
not, the extra letter). Weeks start on Monday (`weekstart`). A week profile
dated a Sunday is for the week starting the next day; any other one is for
the week of its date (`Entry.weekmonday`). `Entry.groupday` is the date an
entry is placed at: its own date for a day, the Monday of its week for a
profile. `sortkey`, `groupkeys` (year, month and week groups of the list),
`weekmonth` (the one month a week across two goes in: the one with more
of its days, the first on a tie; `Journal.weekmonths` has it for each
week, made at `load`, and the data list uses it too),
`Journal.weekof` and `Journal.daysof` all build on these. Names starting with `htf`
(`htf220103.png`) are HTF captures (`Entry.htf`): named after their first
day, sorted first, in their own `("h",)` group, and left out of the days,
weeks and calendar. `capture.htfguess` tells them in the add window. An entry's `title`
(shown instead of the date of HTF captures) is the first line of its
notes file, `title = ...`: `splittitle` reads it, `savenotes` writes it
back before the notes, `settitle` changes it. A titled HTF capture is named by `htfstem(title)`
(`htf2022-rangos.png`, `HTFRE`): its `stem` replaces the date (its day is
`TITLEDAY`, after the dated ones), `slot()` is what captures with letters
share, and `splitletters` tells the letter of `htf2022-rangosb.png` from
its title or the plain name being there. `Journal.weeks`
are the Mondays of the weeks with images, and `weekno(monday, first)`
numbers a week in calendar weeks from the first one (1); `fillist` uses
them for the week labels and the count. `MainWindow.collapseto` is the
**m** and **w** buttons.

## The window

`MainWindow` keeps:

- `journal`, the open `Journal`, and `current`, the `Entry` shown;
- `shown`, the entries that pass the search and the Days/Weeks boxes, in
  order. Moving to the previous or next image, the calendar and First/Last
  all go through `shown`;
- `items` and `groups`, the tree items of the list, and `expanded`, the keys
  of the groups open, which survive refilling the list;
- `pending`, the drawings changed and not saved, by image name, and the
  notes typed and not saved, by `NOTESPFX` and the image's name (or
  `notes:m15:kind:date` for a data row); `savenotes` only puts the notes
  shown there (when they differ from the saved ones), and Save
  (`savedrawings`, `writenotes`) writes them.

**New Window** (`newwindow`) makes another `MainWindow` on the same journal,
showing the same image with the same unsaved drawings; the extra windows
are kept in `mainwin.windows` until closed. Windows share nothing in memory:
each has its own `Journal`, and `reload` (run by the directory watcher)
shows notes and drawings that another window saved for the image shown.

`show_(e)` is the one place an image is shown: it keeps the notes typed, ends the
editing of a text box, and loads the image, its notes, tags and drawing
(`drawingof`: the pending one, or the saved one).

`applysearch` recomputes `shown` and refills the list (`fillist`). It runs
when the search text, the Days/Weeks boxes, or the tags change.

The left panel (`left`) and the tags and notes (`bottom`) are hidden and
shown by `showpanel`, kept in the settings (`showlist`, `shownotes`).

The look of the chrome is `util/look.py` (shared with RoadBook, Slate):
slate ink (`look.INK`), one accent blue (`look.ACCENT`) for what is on or
picked, the toolbars' tool buttons in white boxes (`look.toolbar`, used by
`mktoolbar` and `DrawBar`), small keys in one white box (`look.paintkeys`:
`PaneFill`, and the axis buttons, `dataview.paintgrip` with
`BUTTONPAIRS`), the four dots of `PaneHandle` (`look.paintdots`) and the
header strip of a chart (`dataview.paintheader`, `HEADH`). Icons are
`drawbar.glyph`'s Phosphor ones, their duotone layer in the accent
(`phosphor.duotone`); `mkaction` takes a glyph's kind. The panes' frames
are `panes.PANESELECTED`, `PANEJOINED` and `PANEPLAIN`. The candles and the
drawings keep their own colors.

A `QFileSystemWatcher` on the directory calls `reload` a second after a
change: it reads the directory again and shows the current image again only
if its file changed, so saving the notes doesn't reset the drawing or its
undo history.

## OCR

Running easyocr (torch) in a thread of the Qt program deadlocked, and
importing it there is very slow under PySide's import hook. So the OCR runs
in a separate process: `ocrworker.OCRWorker` starts this same program with
`--ocr` (`sys.executable` with `dj.py`, or the app itself when built by
pyinstaller), writes the image paths to its standard input, one per line,
and reads one JSON line per image back: `{"path", "raw", "boxes"}` or
`{"path", "error"}`. `dj.py` handles `--ocr` before importing Qt, and sets
`ocrworker.SCRIPT` to itself. RoadBook uses the same files (`util/`).

`MainWindow.startocr` sends the images whose cache entry is missing or old,
newest first; `tagged` stores each result, saves the cache every few
images, and refreshes the tags and the search. Images asked for while the
process runs wait in `ocrpending`.

`tags.cleantags` keeps the words that look like words: it splits on
punctuation, drops low confidence text, numbers, dates, month and weekday
names, short Spanish and English words, chart chrome (`NOISE`), lowercase
runs without vowels and misread capitals (`PtHOG`), and keeps time frames
such as `m15`.

## Adding captures

`MainWindow` accepts drops of image files (the view and the notes don't,
so they reach the window) and **Add Capture…** picks them with a file dialog;
both end in `addcaptures`. For each file, `CaptureDialog` starts its own
`OCRWorker` on it and shows `capture.guess` at once with the file's date,
then again when the OCR answers, unless the user changed the date or the
week box meanwhile.

`guess` takes the dates in the OCR text (`datesin`: `YY-MM-DD` as the charts
write them, `YYYY-MM-DD`, `D/M/Y`, `14 oct 2026`, `Oct 14`; `mar` is not
taken as March before a number, since it is Tuesday in Spanish), in the
order the OCR found them, and adds the day the file was last changed. The
guess is the last date in the image not after the file's day (charts show
the days before), or the file's day when there is none; but a Sunday found
with the Friday after it wins, as a week profile. `kindof` makes a weekend day a week profile, named
on its Sunday (`weekname`), and any other day a day; picking a date in the
dialog uses it too.

A double click on an image of the list opens the same dialog with
`entry` (`MainWindow.changedate`): it starts with the entry's date and kind,
takes the OCR text from the cache instead of reading the image, and
`newname(..., keep=entry)` keeps the entry's own name when its date and kind
don't change. `Journal.rename` moves the image, its `.txt` and `.drw`
files and its cache entry, refusing to replace any file.

`Journal.newname` gives the name: the plain one for the first capture of a
day (or week profile), then the first letter not in use there, counting
the plain one as `a`, so a removed capture's slot is used again. `savecapture` copies through a temporary file, or
converts to PNG with `QImage`, and never replaces a file. The OCR results
are stored in the tags cache for the new name, so it is not read again.

Cut, copy and paste in the list (`MainWindow.clipcapture` and
`pastecapture`, in the list's context menu) put the journal directory, the
image name and whether it was cut on the system clipboard as JSON, with the
`CLIPMIME` type, so another DayJournal process can paste it too; the
image's file URL goes with it for other programs. `Journal.paste(src,
entry, move)` copies the image, its `.txt` and `.drw` and its cache entry
from journal `src` under `newname` for the entry's date and kind, removing
them from `src` for a cut. A cut is pasted only once (the clipboard is
cleared) and never in its own journal. Clipboard files without that type
go to `addcaptures`.

The list has a row per day (and per week's profiles): `fillist` makes one
item for the captures of a day under a week, with their names, in order,
under `NAMESROLE`, and `items` maps each capture's name to its row. A row
with several captures is drawn by `RowDelegate`: the day, with the
selection only behind it, then a chip per capture (`chiplabel`: its letter,
✎ for notes or drawings), the one shown (`current`) filled, the one cut
gray. `CaptureList.chips(row)` gives the chips' rectangles (the same layout
the delegate uses, the label padded so they line up) and `captureat(pos)`
the capture under the mouse; a press shows that capture (`pick` makes
`listchanged` choose it when the row changes), ←/→ go along the chips, and
tooltips name the chip's capture. `rowentry(row)` is the capture of a row:
the one shown when it is there, else its first, and `listentry` is that of
the current row.

The rows of this list and of the data list keep their ✎ and ¶ under
`MARKSROLE`; the delegates of both add to the label of a closed group those
of the rows under it (`mainwin.closedlabel`).

The list (`CaptureList`) drags its captures with the `DRAGMIME` type (the
journal directory and image name) and the image's file URL. The calendar's
view viewport has `MainWindow` as event filter: a drag of a capture of this
journal (`owndrag`) over a day (`calendardate`, from the cell's row and
column and where the 1st of the month shown is) selects that day, and a
drop calls `movetodate`, which renames it like Change Date does
(`renamecapture`, `Journal.newname`). The window itself ignores its own
drags, so dropping one elsewhere doesn't add it again; other windows and
programs take the file URL.

The list also takes its own drags: `CaptureList.droporder` finds the
chip nearest the pointer in its row and, when it is of the same day and kind,
the order the day's captures get with the one dragged before or after it (by
the half of the chip), drawing a vertical line there (`dropline`, in
`paintEvent`).
The drop calls `MainWindow.reorder`, and `Journal.reorder(names)` renames
them all to the plain name, b, c... in that order, through temporary
`.reorder` names so none is overwritten (and puts them back if a rename
fails), moving their OCR cache too. Drawings not saved and the selection
follow the new names; a clipboard naming a renamed one is cleared. Other
drags on the list (image files) go to the window, which adds them.

Del goes to `MainWindow.delpressed`: from the list's own `dellistact` (the
Edit menu entry has no shortcut, so Del doesn't reach it from the image)
and from the view's `delkey` hook. With the mouse on the list (`mouseon`) it
deletes the capture; else the view deletes its drawings selected (from the
list's Del only when the mouse is on the image), and the list's Del with
nothing there deletes the capture.

`MainWindow.deletecapture` (Del in the list, the context menu, Edit) asks
unless the `askdelete` setting is false, then `Journal.delete(entry)`
removes the image, `.txt`, `.drw` and cache entry; `forget` drops its
unsaved drawing and clears the clipboard if it holds it. The Add Capture
dialog's Replace box makes `savecapture(journal, src, name, replace)` copy
the new image to a temporary file, delete the captures of that day and
kind (`Journal.capturesof`), keeping their notes for the new one, and then
put it in place as the plain name.

## Search

`search.Search` is a small recursive descent parser of `search.GRAMMAR`
(the notation of the grammars is in [Grammars](#grammars)):

```
search := [or]
or     := and ('|' and)*
and    := not+                  # words one after another: all of them
not    := '!' not | '(' or ')' | word
word   := char+                 # char: any but blanks and ! | ( ); * any letters
```

Each word becomes a regex (`wordpattern`): a whole word, ignoring case, with
an optional lowercase final `s` and `*` as any word characters. An entry
matches when the expression is true over its tags, notes and the text of its
drawing (`Entry.drawtext`, made by `journal.shapestext` from the texts and
labels of `journal.TEXTKINDS`). A day or week of the data is an entry made by
`MainWindow.dataentry`, whose `drawtext` is `MainWindow.datawords`: the words of
its charts in every time frame and of the global drawings (week's and month's)
whose first point (`dataview.firsttime`) falls on its days, pending or saved
(`MainWindow.digests`, read through `Data.digest`). A bad expression raises
`ValueError`; the search box shows the message and keeps the last good search.

Aliases: `Journal.load` reads `~/lib/dayjournal/aliases.txt` with `search.parsealiases` into
`Journal.aliases`, `{aliaskey(word): [alias...]}`, where `aliaskey` lowercases
and drops a final `s`. `Search(text, aliases)` makes each word without `*`
a single regex alternating the word and its aliases, each built as a word is
(`wordre`). Lines that don't parse go to `Journal.badaliases`, which the
Aliases dialog reports.

A line of the file is of `search.ALIASGRAMMAR`:

```
line   := [word ':' alias ((',' | ';') alias)*] ['#' text]  # one a line
word   := char+                 # char: any but blanks, : and #
alias  := (any character but , ; and #)+  # blanks around it dropped
text   := any characters
```

## Windows

`winlayout.py` (the same file in RoadBook and DayJournal; keep them the
same) makes the Window menu (`windowmenu`). `windows()` are the visible
top level windows of kind Window or Dialog (not tool windows, so not the
floating draw bar or docks), sorted by their place on the screen with the
active one first. The layouts in `ALL` take the screen rectangle and the
number of windows and return a rectangle for each (`grid`, `split`,
`mainleft`, `maintop`, `cascade`); those in `ONE` place the active window
alone. `place` sets a window's frame on its rectangle and moves it back on
the screen when its minimum size is larger. `narrow` lets push buttons
shrink to their text, so the windows fit those rectangles.
`MainWindow.mkmenus` adds it, and `dupicon` paints the New Window icon.
`spotof` and `putspot` keep and restore where a window is: its screen
(by name), its frame relative to that screen, maximized or full screen.

`winsets.py` (`WinSetsMixin`) saves the windows open as a window
configuration (`winconf`: each window's `winstate`, the main one first,
plus Pages/Continuous and the multi-TF layout) with `named.py`, and goes
back to one (`usewinset`): New Window ones closed (`closechildren`), the
main one set with `applystate` (through `showview`), the others made with
`mkchild` (as New Window does) and set the same way. `PLAIN` is built in
(`plainwindow`). `named.fillmenu` takes a `rename` for a Rename submenu.
Quitting keeps the windows open (`savelastwinset`, `winconf(True)`: the
newest day or capture as `LASTDAY`, from `shownkeys`) in the settings
(`LASTKEY`) while a configuration other than `PLAIN` is in use, and
`dj.py` makes them again at start (`reopenwinset`, `applywinconf`, which
`usewinset` uses too). They are kept before any window closes, by
`quitall` (File ▸ Quit); `QuitWatch` makes any other quit of the app (its
Quit event: the Dock's Quit, logging out, mkprj) with `quitall` too.
`quitsaved` stops the main window's `closeEvent` keeping them again,
until `quitall` sees a window stay (`unquit`): a question while closing
(drawings not saved) runs the event loop, so it can't end on a timer.
Closing the main window alone keeps those still open. Each window's
state has its own multi-TF layout (a New Window can have that view);
`layoutof` reads files from before, whose one layout was the main
window's, taking the layout named there for another window.

## Drawing

`ImageView` puts the image in a `QGraphicsScene` as a `QGraphicsPixmapItem`
at z 0, and each drawing as an item above it, all in image coordinates.
Zooming changes only the view transform. `viewportEvent` takes the
trackpad gestures: a two finger double tap (`SmartZoomNativeGesture`) steps
the zoom (`zoomstep`: in, in again, fit) and pinching zooms. Double clicks
on the image step it too when `dclickzoom`, which DayJournal turns off.

The crosshair is `ImageView.cross`, the scene point under the mouse
(`crossat` gives None when it is off, out of the image, while drawing, with
a button down or while a text is edited); mouse moves, scrolls and zooms set
it, `drawForeground` draws the two lines across `sceneRect` with a cosmetic
white pen in difference mode, so they show on any chart, and `setcross`
repaints only the strips they cover. `DrawBar` turns it on for good
(`setcrosshair(True)`). Its **Hide** button (H) calls `togglehidden`:
`setdrawingsshown` sets `hidden` and the items' visibility, `additem` and
undos keep new ones hidden too, and drawing or pasting shows them again;
`hiddenchanged` makes the button say Show or Hide. A double click on a fib
calls `ImageView.editfib`, which asks `fibform` (set by `DrawBar`: a
`FibDialog` with its levels checked) and pushes a `LevelsCmd` for it.
`FibDialog.changed` and `shown` let the fib show the levels while the form
is open (`fibform`'s `show`; the custom form does it for the fibs
selected); they are put back before the `LevelsCmd`, so OK is one undo
step and Cancel leaves nothing. `pickcolor` opens a `QColorDialog` whose
`currentColorChanged` shows the color as it moves, for `ColorButton`, the
rectangle fill and the bar's Color… on the selection.
`renderimage` renders the scene (image and drawings, without the selection)
at the image's size; `copyimage`, `DrawBar`'s **Copy** (⇧⌘C, and Copy Image
in the list menu and Edit menu), puts it on the clipboard. `renderfile`
does the same for an image file and a drawing as saved, in a scene of its
own with no view, for **File ▸ Export**: `MainWindow.export` takes the
entries shown (`shown`) or `selectedentries` (the one current in the list,
or the ones under the group current), and `exportto` writes each to a
deflated zip as `<base>.png`, using `drawingof` so unsaved drawings count,
and the file itself when nothing is drawn.

- The mouse works in gestures (see **Input: gestures** below). The tool
  (`settool`) decides what a press starts: with **select**, what the scene
  does (selecting and moving items, `selectgesture`), and a drag on the
  image pans (`ScrollHandDrag`); with a drawing tool, `drawgesture` makes
  the shape (`newshape`) and draws it: `drawtwo` for lines, arrows,
  ellipses and rectangles (a drag, or a click at each point), `drawfib`,
  `drawtrade`, `drawpencil`. A fib takes more steps (`drawstep`: `drag`,
  then `p2` when the first press was a click, then `right`, following the
  mouse with no button down); the click that sets the right end finishes
  it after the double click interval (`lastclick`), unless a double click
  comes, which takes the lines to the image's right edge (`extend`); the
  right button or Esc drops it (`dropped`, `canceldrawing`). While it is drawn it is `live`, with a dashed line at
  `p2`. Its JSON has `p1`, `p2`, `right`, `extend`, `diagonal` and
  `levels`; level 0 is at `p2` and 1 at `p1`. `DrawBar` keeps the 20 rows
  of the custom form (`FibDialog`: on, text) and its diagonal as JSON in
  `~/lib/drawing` (`appconf.drawsettings`), key `customfibrows`, shared by both
  programs.
- **Input: gestures.** `util/gesture.py` reads the mouse as acme does, in
  one flow of control: idle, a press on an image view (or a mode started
  from a menu: picking, scaling, cropping, Hide Portion, Insert HTF Graph,
  Adjust Profile) starts one gesture, and from then on every mouse event
  and key of that window goes to it alone until it is done. `Router` is
  the app's only event filter for this (`router()`); a gesture is a
  generator that is sent each event and yields whether it took it
  (`PASS` lets it go on), `Wait(ms)` for a double click or a hold
  (`TIMEOUT`), and returns `AGAIN` to give a press back. A press tries
  `ImageView.starters` in order: the app's `prestarters`, `writeclick`,
  `drawgesture`, `copygesture` (cmd), `shiftgesture`, `reshapegesture`,
  the app's `poststarters`, then `selectgesture`; `pressfn` sees every
  press first. Moves into another chart of the window (a pane, the chart
  under a graph in a graph) go to the gesture's view (`onview`); `Track`
  keeps the last point, the modifiers and space held (shift or space keep
  a point straight). While a gesture changes drawings (`keepsimage`) the
  app does not draw the image again; it does once the gesture ends
  (`gestureend`). A new image cancels such a gesture, and ends a mode
  begun from a menu (`endmode`); one moving the chart (a drag panning it,
  its grips) goes on and draws it as it goes. Double clicks and the wheel with no gesture going on,
  and moves with no button (`hoverfn` lights what is under the mouse),
  go as Qt sends them. Point to type, as in acme: a move with no button
  over a view of the active window gives it the focus (`pointedat`), and
  a key goes to the view under the mouse in whatever window is on top
  there (`keyatmouse`, the router's `idlekey`, on `viewat`, the view on
  top), that window made the active one; not while a box is typed in, a
  text box written, or a menu or dialog is up (`typingfree`), nor the
  menus' shortcuts. Space shows the tools of the view under the mouse, so
  the tool picked is its own (`QuickBar.picked`), never that of the view
  that had the focus; with no view under the mouse, the one with the
  focus shows its tools there. The view with the focus is the current
  one: `focusfn` tells the app (DayJournal selects that pane of the
  multi-TF view, `panefocus`; its frame no longer marks it, the border
  does).
  A press taken by a gesture gives its view the focus, as Qt would
  (`Router.start`). The view getting the input, the one a gesture is going
  on in, else the one with the focus in the active window (`getsinput`),
  has a thin border of the accent color, half seen (`inputframe`, set by
  DayJournal for all its charts; `INPUTFRAME`, `INPUTALPHA`), drawn again
  as the focus, the active window or the gesture changes (`gesture.shown`).
- `DrawBar.detach` moves the bar into a `FloatBar`, a tool window that
  stays on top, remembering where it was (the `QMainWindow` toolbar area,
  or the layout and index); `attach`, or closing the window, puts it
  back. Undo and redo are added to the main window so their keys still
  work.
- Each change is a `QUndoCommand` on the view's `QUndoStack`: `AddCmd`,
  `DeleteCmd`, `MoveCmd` (made on release from the positions at the press),
  `GeomCmd` (a reshape: boxes have their corners and then the middle of
  their sides, `reshaped`; the shapes but pencil and text have `handles()`, in
  scene points, `geom()`/`setgeom()` and `movehandle(i, p, start)`; the view
  draws the handles of the items selected in `drawForeground`, in pixels,
  `handleat` finds the one pressed: on a press, also within `GRAB` pixels of
  a point of any drawing, selected or not, or on the line of a level of a
  position or inside its stop or target zone, `TradeShape.levelat`, whose
  point then keeps its x, `reshapex` (as does a stop or target point
  grabbed within `GRAB`);
  `reshaping` holds it while dragged),
  `TextCmd`, `StyleCmd`, `LevelsCmd` (fib levels) and `PropsCmd` (a
  rectangle's fill, middle line and label and their colors, set in
  `RectDialog`, opened by a double click on it, or by a preset of
  `drawing.RECTSETS`, picked in the Rect menu of `DrawBar` and kept in
  `ImageView.rectpreset` for the next rectangles). Commands made after the fact (the shape is
  already drawn) skip their first `redo`.
- Text boxes have a `style` (normal, bold, slant, boldslant), a `border`
  and a `bg` color ("" for none); old files without them stay framed on
  white. `drawing.TEXTSETS` holds the built-in looks (note, plain,
  bigblue), shown in the Text menu of `DrawBar` (`BUILTINLOOKS`); new
  text boxes take `presets["text"]`. `TextDialog` edits one (Look… in
  its right click menu) and saves it by name like the other looks.
- An extended line (`LineShape.extend`, lines only) keeps its two points;
  `drawn()` is the line clipped to the image (in item coordinates), used to
  paint it, pick it and bound it, and it sends geometry changes so a move
  updates its bounds. With a label and `align` left or right (`endlabel`),
  `endlabelrect` puts it at that end (top or bottom when `vertical`) and
  `drawn` clips the line short of it. `extend` is one of `EXTENDS`
  (before, after, across; `extendside` reads an old `true` as across), and
  `stops` (points, from **End Extension Here**, `ImageView.endmenu`) cut
  it short on their side; a fib's first stop cuts its lines (`FibShape.xs`).
  `dataview.timespan` ends a drawing's times at its stops.
- `ImageView.copydrawings` puts the `todict` of the drawings selected on
  the clipboard as `DRAWMIME`; `pastedrawings` adds them with `fromdict`,
  centered under the mouse, as one undo macro. `event` takes the copy and
  paste `ShortcutOverride` first when there is something to copy or paste,
  so the window's shortcuts don't get them.
- Sets saved by name: the custom fib levels (`FibDialog`'s Name, `savefib`,
  `savedfibs`) and the look of rectangles, lines, arrows and circles (the
  Save as field `namerow` adds to `RectDialog` and `ShapeDialog`; the view
  emits `shapesaved(kind, name, preset)` and `DrawBar.shapesaved` keeps the
  `SHAPEKEYS` of it with `saveshape`), as JSON under `savedfibs`,
  `savedrects`, `savedlines`, `savedarrows` and `savedcircles` in
  `~/lib/drawing` (`appconf.drawsettings`). `mkfibmenu` and `mkshapemenu(kind)`
  rebuild the menus after them; picking one calls `ImageView.setpreset(kind,
  preset)` (`presets`, used when the next shape of that kind is made, and
  applied to the ones selected). `SavedDialog` (Edit Saved…) edits
  (`DrawBar.editpreset`: the `FibDialog`, or the shape's form on a
  stand-in shape, with no name row), renames and removes them (saved
  ones are kept sorted by `viewer.namekey`; the name rows are `NameBox`es);
  a name in the menu, given in a form or a rename, replaces that one if
  the user says so (`askreplace`; a built-in one is replaced as edited,
  `keepfib`, `shapesaved`), and only Plain and Custom can't be used. The
  one in use is drawn as edited. The
  built-in sets are listed first and can be edited as well: what changed
  of them is kept apart (`edited`, `setedited`: `editedfibs`,
  `editedrects`) and `builtinsets` lays it over `FIBSETS` and `RECTSETS`;
  Remove drops the change. **Edit All…** (`SavedDialog.editall`) edits as
  Edit does and keeps `(old, new)` in `applied`; on OK `editsaved` calls
  `ImageView.applylook` on the views of `DrawBar.viewsfn` (DayJournal's:
  every pane), which gives `new` to the drawings that have all of `old`
  (`haslook`), in one undo step, and `DrawBar.relookfn` (DayJournal's
  `relookall`: the journal's directory; RoadBook's: its graphs'), which
  rewrites the drawing files with it (`drawing.relookfiles`, `relook`)
  and the drawings not saved yet. A fib set may keep `width`, `dash` and `color`
  (`fibpreset`, `fibstyle`), which `ImageView.fibstyle` uses for the next
  fibs and `applyfib` gives the ones selected.
  Edit Looks (`DrawBar.looksact`, in the window's Edit menu) opens
  `LooksDialog`: a tree of `LOOKKINDS` and their looks (`looknames`),
  checkable with tristate parents, and the `LOOKFIELDS` rows, a check and a
  value each; `DrawBar.applylooks` gives each look checked the changes its
  kind keeps (`changedlook`, `lookkeys`), saved or `edited`, and with
  the drawings box calls `relookdrawings` with only the fields checked,
  for the drawings made with each look (`lookmark`: its label, a fib's
  levels, else all of it) or, for a kind checked whole (`kinds`), for
  every drawing of it (an empty look matches all). Apply and OK emit
  `applied`.
  The context menu of a drawing (`ImageView.contextMenuEvent`) is filled by
  `DrawBar.presetmenu`, set as `view.presetmenu`: the fib sets or the looks
  of its kind, applied by `applyfib` or `applypreset` to it and the others
  of its kind selected, without changing what the bar draws next. A fib's
  `from2` (the **From 2** box) starts its lines at `p2` (`FibShape.start`);
  it goes with its levels and diagonal everywhere (`LevelsCmd`, the custom
  rows, the sets saved). The form of a fib drawn (`fibform`'s `style`)
  also asks for its look (`FibShape.LOOK`: width, dash, color, label size,
  `labelat`, left or right, and text `style`), a `PropsCmd` in the same undo step, and
  for a fib drawn its `extend` (a `GeomCmd`);
  `RectDialog` asks for the border's width and dash too.
- Every shape but the text boxes has a `dash` (solid, dash, dot); lines,
  arrows, circles and rectangles a `label` with its `size`, `style`
  (`TEXTSTYLES`, `LABELSTYLE` bold when kept without one; fibs' levels
  normal, `FibShape.STYLE`; `textfont`, `labelfont`) and
  `labelcolor`, placed by `labelrect` (lines and circles also by `valign`
  and `align`; a label past the right end is kept on the image by
  `inscene`, and `clipout` keeps the line from crossing it). `PROPS` lists
  what `setprops` changes; `PropsCmd` undoes it. A double click on a line,
  arrow, circle or rectangle calls `ImageView.editshape`, which opens
  `ShapeDialog` or `RectDialog` and applies their `changed` at once,
  putting it back on Cancel. The bar's style and text size apply through
  `setselprops` to what is selected, in one undo step; **Clear** is a
  `DeleteCmd` of every shape. The fib numbers go past the end of each line,
  and lines taken to the edge stop short to leave them room (`xs`).
- A text box is edited in place; `TextShape.endedit` (Esc, a click
  outside, the focus lost) calls `ImageView.textedited`, which makes the
  undo step, or removes it if empty. Not being written, it takes the mouse
  as any `QGraphicsItem` (a text item's own handling dropped the
  selection on the click after a double click). A double click on it
  calls `editshape` (`TextDialog`); the button held `TEXTHOLDMS` on it
  selected (`textat`, held `TEXTHOLDMS` in `selectgesture`) starts writing there
  (`TextShape.startedit(at)`); while writing, `writeclick` moves the caret
  to a click in it (`movecaret`), even over another drawing, or ends it.
  A plain click on drawings that overlap picks the next under it
  (`nextunder`, `cyclenext`). The context menu starts with `infofn`'s
  lines, greyed (DayJournal's `drawinginfo`: study, time frame drawn on). Qt's blinking caret is off (`cursorWidth`
  0): `paint` draws its own, always, at `caretrect`. The forms share
  `textrows`, the rows of the text's size and style.
- Every drawing made (drawn, pasted, copied, Mark Time/Price) goes in
  through `ImageView.pushadd`, which shows it to `addedfn` first (on a
  DayJournal data chart, `newdrawn`, which puts it in a study).
- Keys on the view: Del deletes, Esc deselects, S/P/L/A/C/R/T/F pick the tool,
  and the arrows, Home, End (`navkeys`) are sent as `navigate` to the window,
  unless a text box is being edited. DayJournal sets its own `navkeys`
  (`mainwin.NAVKEYS`: ↑/↓ prev/next, ←/→ `climb` up and down day, week,
  HTF, I the indicators). A number typed, letters after it and Return
  go to `typedkey` (`ImageView.typekey`; DayJournal's `typedtf` changes
  the time frame, the time at the mouse kept); the tools at the mouse
  hand those keys to the view (`QuickBar.keyPressEvent`).
- `drawchanged` is emitted on every undo stack change. The window then
  compares `drawingdata()` with the saved drawing and keeps it in `pending`
  if they differ; the title says *(unsaved)* while `pending` has anything.
  **Save** writes them all (`savedrawings`); quitting or opening another
  journal asks first (`keepdrawings`).

The undo stack is cleared when another image is shown, so undo is per image
and per visit.

## Tests

```
for t in tests/test_*.py; do QT_QPA_PLATFORM=offscreen python3 $t || echo FAILED $t; done
```

Each file is a script that prints `ok` and what it checked, and exits with
an error at the first check that fails. `test_journal`, `test_drawing`,
`test_capture`, `test_clip`, `test_panels`, `test_window`, `test_layout`,
`test_weekprof` and `test_toolbar` are the captures and the toolbars; `test_m15`, `test_periods`,
`test_scale`, `test_v3`, `test_v33` and `test_fill` the data view;
`test_news` and `test_holidays` the news and holidays; `test_pine`,
`test_indmenu` and `test_quit` the indicators; `test_patterns` the swing
times and macro times; `test_strategy` the broker and the Strategy Tester.
`test_grammars` that the documents show the grammars of the code
([Grammars](#grammars)).
`test_strategy` also runs ICTScalp strategy when `ICTSCALP` names its
source.

`tests/sandbox.py` makes them keep their settings in files of their own
(`appconf.LIBDIR` set to a temporary folder), never the user's `~/lib`.

They run without a display and without easyocr: `ocrworker.ocrcommand` is
replaced by a small script that answers with made up text. `python3 util/ocr.py
image.png` prints what the real OCR reads in an image, to tune `tags.py`.

## Building

`pyinstaller --noconfirm dj.spec` makes `dist/dayjournal3.app` on macOS (and
`dist/dj` elsewhere). The workflow in `.github/workflows` builds it on
GitHub for the three systems. The OCR models are not bundled: easyocr keeps
them in `~/.EasyOCR` and downloads them the first time.

`version.py` holds the version that About shows; the release workflow
writes the tag it builds there. Fixes bump the third number (2.0.1), new
features the second (2.1).

`bin/releaseprj v2.7 notes.md` makes a release from master: it writes the
version to `version.py` and pushes it, runs the workflow and waits for it,
checks the three downloads and sets the release notes from `notes.md`,
adding the paragraph on what each download holds. `-n` only checks that the
release can be made, `-i` then installs it on macOS with `bin/mkprj`, and
`-s v2.6.1` removes the downloads of the release it fixes. `bin/mkprj` builds
the app and installs it in /Applications; `bin/syncprj` pulls and pushes, then
installs (`-r v2.7 notes.md` also releases). The scripts in `bin/` are copies of
the canonical ones in `~/bin`, the same in both repositories, and
`bin/README.md` describes them; they find what to build and release on
their own, and use only `gh api` for GitHub. A file `guide` at the top is
for personal notes and is ignored by git.

The PDFs next to these documents are made with `bin/md2pdf` (a copy of the generic
one in `~/bin`), run in the top directory.

In the PDFs, a code span naming a file or a def, class or global of the
source links to it as an acme address relative to the PDF
(`../journal.py:/^def.monthdir[(]/`, with `.` for each space, as apdf
cuts a link at a space): B3 on it in apdf opens the source there. A name
defined in several files needs its file named in the same paragraph or
table row, or written as `module.name` or `Class.name`.

## Where to change things

| To | Change |
|----|--------|
| accept other image names | `NAMERE` and `parsename` in `journal.py`, `capturename` |
| find other ways of writing dates | `datesin` in `capture.py` |
| keep or drop other words as tags | `tags.py` (`NOISE`, `STOP`, `isword`) |
| change how searches match | `search.py` (`wordpattern`, the parser) |
| add a kind of drawing | a shape class with `todict`, `setend`, `small` and `setstyle` in `drawing.py`, `fromdict`, the tool in `ImageView.newshape` (and a gesture to draw it, see `drawgesture`) and `drawbar.TOOLS` |
| add a menu entry | `MainWindow.mkactions` and `mkmenus` |
| support more of Pine | `parse.py` (syntax), `compile.py` (statements), `runtime.builtins` (functions, constants, variables), `strategy.builtins` |
| change how orders fill | `strategy.Broker.candle`, `triggers`, `gaps` |
| add a figure to the tester | `backtest.Report.stats` |
| add a way to group the trades | `backtest.BYKINDS`, `periodof`, `periodsort`, `periodlabel` |
| change the list groups | `journal.groupkeys` and `MainWindow.initialgroups` |

## Scaling a panel

`ImageView.startscale(done)` (Edit ▸ Scale Panel) puts the view in a mode
of its own, `scaler`, which takes the mouse before the tools: a click sets
the split `x`, the next the base `y` and the `side` (left or right of the
split, or `all` when the split is at an edge). The side's rows above the
base go from source row `s` to `t = a*s + b` (`scalemap`). A plain drag in
the side moves it (`b`), and makes the source row under the press the
`anchor`; the wheel (`scalewheel`, 6% a notch) and a shift drag (1% a view
pixel) call `scaleby(k)`, which scales `a` within 0.2–5 and sets `b` so the
anchor stays where it is (`anchorat`; the base when none was dragged yet).
`scaledimage` paints the original (`orig`) with source rows `[0, base)`
drawn at `[b, a*base + b)` cut to `[0, base)`, the rest filled with the
color of the side's top left pixel; the pixmap shown follows (`showscaled`).
`drawscaler` draws the split and base (blue, dashed) and, in difference
mode, a white line across the whole image at the anchor while dragging, or
at the mouse. A double click (`scaledouble`) ends: with nothing changed it just ends,
else `done(img, a, side)` runs: `MainWindow.panelscaled` asks, writes the
PNG over the capture when told yes, with the drawings mapped too
(`scaledrawing`, `mapdrawing`: the points of the shapes on that side above
the base go through the same map) and saved, and calls `endscale(keep)`, which puts
the original back otherwise. `hint` tells the window what to do next, for
the status bar. Esc or the right button cancel (`cancelscale`).

## Cropping a panel

`ImageView.startcrop(done)` (Edit ▸ Crop Panel, and the gear's menu, as
Scale Panel) puts the view in another mode of its own, `cropper`, which
takes the mouse like `scaler` does: `{"rect", "drag", "done"}`. A press
(`croppress`) near an edge or corner of the rectangle (`cropedges`, within
`CROPREACH` screen pixels) drags those edges, inside it moves it, elsewhere
starts a new one; `cropmove` sets the cursor from `CROPCURSORS` and keeps
the move inside the image. A release with a rectangle under `CROPMIN`
pixels was a click: no rectangle. `drawcropper` dims what is cut. A double
click or Return (`cropdone`) calls `done(croprect())`, the rectangle in
image pixels, unless there is none or it is the whole image;
`MainWindow.panelcropped` asks, cuts the pixmap, moves the drawings by the
rectangle's top left (`movedrawing`: every point of every shape) and writes
both through `replacecapture`, as `panelscaled` does, then `endcrop`.

## The user guide

`helpwin.py` (the same in RoadBook) shows `doc/MANUAL.md` (`guidepath`:
next to the program, or in the bundle, where the spec's `datas` puts it) in
`HelpWindow`, opened by Help ▸ User Guide (`showguide`, one window per
application, not owned by the main window). `sections` splits the markdown
at its headings for the contents tree; a search keeps the sections whose
text, without markup, has every word, marks every place found
(`setExtraSelections`) and goes through them with `QTextBrowser.find`.
`GuideView.loadResource` shrinks the pictures to fit, and links to
`#anchors` go to their section (`slug`). `addtopics` adds Help ▸ Guide
Topics, an entry per section (levels 2 and 3, `guidetopics`) calling
`gotosection`. On macOS `registerhelpsearch` registers a
`NSUserInterfaceItemSearching` handler (PyObjC, `pyobjc-framework-Cocoa`;
skipped without it), so the Help menu's search box lists the sections that
have the words typed under Help Topics, opens one with `gotosection`, and
Show All Help Topics opens the guide with that search.


## Tutorials

`util/tutor.py` (the same in RoadBook) runs the lessons of Help ▸
Tutorials on the real window. The lessons are data, `doc/TUTORIAL.md`
(`docpath` finds it as `guidepath` finds the guide, and the spec's
`datas` bundles it): a `##` section per lesson, a `###` one per step,
and `@` lines in a small notation read by `parse` and `directive`:
`@do` an action (by its text) or a button, `@point` a widget (an
attribute of the window, dotted, or `Class.attr` of another window
shown), `@wait` a window shown or gone, or a check of the app true or
changed, and `@practice` for a lesson meant for the practice journal.
The checks are the app's, `TUTORCHECKS` in `actions.py`: small functions of the window, so
the tutor knows nothing of the app.

`Tutor` is a tool window that stays on top. `go` shows a step:
`hint` says where its action is (`buttonof`, `menupath`, its keys),
`waitfor` connects to its actions' `triggered` (or a button's
`clicked`), and `poll`, every `POLL` ms, sees whether the wait is over,
keeps the `Ring` (a frameless window the mouse goes through) on the
widget meant, connects to a window's button once it is shown, and
`overmodal` makes the tutor the child of a modal dialog while it is up
(else the dialog blocks it), and its own again when the dialog hides.
A step done shows ✓ and goes on after `DONEWAIT`. `addmenu` makes Help
▸ Tutorials. `tests/test_tutorial.py` checks with `problems` that every
action, attribute and check the lessons name is there, so renaming a
button or a menu entry fails the test rather than a lesson.

`practice.py` makes the practice journal with `sample.write`
(`sample.py`, the sample of `doc/mkshots.py` too: m1 `candles` of a
random walk, wilder in the sessions (`VOL`), and their m15) for the last
`WEEKS`, in `DayJournalPractice` in the temporary directory
(`upath.istemp`, so `addrecent` and the window configurations leave it
out). `practice.show` opens it as New Window does (`child`, not in
`windows`), with its list and notes.

## Week profiles

`weekprof.profile(path)` finds the profile of a week in its image, without
knowing the chart's colors:

- `bluelines`: columns mostly blue are the week's line (dashes of 6 pixels
  or more, Sunday 18:00) and the days' (dots, at midnight). Without them
  the week is the whole chart, and its days are spread evenly.
- `candles`: pixels dark, or saturated red or green, between the week's
  line and the end of Friday (0.72 of a day after its midnight, which also
  leaves out the labels at the right). Horizontal runs of 12 pixels or more
  are lines and go; a column's candle is its vertical runs of 9 pixels or
  more, and it is kept only when a neighbour within 12 pixels reaches about
  its high and another about its low, which drops labels and vertical lines.
- `zigzag`: the swings of at least `SWING` (a third) of the week's range,
  from the first candle (its low when the week goes up first) to the last.
- `clean`: turns less than an hour apart go in pairs.

A profile is `[(t, v)]`: `t` in days from Monday 00:00 (Sunday evening is
below 0, Friday 4 to 5), `v` from 0 at the week's low to 1 at its high, so
weeks can be compared. `Profiles.get` finds one when its image is new or
changed (about half a second), and `MainWindow.profsave` saves the cache a
while later, once. `RowDelegate.paintprofile` draws it at the right of the
week profile's row; `sizeHint` makes those rows taller, so the list has no
uniform row heights.

`detect` gives the profile in the image (`px`, with the week's lines that
place it in time) and `points` turns it into `(t, v)`, with `v` from its
lowest point to its highest; `Profiles.adjust` replaces `px` with the one
drawn by hand and marks it `adjusted`, which keeps it when the image
changes.

`weekedit.ProfileEditor` draws `px` over the image with two
`QGraphicsPathItem`s (made again when the view shows the image again, which
clears its scene) and takes the mouse and Esc/Return with event filters on
the view and its viewport, so `util/viewer.py`, shared with RoadBook, knows nothing of
it. Points keep their order in time: a point can't be dragged past its
neighbours. Showing another capture drops the adjusting.

Matching: `similarity(part, full)` samples both every few minutes (and at
their turns) from the later of their starts to the end of `part`, scales
each to 0..1 over that time, and is 1 minus the RMS of the difference.
`matches` sorts the full weeks by it; `MainWindow.matchweek` leaves out the
week itself and the weeks in progress, keeps `matching`, `matchsrc` and
`matchend` for `RowDelegate.paintprofile` (the score, and the red part, by
clipping), and opens a `MatchDialog`; closing it clears them.


## Data structures

![The main data structures and how they feed each other](img/dj-structures.svg)

The captures are files and `Entry` objects (above). Everything else that
is computed works on numpy arrays of candles:

- `m15.Data(dir, tf)` reads the candle files of a time frame (m15 by
  default; `m15.lowtfs(dir)` lists the lower ones there are) into parallel
  arrays: `t` (UTC seconds), `o`, `h`, `l`, `c`, `wall` (the same instant on
  New York's clock) and `dayno`, the trading day of each candle in days since
  1970, where a day runs from 18:00 the day before to 17:00. `days()` and
  `weeks()` are the trading days and the Mondays with candles;
  `periodbars` gives the candles of days, weeks or months. A `Data` has no
  widgets and is shared by the window, the indicators, the swing times and
  the tester; nothing changes it but `add` (an import).
- `dataview.Geom` is a chart: which candles (`bars`), the pixels (`W`×`H`,
  the margins `L R T B`, the plot `pw`×`ph`) and what is shown (`top`, `bot`
  in prices; `t0`, `t1` in hours of the day or days of the week, `vt1` where
  the candles end). `X`, `Y`, `t`, `price` and `tx` go between them. Its own
  width `W0` is 1800 for a day, 2400 for a week and 2000 for days, weeks or
  months; `W` is what it is drawn at.
- `pine.runtime.Series` are the bars a script sees (lists of `t`, `o`, `h`,
  `l`, `c`, `v`, `tc` in milliseconds, and per bar fields for `hour`,
  `dayofweek`…), made by `pine.feed.Feed` from `Data`, resampled and cut at
  the last candle shown (`upto`).
- `pine.Result` is what a run left: the drawing objects alive at the end,
  the plots, the inputs it asked for and, for a strategy, its `Broker`.

## The data view

![Drawing a data chart: from the list to the image view](img/dj-dataview.svg)

The data view shows the candles of the journal (`m15.Data`) instead of a
capture, in the same `ImageView`, so the drawing tools work on it.
`MainWindow.setdatamode` switches the left panel to `DataPanel` (weeks
with their days, in year and month groups, each with its profile) and `showdata(key)`
(`key` is `("d", date)`, `("w", monday)` or `("h", first)`, the HTF row
with all the data, weekly unless D or M is picked) draws the chart. On D, W
and M, `Geom` takes all the candles (`periodbars(n=len(data))`) when
continuous or for `"h"`, the view a window of the usual `PERIODS` count
ending at the day or week picked; `perioddate` is the crosshair's date and
`firstday` the name of a capture made from it:

1. `renderdata` makes a `Geom` for the day or week, the time frame shown
   (`datashowntf`; `getlow` reads the lower time frame data when it is
   under m15), the zoom of that chart asked for (`datazooms[(kind, d,
   tf)]`) and the view's size (`datasize`: the chart has the view's
   pixels, and `render` draws it with the screen's, `dpr`, so the view
   shows it as it is, never scaled; `viewresized` draws it again 250 ms
   after the view changes size). The view drawn is
   `chartview.viewfor`'s (below).
2. `indicators.overlay` gives a painter for what the indicators on in this
   window (`windowind`) draw: the runs cached for that chart, or the last
   ones of it while a `Job` with the runs it needs goes to the `Runner`
   thread (see below). Their `reach`, the furthest time they draw at past
   the last candle, makes room right of it (`chartview.marginfor`, at most
   `MAXMARGIN` of the times shown).
3. `dataview.render` paints the candles, sessions, profile, news and
   holidays (`paintchart`) and the overlay into a `QImage` of `W`×`H`, and
   the view shows it with the chart's drawing.

`chartview.py` holds every rule that moves or cuts the view a chart is
drawn with, in the order they apply, as functions of `Geom`s and of what
the window passes in (no widgets, no settings read there), so a new rule
goes in one place and `tests/test_chartview.py` tests them without a
window:

1. `viewfor(mk, kept, hours, live)`: a view kept is cut to the times the
   chart can move over (`Geom.inlim`: one kept from the continuous view,
   shown in pages), and kept so; with none, or none of its times left, a
   day is shown in the hours of Settings ▸ Data View (`hoursview`); the
   day or week going on (`islive`), out of the multi-TF view, ends at its
   now at the same scale (`liveview`), the room after it the margin.
2. `marginfor(g, share, far, room)`: the share of the grip set by hand,
   else what the indicators draw past the last candle; in the multi-TF
   view and on the day going on, room after the now as in the panes.
3. `tfview` (a change of time frame keeping the candles' width,
   `setdatatf`) and `weekview` (a week from its start, `pickdata`).

`tests/test_fuzzview.py` moves the charts at random as a user does and
checks the view after each move: inside the times it can move over, the
hours of a day, the day going on ending at its now, the margin's share,
the end kept on a change of time frame.

Drawings of a data chart are kept in `m15draw/` in times and prices
(`"space": "tp"`, each point UTC seconds and a price, `TIMEPRICE`):
`keptas` makes them so from the pixels of a chart, `onchart` puts them in
the pixels of the chart shown, whatever its width, zoom, time frame or
the prices its day has come to. Drawings kept before, in pixels of the
whole chart, are read by `fitted`: from the chart they were on (`framed`:
its `frame` and `width` when it says them, else the wider charts of
before, `oldwidth`) to times and prices. Every reader of a drawing to
show or change fits it first, and every writer keeps it so
(`drawchanged`, `keepshared`, `capturemoves`, `addtradeshape`,
`rollover.moved`); `samekept` tells two kept drawings that draw the same. `chartdraw.py` does it: `fromcanon` keeps each
shape as kept next to it as shown, so `tocanon` gives back the one kept
for a shape not changed (one with points in hidden times would move).

Charts share their drawings downwards (`sharedcharts`): the chart of a day
or week in a time frame under D shows those of the same day, of its week
(or of the days of the week) in that time frame and above.
`chartdrawing` moves them onto it by UTC time and price
(`dataview.sharedrawing`, `Geom.utcat`, the inverse of `tx`), each shape
saying its `owner` (the `pending` name of its chart; `ImageView` keeps it
on the item: `ownedshape`, `owneddict`, and `clearall` leaves those).
From a lower time frame (all kinds within `BOTHWAYS`, m1 to m5; from
further down only fibs, lines, boxes and notes, `goesup`, global ones
too in `globalcharts`) fibs, lines and boxes show only
when big enough there (`bigenough`: `MINCANDLES` candles, the part
drawn of an extended one, a fib's levels `MINGAP` pixels apart), lines
and boxes with labels of `LABELSHARE` of them at most (`labelfits`),
boxes with top and bottom within `BOXTICKS` of a price of the candles
across them (`onprices`, `Geom.candleprices`), fibs only with points 1 and 2 on swings there
(`onswings`, `Geom.swingat`, `isswing`: at the high or low of the
highest or lowest candle within `SWINGSIDE` of it, one not under or over
the `SWINGSIDE` candles each side; or the same by the bodies, `bodies`,
for fibs drawn on them). In the multi-TF
view (`chartdraw.panetfs`) a chart takes only those of the time frames
its own is the nearest pane to (`nearesttf`), global ones too, but for
`allpanes` (`sharedshapes(keep=)`). A shape's `upto` (Show up to,
`shownupto`, kept on the item by `KEPTKEYS`) takes it up to that time
frame with none of those rules (nor `reaches`, nor `notesshown`), and
not above; an extended vertical line with it goes on every pane
(`allpanes`). `ImageView.formfn` (`chartdraw.drawingform`) adds Show up
to and Drawn at to a drawing's form (`viewer.addrow`, `fibform(more=)`)
and gives the undo commands (`AttrCmd`; Drawn at by `movecmd`) that
`editshape` and `editfib` push with the rest in one step (`pushall`);
`savelayout` calls `redrawpanes` when the time frames of the panes
change. The magnet (`Geom.snap`) puts a point on the first candle of
the lowest time frame making that price (`Geom.finest`). `sharedshapes` gives the owner's shapes shown, in
order, kept in `datashared`; `keepshared`, from `drawchanged`, gives each
owner back those when they changed (the ones not shown stay as they
were), moved back onto its chart, pending there; `sharedchanged`
redraws the other panes of the multi-TF view that show them
(`reloaddrawing`). Every window on a journal shares one `pending`
(`mainwin.journalpending`, as the panes share their window's; it is
changed in place, never replaced), so `drawchanged` and `savedrawings`
call `otherschanged`, which redraws the other windows on the journal
(`journalwindows`, and their panes) that show those charts
(`showsdrawings`) and their titles; `keepdrawings` asks nothing on a
close while another window stays on the journal. Trade marks (`isshared`) are not shared.

The global studies hold what is drawn on `GLOBALTF` (m15) and above:
`newdrawn` labels it with the one drawn in (`globaldest`, at first
`dataview.GLOBALSTUDY`) and gives it as owner the drawing of its week
(`globalowner`, `weekkey`: key `("gw", Monday)`, one file a time frame,
`gw261130-h4.drw`), or of its month when that study is kept by month there
(`monthkey`: `("g", first day)`, `g261201-h4.drw`), kept in times and
prices. The week or month is only where it is kept: `globalcharts` (`dataview`
and `chartdraw`) gives every week's and month's drawings, drawn on the chart's time
frame or above, whose times (`reach`, `timespan`, cached by file with
`Data.digest`; `Data.drawnof` lists them) reach the chart's
(`Geom.lim`), and `chartdrawing` shows them as shared ones (`sharedshapes`
takes them as kept, with no geometry). `keepshared` gives a month its
first one even when none of its drawings were shown. `StudyCmd` changes
the owner with the study (`studyowner`): out of global, the chart's own;
into it, its month's. **Move Here**, an entry `drawinginfo` gives the
view's `infofn` as `(text, fn)`, makes a drawing of another time frame
one of that shown (`movehere`, `movecmd`, `AttrCmd`, one undo step): global on
`GLOBALTF` and above, else of its chart (day or week) in this time
frame; `keepshared` makes an entry in `datashared` for an owner not
shown yet (`drawnname`). `sharedshapes` shows them with every study,
but for those hidden (`globalshows`, by `globalpick`: all but some, or
only some, of `(key, label)`, as `chartdrawing`'s keep). The mixin
`GlobalStudiesMixin` (`globalstudies.py`) has the rest: `globallabels`
of a week or month, `clickglobal` (click and shift-click, as
`clickstudy`), and `renameglobal`, `combineglobal`, `removeglobal`,
`rescopeglobal` (week to month and back), all by `restudyglobal`, which
takes a study's shapes out of its week's or month's drawings in every time
frame and gives them to a function that puts them where they go (`putglobal`),
not saved yet. The data list draws their chips (`globalchips`,
`DataPanel.globalchipsof`, `DataDelegate.paintglobals`) on week rows (second
line, after the study chips) and month rows; `globalat`, `globalmenu` and
`dropglobal` take the clicks, menu and drags. `drawingstoglobal` (Edit ▸ Drawings to
Global…) moves the drawings made before, once, after a copy of `DRAWDIR`,
by week.
The phone page shows them too (`phone.chartshapes`).

Text boxes of the data charts (`labels.py`, `LabelsMixin`):
`fromcanon` moves each one shown to the place nearest it, within
`CLEARREACH`, that hides no candle (`clearofcandles`, `clearat` on the
candles in view, `candleboxes`); `tocanon` keeps it where it was put,
unless it was moved by hand. A text box, line or box
(`dataview.NOTEKINDS`, `isnote`) can be a note: its `note` is a
list of targets, `{"nid": id}` (a drawing, which gets that `nid`),
`{"swing": [utc, price, side, tf]}` and `{"span": [utc0, utc1]}`, both
kept on the items (`viewer.KEPTKEYS`). **Note for…** in its context
menu (`notemenu`, the view's `menufn`) starts `ImageView.startpick`:
clicks pick drawings or points, a drag a span, a double click or
Return calls `setnote` (`NoteCmd`, one undo step), Esc or the right
button drop it. `dataview.reaches` lets notes past `TEXTREACH`, and
`chartdrawing` keeps a note of a lower time frame only while
`shownote` holds there: its drawings shown (`notesshown`), its swings
still swings (`dataview.isswing`), its spans `NOTECANDLES` candles or
more. While the view waits for points (a drawing tool, picking,
scaling, cropping: `wantspoints`) the cursor is a red cross
(`pointcursor`).

Studies (`studies.py`) are a `study` label on the shapes, kept on the
item as the owner is (`util/viewer.py` `KEPTKEYS`), so the files stay as
they were and old drawings are of none. The window's `datastudy` is
`(key, label)` and holds while that row is shown (`studyshown`; a pane
asks its host). `chartdrawing` shows only that study's own shapes and
shared ones (`studypart`, `instudy`), keeping all of them in `studyall`;
`keepshared` labels the new ones and puts the study's back in their places
(`mergestudy`), so a study shown and left unchanged is the same drawing.
Its undo history is its own (`setimage` key `path#study`). With several
shown (`severalshown`: a tuple, or all the drawings of a row, with studies
or none yet) new drawings go in `drawstudy`, `datadest` `(key, label)`:
`newdrawn` (the view's `addedfn`) puts each in the study of the drawing
nearest it (`neareststudy`, in view, not of other charts), else in the
one drawn in, else in a new one (`newanon`); `followstudy`, after each
`showdata`, takes that of the drawings nearest the middle of the view
(`setdrawstudy` adds it to those shown). `DataPanel.destat`
gives the chip painted `DESTCOLOR`; `studybtntext` the button's
*→ label*. `mergestudy` puts one study into another (`renamestudy` into
it, then `pickstudy`), from `intomenu` on a chip and in the Study menu. The data list
draws the chips (`dataview.studychips`, `DataDelegate.paintchips`) from
`chartstudies`, the saved ones (`Data.studies`, cached by the file's time)
and the pending ones; `DataPanel.eventFilter` takes a click on one and
`picked` carries the study. `opswin` asks for `study` *trade*N in its
requests; `gototrade` sets it, `addtradeshape` labels the position and
`dropposition` keeps what has a study. Removing and renaming a study go
through `restudy` (every time frame's drawing of the row, pending); its
order in the list is `Data.studyorder` (`d261117.studies`). The list's
`eventFilter` tells a click on a chip from a drag (`dropindex`, a line
where it goes) and from the mouse held (`HOLDMS`, `editchip`), takes Del,
and a click on the row's `STUDIESMARK` (`markat`) hides its chips.
`pickstudy` goes to the study's time frame (`tfofstudy`, `studytf`) and
times (`studyspan`, `studytimes`, setting `datazooms`). The **Studies**
box (`STUDIESKEY`) says whether rows show their chips; `chipsflipped` are
the rows a click on ✎ turned the other way (`chipsshown`).
Captures to Studies (`capturestudies`, `studyjobs`) runs the OCR of each
capture in turn through `captureheader`, which ends in a function given,
and `capturemoves`, the part of Data for Capture that puts a capture's
drawings on a day's chart; `capturestudy` makes the captures of studies
(`takecapture`, titled with `Journal.settitle`).

Hidden parts (`hides.py`): kept in the chart's drawing, under
`HIDESKEY` (`"hides"`): `{"from", "to", "hidden", "study"}`, UTC
seconds, `study` when made in one. `charthides` reads them as the
drawings are read (pending, else the file), `shownhides` keeps those of
the study shown, `sethides` puts them in `pending` (`withhides`), and
`drawchanged` keeps them when the shapes change; `samedrawing`,
`Data.savedrawing`, `studiesof` and `restudy` (remove, rename) count
them. `addchart` copies the hidden ones, without study, into the
capture's drawing (`capturedrawing` keeps them through its edits, crops
and scales); `capturemoves` gives them to `capture.axesof` as `hidden`,
which fits the time labels with them out (`dataview.squeezed`, the
same as `Geom.shown`), and puts them on the chart in the study.
`renderdata` sets `Geom.hides`, the hidden ones in `t`; `Geom.X` and `t`
then go through `shown`/`unshown`, which take out the hidden times before
`t`, so everything drawn with them (candles, indicators, drawings) is cut
there; `paintchart` skips the candles hidden and draws the dashed line
(`painthidden`), and `ChartItem` the handles, shades and the part being
picked (`cuts`, `pick`, `painthides`). Hide Portion is a gesture
(`hidestart`, `hidepicking`: the second click, or the right button for
none); `hidehandle`, first of the view's `prestarters`, takes the clicks
on a handle, and `hidemenu` the right button (a pane adds `addhideitem`
to its layout menu).
`Geom.slot()` is the pixels of a candle, with the hidden times out.

Nights (`Geom.squeezenights`, called by `renderdata`'s `mk` and the
phone's `chartpng`): `Geom.gaps` holds `(t0, t1, width)` for each
17:00 to 18:00 between two days of the chart, and for any other
`CLOSEDHOURS` or more between the end of a candle and the start of the
next (`closedtimes`: an early close, a holiday), joined where they
touch (`joinedtimes`), drawn `NIGHTCANDLES` candles wide. `squeezes` merges them with the hidden times (width 0;
a night inside a hidden time is left out), and `shown`/`unshown` squeeze
each by its width, so `X` and `t` still map both ways. A `Geom` is made
without them and `unzoomed` drops them: drawings are kept, and shared,
on the whole chart as before (no file changes), and moved onto the
squeezed one by `fromcanon` as for a zoom (`mapped`). Views stay in `t`;
what goes by pixels works as drawn: the margin (`marginof` of
`drawnspan`, `t1` put back after a night by `squeezenights`), drags and
the wheel (`drawnby`), zooms and the panes moved to a time (`startat`).
`render` squeezes its own `Geom` when the one it is given does.

The wheel on a chart (`wheelzone`) scales the prices near the left and
right edges and the times near the top and bottom and pans elsewhere
(with ⇧ it zooms both); each makes a new view (`Geom.zoomed`,
`zoomedat`). A scroll or drag past the start or end of its day or week
(`Geom.atedge`) adds up in `edgepush`; past `EDGEPUSH` pixels,
`toneighbour` shows the row before or after of the same kind with
`dataview.edgeview`: as many times and prices, at its end or start, around
its candles there. The orange grip at the top (`cutdrag`, `Geom.cutat`,
`paintcut`) keeps in `indcuts[(kind, d)]` the UTC time the indicators run
up to; `Geom.cut` carries it to `indicators.needed`, which cuts `upto`
there. The grip or button under the mouse (`showhot`) shows its
`GRIPTIPS` tooltip and is painted `HOTGROW` bigger (`paintgrip`). In the continuous view (`contact`, the `datacontinuous` setting) `Geom(cont=True)` adds the candles of `CONTN` days or weeks each way (`addsegs`): their wall times moved by a day or a week per step (`segs`, `per`), their real UTC starts in `utcs` for `tx`, `lastend` and `cutat`; `lim` is what the view can move over, and `reanchor` shows the day or week the view's middle went into, the view moved by as many steps. The charts in sync follow one scrolled or zoomed (`followtime`, `follownow`, `showtime`) by its view (`viewspan`), kept nested with it by `keepinside`: the narrower of the two views stays inside the wider, moved the least that does it, `followroom` (`FOLLOWEDGE` of the view, `FOLLOWROOM` candles at least) past the edges of the other when it is the wider, so an HTF chart zoomed out moves none showing a part of it; its prices always put on its candles as a scroll by hand does (`Geom.withcandles`, the candles drawn only, `shownbars`). A pane is grown first to the other's start (`paneto`), and an edge in a closed hour is taken to that of the closed time (`Geom.tof`). Only when it hasn't those times does it go by the middle of the other with `carryview(to, at)`, a pane grown to its day. ⇧ with a scroll always zooms around the mouse, read in the view being made (`pendinggeom`, its margin scaled with it), not the one drawn, so a burst of steps keeps the time under the mouse there. `ImageView.datalike` gives the captures the same wheel zones
(`wheelzone`, `stretch`, `unstretch`), off in the data view. While the chart moves (`datamoved`), indicator runs are not
started and those going on are stopped; one second after the last move
(`QUIET`, `dataquiet`) they run where it went.

## The multi-TF view

The six panes are `MainWindow`s: the window with the list is the m15 one,
and `mkpanes` makes the other five with `MainWindow(host=self)` (no journal
opened, no OCR), embedded as widgets (`Qt.WindowType.Widget`) in
`self.grid`, splitters in the columns of `multitf.LAYOUT`. A pane hides its
menu bar, toolbars, status bar, list, notes and title, loses its shortcuts,
and shares its host's `journal`, `data`, `lowdata` (`getlow`) and `pending`
(so Save writes its drawings, kept under its own time frame by `drawkey`;
its `updatetitle` is its host's). Its draw bar goes into the host's
`drawstack`; `selectpane` (from `panepress`, the `pressfn` of a pane's view;
a shift-click off the drawings joins panes, `joingesture`)
shows the selected one's, gives it the Undo, Redo and Copy Image
shortcuts, and sets the title and tags. `showgrid` puts the grid in the
vertical splitter in place of the view, and the view into the m15 cell
(the host's `datatf` is that of its place meanwhile, `singletf` the one it
had).

A pane's `slot` is its time frame in `LAYOUT`; `slottf(slot)` is the one
picked for it (setting `multitfs`, one per slot in `multitf.tfs()` order).
With the view on, `setdatatf` calls `setpanetf` on the selected pane:
it keeps the pick, sets the pane's `datatf` and `contn` (`multitf.spec`,
which for a time frame not in `LAYOUT` scales the hours of the nearest one)
and aligns the panes again; `selectpane` puts the selected pane's time frame
in the menu and box (`settfs`). `sendcross` keeps the time under the cursor
in the host's `crossat`, which `multititles` shows.

The layout (`multitf.py`) is a tree, `{"tree": node}`: a node is a pane
`[slot, tf]` or a split `{"dir": "h"|"v", "kids", "sizes"}`; the root is a
split (its kids the columns), and the layouts of 3.39 and 3.40 (groups,
orient, flip) are read as trees by `valid`. `_insert` puts a pane beside a
node (in its split when that goes the same way, else the two made a split
of their own); `_take` leaves None in place so paths stay valid until
`_tidy` drops it (its room to a neighbour) and makes splits of one kid
that kid. `moveto(l, slot, target)` takes ("chart", slot, side), ("gap",
path, i) or ("edge", side). `mkpanes` builds a QSplitter per split
(`self.splitws`, path -> splitter; `keepsizes` saves all their sizes).
`PaneHandle` (a box at the top left of each frame, `self.handles`, raised
by `raisehandles`, also in `showgrid` after the window's own chart is put
in) starts a QDrag; `DropOverlay`, over the grid while it lasts, asks
`droptarget` (edges of the view, then the lines between the kids of
splits, deepest first, then the quarter or half of a chart) and draws the
rectangle; `panedrop` applies it. Shift-click on a
viewport keeps `joinsel` (the first one is kept); `canjoin` and `join` join
panes that are kids of one split (the sizes add up).
`m15.parsetf` reads time frames written as TradingView does, and
`m15.needslow(tf)` says whether one needs the low (m1) data: under m15 or
not a multiple of it; `asktf` asks for one (the **Other…** items).

A pane's `contn` (the days each way of `LAYOUT`) makes its charts
continuous (`continuous`, `Geom(contn=)`, `render(contn=)`); `reanchor` is
off in the view, so a pane stays on its day. In the view the charts are
drawn at the size of their pane (`dataheight`, `datasize`: `PANESCALE`
pixels per pixel of it, with `Geom(height=)`, which lets them be narrower
than `MINW`; `mapped` and `unzoomed` take the height into account), the time
axis has fewer labels on a narrow chart, and the h1 and h4 panes leave out
the sessions (`Geom.sessions`, `render(sessions=)`).

`multinow` is the pane's own cut (`indcuts[datakey]`), else the host's
`multiend`, while the view is on; `renderdata`
passes it as `render(upto=)` (`Geom.upto`), and `paintchart` leaves out
the candles starting at or after it and clips the sessions and the profile
there.

`alignpanes(key, end)` puts every pane at `multitf.view` of its time frame
(in `datazooms`), its cut at `end` (`indcuts`, so the indicators run up to
it), and the trade shown in `tradeshown`. The view ends at the now: the
room after it is the margin, `multitf.margin` through `chartview.marginfor` (the share
of the grip, `marginshare`, else `ROOM` of the times shown or the
indicators' reach), so the now is at the grip in every pane; the cut grip
dragged into the margin (`pullcandles`) stretches the view to the candles
it shows. With `multiweek` (a week picked, set in `moved`) the panes of
`multitf.WEEKTFS` (and h4 up) show the week from its Monday
(`view(week=)`, `contn`), and the others keep their span
(`view(hours=)`). A double click on nothing, or Return (`syncpanes`,
`ImageView.enterkey`), sets the other panes' views to show that time
(`Geom.tat`) and price as far across and down, keeping their spans.
Days are tagged with their condition (`MainWindow.findmoves` in
`loaddata`, `query.daymoves`, cached in `moves.txt` with the thresholds
on its first line; `dataentry` adds it); `upaway`/`downaway` (`Model.away`) is a day trending away from 09:30, tagged with the groups it is in (`trendaway`), and `upbig`/`downbig` (`Model.big`, the whole session, `bigtrend`); `chopping` is a consolidation
with `chop` swings and `wicks` of its candles' ranges, matched by
`is consolidation` through `GROUPS`. `pangesture` shows `dataview.candletext` of the candle held down on
(`Geom.barat`), and shades its times (`Geom.barspan`) on the `synccharts` of
lower time frames till let go (`showlower`, `LowerShade`; `lowershade` is the
view's `shadefn`, `drawshade` multiplies `SHADE` over the image, so its white
goes grey and its candles stay; `Geom.spanrect`); Show in Lower TFs
(`addchartitems`) keeps it till the next press (`panepress`, `droplower`); `paintitle` adds the prices of `Geom.lastbar` to the
title. `multiendof(key)` is the end:
`indcuts[key]` (Earlier and Later, `multistep`, or the host's own cut
grip), a while after the exit of `tradeshown` on its day (`tradeend(key,
tf)` for the lowest tf: its minute plus `multitf.after(at, ex, tf)`, a tenth
of the hours of tf, at least three of its candles and an hour, less for long
trades so their entry stays in the pane, at least a quarter of an hour, but
no further than the day's last candle), or the end of the day's last
candle. `alignpanes(key, end, follow=True)`, with no cut set, ends each
pane at its own `tradeend`, kept as its `indcuts` and its `candleends`
(its now, `multinow`, where its candles end). In the view the cut grip of a
pane (`cutdrag`) sets only that pane's `indcuts` (where its indicators
run up to), and its `candleends` too when dragged past them (more
candles; to the left they stay); a double click sets `indcuts` back to
`candleends`; `alignpanes` sets them all again. `moved`
aligns the panes when the host goes to another row (`alignedkey`), and
doesn't move anything from a pane; `peers` adds the panes to the windows
`sendcross` shows the crosshair in. `redrawall` draws the panes too;
`loaddata` drops them (`droppanes`) and makes them again.

A request of RoadBook with `multitf` turns the view on in `gototrade`,
which keeps the trade in `tradeshown` instead of adding its position to
the chart's drawings, and aligns the panes (unless it is a capture of the
trade shown already, `shownfor`, so the panes stay as they were left). One
with `capture`, a path, is answered by `link.serve` only after `handle`
returns: `savemulti` draws each pane again at its size with the
indicators waited for and saves `grid.grab()` there; the answer is `ok` or
`failed`.

`importdata` opens a CSV of trades of TradingView (`tvops.ispositions`, by
its header) in File ▸ Import Operations (`opswin.importoperations`).
`OpsWindow` is a `Qt.Tool` child of the window, so it stays above it. Going
to a row builds a request as RoadBook's (`request`: entry and exit, prices,
stop and target, `multitf`) for `mainwin.gotorequest`; Send to RoadBook,
for the trade shown, calls `savemulti` straight away (otherwise it asks
for it again with `capture`). `savemulti` grabs the panes as they are
painted: it only waits for, or redraws, a pane still loading, so a
capture never brings back the overlay tags of a cleared position or
re-aligns the panes (`positionmoved` keeps `tradeedit` when the position
was deleted, and `gototrade` keeps `tradeshown` and the alignment for a
capture of the trade shown, which `shownfor` matches to the minute,
as RoadBook sends its times: a capture RoadBook asks for itself gets the
view as left too). Then `link.torb` sends `import {"items": [tvops.todict + graph,
setup, notes], "setup", "roadbook"}` on
RoadBook's socket (`rb3`) and reads its answer (`added`, `known`,
`saved`); when it isn't running (`link.rbup`) it starts RoadBook, asks it to
`open` the roadbook picked in
`pickroadbook` (RoadBook's last one, `link.rbdefault` from the `[recent]`
of its settings `~/lib/roadbook`, `appconf.rbrecent`, or another folder), and then sends it;
`link.rbknown` asks which ones it has (`known {"items": [...]}`). With `position` in the request (Import
Operations), `gototrade` gives a trade without stop or target
`link.defaultstops`, selects the pane of the lowest time frame and
`editposition` puts the trade there as a `TradeShape` of its pending
drawing (`tradeedit` is that pane and the label, set before `alignpanes`
so the other panes paint `tradeshown` as `link.markpainter` lines, not
as a position; that pane doesn't paint it). A capture of the trade shown
already leaves all of it as it is, its zooms too (`gototrade` sets
`datazooms` only out of the multi-TF view). `marktrade` adds `LineShape`s
labelled IN/OUT, across and up and down (not in the position's pane),
dashed and 1.5 wide, the ones up and down at `Geom.candlet`, the middle of
the candle of the time; `paintchart` draws no day lines above h1 to each pane's view and keeps them with `drawchanged`;
`dropposition` takes them out with the position (`TRADELINES`). A pane's
drawing always says its width, so `fitted` doesn't take one of the m15
or higher panes for an old wider chart. `TradeShape.axistags` tags the
axes with the entry's and exit's prices and times through `axesfn`
(`MainWindow.chartaxes`, set on the view like `pricefn`).
`takecapture` (the camera) saves `savemulti` (or `addchart`) as a capture. `drawchanged` of that pane calls `positionmoved`, which
reads the stop and target from the shape's points (a move under a pixel
and a half keeps the price), keeps them in `tradeshown` for the other
panes, puts the entry back if it was moved, and tells `OpsWindow.adjusted`,
which keeps them in the operation. `dropposition` takes the shape out
when another trade is shown and when the window is closed (`hideEvent`).
`savemulti` first asks the runs of every pane at once and waits for them,
so they are made in parallel.
`tests/test_multitf.py` checks the layout, the panes, the
selection, the drawings, the crosshair, the time frame of a pane, the
capture through the socket, and Import Operations with a history of
orders and a fake RoadBook.

### Graph In Graph

`insets.py` puts charts of higher time frames on top of the data chart of
a window out of the multi-TF view. **Insert HTF Graph** (`addinsetitems`,
added by `hidemenu` to the chart's menu) starts `insetstart`: while
a gesture, `insetdrag`, drags a `QRubberBand` (`insetpick`); the rectangle
(grown to `INSETMINW` by `INSETMINH`, as a chart is never under 300
pixels, see `Geom`) goes to `insetpicked`, which asks the time frame
(`insettfs`: those above the chart's with data). `mkinset` makes the chart
with `mkhosted` (what `mkpane` uses too: a `MainWindow(host=self)` without
bars or panels) in an `InsetFrame`, a child of the view (so `grab` takes
it): its border moves it and its corner resizes it (its own mouse
events), its × removes it, its tag picks the time frame; the chart sits
in its `clip` widget, put by `fitchart` so that only its plot shows
(`dataview.PLOTMARGINS` out of it), again once `resizetimer` has drawn it
at its new size. Its rectangle is kept as parts of the viewport
(`insetrect`, `keepinsetrect`) and put again on a resize (`placeinsets`).
`aligninset` puts it to end at the chart's now (`multiendof`) with
`alignpane`, as a pane; `pickdata` does it again for the day or week
picked, and `synccharts`/`syncpanes` move the chart and its insets
together, as the panes. `chartfile` (Add Chart as Capture) writes the
chart with the insets painted where they are (`insetsimage`, also the
view's `renderfn` for Copy Image); `savechart` waits for their
indicators too. The multi-TF view, the captures and another journal drop
them (`dropinsets`). `tests/test_insets.py` checks it.

## News and holidays

`news.News` holds the days with news (`{date: [names]}`) and their release
times: the built in ones, those fetched (`fetch`: the Federal Reserve's FOMC
calendar and the BLS's CPI, PPI and NFP schedules, kept in `FETCHED` for
every journal) and a journal's `news.txt`. Holidays are reckoned from their
rules (`holidays(year)`: `observed`, `nth`, `easter`, and `SPECIAL` days),
with the NYSE and Federal Reserve tables fetched (`fetchholidays`,
`FETCHEDHOL`) adding those they name; `HOLIDAYS` maps their names to the
abbreviations of the lists. `names(d)` are the tags of a day (the news, the
holiday's name and `Holiday`), `marks(d, week)` the short text of the
lists, and the calendar colors a holiday red and a news day green
(`markcalendar`). The search sees a data day as an entry with those tags
and its notes (`dataentry`).

## Grammars

The little languages are read by recursive descent parsers, each with its
grammar next to it as `GRAMMAR` (and `ALIASGRAMMAR` in `search.py`),
shown here and in the manual as it is there: `tests/test_grammars.py`
checks they are the same and that the grammar of queries names every word
of the tables of `qparse.py` and `query.py` (`STATS`, `KEYWORDS`, `UNITS`,
`WEEKDAYS`, `SESSIONS`, `CONDS`, `ATTRS`…); change a grammar with its
parser. The grammars are for people: where the parser takes any name and
the evaluator decides what it is (a period, an attribute, a condition), the
grammar has a rule for each kind, with the words it takes. In all of
them `'x'` is the text x, `[a]` is a or nothing, `a*` none or more of a,
`a+` one or more, `a | b` either, `( )` group and `#` starts a comment. Searches are under [Search](#search) and Pine
under [Indicators and Pine](#indicators-and-pine).

Queries (`qparse.py`; `query.py` expands the names of `definitions.txt`
first and evaluates the tree). Since Dec 2026 what is counted is said
(`count days`, `of weeks`: `q["unit"]`, else `unitof` finds it from the
periods named), states follow a period (`asia trending`: `STATES`, read as
`("is", ...)`), and `hour when e` is the time of an event; the tree is the
same as before. `qparse.fromold` writes a query of before in these words,
and the saved queries (`querywin.readqueries`) and definitions
(`query.readdefs`) go through it as they are read:


```
line    := name ':=' [text]     # names text, for the queries after it
         | query
query   := ('count' | 'list') [units] [cond] clause*  # where cond
         | 'share' cond [over] clause*
         | 'dist' value [over] clause*
         | ('avg' | 'median' | 'min' | 'max' | 'sum') number [over] clause*
over    := ('of' | 'for') units  # what it is worked out over
units   := ('day' | 'week' | 'month' | 'year' | 'session' | 'macro') ['s']
clause  := 'by' key [',' key]
         | 'where' cond
         | 'in' span
         | ('on' | 'tf') tf
key     := 'weekday' | 'month' | 'monthname' | 'year' | 'quarter'
         | 'hour' | 'session' | 'macro' | value
span    := 'last' [digits] ('day' | 'week' | 'month' | 'year') ['s']
         | date ['..' date]
date    := yyyy | yyyy '-' mm | yyyy '-' mm '-' dd
tf      := digits | ('m' | 'h') digits | digits ('m' | 'h')  # m5, h1

# periods
period  := unit | weekday | sess | 'session' | 'macro' | monthnm
         | hour | window
         | ('prev' | 'next') [digits] period
         | period '.' period      # mon.asia: the Asia of Monday
unit    := 'year' | 'month' | 'week' | 'day'
weekday := 'mon' | 'tue' | 'wed' | 'thu' | 'fri'
sess    := 'asia' | 'london' | 'nyam' | 'nypm'
monthnm := 'jan' | 'feb' | 'mar' | 'apr' | 'may' | 'jun'
         | 'jul' | 'aug' | 'sep' | 'oct' | 'nov' | 'dec'
hour    := 'h' digits             # h9: 09:00 to 10:00
window  := clock '-' clock        # 08:30-10:00, from 18:00 to 17:00
clock   := h[h] ':' mm | hhmm

# gaps and fair value gaps
zone    := [period '.'] gap
         | period '.' ['last'] ['bull' | 'bear'] 'fvg' [fvgtf]
         | zone '.' ('q1' | 'q2' | 'q3' | 'q4')  # a quarter, from the bottom
gap     := 'rthog' | 'ndog' | 'nwog' | 'premarket'  # premarket: its range
fvgtf   := ['m'] digits | 'h' digits  # fvg5: found on m5 candles

# values
extreme := period '.' ('high' | 'low' | 'limit')  # a price, and when it
                                  # was made; limit: the high or the low
price   := extreme ['.' 'price']
         | period '.' ('open' | 'close' | 'mid' | 'ce' | 'dq' | 'uq')
         | zone '.' ('high' | 'low' | 'limit' | 'ce' | 'mid' | 'dq' | 'uq'
           | 'settle' | 'open')   # settle, open: of a gap
time    := extreme | (period | zone) '.' 'start'
number  := term (('+' | '-') term)*
term    := factor (('*' | '/') factor)*
factor  := digits ['.' digits] | '-' factor | '(' number ')' | price
         | period '.' ('range' | 'move' | 'rel' | 'swings')
         | period '.' ['bull' | 'bear'] 'fvgs' [fvgtf]  # how many
         | zone '.' ('size' | 'range')
         | time '.' ('hour' | 'minute')
         | ('hour' | 'minute') 'when' events  # of the moment the last
value   := number                             # of them happened
         | time '.' ('time' | 'day' | 'session' | 'date')
         | ('time' | 'day' | 'session' | 'date') 'when' events
         | period '.' ('dir' | 'cond' | 'away' | 'big')
         | zone '.' 'dir'         # up, down; of an FVG bull, bear
         | price '.' gap          # where it is in the gap: above,
                                  # q4 (the top quarter)...q1, below

# conditions
cond    := and ('or' and)*
and     := not ('and' not)*
not     := 'not' not | atom
atom    := '(' cond ')'
         | period                 # it has candles
         | period ['not'] state
         | period 'is' ['not'] (condnm | state)
         | value 'is' ['not'] (word | digits | group)  # what it is
         | (number | time) cmp (number | time)
         | price 'inside' (period | zone)
         | events
state   := 'trending' | 'uptrending' | 'downtrending'  # is trend...
         | 'consolidating' | 'ranging'         # is consolidation
         | 'choppy'                            # is chopping
         | 'reversing' | 'upreversing' | 'downreversing'  # is reversal...
         | 'away' | 'upaway' | 'downaway'      # is trendaway...
         | 'big' | 'upbig' | 'downbig'         # is bigtrend...
         | 'up' | 'down'                       # is up, is down
condnm  := 'uptrend' | 'downtrend' | 'upreversal' | 'downreversal'
         | 'consolidation' | 'chopping'  # its condition; consolidation
                                  # is either of these two
         | 'upaway' | 'downaway'          # trending away from its open
         | 'upbig' | 'downbig'            # a big trend
         | 'trend' | 'reversal' | 'trendaway' | 'bigtrend'  # either way
group   := 'trend' | 'reversal' | 'consolidation' | 'trendaway'
         | 'bigtrend'             # either of two, as above
         | 'inside' | 'upper' | 'lower'  # q1-q4, q3-q4, q1-q2
cmp     := '>=' | '<=' | '!=' | '==' | '=' | '>' | '<'
events  := event ('then' step)*  # each after the one before
         | extreme ('then' extreme)+  # the period takes one, then the next
event   := period does
step    := event | does           # by the period before
         | level                  # the same again, to this level
does    := ('takes' | 'soups') extreme
         | ('above' | 'below' | 'closes' ('above' | 'below')
           | 'touches' | 'rejects') price
         | 'fills' zone
level   := price | zone
name    := letter (letter | digit | '_')*  # defined with :=
text    := any characters             # a part of a query

# shorthands
# list day soups x        is  list day where day soups x: a cond after
#                             units starting with what follows a period
#                             (a verb, a state, is) is about them
# day soups asia.limit    is  day soups asia.high or day soups asia.low:
#                             each limit in an atom is the high or the low
# time when day takes asia.limit   the first of them that happened
```

## Indicators and Pine

![Running a Pine script](img/dj-pine.svg)

`indicators.py` is the only code that knows about Pine. The scripts are
the `.txt` or `.pine` files imported into `DIR` (in the app data folder,
for every journal) and those of the folders added
(`folders`; `scripts()` takes the first of a name, in that order). Which are
on is a list in the settings (`indicators/on`), as is each one's inputs
changed from their defaults (`indicators/inputs/<name>`). A window keeps
its own list (`MainWindow.indon`), changed with the Ind menu (`IndMenu`) or
View ▸ Indicators. The key of the time frame in a chart's title
(`dataview.painttfkey`, `tfkeyrect`; `title` says no time frame) is a grip
too: `DataNavMixin.tfkeyclick` pops up the menu of `tfaction`. The key of
the indicators in a chart's title
(`dataview.paintindkey`, its rect left in the `Geom` by `paintitle`) is
one of the grips (`GRIPLOOKS`): `DataNavMixin.indkeydrag` shows the menu
on a click and `DataModeMixin.dragindicators` drags the set on a drag,
as `INDMIME`, the text of `indicators.settext`; the window dropped on
takes it (`takeindicators`, `useset`). Named sets (`indicators.saveset`,
`loadset`, files of `indicators.setsdir()` through `named.py`) are the
same text, picked with `useindset`; `indsetname` is the one the chart
shows, `indsetchanged` the one last picked or saved in the window
(`indsetlast`) when the chart no longer matches it (the * and Save).
`saveindset` gives the new version to the other windows and panes that
picked it (`indsetusers`) and still matched it. The tools at the mouse end with an Ind button through the
`DrawBar.backfn` hook.

`needed(data, low, g, tf, names)` says what a chart needs: a run key per
script (its path and modification time, its inputs, the time frame and the
last candle shown, `upto`, and `candlesto`: the candles up to it, so
candles added later change no key of a day before). `results` returns
the runs in the cache and hands the missing ones as a `Job` to the
`Runner`, which emits `done` as each comes; `cancel` stops them. It
makes each script's run of a job in a process of a `ProcessPoolExecutor`
(spawned, `NPROCS` of them, `Runner.processpool`), the slowest first
(`_seconds`): the run goes as the journal's folder, the lengths of its
data, the time frame, `upto` and the script, and `indworker.run` reads
the data there once (again when its length changes) and returns the
`Result`, pickled back without its bars (`withbars` puts them back).
Every run is kept on disk too, in the journal's `indcache/`
(`indworker.keeprun`, `readrun`; the latest `CACHEFILES`, keyed by the
run key and `codekey`, the Pine runtime's code), so a chart seen before
needs no run, after a restart too; **Clear Indicator Cache** (in the
File menu) forgets them
(`forget`); `cancel` changes a shared `epoch`, which stops the runs going
on (`indworker.Stop`). A job of data that isn't on disk as it is in the
program (`run` gives None), or any when the processes can't be started,
is made in the `Runner`'s thread, one job at a time, the newest of each
chart. `dj.py` calls `multiprocessing.freeze_support` for the app built,
and the tests (scripts not under `if __name__ == "__main__"`, which spawn
would run again) set `indicators.PROCESSES` off, but for
`tests/test_indworker.py`. `compute(job)` builds a
`pine.feed.Feed` (the bars of any time frame from `Data` and the lower
data, cut at `upto`) and calls `pine.run` for each script.

The interpreter (`pine/`):

- `parse.py` reads the source into a tree of tuples (`("if", cond, then,
  else)`, `("call", name, args, kwargs)`…), with Pine's line rules.
- `compile.py` turns the tree into Python source: the top level becomes
  `_bar(_c)`, run once a bar, with the variables as module globals (`var`
  ones kept between bars); the inputs and constants go to `_init(_c)`, run
  once. Functions that keep state (`ta.*` calls, `var`, `x[n]`) take the
  call site's `Ctx` first. `Script` compiles once and caches by the
  source's SHA-1.
- `runtime.py` is what that code runs on: `na` (a float NaN), `Hist` (a
  series' values by bar, for `x[n]`), `Ctx` (a call site's state), the
  `Series` of each time frame, `RT` (the one runtime: the bar, the drawing
  objects with their limits, the plots, the inputs) and the built-ins.
  `request.security` runs the expression on the other time frame's
  `Series` in a context of its own up to the chart bar's time (`_Sec`,
  `_swap`).
- `pine.run` (`_run`) resets `RT`, runs `_init` and then `_bar` for each bar
  (`setbar` sets `open`, `close`, `time`… first), stopping when `stop` is
  set. A run holds `LOCK`, since the runtime is one.
- `draw.py` paints a `Result` on a `Geom` (`Mapper` puts bar indexes and
  times on the chart; with the indicators' cut set, `Mapper.shift` moves
  what is past the run's last bar to past the last candle shown, and
  `MainWindow.dataimage` grows the margin for it the same way).

The subset of Pine `parse.py` reads, `pine.parse.GRAMMAR` (see
[Grammars](#grammars)):

```
script  := stmt*
stmt    := 'import' text            # left out
         | ['export'] 'type' name field+
         | ['export'] ['method'] name '(' [param (',' param)*] ')' '=>' body
         | ('indicator' | 'strategy' | 'library') '(' args ')'
         | simple
field   := ['varip'] type name ['=' expr]
param   := ('simple' | 'series' | 'const')* [type] name ['=' expr]
body    := simple | block           # after => on its line, or under it
simple  := if | for | while | switch | 'break' | 'continue'
         | '[' name (',' name)* ']' ('=' | ':=') value
         | ['var' | 'varip'] ('const' | 'simple' | 'series')* [type] name '=' value
         | expr (':=' | '+=' | '-=' | '*=' | '/=' | '%=') value
         | expr
value   := expr | if | for | while | switch  # a block gives its last value
if      := 'if' expr block ['else' (if | block)]  # else as far in as its if
for     := 'for' name '=' expr 'to' expr ['by' expr] block
         | 'for' (name | '[' name ',' name ']') 'in' expr block
while   := 'while' expr block
switch  := 'switch' [expr] case+
case    := [expr] '=>' body
block   := stmt+        # the lines under, 4 spaces (a tab) further in
type    := 'int' | 'float' | 'bool' | 'string' | 'color'
         | 'line' | 'label' | 'box' | 'table' | 'linefill' | 'polyline'
         | 'chart.point'
         | 'array' '<' type '>' | 'map' '<' type ',' type '>'
         | type '[' ']'            # an array of them
         | name                    # a type of the script
expr    := or ['?' expr ':' expr]
or      := and ('or' and)*
and     := eq ('and' eq)*
eq      := rel (('==' | '!=') rel)*
rel     := add (('<' | '>' | '<=' | '>=') add)*
add     := mul (('+' | '-') mul)*
mul     := unary (('*' | '/' | '%') unary)*
unary   := ('-' | '+' | 'not') unary | postfix
postfix := primary ('.' name | '[' expr ']'
           | ['<' type (',' type)* '>'] '(' args ')')*
args    := [arg (',' arg)*]
arg     := [name '='] expr          # the named ones after the others
primary := number | string | color | 'true' | 'false' | name
         | '(' expr ')' | '[' [expr (',' expr)*] ']'
number  := digits ['.' digits] [('e' | 'E') ['+' | '-'] digits]
string  := '"' char* '"' | "'" char* "'"  # \n \t \\ \" \' escape
color   := '#' rrggbb [aa]          # aa: its opacity
name    := (letter | '_') (letter | digit | '_')*
comment := '//' text                # to the end of the line, anywhere
```

### Measurements of the indicators' runs

Measured on 2026-12-25, before the runs were kept on disk and sent back
without their bars, with a copy of a real journal (117585 m15 candles)
and six scripts on (FVGS+IFVG+OTE4, ICTday, NWOGs and NDOGs on 20000
bars, RTHOGs, ICTcotas):

| chart, a week | the six scripts | sent back pickled |
|---|---|---|
| m15 | 3.5 s (FVGS 1.06, NWOGs 0.66, NDOGs 0.64, ICTday 0.54, RTHOGs 0.32, ICTcotas 0.28) | about 7 MB |
| h1 | 2.8 s | about 7 MB |
| h4 | 1.8 s | about 4.8 MB |

Most of what was sent back was `Result.S`, the bars, which the program
has: RTHOGs on h4 drew nothing and sent 420 KB. Since a run's key has
`upto`, a chart runs again from its first bar whenever the last candle
shown changes. All six scripts look at the last bar
(`barstate.islast`, `last_bar_index`, `barstate.isrealtime`), so a run
up to now does not tell what a chart cut earlier shows. Keeping the
scripts' state in the processes at the end of each day would let a chart
up to a day run at most a day of bars, about 92 on m15: tens of ms
instead of 3.5 s.

## Strategies

`pine/strategy.py` makes a script declaring `strategy(...)` a strategy:
`strategy_` in the runtime calls `Broker.declare` with its arguments
(`process_orders_on_close`, `pyramiding`, the default quantity, the
commission and slippage), and `strategy.entry`, `exit`, `close`,
`close_all`, `cancel` and `order` go to `RT.st`, the run's `Broker`.
`strategy.position_size`, `position_avg_price`, `equity`, `netprofit`,
`opentrades`… read it.

![Fills on a bar](img/dj-broker.svg)

The broker works as TradingView's emulator. On each bar `_run` calls:

- `before(i)`: the orders placed on earlier bars fill as the price goes
  through bar `i` (`candle`): market orders at the open when not
  `process_orders_on_close`; then what the open is already past (`gaps`:
  filled at the open); then along the path open → nearest of high and low
  → the other → close, the order nearest on each leg first (`triggers`),
  again after each fill, since a fill arms other orders (an exit is armed
  once its entry is open; a stop limit entry becomes a limit).
- the script (`_bar`), which places orders: an `Order` per entry id, an
  `Exit` per exit id (stop and limit as prices, or `profit` and `loss` in
  ticks from the entry), closes.
- `after(i)`: market orders at the close when `process_orders_on_close`,
  and the equity of that bar (`closedeq`, `openeq`).

An entry the other way closes the trades open first (a reversal); one the
same way is ignored past `pyramiding`. Closing a trade drops the exits of
its entry. A `Trade` keeps its entry and exit (id, price, bar, time), its
profit in points and in money at the symbol's point value
(`pine.POINTVALUES`) less commission, and the best and worst prices while
open (run-up and drawdown). It also keeps when it filled (`at`,
`exitat`, ms: `Broker.when` is the candle's open for market orders and gaps,
its middle for stops and limits on the way, its close for orders on the
close) and the stop and target its exits first had (`sl`, `tp`, set by
`levels_` once an exit is armed).

`backtest.backtest` runs a strategy on the candles of a time frame
(`WholeFeed`: every time frame it asks for has all its bars, not the last
20000) for a range of days, starting `WARM` candles earlier, without
keeping plots (`plots=False`); `onstrategy` sets the commission and
slippage asked for. `Report` keeps the trades entered in the range (and on
the days of the search, `only`), `stats(which)` the figures of all, long
or short trades, `byhour`, `by(kind)` (the trades by `BYKINDS`: year,
month, weekday, killzone session as `SESSIONS` has them, or hour, with
`periodof`, `periodsort` and `periodlabel`) and `tocsv`. `TesterWindow`
runs it in a thread of its own with a progress bar (`progress`, every 1024
bars) and `Stop`, and shows the equity (`EquityChart`), the figures, the
trades, the trades by hour and by period.

`compare` runs `backtest` once for each combination (`combos`) of the
values of some inputs, `[(input key, [values])]`, on top of the inputs as
set, one after the other (pine runs one script at a time), calling `each`
after each run. `inputspecs` gets a script's inputs from a short run,
`findinput` finds one by its title or key and `parsevalue` reads a value
written for it. The Compare tab of `TesterWindow` lists the inputs
(`listinputs`, when the tab is shown), runs `compare` in the tester's
thread (`compare_`), adds a row per run as it ends (`oncompared`: the
figures and the net points of each year) and shows a run in the other
tabs when clicked (`showcompared`).

`main` is the command line (`python3 backtest.py`, see `USAGE`): it loads a
journal's data, sets inputs (`-i`), compares values (`-I`) and prints the
figures, the tables by period (`-b`) and the trades, so long tests can run
without the window.

Clicking a trade (`showtrade`) sets `MainWindow.tradeshown` to
`tradeinfo(trade, tf)`, the data view's time frame to the test's, and a
zoom on the trade's day (`tradeview`: the trade with room around it, the
prices of its candles, entry, exit, stop and target). `renderdata` then
wraps the indicators' overlay in one that also calls
`tradepainter(info)`, which draws the position on the chart's `Geom`: the
target and stop zones from the entry's x to the exit's, the entry line and
dot, and the dashed path to the exit with its result. Closing the tester
clears `tradeshown`.

## Swing times

`patterns.py` finds swings with a zigzag (`zigzag(h, l, thr)`: a turn is
confirmed when the price reverses by `thr`, which is a share of the average
range of the 20 days, 8 weeks or 6 months before) and retracements as the
turns of a smaller zigzag that go against a leg of the large one without
ending it (`retracements`). `byday` counts, per slot of the trading day,
the days a swing or a retracement started there (`Result.swing`, `retr`:
shares of the days; `hits` keeps which days for `windows`); `byweek`
does it per weekday and hour, and `bymonth` per trading day of the month
on daily candles. `only` (from `MainWindow.filtered`, the days and weeks
the search leaves) counts only those, with the zigzag still run on all the
candles. `PatternsWindow` draws them (`Chart`: bars, or a heatmap for the
week).

`windows(res)` joins the slots of a day at least as likely as a threshold
into macro windows (`HHMM-HHMM`, with the share of the days that had a
start in any of their slots). `MacrosDialog` lists them and writes them
into an indicator: `marked` finds the lines with `// @dj-macros`,
`withmacros` replaces the first string of each, and the file is saved
through a temporary one after the user confirms the change, the old one
kept as `.bak`.

Send to RoadBook asks RoadBook's `{"known"}` first: its answer has the
`roadbook` it has open, which the trades go to (`link.rbknown(items,
open_)`). The item sent has `texts`, `mainwin.drawntexts`: the text and
labels of the drawings of the panes and the names of the fib sets their
levels are, for RoadBook's AutoFeatures. The tests read RoadBook's settings
in the `~/lib` that `tests/sandbox.py` makes for them (`appconf.LIBDIR`),
so they never change RoadBook's last roadbook.
