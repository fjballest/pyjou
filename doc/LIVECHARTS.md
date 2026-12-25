# Live data charts: a design proposal

Proposal, Dec 25 2026, for Francisco to read before any code. It
follows the typing fix of DJ 4.8.3 and his two ideas: data charts
should not work like captures, and indicators could run as
processes talking over pipes, Plan 9 style.

## What was built

His answers changed the plan. His scripts window their work by
`timenow` and `last_bar_index`, so a past day can't be restored from
a long run's snapshots: every new cut is an exact run. So:

- Indicator processes kept while DayJournal runs, each script's run
  on its own (`indicators.Runner.processpool`, `NPROCS`), the slowest
  first, as he asked: a chart takes about its slowest script (FVGS,
  0.8 s on his Mac), not all six (about 3 s). A new cut (another day,
  the triangle moved either way) runs them again; runs are kept on
  disk (`indworker.keeprun`), so a cut seen before costs nothing. Runs
  come back without their bars (`indicators.withbars`). No text pipe,
  no snapshots (the sections below say what was proposed).
- Drawings kept in times and prices (`dataview.keptas`,
  `dataview.onchart`); old files read by `dataview.fitted`.
- The chart drawn with the view's pixels (`datamode.datasize`,
  `dataview.render`'s `dpr`): never scaled, so no blur and no sharp
  redraw (`ChartItem` only draws the grips and hidden parts over it).
  A key typed paints only the drawings. Candles and indicators are
  one image, drawn again on a zoom, a scroll or a new candle; layers
  for them wait for timing on his Mac.

## Where we are

A data chart is drawn as a capture is shown. `renderdata` in
`datamode.py` paints the candles and the indicators into an image
1100 pixels tall (1000 for a day); the view shows that image scaled
to fit, as a `ChartItem` (`dataview.py`), and the drawings are
items placed in the image's pixels. Every zoom or scroll draws a new
image, and the drawings are mapped onto it.

Drawings are saved in pixels of the whole chart. Moving them between
charts that differ, a day that grows, a wider window, another time
frame, takes `keptas`, `framed`, `fitted`, `mapdrawing` and
`sharedrawing` in `dataview.py`, plus `sharedcharts` and `keepshared`
in `chartdraw.py`, and every reader and writer has to remember to use
them. Several bugs came from there: drawings that moved up and down
as a day went on, drawings shared to another time frame that were
off.

The indicators run in processes already: `indicators.runner` keeps a
pool of `indworker.py` processes, and `Job` sends each the chart
to run. But a process keeps nothing between runs. `indworker.run`
runs every script from bar 0 up to the chart's last candle on 5000
(or 20000) bars, and sends back a whole `Result` (`pine/__init__.py`),
pickled. The main process keeps the last 40 runs (the run cache of
`indicators.py`), keyed by script, inputs and the cut (`upto`, see
`indicators.needed`), and paints them with `pine/draw.py`.

## What it costs

Measured on Francisco's Mac on Dec 25, on a copy of DayJournalNQ
(117585 m15 candles) with his six indicators, week of 21 Dec, m15:

| script | seconds | bars |
|---|---|---|
| FVGS+IFVG+OTE4 | 1.06 | 5000 |
| ICTday | 0.54 | 5000 |
| NWOGs | 0.66 | 20000 |
| NDOGs | 0.64 | 20000 |
| RTHOGs | 0.32 | 5000 |
| ICTcotas | 0.28 | 5000 |

All six take 3.5 s per chart on m15, 2.8 s on h1 and 1.8 s on h4,
one script after another; charts run in parallel. Each `Result` is
0.4 to 2 MB pickled, about 7 MB per m15 or h1 chart (4.8 MB on h4),
and most of it is `Result.S`, the bars, which the main process has
already: RTHOGs on h4 drew nothing and sent 420 KB.

A full run happens for every new cut: each day or week opened the
first time, each pan or zoom that moves the chart's right edge, and
every live candle, on every chart shown. Charts seen before cost
nothing until the 40 runs kept are gone or DayJournal restarts.

