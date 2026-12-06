# DayJournal: should it be rewritten?

An evaluation of DayJournal's design and implementation as of 3.45
(December 2026), to decide whether any part, or the whole, deserves a
rewrite. Nothing was changed for it. RoadBook has its own evaluation in its
`doc/REVIEW.md`; the parts that concern both apps are the same in both.

## Done since (3.50, dayjournal3.app)

Francisco asked for the steps below, keeping two repositories, and they
are in DayJournal 3.50, installed as `dayjournal3.app` next to the old
`DayJournal.app`: `MainWindow` made of parts in modules of their own
(`actions`, `datamode`, `datanav`, `panes`, `trades`, `captures`,
`capturelist`); the shared code in `util/`, the same in both apps, with
its README, rules and `util/check`; one line-based protocol with RoadBook
(`util/applink.py`); the query parser in `qparse.py`; dead code removed and
hidden errors said on stderr. The rest of this document is the evaluation
as it was written.

## Verdict

No full rewrite. The design is sound: plain files in a folder, the data
model kept apart from the widgets (`journal.py`, `m15.py`, `query.py`,
`pine/` have no Qt), slow work in other processes, and a large headless
test suite (38 files, about 6,800 lines) that makes changes safe. Python
and PySide6 remain the right tools for a personal, portable desktop app.

Three parts do deserve a partial rewrite, in this order:

1. **`MainWindow` (`mainwin.py`)**: one class of 4,764 lines with about 310
   methods does the capture browser, the data view, the multi-TF panes,
   import, export, the calendar, tags, notes and the menus. It is where
   every feature lands, so it grows fastest and is the hardest to change.
   Split it (see below), without changing what the user sees.
2. **The code shared with RoadBook**: about 4,900 lines are kept as copies
   in both repositories and have started to drift. Keep one copy.
3. **The link with RoadBook**: two ways of talking (command line flags and
   JSON over local sockets) for what is one conversation. Make it one small
   line-based protocol.

The rest (the Pine interpreter, the query language, storage, OCR, news)
is fine as it is and should only get fixes and features.

## What the program is now

About 27,000 lines of Python in 37 modules plus the `pine/` package,
most of it written since the repository's history starts (29 November
2026), in near daily releases. Two kinds of material:

- **Captures**: chart images in a journal folder, read with OCR in a
  separate process, with notes (`.txt`), drawings (`.drw`, JSON) and tags.
- **Data**: candles imported or downloaded from TradingView, kept as gzip
  CSV files, drawn as charts from m1 to monthly, with Pine indicators and
  strategies run on them in worker processes, a query language with ICT
  concepts, swing times, week profiles and a multi-TF view.

The largest pieces:

| Module | Lines | What |
|--------|------:|------|
| `mainwin.py` | 5,663 | the main window and nearly all actions |
| `pine/` | 4,722 | Pine parser, compiler to Python, runtime, broker |
| `query.py` | 1,907 | the query language |
| `viewer.py` | 1,691 | the image view and drawing tools (shared) |
| `drawing.py` | 1,425 | the shapes (shared) |
| `backtest.py` | 1,278 | the strategy tester |
| `drawbar.py` | 1,243 | the drawing toolbar (shared) |
| `dataview.py` | 1,178 | data charts |

## What works well and should stay

- **Files, not a database.** A journal is a folder anyone can read: PNGs,
  notes as text, CSV candles, and now settings and caches as text too
  (`journal.txt`, `tags.txt`, `weekprof.json`, `~/lib/dayjournal`). Copying
  the folder is the backup. Keep it.
- **No widgets in the model.** `journal.py`, `m15.py`, `query.py`,
  `patterns.py` and `pine/` run without a window (`python3 query.py
  journal query` works from a shell). This is what makes the tests
  possible and the code reusable.
- **Slow work apart.** OCR, indicator runs and downloads run in other
  processes (`ocrworker.py`, `indworker.py`, `autofeed.py`), so the window
  stays responsive and a crash there does not take it down.
- **Atomic writes.** Every file is written to a temporary one and
  `os.replace`d, so a crash never leaves half a file.
- **Tests.** Headless, fast enough, and they cover the model, the views and
  the Pine interpreter. They are the reason a partial rewrite is cheap.
- **The Pine interpreter.** Compiling Pine to Python, rather than walking
  the tree each bar, is the right design, and the runtime is separated from
  drawing. It is big because Pine is big, not because it is badly made.
- **The documents.** DESIGN.md maps every module and data file; keep it
  current with each change, as now.

## What should change

### MainWindow does too much

`MainWindow` is a single class of 4,764 lines. Most of its methods belong
to one of a few clearly separate jobs, each with its own state:

| Piece | What moves there |
|-------|------------------|
| `capturewin.py` | the list of captures, the calendar, tags, notes, the image pane, add, move, delete, export |
| `datawin.py` | the data view: its list, paging and continuous charts, margins, crosshair, indicator overlays |
| `panes.py` | the multi-TF view: making, placing and syncing the panes (now `mkpanes`, `showgrid`, `alignpanes`) |
| `actions.py` | menus, toolbar and shortcuts, built from a table as RoadBook's `menus.py` does |
| `mainwin.py` | only the window that holds them and switches modes |

The multi-TF panes are themselves `MainWindow`s (`host=`), which is why
the class needs to know about both roles; a pane should be a data view, not
a whole main window.

How to do it: move one piece at a time, keeping the tests green after each
move, with no change in behaviour, over several small commits. This is a
refactor more than a rewrite; it is worth doing before more features are
added to the data view, which is where the work is going.

### Two copies of the same code

These files are in both repositories:

| File | Lines | Lines that differ |
|------|------:|------------------:|
| `viewer.py` | 1,575 | 154 |
| `drawing.py` | 1,336 | 109 |
| `drawbar.py` | 1,239 | 14 |
| `winlayout.py` | 185 | 8 |
| `helpwin.py`, `tvops.py`, `upath.py`, `appconf.py` | 872 | 0 |

They are meant to be the same ("keep them in step"), but they already
differ: a drawing fixed in one app is not fixed in the other, and each fix
must be made twice. Options, simplest first:

1. **One copy, checked.** Keep the shared files in a `common/` directory
   in each repository, identical, and a test that fails when they are not
   (comparing with the sibling clone when it is there). Cheap, but still
   two copies.
2. **One repository for both apps.** `rb/`, `dj/` and `common/` in one
   repository, with two specs and two release workflows. One copy, one
   history, one place to look. This is the Plan 9 answer and the one I
   recommend: the apps are built with the same scripts, share code
   and talk to each other.
3. A shared package installed with pip. More machinery than the problem
   needs; not recommended.

Where the copies differ on purpose (DayJournal's viewer knows data charts),
make the difference a hook or a subclass in the app, not an edit of the
shared file.

### The link with RoadBook

DayJournal and RoadBook talk in two ways: command line flags when one
starts the other (`--goto` with JSON; RoadBook's `--operations`, `--import` and
`--roadbook`) and JSON
lines over local sockets (`DayJournal-goto`, `RoadBook-ops`) when both run.
`link.py` and RoadBook's `opswin.py`/`djlink.py` each know both. Make it
one protocol: one line of text per request, `verb name=value...` (or one
JSON object per line, as now), always over the socket; when the other app
is not running, start it and then send the request, instead of passing it
on its command line. One way to test, one way to debug, and a person can
type a request with `nc -U` to try it.

## What could change but need not

- **OCR engine.** easyocr pulls in torch (hundreds of MB in the app). The
  macOS Vision framework (through pyobjc, already a dependency) is a
  lighter engine worth trying on these charts, but it is not portable; keep easyocr
  as the portable path and consider Vision only if the app size matters.
- **The query language** (`query.py`, 1,907 lines) mixes the parser, the
  model of periods and the evaluation in one file. It reads well and is
  tested; split the parser out only when it next grows.
- **Broad `except Exception`** is used in many places to keep the window
  alive. Fine for a personal tool, but some hide real errors: log them to
  stderr (as the DEBUG mode does in RoadBook) rather than ignore them.
- **Settings as JSON inside settings.** A few settings (custom fib rows,
  saved looks, indicator inputs) are JSON strings inside the settings file.
  They are readable, but name = value lines per item would be easier to
  edit by hand. Low value; do it when those features are touched.

## What not to do

- **Not a rewrite in another language or toolkit.** Nothing here is limited
  by Python or Qt: the slow parts already run apart, the app builds on any
  system with PySide6, and the tests would be lost.
- **Not a database.** The folder of plain files is a feature.
- **Not a web app.** It would add a server, a browser and a second
  language for no gain in a personal desktop tool.
- **Not merging the two apps into one program, yet.** Their data and
  windows are different (trades and statistics against captures and
  candles). Sharing one repository and one copy of the common code gets
  most of the benefit; merging the programs can be decided later, and is
  much cheaper once the code is shared.

## Suggested order

| Step | Size | Gain |
|------|------|------|
| 1. One repository (or one checked `common/`) for the shared files | a day | fixes made once; the drift stops |
| 2. Split `MainWindow` into the pieces above | a few days, in small commits | features in the data view get easier and safer |
| 3. One line-based protocol with RoadBook | a day | one way to talk, testable by hand |
| 4. Logging instead of silent `except` | hours | errors seen |

Each step leaves the app working and the tests passing; none changes what
the user sees.
