# DayJournal tutorials

The lessons of **Help ▸ Tutorials**. Each `##` section is a lesson and
each `###` one of its steps; the `@` lines say what a step points at and
what the user does to end it (see `util/tutor.py`). A test opens every
lesson on the practice journal and checks that what they name is there
(`tests/test_tutorial.py`), so a lesson can't go stale when a button or a
menu changes. The User Guide (Help ▸ DayJournal User Guide) has the rest.

## Getting started
@practice
These lessons show DayJournal by doing things with it. Each step says
what to do, and an orange ring points at the button or the part of the
window meant. When you have done it the step ends by itself; **Next**
goes on without doing it, and **Back** goes back.

The lessons are best followed on the **practice journal**: three weeks
of made-up candles in a temporary folder, so nothing of your journals
changes. When this window is not on it, the button below opens it in a
window of its own (Help ▸ Tutorials has it too).

### The window
@point journaltb
The window shows one journal. The toolbar at the top has the buttons
for the journal (Open, Save, Import), for moving through its days
(First, Previous, Next, Last, Week) and for the view: **Data** shows the
candles of the journal, and says **Captures** there to go back to the
images saved.

### The list
@point left
On the left are the search box, the list and the calendar. The list
groups the days by month and week; the calendar goes to any day.

### Hide the list
@do Show List
Press **List** to hide the list and give the chart the room. Press it
again to bring it back.

### The keys
@do Keyboard Shortcuts
Click the chart and press **?**: a popup lists every key of the
window. Any key or click closes it.

### The User Guide
@do DayJournal User Guide
The User Guide explains everything in detail. Open it, look at its
sections on the left, and type in its search box to find a word.

## The data view
@practice
The data view draws the candles of the journal, a day or a week at a
time, in the time frame you pick.

### Show the data
@point dataact
@wait check datamode
Press **Data** to see the candles (the practice journal opens in the
data view already).

### Days and weeks
@point datapanel
@wait change row
The list now has the weeks with data, by month, each with its days.
Click a day to see it. The line at the right of each row is its
profile, the swings that frame it.

### The day before
@do Previous
**Previous** (PgUp) goes to the day before, **Next** (PgDown) to the
next one; **First** and **Last** go to the ends.

### The week
@do Week
**Week** (⌘W) goes from a day to its week, and back to its first day.

### Time frames
@point tfcombo
@wait change tf
Pick another time frame in this box (m1, m5, h1…). You can also type it
over the chart: **5** and Return is m5, **1** **h** and Return is h1.

### Move and zoom
@point view
Drag the chart to move it. The wheel by the price axis (left or right
edge) scales the prices, and by the time axis (top or bottom) the times;
anywhere else it scrolls. With ⇧ held the wheel zooms around the mouse.

### Fit
@do Fit
**Fit** (⌘0) shows the whole day again.

### Continuous
@do Continuous Data
**Continuous Data** lets the chart go on over the days before and after
as you scroll, instead of a page a day. Press it again to go back.

### A chart in the chart
@point view
Right click the chart and pick **Insert HTF Graph**: drag a rectangle
and pick a higher time frame, and its chart shows there, on top, moving
with this one. Its right button changes it, moves it or removes it.

### Sessions
@point view
The boxes on a day are its sessions: Asia, London, NY AM and NY PM, from
their high to their low. **View ▸ Session Rectangles** hides them. The
notes area below says the day's open, high, low, close and ranges.

## Drawing on a chart
@practice
You draw on the charts of the data view as on any capture, and what you
draw is kept at its times and prices.

### Pick the line
@do Line
The drawing tools are above the chart, on the left. Press **Line** (or
**L** with the chart focused).

### Draw a line
@point view
@wait change drawings
Click on the chart where it starts and click again where it ends (or
drag from one end to the other). A double click on the second point
takes it across the chart; ⇧ keeps it level.

### The magnet
@do Magnet
The **Magnet** (or **M**) makes the points you click go to the open,
high, low or close of the nearest candle. It stays on until pressed
again.