Before 4.8.3 painting was the worst part: on a screen taller than the
chart, every repaint, even for a key typed, painted all the
indicators again, 1.3 s. Now the sharp chart is kept for the view
(`ChartItem.sharpimage`), a key costs 2 to 4 ms and a full sharp
render about 70 ms. The cost that's left is computing.

## The plan

Three ideas, each standing on its own:

1. Charts in time and price. Drawings and indicator objects are kept
   as (time, price); the view maps them to pixels, and only the view.
2. Indicators as long-lived processes, one per time frame, that keep
   their scripts' state, are sent new candles and send back changes
   to their objects.
3. The view paints its chart in layers (candles, indicators,
   drawings), each kept as an image until it changes.

Zoom and scroll stay in the main process: they change only the
mapping from (time, price) to pixels, so nothing needs computing
again, and a round trip to a process on every wheel step would only
add lag. The processes are told what changes their results: data,
inputs, the time frame, a cut.

## Indicator processes

A process per (journal, time frame), started when a chart of that
time frame is first shown and kept while DayJournal runs. It reads
the journal's data itself, as `indworker.py` does now, and runs all
the scripts on for that time frame.

What goes in, one text line per message on stdin:

```
bars T O H L C V        a new or changed candle (the one forming)
inputs NAME JSON        a script's inputs changed: run it again
on NAME / off NAME      a script turned on or off
cut T                   the objects as of time T (a past day)
stop                    drop what is running
```

What comes back on stdout, a line per change, in the order made:

```
box ID t1 p1 t2 p2 ATTRS      new, or changed: the whole object
line ID t1 p1 t2 p2 ATTRS
label ID t p TEXT ATTRS
plot NAME T VALUE             one point of a plot series
del ID
done T                        all changes up to candle T sent
error NAME MESSAGE
```

Times are UTC milliseconds and prices are prices: nothing in pixels.
ATTRS are the colors, widths, styles and extend of `pine/draw.py`,
as `key=value`. One reader thread per process turns lines into a Qt
signal; the main process owns the objects, and a process owns its
scripts' state. No locks, no shared memory, and a process can be run
by hand (`python3 indproc.py journal 15 < bars.txt`) to see what it
says.

Past charts. All six scripts look at the last bar
(`barstate.islast`, `last_bar_index`), so a day in the past can't be
read off a run up to now: its last bars have to be run as the last
ones. So a process runs its scripts once over all the data, from the
journal's first candle up to now, and keeps a snapshot of their
state at the end of each day: their globals, `Ctx`s, `Hist`s and
drawing objects, copied, not pickled. For `cut T` on day D it
restores the end of D-1 and runs the bars of D up to T, about 92 m15
candles instead of 5000, so tens of ms instead of 3.5 s. Daily
snapshots for the last weeks and sparser ones before keep the memory
bounded; a day without its own snapshot runs from the one before it.

Francisco chose this (Dec 25), and when a cut is made:

- Scrolling or zooming back keeps the indicators as they are, run up
  to the chart's cut; it asks for no new run. Today each pan or zoom
  that moves the right edge reruns all six scripts.
- Jumping to another day or week, or moving the orange cut triangle,
  makes a new cut: the indicators are what the scripts had at that
  time, restored from the snapshot before it and run up to it.

So a day shown is the state the scripts had then in the one long
run, as TradingView's replay shows it.
Today a run for a past cut starts 5000 bars before that cut, so a
script with a long memory (NWOGs, counting weekly gaps back) can show
some more levels on old days than it does now; recent days look the
same. The first run over all the data takes longer than today's 3.5 s,
once per process start; snapshots kept on disk, keyed by script,
inputs and data, would spare it on the next start.

What it needs first. `pine/runtime.py` keeps a run's state in one
global, `RT` (a `Runtime`), reset by each run behind `pine.LOCK`, so
a process can only hold the state of one script at a time. It has to become an object
per run, passed to `_run`, before one process can keep six scripts
going.

## Drawings in time and price

A drawing is saved with its points as (UTC ms, price), not pixels.
Showing it is mapping through the `Geom` of the chart shown
(`Geom.X`, `Geom.Y`); the same drawing then shows right on any chart
of the same instrument: another width, the day going on, the week, a
lower time frame. `keptas`, `framed`, `fitted`, `mapdrawing` and
`sharedrawing` go away, and `sharedcharts` keeps only the rule of
which charts a drawing shows on. Francisco's rule (Dec 25): m1 and m5
share both ways (a drawing made on m1 shows on m5 too); from m15 up,
as now, a drawing shows on its own time frame and those below it.

The drawing tools in `util/drawing.py` stay as they are, in scene
pixels, which captures need, and are shared with RoadBook. Data mode
adds a thin layer: when a drawing is shown its points are mapped to
pixels, and when one is moved or changed, back to time and price
(the `canon` hook of `util/viewer.py` already does this for undo).

Old drawings keep reading. A drawing file without times is read as
now, through `fitted`, and written back in time and price the first
time it is saved; the format gets a version number so this is
visible.

## A layered view

The view paints the visible part of the chart itself, for its own
size and the screen's pixels: no image scaled, so no blur on a tall
screen and no "sharp" path. It keeps three images:

| layer | drawn again when |
|---|---|
| candles, axes, sessions | data, zoom, scroll |
| indicators | their objects change, zoom, scroll |
| drawings and the crosshair | as now (scene items) |

A key typed repaints only the drawings, a new candle only the
candles and the objects that changed, and a scroll draws the layers
for the new part.

## Indicators per time frame

Francisco's ask (Dec 25). Today the inputs of an indicator are one set
for every chart (`indicators.inputs`, kept as `indicators/inputs/NAME`
in the settings), and which ones are on is one list. He wants a time
frame to have its own:

- Ind ▸ Use for This Time Frame, named after the chart's own (Use
  for m1, Use for m15, Use for D...): what is on and the inputs of
  each, as they are now on this chart, become that time frame's. From
  then on its charts start with them, and a change made on one of
  them changes that time frame only. Any time frame can have its own,
  m1 to M.
- Ind ▸ Copy from ▸ h1 (any time frame with its own): borrow another
  time frame's set for this one.
- Ind ▸ Use for All Time Frames: the set of this chart becomes the
  one of every time frame, and those of their own are dropped.
- A time frame with none of its own uses the common set, as today, and
  a change made there changes the common set.

Kept in the settings as `indicators/tf/TF/on` and
`indicators/tf/TF/inputs/NAME` (TF in minutes), next to the common ones, so old
settings read as they are. The saved configurations of an
indicator's inputs (its Configurations menu) stay as they are; a time
frame's set can be made from them. With processes per time frame, a
process runs its time frame's set.

This doesn't need the rest: it can be built on its own, before step 1.

## Steps

Each one can be shipped and used alone, in this order:

1. Stop sending the bars back: `indworker.run` drops `Result.S`; the
   main process builds it from its own data. About 7 MB less per
   chart, faster runs to see.
2. A `Runtime` per run in `pine/runtime.py`, with `tests/test_pine.py`
   unchanged and passing.
3. Long-lived processes per time frame over the text pipe above, for
   the day going on: a new candle costs one bar, not 3.5 s.
4. Day-end snapshots in them: opening a day or scrolling costs one
   day of bars. The stateless pool is kept for what snapshots can't
   answer.
5. Drawings in time and price, reading old files.
6. The layered view, painting its own chart; `ChartItem` and the
   chart image go.

Steps 1 to 4 change no file format and no look. Step 5 changes the
drawings' format, so it gets its own release. Each step gets its
tests, in `tests/test_indworker.py` for the processes: the objects
of a run made bar by bar, or from a snapshot, are those of a run of
`pine.run` from the start; a drawing saved on one chart and read on
another time frame and width, at the same time and price.

## Questions for Francisco

- Anything else you want the processes to do (alerts, the
  phone's charts, TradeBar)?