### A rectangle
@do Rect
Press **Rect**. Its arrow picks a kind of rectangle (FVG, BRK…), with
its colors, fill and label set up already.

### Draw it
@point view
@wait change drawings
Click a corner and then the opposite one. Double click its border later
for its fill, its middle line and its label.

### A fib
@do Fib
Press **Fib** and drag from the first point (level 1) to the second
(level 0), then click where its lines end.

### Draw the fib
@point view
@wait change drawings
Draw it now on a swing of the chart.

### The tools at the mouse
@point view
After each drawing the tool is **Select** again. **Tab** takes the last
tool again, and **Space** shows all the tools at the mouse, with their
menus. The wheel on a tool's button turns through its looks saved.

### Select and change
@point view
Click a drawing to select it, drag it or its handles to change it,
and double click it for its form: color, width, style, label. **Del**
deletes the drawings selected.

### Undo
@do Undo
**Undo** (⌘Z) goes back through what was drawn, also after going to
other days.

### Save
@do Save
What is drawn and not saved shows in dark blue in the list. **Save**
(⌘S) keeps it in the journal.

## Studies
@practice
A study is a set of drawings that go together, with a short label: a
session (london), a trade (trade12), an idea. The list shows a chip for
each study of a row, to see one at a time.

### The study menu
@point studybtn
@wait change study
The **Study** button says which study the chart shows. Open it and
start a new study (call it **london**), or pick one.

### Draw in it
@point view
@wait change drawings
What you draw now goes in the study shown. Draw something.

### The chips
@point datapanel
@wait change study
The day's row in the list has a chip for the study. Click it to show
only that study, and click it again (or the row) for all the drawings.
⇧-click adds a study to those shown.

### Put drawings in a study
@do Study…
**Study…** (⌥⌘L) puts the drawings selected in a study, or, with none
selected, shows one study of the chart.

### All the studies
@do Studies…
**View ▸ Studies…** lists every study by month and week, in a form that
stays on top: a click shows one, ✕ removes it.

### Global studies
@point datapanel
What is drawn on m15 and above (h1, h4, D) goes in a **global** study,
shown with every study on every chart whose times it reaches. Its chips
are on the week's row; their menu (right button) renames, combines and
hides them.

## The multi-TF view
@practice
The multi-TF view shows six time frames of the same moment at once, as
a layout of six charts in TradingView.

### Turn it on
@do Multi-TF View
Press **Multi-TF** (⇧⌘T).

### The panes
@point view
Each pane is a chart of its own: drag, zoom and draw on it as on the
single one. The crosshair of one shows in the others at the same time
and price. The three keys at the top right of a pane make it fill the
window, its row or its column; a click on the key pressed puts the
others back.

### Earlier and later
@do Multi-TF Later
**View ▸ Multi-TF Later** (⌥⌘→) moves the end of all the panes five
minutes on, and **Earlier** (⌥⌘←) back: replay the day as it came.

### Layouts
@point layoutsbtn
The arrow of **Multi-TF** picks a layout saved, or saves this one under
a name. **View ▸ Multi-TF Layout** adds, removes and moves panes.

### Back to one chart
@point layoutsbtn
@wait check single
Press **Multi-TF** again to go back to one chart.

## Indicators
@practice
DayJournal draws TradingView Pine indicators on the data charts, from
their source as copied from the Pine editor.

### Import them
@point indbtn
**View ▸ Indicators ▸ Import Indicators…** takes the `.txt` or `.pine`
files of the scripts and keeps a copy for every journal.

### Show and hide them
@point indbtn
@wait change indicators
The **Ind** menu lists the indicators: click one to show or hide it in
this window (the menu stays open), right click it for its settings.
Turn one on or off.

### All at once
@point indbtn
**Show Indicators**, at the top of the menu (or **I** on the chart),
hides all of them to see the candles alone, and shows them again. The
small key in the chart's title opens the same menu; drag it to another
chart to show the same indicators there.

## Captures
@practice
A capture is an image of a chart, a day's or a week's, kept in the
journal with its notes and drawings. You can take them from the data
view or add them from TradingView.

### Take a capture
@do Take Capture
In the data view, the camera (**Capture**, ⌥⌘K) adds what is shown to
the captures of its day: the chart, or the six panes of the multi-TF
view.

### See the captures
@point dataact
@wait check capturesmode
Press **Captures** to go back to the captures. The one taken is the
day's first.

### Notes
@point notes
@wait change notes
Write a note under the image. It is kept as you type; **Save** writes
it.

### Tags
@point tagslabel
DayJournal reads the words of each image (OCR) and makes its tags:
they show above the notes. Click one to search it.

### Search
@point searchbox
@wait change search
Type in the search box to list only the images whose tags or notes
have the words: `a b` both, `a | b` either, `!a` without it. Esc
empties it.

### Add a capture
@do Add Capture…
Drop an image on the window, or use **File ▸ Add Capture…** (⌘I), to
add it: DayJournal reads its date and asks for it. You can skip this
step.

### Back to its data
@do Drawings to Data
**To Data** shows the data of the capture's day in the time frame and
hours it shows, with what is drawn on it, to go on there.

### Crop and scale
@point toolsact
The gear's menu has **Crop Panel** (keep a part of the capture) and
**Scale Panel** (scale one of two charts so their prices match), and
the tools on the data of the next lesson.

### Export
@do Export Selected…
**File ▸ Export Selected…** (⌘E) saves the capture with its drawings
as a PNG in a zip file, to send it; **Export All…** saves all those
listed. You can skip this step.

## Asking the data
@practice
The gear's menu has tools that look at all the data of the journal.

### Queries
@do Queries…
**Queries…** asks the data a question in a few words and answers with
a table and a chart. Pick one of the list on the left, or type one like
`count days where asia trending`, and press Return.

### Match a day
@do Match Day…
**Match Day…** (⇧⌘Y) compares the day shown, up to a time, with the
other days of the data, and lists the closest.

### Swing times and strategies
@point toolsact
**Swing Times…** shows the times of the day when swings usually
started, and **Strategy Tester…** runs a Pine strategy on the data, as
TradingView's does.

## Windows
@practice
Several windows can be open on the same journal, or on others, and
DayJournal keeps how you lay them out.

### A new window
@do New Window
**Window** (⌥⌘N) opens another window on the same day. Its arrow, in
the data view, opens it in another time frame.

### Synced windows
@point syncact
A window made so has **Sync**: on, it follows the main window to the
day shown, with its crosshair.

### Lay them out
@do Tile
**Window ▸ Tile** (⌥⌘T) puts the windows side by side; the Window menu
has other layouts.

### Window configurations
@point journaltb
**Window ▸ Window Configurations** saves the windows open under a name,
to go back to them; the one in use opens again at start.

## RoadBook, files and settings
@practice
DayJournal works with RoadBook, the trading diary, and keeps its
settings as plain text files in `~/lib/dayjournal`.

### From RoadBook
@point view
The **Journal** button of RoadBook's graphics window shows the day of
its trade here, zoomed on the trade, drawn as a trade position.

### Import operations
@do Import Operations…
**File ▸ Import Operations…** reads the trades of a CSV of TradingView
or Tradovate and steps through them in the multi-TF view, to send those
you pick to RoadBook with a capture. You can skip this step.

### Import data
@do Import Data…
**Import** adds the candles of a CSV exported from TradingView (m15, or
m1 for the lower time frames). TradeBar, the app in the menu bar,
downloads them every hour. You can skip this step.

### Settings
@do Settings…
**Settings…** (⌘,) has the look of the candles, the time frames a day
and a week are shown in, the toolbar, the captures, the indicators and
the journal's own settings.

### That's all
@point journaltb
**File ▸ Save As…** copies a journal to use it on another machine.
**Help ▸ Tutorials** has these lessons again, and the User Guide all the
rest. Close the practice window when you are done: nothing of it is
kept.
