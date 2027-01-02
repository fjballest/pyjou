# DayJournal user manual

DayJournal browses a day journal: a directory with snapshots of day and
week charts. It reads the words written on each image to make tags you can
search, keeps notes for each image, and lets you draw on them. See
[DESIGN.md](DESIGN.md) for how it is built.

## Opening a journal

At start DayJournal opens the journal used last, on the day (or week) and
in the view, captures or data, it showed when it quit. When that was the
newest day, it opens on the newest one, which may be a newer day by then.
Another journal opens on its newest day. The first time, it opens
the first `DayJournal*` directory in `/u/trade` (or `~/u/trade`). When there
is no `/u` or `~/u` directory, it looks in `trade` in your documents directory
(`~/Documents/trade` on macOS, `Documents\trade` on Windows), and in the
documents directory itself. **Open**
picks another directory, and its drop down lists the recent journals and
the ones found there. Journals in temporary directories (`/tmp`, or
`/var/folders` on macOS) are not kept as recent ones, and those whose
names match the patterns of Settings ▸ Open Recent (backups and copies
saved before a change, by default) are not listed. A journal reached
through a symbolic link is listed once. Everywhere DayJournal shows a path
(menus, tooltips, dialogs, settings), a place that is both `$HOME/u/...`
and `/u/...` is shown as the shorter `/u/...`. A journal
keeps only file names inside it, never full paths, so it still works when
its directory is moved.

**File ▸ New Journal…** makes a journal: pick its instrument from the list
(the micro continuous futures of the US indices and commodities, NQ as
`MNQ`/`CME_MINI:MNQ1!`, ES, YM, RTY, CL, GC and SI; and CFDs of the European
indices, DAX as `PEPPERSTONE:GER40`, Euro Stoxx 50, FTSE, CAC, IBEX, AEX
and MIB) or **Other…** to say your own. A journal has a name (NQ), the
symbol its data files are named after (MNQ) and the TradingView symbol its
m1 candles come from (`CME_MINI:MNQ1!`), and whether those are downloaded
by themselves (on by default; see Lower time frames). Its folder is
`DayJournal` and its name where the journals are (`DayJournalES`), or
another one picked. These settings are kept in the journal, in
`journal.txt` (a `name = value` line each), and can be changed in Settings; a journal without them gets
them from its folder's name and its data.

**File ▸ Save As…** saves a copy of the journal open, its drawings and
notes saved first, to use somewhere else or on another machine; the
journal open stays the one open. The copy is a folder (next to the
journal by default, `DayJournalNQ-copy`), or, with **Compress**, zip files
in a folder, to send: as many as it takes for none to be over the size
given (1000 MB by default), `DayJournalNQ-1of3.zip` and so on, each with
whole files under the journal's folder name, so unzipping them all in
one place gives the journal back. The copy takes with it what the journal
needs that DayJournal keeps for every journal (in `~/lib/dayjournal`):
the conditions and aliases, the news dates and holidays fetched, the
indicators (imported or from folders of your own) with their saved
configurations, and which of them are on with their inputs. It keeps
them in its `lib` folder, and the DayJournal opening it takes each one
where it has none of its own yet (its own settings win). The indicator
runs kept (`indcache`) are left out, as they are made again, and so are
the backups of the studies.

**File ▸ New Window** (⌥⌘N) opens another window on the same journal and
image. Use it to look at two images at once, or open another journal in it.
Each window has its own search, list and drawings; notes and drawings saved
in one show up in the others on the same journal. **Quit** closes them all.
The **Window** button in the toolbar does the same.

**Window** arranges the windows shown on the screen of the one you are in.
The main window goes first: the one you are in when it shows its list and
calendar, else the first one that does (the windows made with New Window
show only the image):

| Entry | What it does |
|-------|--------------|
| Minimize (⌘M) | minimizes this window |
| Tile (⌥⌘T) | all the windows as a mosaic: two side by side, three with one wide below, four in a 2×2 grid, and so on |
| Side by Side | all the windows in columns |
| Stacked | all the windows in rows |
| Main on the Left | the main window on the left half, the others one over the other on the right |
| Main on Top | the main window on the top half, the others side by side below |
| Cascade | all the windows a bit apart, one over the other |
| Fill the Screen, Left Half, Right Half, Top Half, Bottom Half, Center | this window alone |

At the end it lists the windows shown, to bring one to the front. The
other windows keep more or less their order on the screen. A window that
can't get as small as its place keeps its smallest size and stays on the
screen.

Images are found by their names: `day261014.png` for a day,
`day261014b.png` for another chart of that day, and `day261011weekprof.png`
for a week profile. A week profile dated a Sunday (11 Oct) is for the week
that starts the next day (Monday 12 Oct); one dated another day is for the
week of that day. Charts of high time frames (days, weeks, months, years of
data) are named `htf220103.png`, after the first day they show. Other files are left alone. New images are picked up as
they are saved into the directory; **Reload** (⌘R, F5 elsewhere) looks again.

## Adding captures

Drop a capture (a PNG, JPEG or other image) anywhere on the window, or use
**File ▸ Add Capture…** (⌘I), to add it to the journal. A window shows the
capture and asks for its date:

- At first the date is the day the file was last changed. Meanwhile the OCR
  reads the dates written in the image (`mié 26-10-14`, `14/10/2026`,
  `29 sept 2026`...), and when it is done it proposes the last one that
  isn't after the day the file was changed (charts show the days before
  too), or that day when all of them are after it. If the image has a
  Sunday and the Friday after it, it is taken as the week profile of that
  Sunday.
- **Week profile** starts checked when the date proposed is a Saturday or
  Sunday (the profile is then named on that Sunday), and unchecked for any
  other day. Check or uncheck it to change it; a week profile is named on
  the Sunday before its week.
- **High time frames (HTF)** starts checked when the capture looks like a
  chart of days, weeks or months: its header names such a time frame (1D,
  1W, 1M...), its time axis has two years or more, or its dates are two
  months or more apart. It is then named after the first date found (or
  the first of January of the first year), `htf230102.png`, and goes to the
  HTF group at the top of the list. Check or uncheck it to change it; it
  and **Week profile** can't both be checked.
- **Title** (only for HTF captures) is what the list shows instead of
  its first date, like `2022 rangos`, and it names the file: its letters
  and digits, without accents, blanks as `-` (`htf2022-rangos.png`).
  Captures with the same title get letters as those of a day,
  `htf2022-rangosb.png`, `htf2022-rangosc.png`, and share a row. Double
  click the capture in the list to change it (the file is renamed). The
  title is kept as the first line of its notes file, `title = ...`, apart
  from the notes, and searches find it.
- **Saved as** can be written for HTF captures, any name starting with
  `htf` that is not taken (`.png` is added).
- **Dates found** lists the date proposed first, then the other dates in
  the image, in the order they were found (and how many times), and the day
  the file was changed. Pick
  one to use it, or set the date by hand. Picking one sets **Week profile**
  the same way; you can still change the box afterwards.
- **Saved as** shows the name it gets: the first capture of a day is
  `day261014.png`, and the next ones `day261014b.png`, `day261014c.png`...
  A name left free by a capture you removed is used again before a new
  letter: with `day261014.png` and `day261014c.png` there, the next one is
  `day261014b.png`.
  Nothing already in the journal is replaced, unless you check the box
  below.
- **Replace** (unchecked at first, and only there when the day or week
  already has captures) saves this one as the only capture of that day or
  week profile, `day261014.png`, instead of adding another. The captures
  replaced are deleted with their drawings and tags; their notes go to the
  new one.

**Add** copies the capture into the journal with that name (as PNG if it was
another format), keeps what the OCR read as its tags, and shows it.
Dropping several captures asks for each one in turn.

On macOS a capture can also come from other apps: Finder's **Open With ▸
DayJournal**, a drop on DayJournal's Dock icon, or **Share ▸ DayJournal** in
the Share menu (the one of a screenshot's thumbnail too). It goes to the
journal of the window in front, asking its date as above (today, at first).
The Share menu entry is a shortcut made once with `bin/mkshare dayjournal3
DayJournal`, or with **Add Share Menu Shortcuts** in the menu of TradeBar, the
app in the menu bar (see below) (Shortcuts asks to add it, and must allow running
scripts in Settings ▸ Advanced).

A file dropped is then moved to the Trash (the Recycle Bin on Windows),
once its copy in the journal is written to the disk and reads back as the
same image, so the Desktop doesn't fill with captures already in the
journal. If the copy can't be checked, or the file can't be moved, it is
left where it was and DayJournal says so. **File ▸ Move Dropped Captures
to Trash** (on at first) turns this off: the dropped files are then left
where they were. Files added with **Add Capture…** and captures dragged
from another DayJournal window are never moved.

## Tags

The first time an image is seen, DayJournal reads its text with OCR in the
background; the status bar shows how many are left. This takes a few
seconds per image, and only happens once: the results are kept in
`tags.txt` in the journal directory. An image that changes on disk
is read again.

Of the text read, the tags are what looks like words. Prices, numbers,
dates, short Spanish and English words (*de*, *en*, *the*), letters with no
vowels and other OCR noise are dropped; trading terms in capitals (*RTHOG*,
*SMT*, *ES*) and time frames (*m15*) are kept. The tags show under the
image; click one to search for it.

**Edit ▸ Read Tags Again** (⌘T) reads the image shown again, and **Read All Tags
Again** all of them.

## Searching

Type in the search box to show only the images whose tags or notes match:

| Search | Images shown |
|--------|--------------|
| `judas swing` | with both words |
| `judas \| silver` | with either word |
| `!judas` | without the word |
| `(silver bullet) \| !(EQL EQH)` | parentheses group |

Words match tags and whole words of the notes and of the text boxes and
labels drawn (of boxes, lines, arrows, circles and fibs), ignoring case. On
the data charts a day is found by what is drawn on it in any time frame,
saved or not, including the global drawings (m15 and above) first drawn on
that day; a week by what is drawn on the week's chart and its global ones. A final lowercase `s` is optional, so `EQL` finds *EQLs*, and `*` matches any letters within a word: `EQ*`
finds *EQL*, *EQH* and *EQLs*. A wrong search turns red and its tooltip
says why. Esc empties the box. **Days** and **Weeks** choose which kind of
image is listed.

The grammar of a search, where `'x'` is the text x, `[a]` is a or nothing, `a*` none or more of a,
`a+` one or more, `a | b` either, `( )` group and `#` starts a comment. Case is ignored.

```
search := [or]
or     := and ('|' and)*
and    := not+                  # words one after another: all of them
not    := '!' not | '(' or ')' | word
word   := char+                 # char: any but blanks and ! | ( ); * any letters
```

### Aliases

A word can stand for others too. The file `aliases.txt` in
`~/lib/dayjournal`, the same for every journal, has a line for each word, the word, `:` and its aliases separated
by commas:

```
# news, and the reports that are news
news: NFP, PPI, CPI
FVG: IFVG, gap*
```

Searching `news` then also finds the images with *NFP*, *PPI* or *CPI*;
`!news` hides them all. The word and its aliases match as any search word
does: ignoring case, with an optional final `s` (`NEWS` and `new` use the
same aliases), and `*` within an alias. Aliases go one way only: `CPI`
finds just *CPI*, and a search word with `*` has no aliases. `#` starts a
comment, and a word with several lines gets all of them.

The grammar of a line of `aliases.txt`:

```
line   := [word ':' alias ((',' | ';') alias)*] ['#' text]  # one a line
word   := char+                 # char: any but blanks, : and #
alias  := (any character but , ; and #)+  # blanks around it dropped
text   := any characters
```

**Edit ▸ Aliases…** (or **Aliases…** in the Advanced part of the
Settings) edits the file and every window searches again; you can also edit
it with any text editor, and a window reads it when its journal reloads.
Before 4.8 each journal kept its own `aliases.txt`; the first one opened
moves it to `~/lib/dayjournal`.

## The list

The list groups the images by year, month and week. HTF captures go in
an HTF group at its top. Weeks start on Monday,
and each week profile is listed first in the week it is for. Click a
closed group to open it and go to its first image, an open one to close
it, or use ←/→ on it to open or close it. In the data list a click on a
closed year, month or week opens it and goes to its first row (the week). The small triangle above the list opens all the groups, or closes them
all when some are open. At start only the last year, month and week are
open, and the week before too when the last one has a single day. Moving to
an image opens its groups, and a search opens the groups of what it finds.
A week that spans two months is listed in one of them only, the one with
more of its days, so its days stay together (the data list does the same).
On a tie it stays where it was, so a week doesn't move as its days come
in until a day makes the other month win.

The thin line on the left of the list (and of the data list) has a circle
by each row that opens or closes. Scrolling on it zooms the list there:
scrolling up on a closed group opens it, and on an open one opens the
groups in it; scrolling down closes the groups open in the row, then the
row, then the group it is in. The row under the mouse stays where it is.
The calendar below the list goes to any date.

Weeks are numbered in calendar weeks from the first one in the journal,
which is 1: `5. Week 26 Oct` is the fifth week since then, counting weeks
without images too. Each day is one row. A day with several images shows
them side by side in its row, after the day, as compact names: its letters,
`a` for the first (`day261026.png`), then `b`, `c`... with ✎ on the ones
with notes or drawings, and the one shown highlighted. Click one to show
it, or use ← and → on the row to go along them; hover one to see its name,
notes and tags. Week profiles get a row of their own in the same way, taller, with the
profile of the week drawn at its right (see below). Above the list, the count says how many images are
shown, of how many, and how many weeks have images (`12 of 40, 9 weeks`).

The profile of a week is the line of the swings that frame it: Monday
up, Tuesday down, Wednesday up to the high of the week, Thursday down... It
is found in the week profile's image, a TradingView chart of the week: its
candles, from the dashed blue line where the week starts (Sunday evening)
to the end, with the dotted blue lines between days drawn faintly behind
the profile. Only the swings of about a third of the week's range or more
count. The images are only read, never changed; the profiles found are kept
in `weekprof.json` in the journal, and found again when an image
changes. A chart with other kinds of candles, or the whole screen captured,
may give a wrong profile or none.

**Edit ▸ Adjust Profile…** (⇧⌘R) draws the profile of the week shown
on its image, in red, to fix it by hand: drag a point to move it, click a
segment to add a point there, right click a point to remove it. A double
click (or Return) keeps the result, and Esc leaves the profile as it was. A
profile adjusted by hand is kept even if its image changes; the image
itself is never changed.

**Edit ▸ Match Week…** (⇧⌘M) compares the week shown, usually a week in
progress (a capture of the week so far, from Sunday to now), with the same
days of the other full weeks of the journal, each scaled to its own range so
the size of the moves does not matter. A window lists the closest weeks
first, with how well each matches; click one to show it. While the window
is open, the list shows the score of each week next to its profile, the
part matched drawn in red and the rest, what came after, in the usual
color. Closing the window ends the match.

Beside the triangle, **m** closes the list down to the months, keeping the
last month open with its weeks and the days of its last week, and **w**
closes it down to the weeks, keeping the days of the last week.

Double click an image in the list to change its date, or whether it is a
week profile. The window is the one used when adding captures, titled
*Change Date*, with the dates read in the image. **Change** renames the
image, with its notes, drawings and tags, to the name shown in **Saved
as**; keeping the date keeps the name.

To move an image to another day, drag it from the list to that day in the
calendar (go to another month with the calendar's arrows first). The day
under the image is selected while you drag; dropping renames it, with its
notes, drawings and tags, to the next name free for that day. A week
profile dropped on any day goes to the week of that day, named on the
Sunday before it. Dragging an image to the Finder or to another DayJournal
window copies it there.

To change the order of the images of a day (or of the week profiles of a
week), drag one of its names in the row and drop it before or after another
one: a line shows where it goes. The images of that day are renamed, with
their notes, drawings and tags, to keep the new order with the usual names:
the first `day261014.png`, then `day261014b.png`, `day261014c.png`... with
no letters left out.

Right click an image in the list for **Cut**, **Copy** and **Paste**
(⌘X, ⌘C and ⌘V work too while the list has the focus). Copy an image, open
another journal (or keep this one) and paste: the image is copied there with
its notes, drawings and tags, keeping its date. It gets the next name free
for that date (`day261014b.png` when `day261014.png` is there), so nothing
is overwritten. Cut works the same, but the image leaves its journal when it
is pasted, and is shown in gray until then; pasting it in its own journal
does nothing. Paste also works between two DayJournal windows, and pasting
image files copied in the Finder adds them as captures.

**Delete Capture…** in the same menu (or Del, or ⌫, with the mouse on the
list, or while the list has the focus, or **Edit ▸ Delete Capture…**)
deletes the image selected with its
notes, drawings and tags, and shows the one after it. It asks first; check
**Don't ask again** to delete without asking from then on, and turn **Edit ▸
Ask Before Deleting** back on to be asked again. With the mouse on the image
and drawings selected, Del deletes those drawings instead, never the image. A deleted capture can't be
recovered from DayJournal.

## Moving around

- Click an image in the list, or use ↑/↓ there.
- With the image focused (click it): ↑/↓ for the previous or next
  image, Home/End for the first or last. ← goes up, from a day to the
  profile of its week and from a week to the HTF; → goes back down the
  way it came (else from a week to its first day, and from the HTF of
  the data to its last week). **I** hides or shows the indicators. While
  writing in a text box the keys go to the text.
- On a data chart, type a time frame and Return to change it, as if
  picked in the tools at the mouse: the time under the mouse stays
  where it is. A number is minutes (`1` `5` Return is m15), and a
  letter after it says hours, days or weeks (`4` `h`, `1` `d`, `1` `w`;
  `1` ⇧`M` for months). It works with the tools at the mouse up too;
  Esc drops what was typed, and the status bar shows it meanwhile.
- PgUp/PgDown anywhere for the previous or next image, ⌘Home/⌘End for the
  first and last.
- **Week** (⌘W) goes from a day to the profile of its week, and back to
  the first day of the week.
- Click a day in the calendar to see it. Days with images are in bold
  blue, and the ones the search hides are grey; a day without an image
  goes to the next one that has one.

Searching, the arrows and the calendar move through the images listed.

### Bookmarks

**Bookmarks ▸ Add Bookmark…** (⌘D) keeps a name for what is shown: a
capture, or a chart of the data (a day, a week or all the data) in its
time frame, with the study shown, if one is. It asks the name (the day
and study by default) and the group it goes in, picked or typed as names
between slashes for a subgroup (`ICT / FVGs`); one not there is made, and
none is the top. The Bookmarks menu lists them, a submenu for each group;
picking one shows it, going to the data view or out of it as needed. One
of a day or capture no longer in the journal says so in the status bar.
A query of **View ▸ Queries…** is bookmarked with the **Bookmark…**
button under its saved queries: it keeps the query and its time frame,
and picking it opens the Queries window with it and runs it.

**Bookmarks ▸ Bookmarks…** (⌘⌥B) opens them in a form that stays on top,
in their groups. A click on one shows it. Drag bookmarks and groups to
arrange them: into a group, or between rows. The right button adds a
bookmark of what is shown in that group, a new group or subgroup, and
renames (or double click) or removes a row; a group with something in it
is asked about first. ⌫ removes the row picked, Return shows it.

They are kept in `bookmarks.txt` in the journal's folder, a plain text
file: a group is a line of its own with what is in it below it one tab in,
and a bookmark is `name = data kind day tf study` (kind `d`, `w`, `h`, or
`gw`/`g` for a global study; `-` for none) `name = capture file` or `name = query tf text`.

## The image

**Fit** (a magnifier with a double arrow) fits the image in the window,
**Real Size** (a magnifier with =) shows it at its size, and **Zoom +**/**Zoom
−** (a magnifier with + or −) zoom. On a trackpad, a double tap with two
fingers zooms in, zooms in again, and fits again, keeping the point tapped
in place, and pinching zooms in and out. Drag to move around. Scrolling
works as on the data charts: by the left or right edge it stretches the image up and down, and by the
top or bottom edge sideways; anywhere else it scrolls. With ⇧ held,
scrolling anywhere zooms in or out around the mouse. A double click by
an edge makes the image as tall as wide again, and **Fit** fits it
unstretched. **View ▸ Open
in Preview** opens it with the system viewer, with the drawings shown on
it: a PNG at the image's size, made in a temporary folder (the image itself
when nothing is drawn).

The cursor is a crosshair: a dashed horizontal and vertical line through
the mouse, across the whole image, so you can see the same level or time at
other places of the chart. It hides while you draw, drag the image or write
a text, and comes back when you move the mouse again. It is always on. On
the data charts its price and time are shown on the price and time axes.
While DayJournal waits for you to give it points (drawing a line or a
fib, picking what a note is for, scaling or cropping a panel) the cross
of the mouse is red.

**Hide** on the drawing bar (or H with the image focused) hides all the
drawings, to see the image as it is; the button then says **Show**, and
pressing it (or H) brings them back. Hidden drawings are kept and saved, and
stay hidden as you go to other images, until you show them, draw something
new or paste drawings.

**Copy** on the drawing bar (⇧⌘C, **Edit ▸ Copy Image**, or **Copy Image**
when you right click an image in the list) copies the image with its
drawings to the clipboard, at its own size, to paste it in a message, a
document or another program; on a data chart, with the HTF graphs inset
on it (see Graph In Graph). ⌘C in the list still copies the capture, to
paste it in another journal.

### Scaling one of two charts

Some captures hold two charts side by side, with different vertical scales.
**Edit ▸ Scale Panel…** (⇧⌘S) scales one of them vertically so its price
levels match the other one's. Click where the two charts meet (a blue line
follows the mouse), then click on the chart to scale, near its time axis:
below that line the chart stays as it is, so its times do too.

Then drag that chart up or down to put one of its prices on the level the
same price has in the other chart: a white line across the whole image
follows that price (and the mouse), so you can see whether they line up.
Then scale the chart with the scroll wheel (or the trackpad), or by dragging
up or down with shift held: it stretches or shrinks keeping that price where
you put it. Drag again to move it, from any price; that price is then the
one kept in place. The status bar says the scale.

Double click when done: DayJournal asks whether to replace the image with
the result. Yes saves it over the capture's PNG, at the same size (what goes
past the top is cut, and what is left empty is filled with the chart's
background), No puts the image back as it was. Clicking first beyond either
side of the image scales the whole image instead. Esc, or the right button,
cancels. The drawings on the chart scaled, above the line, move and scale
with it, so they stay on the same prices; the others stay where they are.
They are saved with the image.

### Cropping a capture

**Edit ▸ Crop Panel…** (⌥⌘C) cuts the capture shown to a rectangle, to keep
one chart of a capture with two, or to drop the borders of the screen.
Drag the rectangle to keep: what is outside it is dimmed. Drag its edges or
corners to change it, inside it to move it, or outside it for a new one;
the status bar says its size. Double click or Return when done: DayJournal
asks whether to replace the image with what is inside the rectangle. Yes
saves it over the capture's PNG, No leaves it as it was. Esc, or the right
button, cancels. The drawings move with the charts, so they stay on the
same prices and times; those outside the rectangle are kept, out of sight.

**Scale Panel** and **Crop Panel** are in the gear's menu too, below
**Match Week**.

**View ▸ Toolbar** shows the buttons of the toolbars with their icons and
text, their icons only, or their text only, in every window; the choice is
remembered. It applies to the drawing tools too, each with its own icon (an
arrow pointer for **Select**, a pencil, a line, an arrow, a circle, a
rectangle, a T and the Fibonacci levels). A button without an icon keeps
its text. The gear at the end of
the toolbar is a menu with **Swing Times**, **Strategy Tester**, **Queries**, **Match
Day**, **Match Week** and **Download m1 from TradingView**. In the drawing tools, **Copy** (two sheets) copies
the image with its drawings, and the eye hides the drawings; it is struck
out while they are hidden, and a click shows them again.

The **List** and **Notes** buttons, at the left of the toolbar (**View ▸ Show List**, ⇧⌘L, and **View ▸
Show Notes**, ⇧⌘N) hide and show the panel on the left (the search, the
list and the calendar) and the tags and notes under the image, so the image
gets the room. The window remembers them. **Search** (⌘F) and **Edit
Notes** (⌘N) show their panel again.

## Drawing

The buttons above the image, on the left, draw on it: **Pencil** (free hand), **Line**,
**Arrow**, **Ellipse**, **Rect**, **Text**, **Fib** and **Trade**. With the image
focused the keys S, P, L, A, C, R, T, F and O pick the tools too.

Lines, arrows, ellipses and rectangles are drawn as fibs: click the first
point, move the mouse (the drawing follows it) and click the second point;
a drag from one to the other does it too. The right button, or Esc, drops
the one being drawn. A double click on the second point extends it: a line
goes across the image, an arrow on to the edge of the image, and a
rectangle to the right edge. Hold Shift to keep a line or an arrow
horizontal or vertical.

- **Line** and **Arrow**: from one end to the other.
- **Ellipse**: first its center, then any point of its edge; the ellipse
  goes through it (Shift makes it a circle). Selected, it shows its center
  and the ends of its two radii, across and up: drag the center to move it,
  and the end of a radius to change that radius (with Shift, both, as a
  circle).
- **Rect**: a corner, then the opposite one.
- **Text**: click where the box goes and type; click elsewhere or press Esc
  when done. Its menu has looks for the text boxes: **note** (black, framed, on white), **plain** (black, no frame, no background) and **bigblue** (blue, framed, on white, larger), and your own. Double click a text box (or right click ▸ **Look…**) to set its color, **Text size**, **Text style** (Normal, Bold, Slant, Bold slant), **Frame** and **Background** (a color, or none to see through it) with its **Transparency** (16% unless changed; the text and frame stay solid), and type a name in **Save as** to keep it. Hold the button down on a text box already selected (half a second) to write in it, there: its caret, always shown while writing, says where the keys go. While writing, a click in the text moves the caret there, even over another drawing; a click outside it or **Esc** ends the writing. A plain click on drawings that overlap picks the next one under the mouse.

After each drawing the tool is **Select** again, so the next clicks don't
draw another one: press **Tab** to take the tool you drew with again (Tab
in a tool goes back to Select). **Space** shows the tools at the mouse, with
their menus (the kinds of rectangle, the fib levels and the looks saved);
picking one takes it and hides them, and the bar itself stays as it was.
They are the tools of the chart under the mouse, in whatever window
(that window comes to the front): the tool picked is that chart's.
Point to type, as in acme: the chart under the mouse is the current one,
with no click needed. It gets the keys, and a key typed with the mouse on
a chart of another window brings that window to the front and goes to
that chart (not the menus' shortcuts, nor while you type in a box). The
current chart has a thin, soft blue border.
While a point is being placed or dragged, Space held keeps it level or
plumb with the other one instead (see Select below).
On a data chart they start with its time frame (m15, h1...): its menu, or
the wheel on it as on a tool's looks, shows the chart (the pane's, in the
multi-TF view) in another one.
The wheel on a tool's button pops up its menu of looks (fib sets,
rectangles, lines saved...) centered on the button, with the one in use
on it: the wheel turns the looks through that row, round and round, one
at a time, and a click or Enter takes the one lit; Space, or the mouse leaving it,
closes it. The same goes for the tools Space shows at the mouse: Space on
the menu goes back to them, and Space again closes them. A click
elsewhere just closes them and the menu.

Press **?** in a window (or **Help ▸ Keyboard Shortcuts**) for a popup
with its keys: those of the drawing tools and the image, the ones that
move through the days and captures, and those of the menus. Any key or
click closes it. A ? typed in the notes, a search or a text box is just
typed.

On a chart drawn from the data, **Magnet** (the magnet next to the tools,
or M with the chart focused) makes the points of what is drawn, and of
the handles dragged, go to the open, high, low or close of the candle
nearest: that of the candle under the mouse (or next to it) nearest in
price, when it is within a few pixels of the mouse (16 on the screen).
On a time frame above m1 the point goes to the first m1 candle making
that price (the first at the high or low, the first for the open, the
last for the close), so it is on that candle on the m1 chart too.
Points away from the candles, far above or below their prices, out in the
margin or over the axes, stay where clicked. The magnet stays on or off for every chart until
pressed again; it is not shown on the captures.

Undo and Redo go back through everything drawn on an image since the app
was opened: going to another image and back, or zooming a data chart,
keeps them.

**Line**, **Arrow** and **Ellipse** open a window when you double click
them, to change their **Color**, **Width** and **Style** (solid, dashed,
dotted) and give them a **Label**, with its **Text size** and **Label
color**. An ellipse can also have a **Fill**, with its color and
**Transparency** (0% hides what is under it), for the inside alone: its
border stays solid; once filled, a click anywhere in it picks it. The label goes **Above**, **Center** (across it; the line stops
around the label) or **Below**, and **Left** (at its left end), **Center**
(in its middle) or **Right**. For lines and arrows, **Right** puts the label
past the right end of the line, kept inside the image.
A line (not an arrow) also has **Extend**: **Before** (left, or up for a
vertical line), **After** (right, or down) or **Across**. Across, a
horizontal line goes from the left edge to the right one, a vertical one
from top to bottom, and any other to where it meets the edges; on a data
chart, the edges of its plot, where the candles end (not over the title or
the axes); before or after, only on that side of its points. Its ends stay
where they were, for its handles. The right button on the part of an
extended line or fib past its points gives **End Extension Here**: it stops
there (one stop on each side of a line), still extended for its label and
the rest; **Extend Fully Again** takes it to the edges again. Extended, a horizontal
line's label goes by the left or right edge (**Left**, **Right**), above,
across or below the line; a vertical line's by the top or the bottom
(**Above**, **Below**: the form says **Top** and **Bottom**), left of it,
across it or right of it; **Center** keeps it in the middle of its two
points. **Mark its price or time on the axis**, on a data chart, shows the
price of a horizontal line extended on the price axis, or the time of a
vertical one on the time axis, in the line's color.

To copy drawings, select them and press ⌘C (Ctrl+C elsewhere). ⌘V pastes
them under the mouse, selected, on this image or on another one (in
DayJournal or RoadBook); with the mouse off the image they go a little to
the side of where they were. **Undo** removes them.

A picture on the clipboard (a screenshot copied, an image copied from
another program) is pasted the same way, with ⌘V on the image: it becomes
a drawing of that picture under the mouse (in the middle with the mouse
off the image), as large as it is, or less than half the view each way
when it is larger. Drag it to move it, and a corner to make it larger
or smaller, its aspect kept; Del and **Undo** remove it. On a data chart
its top left corner stays at the time and price where you put it, and
it keeps its size as the chart is zoomed. It is kept with
the drawings (the picture itself, in the drawing's file), so it goes
wherever they go: copied, saved, in captures. Files copied in the Finder
are not pictures to paste: ⌘V in the list still pastes them as captures.

**Rect** draws a rectangle, just its border at first. Double click its
border (anywhere on it once filled) to set:

- **Width** and **Style** (solid, dashed or dotted) of its border;
- **Fill**, with its color and **Transparency** (0% hides what is under it);
- **Line across the middle**, dashed, with its color;
- **Label** (FVG, OB...), aligned **Center**, **Left** or **Right**, written
  across the middle of the rectangle (the middle line stops around it), with
  its **Label color**.

The arrow next to **Rect** picks the kind of rectangle to draw: **Plain**
(just the border, in the drawing color) or one already set up, with its
colors, fill, middle line and label:

| Kind | Looks like |
|------|------------|
| BRK | green border and fill, green middle line |
| MB | green border and fill, green middle line |
| FVG | black border, light orange fill, black middle line |
| IFVG+ | orange border and fill, red middle line |
| IFVG- | blue border, light cyan fill, black middle line |

Picking a kind with rectangles selected changes them to it instead.

In these windows the drawing shows each change at once, colors too while
you pick them; **OK** keeps the result and **Cancel** puts it back as it
was.


**Fib** draws Fibonacci levels. Press on the first point (level 1) and drag
to the second one (level 0), or click one and then the other. Then move the
mouse and click where the lines end, or double click on the second point to
take them to the right edge of the image. While you draw it, a dashed line
shows where the second point (level 0) is. Esc or the right button drops a
fib not finished. Each level has its number just past the right end of its
line, centered on it; lines taken to the edge of the image stop short of it
to leave room for the numbers.
The arrow next to **Fib** picks the levels:

| Set | Levels |
|-----|--------|
| OTE (the default) | 0.5, 0.62, 0.705, 0.79 |
| Quadrants | 0, 0.25, 0.5, 0.75, 1 |
| PO3 | the quadrants and −0.5, −1, −1.5, −2, −2.5, 1.5, 2, 2.5, 3, 3.5 |
| Custom… | a form with 20 levels in two columns: check the ones to draw and type their values |

The custom form starts with all the levels above, and two blank ones, and
remembers what you set. Its **Draw the diagonal** box adds the dashed line
from the first point to the second; the other sets never draw it. Its
**From 2** box starts the lines at the second point instead of the first, so
they go from the second point to where you clicked the third; while you
draw it they still start at the first point, so you see the levels. Picking a
set with fibs selected changes their levels instead. Double click a fib
(on one of its lines) to open its levels, checked, and change them, or
draw its diagonal, or set the **Width**, **Style** and **Color** of its lines,
whether its levels go at the **Right** of the lines or at their **Left**
(**Labels**), their **Size** and style (Normal, Bold, Slant), and whether its lines go on to the right
edge (**Extend right**, as a double click on its last point does); a name
there keeps them in the menu too (all but Extend right). The fib shows
the levels as you check or type them, and so do the fibs selected while the
custom form is open; **OK** keeps them, **Cancel** puts them back, and
**Undo** puts the old ones back. A color picked from the bar's **Color…**
shows on what is selected while you pick it, the same way.

**Clear** in the custom form unchecks all the levels, to start a set from
scratch. Type a short **Name** before OK to keep the levels in the Fib menu,
after the built-in sets, or pick one from its pull-down list (the names in
the menu) to replace it. A name already in the menu, built-in or saved,
asks whether to replace that one; **No** goes back to the form to pick
another. This goes for the looks saved from the other forms too, and for
renaming in **Edit Saved…**; only Plain and Custom can't be used.

Rectangles, lines, arrows and circles can be kept the same way: double click
one, set how it looks, and type a name in **Save as**. Its color, width,
style, fill, middle line and label, with the label's **Text size** and
**Text style** (Normal, Bold, Slant; labels start bold), not its size or
place, go to the menu of its tool, and picking it there draws the next ones like it (or changes the
ones selected). **Plain**, first in each menu, draws with the color, width
and style chosen on the bar. **Edit Saved…** at the end of each menu lists
the ones saved there, to change (**Edit…** opens its form: the levels of
a fib, or the color, style, label... of a rectangle, line, arrow or
circle; **Edit All…** does the same and, on OK, gives the new look to
every drawing that had the old one, on every day and capture: those
shown in one Undo, the others saved at once), rename (double
click) or remove them. The built-in rectangles label in 14, bold. **Edit ▸ Edit Looks…** changes many looks at once: on the left a tree
of all the looks (**All**, then each kind, Line, Rect, Text, Fib..., then
each of its looks, built-in and saved) where checking a node checks all
under it; on the right the properties (**Color**, **Line width**, **Line
style**, **Text size**, **Text style**, **Label color**, **Label
placement**, **Label above or below**, **Fib labels**, **Extend**,
**Transparency**, **Text frame**), each with a check to apply it and its
value. Each look checked gets the properties checked that its kind has.
With **Also the drawings made with these looks**, the drawings made with
one of them (those with its label, such as EQHs, or a fib with its
levels; a look with no label goes by all of it) get the properties
checked too, whatever else was changed in them, and with a kind checked
whole (**Line**, or **All**) every drawing of that kind does, whatever
its look. Shown ones can be undone, the others are saved at once.
**Apply** applies and keeps the form open for more changes; **OK** applies
and closes it. The ones saved are kept
sorted by name, ignoring case and punctuation. They are
shared by DayJournal and RoadBook. Lines keep **Extend** too. A fib set's
form there also has its line **Width**, **Style** and **Color**, and so does
the custom form; once a set has its own, the fibs drawn with it use them
instead of the bar's.

The built-in ones (the OTE, Quadrants and PO3 fib sets, and the BRK, MB,
FVG... rectangles) are listed there first, marked built-in: **Edit…**
changes them like the saved ones, and **Remove** puts one back as it came
instead of taking it out of the menu. They can't be renamed or moved.

Click a drawing with the right mouse button for a menu of the
configurations of its kind: the fib sets, or the rectangle looks and the
ones saved for lines, arrows and circles. The one it has is checked, and
picking another changes it to that one (and the others of its kind
selected with it), in one **Undo** step. The bar keeps what it draws next.
Picking one in the menu of a drawing button (OTE in the fib one, say) also
takes that tool, to draw one, and changes those of its kind selected.

The **Detach** button (a window with an arrow out of it) at the start of the drawing buttons detaches them as a
small floating bar that stays on top of every window, so you can keep it
where it suits you. Click it again, or close the bar, to put it back.

**Select** (the usual tool) clicks a drawing to select it, drags it to move
it, and Del or **Delete** removes the ones selected. Shift-click selects
more than one. A drawing selected shows small squares (handles) where it can
be reshaped: the two ends of a line or arrow, the corners and the middle of
the sides of a rectangle or circle, and the two points and the right end of
a fib. Drag one to move just that point: a side's handle moves only that
side (the right one widens a box keeping its top and bottom). With shift, a
line's end stays level or plumb with the other, and a corner moves only
across or only up and down, as the mouse goes most. Holding **Space**
while a point is placed or dragged (the second end of a line being drawn,
or a handle) does the same as shift, and shows no tools. A drag with ⌘
held on a drawing leaves a copy of it where you let go (the original
stays; one Undo takes the copy away); a ⌘-click without moving copies
nothing. A drag that starts
within about 16 pixels of a point of a drawing moves that point, selected or
not, rather than the whole drawing; on a trade position, a drag on or near
the line of its stop, target or entry, or anywhere inside its stop or
target zone, moves only that level, up or down. Drag from elsewhere inside
it (by its exit area) to move all of it. **Undo** puts it back. Hold the button on a text box selected to change its text (a double click opens its look); emptying it
removes it. Dragging the image itself moves around it, as before.

The color button (black at first), the width list (2 px at first), the line style list (solid, dashed,
dotted) and the text size list (**Aa 14** by default, for text boxes, labels
and fib numbers) set how new drawings look, and change the ones selected.
**Clear** deletes every drawing on the image; **Undo** brings them back. **Undo** and **Redo** (⌘Z, ⇧⌘Z) undo and redo the
drawing changes of the image shown. On the bar, Undo, Redo and Delete are
icons: the curved arrows and the bin.

Drawings are kept until you **Save** them (⌘S, or the Save button in the
toolbar); meanwhile the window title says *(unsaved)*. You can go to other
images and draw there too before saving, and Save writes them all.
Quitting or opening another journal with unsaved drawings asks whether to
save them. They go in a file with the image's name and a `.drw` extension
(`day261014.drw`), and saving an image without drawings removes its file.
Notes are kept the same way: Save writes them with the drawings.

Drawings are kept in image coordinates, so they stay in place when zooming.
The words in the text boxes and labels are found by the search, as the notes are.

### Trade positions

**Trade** (O) draws a position, as TradingView's long and short position
tools: click at the entry, then at the stop, then at the target. While you
place them the position follows the mouse, so you see how it will be; a
right click (or Esc) drops it. A stop under the entry makes it a long, one
above a short. It draws a green zone to the target and a red one to the
stop, with their tags: on a data chart, only their points from the entry
(and, by the label, those of the exit); elsewhere, the target's R. The tags
go right of the zones, so the candles in them are seen; a double click on
it asks for its label and for **Text**, right of it or in the middle of
its zones. On a data chart it also tags the price axis and the time axis
with its entry's price and time and its exit's (the exit's left out where
it would be over the entry's). Like other drawings it can be selected, moved (its handles move
the entry, the stop, the target and the end), hidden, deleted, copied and
undone.

A trade sent from RoadBook is drawn as one of these (see From RoadBook),
with its exit as a dashed line, kept as a drawing of the day not yet saved:
Save keeps it, and sending the same trade again replaces it.

## The data view (m15 data)

Besides the captures, a journal can keep the 15 minute candles of its
market, exported from TradingView as a CSV (`time,open,high,low,close`, the
time in seconds, as TradingView writes it). **File ▸ Import Data…** (**Import** in the toolbar), or
dropping the `.csv` (or a `.zip` with it) on the window, adds them to
compressed files in the journal directory named after the day of their first
candle, `MNQ-260102.m15.csv.gz`. A file is not made larger than about 512 KB
(a year and a half of m15 candles): when it is full, the candles that come
after start a new file. Data files named otherwise, from before, are renamed
so when the journal opens. A file imported later adds only
the candles after the last one kept (and any before the first), so
exports that overlap don't make duplicates.

A CSV of trades instead (TradingView's list of trades or history of
orders) is told apart by its header: imported or dropped here, it opens in
**File ▸ Import Operations** (see Importing operations), and nothing is
added to the data.

**View ▸ Data View** (⇧⌘D, **Data** in the toolbar, which says **Captures**
while in the data view, to go back) shows, instead of the
captures, the weeks with data by year and month, each with its days, and at the right of each
row its profile. The **Weeks** and **Days** boxes list only the weeks or
only the days, and **+**/**−**, **m** and **w** open and close the groups as in
the list of captures: the swings that frame it, as in the week profiles. Picking
one draws its candles where the capture goes, in New York time: a week from
Sunday 18:00 to Friday 17:00 with its days, a day from 18:00 the day before
to 17:00 with its Asia (20:00–00:00), London (02:00–05:00), NY AM
(07:00–11:30) and NY PM (13:30–16:00) sessions, the times of the ICTlevels indicator, as boxes from their high to their low. The profile
is drawn over the candles, and the notes area says the open, high, low,
close and range, and each session's range. Previous, Next, First, Last and
Week (day ⇄ its week) move through the data, and the calendar goes to a day.

The first row of the data list, **HTF**, draws all the data in one chart,
weekly unless D or M is picked (an intraday time frame shows weeks). On D,
W and M, and on the continuous view of a day or week, the chart has all
the candles since the first data, the view starting on the last ones; the
crosshair says the date (`Mon 14 Oct 24`, `Wk 14 Oct 24`, `Oct 2024`)
instead of a time. Adding a chart of it (**Add Capture** from the data view
on D, W or M) saves an HTF capture named after the first day in view. The
multi-TF grid is left while on the HTF row, and comes back after it.

Switching the data view on goes to the day or week of the capture shown;
switching it off (**Captures** in the toolbar) goes back to the capture of
the day or week the data view was on, or the nearest one.

You can draw on the charts of the data view as on a capture. **Save** keeps
the drawing of each day or week in a file of its own, in the journal's
`m15draw` folder (`d261117.drw`, `w261116.drw`). The windows open on a
journal share what is not saved yet: what is drawn or changed in one
shows at once in the others where it belongs, Save in any of them saves
it all, and closing a window while another stays open on the journal
asks nothing (the last one asks); and the list marks those
rows with ✎ (rows with drawings or notes not saved yet are written in
dark blue, with a blue dot right of their label, in the data list and in
the list of captures; the weeks, months and years holding them get the
dot too). A closed week or month shows the ✎ and ¶ (notes, see below) of
the rows hidden in it, after its label; open, only its own. What is drawn on a data chart is kept at its times and prices, so it
stays on the same candles when a day goes on and its prices get wider, on
a window of another size and in another time frame. Drawings kept before
(in the chart's pixels) are read as they were and kept in times and
prices when saved again.

What is drawn on a chart in a time frame shows also on the charts of the
same moment in that time frame and in those below it (under D): a level
drawn on the h1 chart of a day is on its m15, m5 and m1 charts, and on
those of its week; one drawn on a week's m15 chart is on the m15 charts of
its days and below. m1 to m5 show each other's drawings too, but for text boxes, which show only on time frames up to twice their own (an m1 one on m2, not m5), and fibs, lines and boxes, which show on a higher one only when they take three of its candles at least (an extended line, the part drawn; a fib's levels a few pixels apart there), a fib also only
when its points 1 and 2 are still swing highs or lows there (of the
wicks, or of the candles' bodies for a fib drawn on bodies, as a PO3's), a line
or box only when its label takes half its length (width) at most there,
and a box only when its top and bottom are each a few ticks at most
from an open, high, low or close of a candle there. Fibs, lines, boxes
and notes go higher still, on any time frame under D (an m1 fib on
h1), by those same rules; other drawings of m1 to m5 stop at m5. In the multi-TF view a drawing shows only on
the pane of the time frame it was drawn on, or of the nearest one (m3
is nearer m5 than m1), global ones too; other windows show them as
said.

The form of a drawing on a data chart (a double click on it) has two
rows more. **Show up to** picks the highest time frame it shows on
(under D): there and below, it shows whatever the rules above say (a
short level with a long label, a box on no prices, an ellipse), and
never above it; *By the rules* goes back to them. An extended vertical
line shown up to a time frame shows on every pane of the multi-TF view
up to it, not only on that of its own. **Drawn at** makes it a drawing
of another time frame, as if drawn there (as Move Here does, below).
Both are one undo step with the rest of the form.

A text box never hides candles: when a
change of scale or time frame puts candles under it, it is shown at the
nearest place clear of them, and kept where you put it.

A text box, a line or a box can be a note for drawings, swings and
candles (an EQHs level a note for its two highs, a box for a fib):
right click it ▸ **Note for…**, then click the drawings (a click again drops one),
click a high or low for its swing, and drag across candles for those
times (the chart doesn't move meanwhile). Where drawings overlap, a
click again at the same place drops what the last one picked and picks
the next drawing under it, then the swing there, then nothing, round
again; a double click or Return ends, Esc or the right button drops it
all. The menu then says what it is a note for, and **Not a Note** makes
it a plain one again. A note shows on higher time frames while all
it is for shows there: its drawings, its swings still swings (a high
or low not under or over the candles next to it; a point a candle off
it still finds it), and its candles three or more there.

It stays the drawing of the chart it was made on:
moved, changed or deleted on a lower one, it changes there, and **Save**
saves it there. **Clear** clears only the chart's own drawings. The marks
of trades (positions, IN and OUT lines) are not shared.

The same menu has **Mark Time** and **Mark Price**: a vertical line at
that time, or a horizontal one at that price, across the chart, with its
time or price on the axis. They take the look of the line saved as
**t-mark**, if there is one (else a thin dashed blue line), and are
drawings like any other (undo, delete, Save).

To hide a part of a data chart, right click on it where the part starts
and pick **Hide Portion** (in the multi-TF view it is the first item of the
pane's menu), then click where it ends, left or right of there: the part
to hide is shaded as the mouse moves, and a right click hides nothing. The
candles in it (from the one at the first click to the one at the second)
are cut out of the drawing: what comes after is drawn right after what
comes before, with a dashed line where the cut is. The indicators still
run on all the candles; only the drawing leaves them out. A round handle
on the time axis, at the cut, shows the part again (a click: it is
shaded, with dashed lines at its ends) or hides it again; a right click
on it, or Del with the mouse on it, forgets it. Each chart, in each time
frame, has its own hidden parts, kept like its drawings: saved with them
(until then the row is dark blue), and in the study shown when the part
was hidden, so they show with that study, or with all the drawings, and
go or are renamed with it. A capture of the chart (Add Chart as Capture,
Study to Capture) has them hidden too, and keeps them, so Drawings to
Data reads its time axis with them out and hides them on the chart again,
in the study the drawings go to.

The hour the market is closed, from 17:00 to 18:00 between two trading
days (in a week, and in the continuous view of days), is drawn two
candles wide, not a whole hour, under a light grey band, so the days
don't look apart; in h1 and above the hour is a candle or less, drawn as
it is. So is any other time the market was closed between two candles,
an hour or more long: an early close (Christmas Eve ends at 13:15) and
the holiday after it are drawn as one night. Drawings and indicators keep their times: what is drawn on that
hour is squeezed with it.

**Edit ▸ Adjust Profile…** (⇧⌘R) on the chart of a day or week of the data
adjusts its profile as on a week capture: drag its points, click a segment
to add one, right click one to remove it, double click or Return to keep
it. It is kept in `m15draw` (`d261117.prof`) and used from then on, in the
list and by Match Week and Match Day; **Edit ▸ Find the Data Profile Again**
forgets it.

**Edit ▸ Match Week** also uses the data: it compares the week with the week
profiles of the captures and with the weeks of the data, marked *(m15
data)*. The week is the week profile shown, or, on a day (a capture or a day
of the data), its week from the data up to the end of that day. Picking one
shows it.

**Edit ▸ Match Day** (⇧⌘Y) compares the day shown, a capture's day or a day
of the data, with the other whole days of the data, from 18:00 the day
before. On a capture of an m15 chart in New York time it reads the day so far
from the capture itself: the day starts at the last dotted blue line
(midnight) with candles after it, and the candles are placed by the line
before it (a day is 92 candles) or the dashed line of the week, so take the
capture with the previous Asia session and the midnight line before it.
When the capture can't be read so (another time frame, no lines) or you pick
**the m15 data** in its window, the day comes from the data, up to the time
picked (New York time; the end of the data for a day still going on).
Picking a day shows its capture, or its chart in the data view when there is
none (in the data view, always its chart).

### Lower time frames

**File ▸ Import Data…** also takes candles of a lower time frame, such as an
m1 dump (`time_utc_close;open;high;low;close;volume`, with `;` or `,`, the time
as a number or a UTC date, and as the candle's close when the column says
so). They are kept in files of their own (`MNQ-220103.m1.csv.gz`, at most
about 2 MB each), and made into m15 candles that the m15 data takes as any
other import: only those after its last candle or before its first.

**Download m1 from TradingView…**, in the gear's menu and in File, gets the
last m1 candles of the journal's market straight from TradingView's chart
feed and adds those missing, as Import Data would (holes are filled too).
It asks for TradingView's symbol, the journal's (MNQ is `CME_MINI:MNQ1!`,
DAX `PEPPERSTONE:GER40`), and keeps the one given in the journal. TradingView sends
at most about 5000 candles at once, three or four trading days of m1, so
run it every day or two, or let it run by itself: with **Download its m1
from TradingView by itself** set for the journal (Settings, or New
Journal; on by default), it is downloaded every hour by TradeBar, the
app in the menu bar (see below), and the windows on it read the data
again when candles were added. Without an account some symbols may be refused;
with one, put `TV_USER=name` and `TV_PASS=password` in `~/lib/tvbars` (the
file the `tvbars` script in ~/bin reads; accounts with two-factor login
can't log in so).

A continuous future (`NQ1!`, `MNQ1!`) changes contract every quarter, and
the new one trades at another price. The candles come back-adjusted, as
TradingView's chart shows them with **B-ADJ**: when a download holds a
change of contract, everything the journal keeps from before it (the
candles in every time frame back to the first, what is drawn on them,
the profiles adjusted by hand) is moved by the difference between the
contracts, once, so the data goes on with no jump. A small purple **R** at
the bottom of the chart marks the change, and the journal's `rolls.txt`
keeps each one and its difference. The prices of a trade from before a
change of contract, as RoadBook sends them, are moved the same way to be
drawn on its candles, and its stop and target go back to RoadBook as
they were then.

#### Exporting the data

**File ▸ Export Data…** saves the journal's candles in a zip file, named
`DayJournalNQ-data.zip` by default: a CSV for each time frame kept
(`MNQ.m15.csv`, `MNQ.m1.csv`), as TradingView exports them
(`time,open,high,low,close`, the time in seconds since 1970, UTC, the open
of the candle), and the journal's `rolls.txt` when it has one, telling the
changes of contract the prices were back-adjusted at. Any program (a
spreadsheet, Python, R) reads them, on any system. **Import Data…** takes
the zip back, into this journal or another one: each CSV in it, the m15
first, only the candles missing, as with any other import.

#### TradeBar, the app in the menu bar

TradeBar is a small app of its own, `tradebar.app` next to DayJournal in
/Applications (built and installed with it, macOS only), with an icon in
the menu bar (a candle and an arrow down) and no window nor Dock icon.
It opens DayJournal and RoadBook and keeps the data up to date while it
runs, also with DayJournal closed: every hour it downloads the m1 of the
recent journals set to download by themselves, open or not (not at night,
23:00 to 07:00 local time, on Saturdays and Sundays, nor on the holidays
the US markets are closed all day; the first download after gets what was
missed, and **Download m1 Data** works at any time), and the news
dates (as **File ▸ Update News Dates**) when those known for a report
run out within a week, or were last read a month ago (trying once a day
at most). The DayJournal running reads the data and news again when it
is done. Its menu says when each was last done, and has **Open
DayJournal**, **Open RoadBook** (each started, or brought to the front),
**Download m1 Data**, **Update News** (both at once), **TradingView
Login…**, **Show Errors…** (the errors of the last downloads, whole; the
menu says only which failed), **Add Share Menu
Shortcuts** (DayJournal and RoadBook in the Share menu again, see
[Adding captures](#adding-captures); Shortcuts asks to add each one) and
**Quit TradeBar**. When a download fails it shows the errors once, in a
small window (not a notification: macOS may have those off for it). It logs in to TradingView as DayJournal does: with the
login in `~/lib/tvbars`, else the one kept in the keychain for
www.tradingview.com; the first time macOS may ask to let it read the
keychain (**Always Allow**, so it doesn't ask again). When TradingView
wants a login and there is none, or the one kept expired, TradeBar asks
once for your browser's session on TradingView (TradingView refuses a
password sent by a program, it wants a captcha): in the browser signed in
to tradingview.com, the developer tools ▸ Cookies ▸ www.tradingview.com,
copy the value of `sessionid` and paste it. TradeBar checks it signs in,
keeps it in the keychain (user `sessionid`, for www.tradingview.com) and
downloads again; **TradingView Login…** asks for it at any time.

DayJournal starts TradeBar when it opens, if it is not running. To have
it from the start of the session, add it to System Settings ▸ General ▸
Login Items. With **DayJournal downloads the m1 data and news dates
itself** set in Settings ▸ Downloads (off by default), DayJournal
downloads the journals open, when opened and every hour, and the news
when due, as TradeBar does, and doesn't start TradeBar. Only one download
writes at a time: a lock file, `~/lib/dayjournal/download.lock`, is held
while one writes, so the menu entries of DayJournal say to try again
later when another download is writing; each file is written whole, a
new one put in place of the old.

#### The phone, at home

TradeBar can show DayJournal and RoadBook on a phone or tablet in the
home Wi-Fi, read only, in a web page: **Phone Access** in its menu, off
by default. Turned on, it remembers the network the Mac is in as home
(its router) and shows **Phone QR Code…**: scan the code with the
phone's camera. The page is served with https, by a certificate TradeBar
makes for the Mac (in `~/lib/tradebar-certs`), and the first time the
code opens a page telling how to make the phone trust it, once: **Get
the certificate**, install it in Settings (Profile Downloaded), and turn
it on in Settings ▸ General ▸ About ▸ Certificate Trust Settings. Back
in Safari, the page goes on to TradeBar by itself. There, **Share ▸ Add
to Home Screen** keeps it as an app, with TradeBar's icon (a page kept
there before, without https, has to be added again). The menu says
whether it is on and its address (`https://name.local:8766`).

The page has two parts. **RoadBook**: the result of today, this week,
month and year, the trades newest first (of one type, when there are
several: demo, real...) and each trade with its notes, features and
images. **DayJournal**: the days of the journals opened last, newest
first, in months and weeks that fold (the newest open), with their news,
studies and week profiles; the HTF captures after them. A day (or
**Chart of the week**) is shown as in DayJournal, as its **Data** or its
**Captures**, switched at the top, with **‹ ›** for the day or week
before or after and **Day** / **Week**; a day from the list opens as the
last one was shown. Data is its chart, in the time frame picked (m1 to
h4; first, the one days or weeks are shown in, Settings ▸ Data View),
with its drawings, the indicators on in DayJournal and the notes of its
data; the study chips (**All** and each study) draw only that study's
drawings, in the time frame it is drawn in, scrolled to them. Captures
are its captures with their drawings, titles and notes. View only.
Lower time frames scroll sideways to keep the candles readable.
RoadBook's trades fold in months and weeks too, each with its result.
A tap on a chart or an image opens it alone,
filling the screen, turned to be seen with the phone rotated to the right; **‹ Back**
comes back to the same place.

Away from home, or with the Mac asleep, the page added to the Home
Screen shows what the phone kept: the last week of trades and days, with
their captures and their charts in the time frame they are first shown
in, and whatever else was seen there that week; a line under the top says
the Mac can't be reached, and since when it is kept. The phone keeps it
again at most once an hour while it reaches the Mac.

Only the home network reaches it: TradeBar listens on the Mac's address
there alone, only while it is a private one (10.x, 172.16-31.x,
192.168.x) and the router is the one remembered, and stops when the Mac
joins another network (a café's Wi-Fi). Turned on in another network,
it asks whether to make that one home. A phone is paired by the code: it
has a key the page keeps, and anything asked without it is refused.
**New Code** in the code's window makes another key, and the phones
paired must scan it again. The settings, with the key, are in
`~/lib/tradebar`, readable by you alone. The Mac must be on and TradeBar
running; macOS may ask once (or after an install) to let TradeBar take
connections.

Another feed may quote another contract, so its prices can differ from
those already there by a few points, and by a different amount after each
contract roll. When the candles imported overlap the m15 data there, each
contract's offset is found from the candles in common (the median close
difference, from the first day of a run of days that agree), and the
imported prices are moved by it: the earliest offset for the candles before
the data there, the latest for those after. The status bar says the offsets
used. Roll days and a bad tick may still differ.

The time frame box on the toolbar (or View ▸ Time Frame), in the data
view, picks the time frame of the charts: m15 and
above (m30, h1, h4) always, and with m1 data also m1, m3 and m5, drawn the same
size as the others: zoom in or scroll on its time axis to see
their candles. The profiles, the sessions and the summary still come from
the m15 data. A day without data in the time frame picked is drawn in m15.
A day picked coming from a week (or a capture) is shown in m5, and a week
coming from a day in m15, or as set in Settings ▸ Data View; the time
frame picked then stays from day to day, or week to week. A week picked
in m15 or less is shown from its start: whole in m15, a third of it in
m5 (its candles as wide as in m15), and so on. A view zoomed or moved in
the continuous view and then shown in pages keeps to the day or week of
the page.
**D**, **W** and **M** chart days, weeks and months, made from the m15 data:
the last 130 days, 104 weeks or 120 months up to the day picked (or the
Friday of the week picked), the last one as far as it got by then, with
their months or years on the time axis. Each candle takes the same width,
so there are no gaps for weekends, and scrolling on the time axis shows ten
of them at least. They have no profile, sessions or news lines; the
indicators, the crosshair of synced windows and drawing work there as in
the others.
**Other…**, at the end of the time frame menu and box (and of those of the
multi-TF layout), asks for any other time frame, written as TradingView
writes it: `5` or `45` (minutes), `2H` or `4h` (hours), `D`, `W` or `M`
(also `1D`, `1W`; `m15` and `h4` work too). Time frames that are made of
m15 candles (m45, h2, h3) come from the m15 data; the others (m7, m10, m20)
need m1 data (or that of a time frame they are made of). The one typed is
added to the menu while the window is open.
**File ▸ New Window** in the data view opens another window on the same day
or week, to look at it in another time frame (from the multi-TF view, a
single chart, in the time frame of the pane last selected there). Those
made with the time frames of its button's menu (**New Window in h1**…) are
tiled with the data windows of the journal already shown: each goes to the
tile nearest to where it was, and the new one to the last. On a capture,
the menu has **Data for Capture**: a new window on the data of its day or
week, in the time frame and hours the capture shows, read in it when picked
(a few seconds): the time frame in TradingView's header, the hours from the
labels of its time axis. What was not read is as in this window. **Data
for Capture with Drawings** also puts what is drawn on the capture of a
day on its chart, not saved yet, at the same times and prices, placed by
the labels of its time and price axes. On a capture without its price
axis, the prices are found matching its candles to the data's (the highs
and lows of its wicks, at the times of its time axis), and the status bar
says so; one without its time axis, or whose candles don't match, keeps
them to itself. TradingView shows the prices as they were, so on a
capture of a day before a change of contract they are moved by the rolls
after it, as the data was (see `rolls.txt`). **To Data** (⌥⌘D, **File ▸ Drawings to Data**), the
button in place of **Capture** on the captures, does that in the same
window: it goes to the data view with them. What is drawn on a chart is
kept for its time frame (`d261117-m5.drw`). Both first ask the study the
drawings go to (see Studies below), offering a tag of the capture that is
the label of a study, else the one used last; empty puts them in none.

### Studies

A study is a set of drawings of a data chart that go together, with a
short label: a session (*ldn*, *ny*), a trade (*trade12*), an HTF
idea (*2022rangos*). The row of a day, a week or the HTF in the data list
has, when its charts have studies, a chip for each on its second line:
a click on a chip shows that study, another click on it, or one on the
row itself, all the drawings again. A shift-click on a chip adds its
study to those shown, or takes it out of them: the chart shows the
drawings of all of them. When their labels
don't fit in the row, the chips say *a*, *b*, *c*… instead, in the same
order; the mouse kept on a chip shows its study's label. Shown as a study,
the chart has only its drawings, those of the lower time frames of the
same study too, and what is drawn there is of that study; the title says
which. The others are kept as they were. Drawings made before there were
studies are of none: they show with all the drawings. **None** in the
Study menu shows only those of none, and what is drawn there is of none
too.

What is drawn on m15 and above (h1, h4, D...) goes in a **global**
study (at first one called *global*), not in the one shown: it shows with every study, on every chart of
its time frame and below whose times it reaches (its fibs, lines and
notes also above, by the rules of lower time frames above), whatever the day, week
or month (an h4 level extended right shows on the days after it, across
months too); only hiding the drawings hides it. Put in a study (Study…,
or Put Selected In), a global drawing becomes the chart's own, of that
study (shown on that day, with it); put in *global*, a drawing of the
chart goes to its week's global ones. A global study is kept by week (the
week of its first time), and the data list shows a chip for each on the
row of the week that keeps it, after the chips of its studies:

- A click on a chip shows only that global study (click it again for all
  of them); a shift-click shows or hides that one and leaves the others as
  they were, as with the study chips. Hidden chips are grey and dashed. This
  lasts while the window is open. The chip clicked is also the one drawn in
  from then on, shown light blue.
- Drag a chip from a week's row onto a month's row to keep that global
  study by month (all of it, there), and from a month's row onto a week's
  to keep it by week again (each drawing in the week of its first time).
  What is drawn in a study kept by month goes to its month.
- Its menu (right button): **Show/Hide**, **Draw In It**, **Rename…**,
  **Combine With…** (then click the chip it goes into, anywhere in the
  list; Esc does nothing), **Keep by Month** (or by Week), **Remove**, and
  **New Global Study…**, which asks a name and draws in it from then on.

Renamed, combined, moved or removed, they are not saved until the drawings
are. **Edit ▸ Drawings to Global…** moves the
drawings made on m15 and above before (but a trade's marks) to it, once:
it asks first, saves the drawings and keeps a copy of the drawings folder
(*m15draw.bak-…*).

With several studies shown (a few, by shift-clicks, or all the drawings of
a day, with studies or none yet), what is drawn goes in one of them, whose
chip is light blue (as the New York morning in the profiles) and named on
the Study button (*Study: all → nyam*). A drawing goes in the study of the
drawings nearest it in view, or, with none in view, in a new study,
*anon* (*anon2*… when taken), to rename later. Scrolling makes the study
of the drawings nearest the middle of the view the one drawn in: drawn
in the middle of the New York ones, a box is New York's, whatever was
drawn in before.

The right click menu of a drawing says, greyed, at its top, the study it
is in (*Study: nyam*, *none*, or *anon* on a capture) and the time frame
it was drawn on (*Drawn on: m1*, *(its week)* when drawn on the week's
chart), or *capture*. Drawn on another time frame, that entry is
*Drawn on: m1, Move Here (m15)*: it makes the drawing one of the time
frame shown, as if drawn there (global on m15 and above, as said
below), and shows by its rules from then on; Undo puts it back.

The **Study** button on the toolbar, in the data view, says the study
shown (*Study: all* for all the drawings). Its menu shows all the
drawings, those of no study (**None**) or one of the chart's studies
(the one shown is checked), starts
a **New Study…** (empty till something is drawn in it), and puts the
drawings selected in a study (**Put Selected In**: one of the chart's or
of the ones used last, a new one, or none when all are shown). **Edit ▸
Select All Drawings** (⌘A) selects every drawing in view on the chart
(in the multi-TF view, of the pane last used) or on the capture shown,
not those scrolled out of it; a shift-click on a drawing adds it to those
selected.

**Edit ▸ Study…** (⌥⌘L) with drawings selected puts them in a study (the
label typed, or one offered: those of the chart, then the ones used last);
empty takes them out of theirs, with all the drawings shown. It can be
undone. With none selected it shows a study of the chart, a new one when
the label is new (it has a chip once something is drawn in it), or all the
drawings when empty.

Picking a study shows it in its time frame, the lowest one it has
drawings in (those of the time frames above show there too), scrolled to
the times of its drawings (a *nyam* study shows New York's morning, though
the chart was on London's); in the multi-TF view, the lowest pane goes to
that time frame, unless a pane has it already, and that pane is the one
scrolled (the multi-TF view's now moves past the drawings when they are
after it). The **Studies** box over the list, by **Days** and **Weeks**,
shows the chips of every row or hides them (kept for next time); a click
on a row's ✎ does the other for that row only.
The right button on a row offers **New Study…** there, and on a chip,
showing, renaming or removing that study, or **Put** it **Into** another:
its drawings go to the other one, it goes, and the other one is shown.
The Study menu has the same for the study shown (with several, the one
drawn in).

**Browse Objects…**, on a study's chip menu (global ones too), opens a
small form that stays on top of the other windows. It lists the objects of
that study, by time, each with its kind, label, time frame and start. A
click on one shows it: its chart, in its time frame, with that study,
scrolled to it and selected. The ✕ by one removes it. **View ▸ Studies…**
opens the same kind of form with every study that has objects, by month
and week (newest first), the HTF first. Each week has its global studies
and its own, and then its days with theirs. Open or close the months and
weeks; a click on a day or week shows it, on a study shows it, on an
object shows the object; ✕ removes that study or object. Nothing removed
there is saved until the drawings are.

**Edit ▸ Captures to Studies…** puts the drawings of the captures of the
days in the list (as the search leaves it) on the data of their days, each
as a study: the 1st capture of a day as *ldn*, the 2nd as *ny*, the 3rd
as *pm* (the labels asked, those typed last next time; *capture4*
and so on past them), or, when a capture has a title, as that. A study the
day has already is left out, so it can be run again. A capture with the
same drawings as another of its day (a copy, or the start of another
study) is asked about first. Each capture is read
by the OCR, one after the other, and nothing is saved until **Save**.
**Edit ▸ Study to Capture** adds a capture of the study shown, in its time
frame, titled as the study; **All Studies to Captures…** does it for every
study of the list, but those with such a capture already. The three are in
the **Study** button's menu too.

On the list, **Del** (or ⌫) removes the study shown, with its drawings in
every time frame, not saved until **Save**. A chip dragged left or right
moves the study among the others (the order is kept in `m15draw`, as
`d261117.studies`). The mouse held on a chip edits its label there:
Return renames the study (into another one, if it has that label), Esc
leaves it.

**Drawings to Data** asks the study of the capture's
drawings, and a trade gone to from **Import Operations** is study
*trade* and its number: its position and its IN and OUT lines are drawn
there, and stay there, not saved yet, when going to another trade.

**File ▸ Add Chart as Capture** (⇧⌘K, **Capture** over the list) adds the
chart shown, in its time frame, to the captures of its day (or as the week
profile of its week), with what is drawn on it, which can still be edited
there. The window flashes white when it is taken, as a phone's camera does
(**Take Capture** of the multi-TF view too).

The images DayJournal saves of its charts (these captures, Take Capture,
and the charts it sends RoadBook for a trade) keep inside the PNG what they
show: the symbol, the day, the time frame (or those of the panes), the
trades drawn (entry, stop, target, exit) and the time marks. Dropped on
DayJournal or RoadBook, they are read from there, exactly; a plain
screenshot is read with the OCR, as any other capture. A position on a
data chart names its levels as TradingView does (**Target: +30.00**,
**Stop: -12.00**), with the entry's time green and the exit's red on the
time axis, so RoadBook reads screenshots of it too.

### Candle prices

The title of a data chart says, after it, smaller, the prices of its last
candle in view: open, high, low and close (in a narrow pane, under the
title). Holding the mouse down still on a candle (with the select tool,
off the drawings) shows a popup with its time, its open, high, low and
close, and its ranges high to low and open to close, as absolute values;
it goes when the mouse is let go or moved. While it shows, the times of
that candle are shaded on the charts of lower time frames that move with
this one (the other panes of the multi-TF view, the HTF Graphs, the
synced windows): the m1 candles an h1 candle is made of, say. **Show in
Lower TFs** in the chart's right-click menu, on a candle, shades them
the same way till the next click on a chart.

### Scaling a chart

A data chart is as wide as its window: a wider window shows the hours wider
instead of leaving room at the sides, and it is drawn again when the window
changes size. Drawings stay at their times and prices.

Scrolling over the price axis of a data chart (its right edge), or inside
the chart by its left or right edge, shows more or fewer prices around the
one under the mouse; scrolling over the time axis (its bottom edge), or
inside by the top or bottom edge, shows more or fewer hours, down to half
an hour of a day or two hours of a week, which then label their hours.
Scrolling anywhere else, the center too, moves the chart: up and down over its prices,
sideways over its times. With ⇧ held, scrolling anywhere zooms in or out on
both, around the mouse. A double click on an axis shows all of it again.
The four grey buttons by the price axis move or scale the chart; each chart
(and each pane of the multi-TF view) has its own. The two above the axis
are for the prices, the two under it for the times:

- **Up or down** (above, left; two arrows, up and down): moves the chart up
  or down, at the same scale, to show the candles of the times shown; when
  they don't fit, the close of the last one is put in the middle.
- **Fit prices** (above, right; arrows out to a bar above and one below):
  scales the prices so the candles of the times shown fill the chart, with
  a little room above and below them. The times stay.
- **Fit times** (under, left; arrows out to a bar left and one right):
  around the candle in the middle of those in view, shows its week with the
  Friday before it; or its session (a trading day, 18:00 to 17:00) and the
  one before it; or its session alone; or its part of the session (the
  evening, 18:00 to 23:00; the night and London, 23:00 to 07:00; New York,
  07:00 to 17:00): the longest whose candles are 4 pixels wide or more. On a
  wide window a week of m15 fits, of m5 two sessions, of m1 a part. In D, W
  or M it shows a page of candles. The prices stay: Fit prices after it
  fits them too.
- **Last** (under, right; an arrow to a bar): moves the chart, at the same scale, to end
  at the last candle of its day or week (of the period, in D, W or M; of the
  now, in a pane of the multi-TF view), up or down to show the last candles
  that fit.

Under the mouse, a button or a grip grows a bit and darkens, and its
tooltip says what it does. The chart's title gives its times in EST (New
York time).

The **Page** button of the toolbar (a sheet; in the data view only) picks
how charts go on past their day or week. As pages, scrolling or dragging
on past the start of a day or week goes to the one before, in the same
time frame, at its end, with as many hours and prices shown, around its
candles there; past its end, to the one after, at its start. Click it to
make it **Continuous** (a strip): the chart then shows the candles of the
days or weeks around it too, right after one another (with no gaps for
nights or weekends, between days or between weeks), and scrolling or dragging moves on over
them as a window on all the data; once the middle of the chart is in
another day or week, that one is the one shown, in the list and in the
title, with its notes and drawings. Every window follows the choice.

Zooming in a data chart (**Zoom +**/**Zoom −**, a double click, pinching
on a trackpad) scales its prices and times instead of enlarging the image,
so its axes are always in the window; **Fit** shows all of it again.
Dragging a chart scaled so moves it over its data, to the times and prices
out of view. Each window keeps the scale of each chart while it is open.
What is drawn stays at its prices and times, and is saved as on the whole
chart, so it shows right at any scale. Hiding the drawings (**Hide**, or H
on the image) hides the profile line too; **View ▸ Profile Lines** (on by
default) shows or hides the profile lines on their own, so the drawings
can be shown without them.

### Multi-TF view

**View ▸ Multi-TF View** (⌘⇧T, or the **Multi-TF** button on the toolbar of
the data view) splits the chart into six panes of the same moment, as a
layout of six panes in TradingView: m15 and m1 large in the middle, one over
the other, h4 and h1 on the left and m5 and m3 on the right. The
splitters between them can be dragged. Each pane is a data chart like the
single one: the wheel zooms and scales its axes, dragging pans it (on
to the left as far as the data goes: it takes more days as it reaches the
first it has), the
grey grip sets where its indicators end, and you draw on it with the
tools, its drawings kept with its own chart (the day in that time frame)
and saved with **File ▸ Save**. The crosshair of one shows in the others at
the same time and price. The low time frames need m1 data (see Lower time
frames).

The three little keys at the top right of a pane make its chart fill
the whole window (the others hidden), its row (across the window, or
across the column the row is in) or its column (down the window, or
down the row the column is in). The key of the fill shown is drawn
pressed; a click on it puts the others back, as they were.

There is one list and one notes panel: picking a day there puts all the
panes on it. The pane under the mouse is the one selected (its chart has
the blue border of the current chart, see Space above): the draw bar,
**Undo**, **Redo** and **Copy Image** act on it, and the title and the tags
tell of it. The notes are those of the day, the same in every pane. The
title also says the day and time under the cursor, in any pane.

**View ▸ Time Frame** (and the box on the toolbar) shows the time frame of
the pane selected, and picking another one there changes that pane only:
m2 in place of m1, say. The pane keeps it, also the next time the view is
shown, with about as many candles as the nearest time frame of the layout
shows. D, W and M can be picked too: the pane shows the last 60 days (52
weeks, 36 months) up to the candle of the view's moment; the candle of the
day going on is the whole day.

The layout can be changed: the right button on a pane (off its drawings),
or **View ▸ Multi-TF Layout** for the pane selected, has **Add Chart
Above**, **Below**, **Left** and **Right**, in the time frame picked (left
or right of a chart in a column puts the two side by side there), **Remove
This Chart**, **Add Column Left** and **Right** (with one chart, in the
time frame picked) and **Remove This Column**. **Arrange These Charts in a
Row** puts the charts of that column side by side (only those), and
**Arrange These Charts in a Column** puts them back one over the other.
**Reset Layout** goes back to the six panes, the layout called
**multiTF6**. The chart of the window itself (the middle m15 one at first)
can be moved, not removed.

Layouts can be saved under a name. The toolbar's **Multi-TF** button
turns the view on and off and, when on, has the name of the layout shown
(with a * when it was changed after it was picked or saved). Its arrow
opens a menu, also **Layouts** in **View ▸ Multi-TF Layout**, that lists
**multiTF6** and the layouts saved: pick one to lay the panes out as it
says, turning the view on. The **Save as** field at its bottom saves the
layout shown under the name typed (Return or **Save**), replacing one of
that name, and **Delete** removes one. Each is a text file in
`~/lib/dayjournal/layouts`.

Each chart has a little square box at its top left: drag it to move the
chart, and a blue rectangle shows where it would go as you move it. On
the top or bottom half of a chart it goes above or below it, in its
column; on its left or right quarter, beside it, the two side by side in
that column. On the line between two columns (or between two charts) it
goes in between, a column of its own; by the edges of the view, a column
at the far left or right, or a row under (or over) all the columns.

Click a chart and shift-click others (shift-click again takes one out) to
select charts to join, marked with a dashed orange border; **Join Selected
Charts** keeps the first one selected and gives it the room of all of
them. Charts are joined when they are in one column, or side by side in
one row. The chart of the window can only be the one kept.
The layout, the time frames of its charts and the sizes of its columns
and charts are kept.

The panes start at the same "now", each showing before it as much as suits
its time frame (ten days in h4, three in h1, thirty hours in m15, seven
hours in m5 and three and a half in m3 and m1), and their indicators run
up to it. The room after it is the margin: the same share of every pane,
the "now" (the last candle) at the grey grip on the time axis. Dragging
that grip, in any pane, sets the share for all of them; a double click on
it gives it back (about a tenth, or more for what the indicators draw
there). The "now" is the time set with **View ▸
Multi-TF Earlier** and **Later** (⌘⌥← and ⌘⌥→, five minutes each), else the
a while after the exit of the trade shown, on its day, as far as there are
candles: in each pane a tenth of the hours it shows, at least three of its
candles and an hour (m1, m3 and m5 an hour, m15 three, h1 about seven, h4 a
day), less for a long trade so its entry stays in the pane; drawn as its
position in every pane. Else the end of the day. No
candles are drawn after it, so the view shows only what was known then.
Each pane has its own grey grip at the top, for that pane only (the
others stay where they are): dragged to the left it sets the last candle
its indicators run on, and its candles stay as they were; dragged to the
right, past its "now" (into the margin), it shows more candles, up to
there, the chart stretched to end at them. The title says the "now" of the pane selected. A double click on
a grip puts its indicators back at the pane's last candle, and Earlier,
Later or another trade or day put all the panes together again. Turn it
off to go back to one chart, in the time frame it had.

A double click on a pane where there is nothing (no drawing, no tool at
work), or Return with the mouse over it, moves the other panes to that time
and price, each at its own scale: the point goes as far across and down in
each pane as it is in the one clicked, and the crosshair marks it.

Picking a week in the list shows the whole week, from Monday up to its
end, in the m15 and h4 panes; the others (m5, m3, m1, h1) stay at the
scale they had and show the end of the week. Earlier and Later keep the
week; picking a day goes back to the day.

**File ▸ Import Operations** makes the captures of the trades it sends to
RoadBook of this view, as it is shown then: its panes, as you left them.

The indicators of the six panes run at the same time, each chart's in a
process of its own (as many as the computer has cores, up to six), so
moving the view doesn't wait for one chart after another.

![A trade sent from RoadBook in the multi-TF view](img/multitf.png)

### Graph In Graph

A chart of a higher time frame can be put inside the data chart, on top
of it, so that a capture of a whole lower time frame chart has a part of
the higher one in detail: right click on the chart and pick **Insert HTF
Graph**, drag the rectangle it goes in (a right click cancels), and pick
its time frame in the menu that comes up. Only its candles show, without
the dates and prices of its axes or its title; a tag in its top left
corner says its time frame (click it for another), and the × in its top
right corner removes it (so does **Remove HTF Graph** in its right
button's menu). Drag its blue border to move it, and its bottom right
corner to resize it; it keeps its place in the chart when the window
changes size. Inside it the mouse works on its chart as on any other:
drag it to move its candles, the wheel scrolls it (by its edges it
stretches it, as on the axes), shift and the wheel zoom it. It is a chart
like a pane of the multi-TF view: it ends at the now of the chart (the
cut of its indicators, a while after a trade shown, or its last candle),
shows as much before it as suits its time frame, has its indicators and
the drawings that show there, and moves with the chart (dragging,
Return, a double click), as the panes do; picking another day or week
puts it at the now of that one. There can be more than one. **Add Chart
as Capture** (and the camera) keeps them drawn in the capture, where they
were, and **Copy Image** copies them too. The multi-TF view, going back
to the captures and opening another journal take them away.

### Synced windows

**File ▸ New Window** opens a window with the image taking almost all of
it: its list and notes are closed (**List** and **Notes** open them). Its
**Sync** button (**File ▸ Sync with Other Windows**) makes it move with the
main window and the other synced ones: going to a day or week in any of
them takes the others there, each staying on days or on weeks as it shows
them, and on the data charts the crosshair of one shows in the others at
the same time and price. Scrolling or zooming a continuous chart moves
the others (the panes of the multi-TF view and the HTF Graphs too) only
as much as it takes to keep the narrower view of the two inside the
wider: a chart that shows a part of an h4 one stays where it is while
the h4 one is zoomed out or scrolled, and slides along only when its
edge gets to it; one wider than the chart moved keeps all of it in
view, with a few candles of room (three, or a tenth of the view) past
it. Each one moves its prices to its candles as a scroll of its own
does. **Return** (or a double click) on a chart moves the others to that
time and price. A new window on the data is synced; one on a
capture is not. In the data view, the menu of the **Window** button on the
toolbar opens a new window in another time frame, on the same chart: this
window and those it opened so are then laid out together, this one on the
left half and the others on the right, when the screen has room.

**Window ▸ Window Configurations** saves the windows open under a name
(the **Save as** field), and goes back to one picked there: the other
windows are closed and those saved opened again, each on its screen (by
name; the main one when that screen isn't there) where it was, maximized
or full screen if it was, showing what it showed: captures or data, the
day or week, its time frame, the multi-TF view and its layout (time frames
of the panes included), its indicators, list and notes, and whether it was
synced; Pages or Continuous too. **Rename** and **Delete** there change
those saved. **Plain** is one window as DayJournal opens: the others
closed, no multi-TF view, list and notes shown, its first size in the
middle of its screen, on the day it shows. They are kept as text files
(JSON) in `~/lib/dayjournal/winsets`. A window with drawings not saved
asks first, and stays open if told to. Quitting DayJournal while a
configuration other than **Plain** is in use keeps the windows open then,
and DayJournal starts again with all of them, as they were (a window on
the newest day or capture shows the newest one); with **Plain** it starts
with one window.

**View ▸ Session Rectangles**, on by default, draws the Asia, London, NY AM and NY
PM sessions of the days as rectangles; turned off, the charts show the
candles alone (or the sessions the indicators draw).

### News days

The days of FOMC decisions (14:00 New York, with its press conference
at 14:30 marked too as `FOMC conf` on the charts), and of CPI, PPI and NFP
releases (08:30), from 2022 to 2027, are built in, from the Federal
Reserve's and the BLS's calendars. **File ▸ Update News Dates** reads those
calendars again for the dates scheduled since, and keeps them for every
journal. The data list names them after their day and week, the
charts mark them with an orange line at their time, the summary lists them,
and the captures of those days have them as tags, so searching `CPI` or
`FOMC` finds them. A `news.txt` in the journal adds others, one a line:
`2027-01-08 NFP 08:30` (the time is 08:30 when left out), and a line that
starts with `-` takes one away (`-2026-12-10 CPI`), for a date that moves.

Holidays and special days are marked too: the days the markets close or
close early (New Year's Day, MLK Day, Presidents Day, Good Friday, Memorial
Day, Juneteenth, Independence Day, Labor Day, Thanksgiving, Christmas, the
day after Thanksgiving, Christmas Eve, July 3) and the bank holidays
(Columbus Day, Veterans Day), reckoned from their rules, as the NYSE keeps
them. Their captures have the holiday's name as a tag (`Thanksgiving`),
and `Holiday`; the data and capture lists show it abbreviated after the
day (`Thu 26 · Thksg`), the chart's title names it, and **File ▸ Update
News Dates** also reads the NYSE's and the Federal Reserve's holiday
calendars. In `news.txt`, a holiday's name adds one (`2027-01-09
Mourning`, or just `Hday`) and `-` takes one away. The captures list shows
the news days as well. In the calendar, holidays have a red background
and news days a green one.

### Indicators

TradingView Pine indicators can be drawn on the data charts. **View ▸
Indicators ▸ Import Indicators…** takes their source (the `.txt` or `.pine`
files of the script, as copied from the Pine editor), keeps a copy for
every journal and turns them on; the menu lists them, checked when on in
the window, and remembers which are for the windows opened next.

Each window shows its own indicators: the **Ind** menu at the end of the
drawing bar, in the data view, lists them, checked when shown in the
window. Clicking one shows or hides it there, and the menu stays open to
click more; a click outside closes it. A right click on one opens its
settings. **Show Indicators**, at the top of this menu and of **View ▸
Indicators**, hides all the indicators of the window and of the panes of
its multi-TF view, to see the candles alone, and shows them again;
which ones are on is kept, and turning one on shows them again. A new window starts with the indicators of the one it was opened
from. The same **Ind** menu is at the right end of the tools at the
mouse (**Space** on a data chart).

Each data chart has the key of its time frame in its title, after the
title text (the title itself no longer says it): a click on it shows the
time frames, to pick another for that chart (that pane, in the
multi-TF view). After it there is a small key of its indicators. A click on it shows the **Ind** menu of that chart (of
that pane, in the multi-TF view). Dragging it to another chart, pane or
window shows the same indicators there, with the same settings: when
those are the common settings, the window dropped on just turns the same
ones on; else the time frame of the chart dropped on gets them as a set
of its own (as **Use for m15** does).

**Named Sets**, in the **Ind** menu and in **View ▸ Indicators**, keeps
the indicators on and their settings under a name: **Save As…** saves
those of the chart, picking one shows it on the chart (as a drop of the
key does), and **Rename** and **Delete** change those saved. The one the
chart shows is checked. A set picked is a copy: changing a setting or
turning an indicator on or off changes the chart, not the set saved. The
menu then reads **Named Sets: london \***, and **Save london**, first in
it, saves the set as the chart shows it now; picking the set again goes
back to it as saved. Saving a set also shows it as saved now on the
other charts and windows that picked it, except those changed since,
which keep their changes (and their \*). Each is a text file in
`~/lib/dayjournal/indicators/sets`. **Remove** forgets one, and **Show Indicators Folder**
opens where they are kept. **Indicator Folders…** adds other folders to
look for indicators in (a folder of Pine scripts kept elsewhere, say):
those folders are looked for first, in the order listed (**Up** and
**Down** change it), then the imported ones, and the first one found of a
name is the one used. So editing a script in its own folder is enough, even
if an older copy of it was imported. **Reload Indicators**, at the end of the
**Ind** menu and in **View ▸ Indicators**, runs them all again, read from
their files now, so the charts show the edits made to them at once. Indicators of those folders are not
removed from the menu; take the folder out instead.

An indicator is run on the candles as if the last candle shown were the
last one: on the whole day or week, its last candle; zoomed in, the last
one at the right edge. It runs on up to 5000 candles of the chart's time
frame before that one (as TradingView does; **Settings ▸ Indicators ▸
Bars run on** changes it: fewer is faster), and those named in **More
for** (NDOGs and NWOGs, whose gaps of weeks ago are still there) on
20000, with its inputs, and
the time frames it asks for (`request.security`, `request.security_lower_tf`)
come from the journal's m15 and lower data, cut at the same candle. What
it draws (lines, boxes, labels, tables, shapes, backgrounds) goes on the
chart and on **Add Chart as Capture**.
Indicators run in the background: while a chart is scaled or moved, or
another day is shown, the chart keeps what its indicators drew last and is
drawn again as their new runs are done (a capture waits for them). Each
script runs on its own, at the same time as the others (as many as the
computer has cores for), and what it draws shows as soon as it is done.
Runs are kept in the journal's `indcache` folder, so a day seen before
shows its indicators at once, after quitting too; **File ▸ Clear
Indicator Cache** (or **Reload Indicators**) forgets them, so all are run
again; **Settings ▸ Indicators ▸ Use indicator cache** (on by default)
turned off keeps none and always runs them.
While a chart is being scrolled, scaled or dragged they are not run at
all: it shows what they drew last, runs going on are stopped, and they are
run where the chart went once it has been still for a second.
When an indicator draws past the last candle (a label or line ahead of
it), the chart keeps room for it right of that candle, up to a quarter of
the times shown, with no candles in it. Drawings made with the draw bar
draw nothing in that room (the margin) but lines and boxes that start
before it, and fibs with both their first points before it. Their labels,
centered or aligned right, end where the drawing shows.
The day going on (the last day of the data, or its week) is shown up to
its last candle, the "now", at the same scale as a whole day, so that room
(the margin) is right after it, as in the panes of the multi-TF view; a
view moved or zoomed past the now is moved back to end at it.

The small grey triangle on the time axis marks where the candles' times
end. Drag it left to keep more room right of the last candle, or right to
keep less: the room stays that share of the chart's width, zoomed or not,
in every window, and with or without indicators. A double click on it goes
back to the room the indicators need.

The small grey triangle at the top of the chart marks the last candle
the indicators are given, at first the last one shown. Drag it left to
run them only up to the candle under it, to see what they drew then: the
candles after it are still shown, with a dashed orange line where they
start, and what the indicators draw past their last candle (bar_index + n,
or a time to come) goes in the room right of the candles shown, as usual,
not over the candles after the triangle. When it is past the right edge
of the chart (the chart moved back) it waits at that edge. Each day and
week of a window keeps its own; a double click on it puts it back at the
last candle. Both
triangles show brighter under the mouse, as things you can drag.

**Indicators ▸ Settings** shows the inputs of an indicator as TradingView
does, in their groups and rows, with their tooltips: numbers, choices,
checkboxes, colors (with their opacity), texts and times. **Restore
Defaults** puts back the script's values. While you change them the chart
is drawn again with the values in the window, so you see their effect; **OK**
keeps them and **Cancel** puts back the ones there were. The values changed
are kept for every journal.

**Configurations**, next to **Restore Defaults**, lists the configurations
saved for that indicator: pick one to set its inputs (still to be kept
with **OK**). Write a name in its **Save as** field and press **Save** (or
Return) to save the inputs shown under that name, replacing one saved with
the same name; **Delete** removes one. Each is a plain text file,
`~/lib/dayjournal/indicators/configs/<indicator>/<name>.txt`, one input
per line as `group|title|inline = value`, the value in JSON, only those
not at their defaults.

Only the part of Pine the journal's indicators use is understood: a script
that uses something else, or fails as it runs, says why at the bottom of
the chart and in the status bar.

#### Grammar of the Pine understood

The Pine the scripts can use, where `'x'` is the text x, `[a]` is a or nothing, `a*` none or more of a,
`a+` one or more, `a | b` either, `( )` group and `#` starts a comment. Case matters. Each `stmt`, `field` and `case` is a line: a line indented 4 spaces (a tab) more than the one before starts its block, and a line inside open brackets, or after one ending in an operator or a comma, goes on with it. Of the built-ins (`ta.*`, `request.*`, `line.*`…), only those the journal's indicators use are there.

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

### Swing times

**View ▸ Swing Times…** looks at all the m15 data of the journal for the
times that usually start a significant move. A **swing** is a leg of the
zigzag of the candles that reverses at least **Swing ≥** times the average
range before it (of the 20 days before, for the day; 8 weeks, for the week;
6 months, for the month); a **retracement** is a pullback against a swing
of at least **Retracement ≥** times that range that does not end it. Each
one starts at the high or low it leaves from, and that candle's time is
counted.

- **Day**: the time of the trading day (18:00 to 17:00, New York time, in
  slots of 15, 30 or 60 minutes) with, as bars, the share of the days where
  a swing (blue) or a retracement (orange) started in that slot.
- **Week**: a grid of weekday and hour; the darker a cell, the more weeks a
  swing (or a retracement) started there.
- **Month**: the trading day of the month (1st, 2nd…), from the daily
  candles.

Pointing at a bar or cell tells its shares of swing and retracement starts and the mean
size of the swings that started there. The text below the chart names the
most likely times. The list at the top left takes only part of the data (the last 3 or 6
months, the last year…). With a search in the list, only the days (and,
for the week, the weeks) it leaves are counted: search `CPI` to see when
swings start on CPI days. The swings are still found on all the candles,
and the window counts again when the search changes.

#### Macro times

**Macro Times…** turns the slots of the day most likely to start a swing (or
a retracement) into macro windows: the slots with at least the share set
(the slider), next ones joined, as `HHMM-HHMM` times, such as
`0930-1000,1030-1100`, which can be edited. **Set in Indicator…** writes
them in an indicator's source, after showing the change and asking: it
replaces the first string of each line of the script marked with a
`// @dj-macros` comment, and keeps the old source next to it, with `.bak`
added to its name. For example, a script with

    string djMacros = "0950-1010,1050-1110" // @dj-macros

gets the new times in that string; the script decides how to use them
(splitting them at the commas, say). Only indicators with such a line are
listed.

### Strategy Tester

**View ▸ Strategy Tester…** runs a Pine strategy (a script declaring
`strategy(...)`) on the journal's data, as TradingView's Strategy Tester
does on a chart. The indicators that are strategies are listed; **Add
File…** adds one kept elsewhere. Pick the **Time frame** of its candles
(those under m15 need the lower time frame data), the **Range** of days, and
**Run**: it runs in the background with a progress bar, and **Stop** ends it
with the trades made so far. **Settings…** shows its inputs, the same ones
the charts use.

Orders are filled as TradingView's broker emulator does: market orders at
the close of the candle when the strategy says `process_orders_on_close`,
or else at the next open; stops and limits (of entries and of
`strategy.exit`) on later candles, as the price goes from the open to the
nearest of the high and the low, to the other, and to the close; a candle
opening past one fills it at the open. An entry the other way reverses the
position. **Commission** (a contract, each side) and **Slippage** (ticks)
replace the strategy's own when set. Profits are in dollars at the
symbol's point value (2 for MNQ, 20 for NQ).

A range starts 5000 candles earlier, so the strategy has its history, and
only the trades entered in the range count. With a search in the list,
only the trades entered on the days it leaves count: the strategy still
runs on all the candles.

- **Overview**: the net profit as it went (closed trades and the one open)
  and the figures of all the trades, the longs and the shorts: net profit,
  profit factor, win rate, average and largest trades, max drawdown…
- **List of Trades**: each trade, with its run-up and drawdown. Clicking
  one shows it in the data view, in the time frame of the test, zoomed on
  it, and drawn as a long or short position: a green zone from the entry
  to the target and a red one to the stop (as the trade's exits first had
  them, with their distance in points), the entry (a blue dot), and a
  dashed line to the exit with the result in points and dollars. A trade
  without a stop or target gets a zone to its exit, green if it won. The
  drawing goes when the Strategy Tester is closed; double-click the chart
  to see the whole day again.
- **By Hour**: the trades by the hour they were entered.
- **By Period**: the trades by the year, month or weekday they were
  entered, or by the killzone (New York time: Asia 20:00-00:00, London
  02:00-05:00, NY AM 07:00-11:30, NY PM 13:30-16:00, or Other): trades,
  net profit and points, win rate and profit factor. A strategy that only
  makes money in one year or one session shows it here.
- **Compare**: runs the strategy once for each value of an input, or of
  two (every combination), with the time frame, range, commission and
  slippage above and the other inputs as set. Pick the input and write
  its values separated by commas (`10, 20, 30`, `true, false`, or options
  as the settings show them), and **Compare**. Each run adds a row: its
  values, trades, net points and points a trade, net profit, win rate,
  profit factor, max drawdown and the net points of each year. Clicking a
  row shows that run in the other tabs. **Stop** ends it with the runs
  made.

**Export Trades…** saves the list as CSV. While a strategy runs, the
indicators of the charts wait for it.

The same tests run without the window, from a terminal in the source
folder, for long runs or many of them:

    python3 backtest.py -t 5 -f 2022-01-01 -b year -b session ~/u/trade/DayJournalNQ ICTScalpStrategy.txt
    python3 backtest.py -t 5 -I Auto=true,false -I "Risk ratio=1.5,2,3" -q journal strategy.txt

`-t` is the time frame in minutes, `-f` and `-l` the first and last day,
`-i name=value` sets an input (by its title or the start of it, or by
its key, `group|title|inline`, when titles repeat), `-I name=v1,v2` compares values
(more than one `-I`: every combination), `-b` prints the trades by Year,
Month, Weekday, Session or Hour, `-c` and `-s` are the commission and
slippage, `-o` exports the trades to CSV and `-q` leaves out the list of
trades.

### Queries

**View ▸ Queries…**, also in the gear's menu, asks the data a question
in one line and answers with a table and a chart. Type the query and press
Return or **Run**, or pick one of the list at the left:

    count days where asia trending
    list days where asia trending in 2026
    share nyam takes london.high of days where asia ranging
    dist week.high.day of weeks where mon uptrending
    avg nyam.range of days by weekday in last 6 months
    dist session when day takes asia.low for days on m5

The third reads "of the days where Asia was ranging, the share where New
York's morning took London's high". A query is made of:

1. a **stat**, what to work out: `count`, `list`, `share`, `dist`, `avg`…;
2. for `count` and `list`, what is counted: `days`, `weeks`, `months`,
   `years`, `sessions` or `macros`; for the others, what to work out
   (a condition, a value, a number) and then, after `of` or `for`, what
   it is worked out over;
3. then, in any order, **where** (which of them count), **by** (a row for
   each key), **in** (the dates) and **on** (the time frame).

#### Periods

A period is a stretch of time with candles; the query names them:

| Write | It is |
|---|---|
| `year`, `month`, `week`, `day` | a year, a month, a week (Sunday 18:00 to Friday 17:00), a trading day (18:00 the day before to 17:00) |
| `mon`, `tue`, `wed`, `thu`, `fri` | that day of the week |
| `asia`, `london`, `nyam`, `nypm` | the sessions of a day: 20:00–00:00, 02:00–05:00, 07:00–11:30, 13:30–16:00 |
| `session` | any of those four: each session of each day is counted, in a row, and `prev session` is the one just before (London's is Asia, Asia's the NY PM of the day before) |
| `macro` | any of the macros, as ICTlevels has them: :50 to :10 of every hour inside the London (02:00–05:00), NY AM (07:00–11:30) and NY PM (13:30–16:00) killzones, cut at their edges. Each is named by its hour (`09:00` is 08:50–09:10), for `by macro`; `prev macro` is the one before. Use `on m5` or `on m1`: on m15 a macro has one or two candles |
| `h9` | an hour of the day, 09:00–10:00 (`h20` is 20:00 the evening before) |
| `08:30-10:00` | any window of the day (also `0830-1000`); `20:00-02:00` starts the evening before |
| `prev day`, `next week`, `prev 2 day` | the period before or after (the London before is `prev london`) |

All times are New York's. A dot goes into a period: `mon.asia` is the Asia
of Monday, `week.fri` the week's Friday.

**What is counted** is said after `count` or `list`, or after `of` or
`for`: `of days`, `for weeks`, `of sessions` (each session of each day).
Left out, it is the smallest of the periods named: a query about `asia` or
`london` counts days (the Asia of each day), one about `mon` weeks, and one
about `session` sessions.

#### What a period has

After the period, a dot and what you want of it:

| Write | It is |
|---|---|
| `open`, `close`, `high`, `low`, `mid` | prices: its first and last, its highest and lowest, half way |
| `ce`, `dq`, `uq` | half way (as `mid`), a quarter of the way up, three quarters |
| `range` | high minus low |
| `move` | close minus open |
| `dir` | `up` or `down`: close above or below the open |
| `cond` | its condition (below): `uptrend`, `consolidation`… |
| `swings` | how many swings it made (back and forth), of at least half its range |
| `rel` | its range as a part of the average range of the periods before it (20 days, 8 weeks, 6 months): 0.5 is half the usual |

A high or a low is also *when* it was made, with a dot more:

| Write | It is |
|---|---|
| `.hour` | the hour, 18 to 16 in the order of the day |
| `.time` | the time of its candle, 09:35 |
| `.session` | `asia`, `london`, `nyam`, `nypm` or `other` |
| `.day` | `mon` to `fri` |
| `.date` | the day |

So `week.high.day` is the day of the week's high, `day.low.session` the
session of the day's low, `london.high` London's high (a price). Numbers can
be worked out with `+ - * /` and parentheses: `day.range / prev day.range`,
`nyam.high - asia.high`.

#### Conditions of a period

`cond` tells what price did in the period, from its open, high, low and
close and which of the high and the low came first; nothing before it
matters, and the time frame hardly does. Price goes from the open to the
extreme it made first, then across the whole range to the other one, then
back some to the close. With *r* the range, *a* how far the open is from
the first extreme and *b* how far the close came back from the last one,
the first that fits:

| Condition | What price did |
|---|---|
| `consolidation` | went against it a lot and came back a lot too (*a* and *b* at least half *r*): back and forth |
| `upreversal` | went down first, at least half *r* from the open, then up across the range (*b* less than half *r*); or went up a little, down across the range and back up at least two thirds of *r* |
| `downreversal` | the same, the other way |
| `consolidation` | closed half way back or more (*b* at least half *r*): in the middle of its range |
| `uptrend` | none of those: from near the low, the open, up across the range to near the high, the close |
| `downtrend` | the same, down |

So a session that opens near its low and closes near its high is an
uptrend, however much it went up and down in between; one that first went
well below its open and then closed near its high is an upreversal; one
that ends in the middle of its range is a consolidation. A period with no
candles (a holiday) has no condition, and is left out of `dist`.

A consolidation that chops is `chopping`: price swung across its range
again and again (at least `chop` swings, 4) with violent wicks up and down
(at least `wicks`, 0.55, of its candles' ranges are wicks, not bodies).
`is consolidation` takes chopping periods too; `dist` shows them apart.

`trend` stands for either trend and `reversal` for either reversal.

A day trends away when from the open at 09:30 (New York) price simply
moved away one way, without waiting: `upaway` or `downaway`, and
`trendaway` for either. On 5-minute candles (when the journal has m1 or
m5 data), from the one starting `awaystart` (5) minutes after 09:30, that
candle included, every candle is going away: price went at most
`awayjudas` (0.2) of the range the other way from the open (no Judas
swing), each pullback from the extreme made so far was at most `awaypull`
(0.3) of the range, and the candle closed at most `awayback` (0.25) from
the extreme. That move has to be large: at least `awaysize` (0.5) of the
average range from 09:30 to `awayend` (16:00) of the days before. However
long it lasted, what the day did after it doesn't matter, and a day still
going on is judged up to now. A minute or two of noise at the open is
fine; a day that chopped until 10:00 and trended after is not one. On NQ
about one day in fifteen is one.
A day is a big trend when from 09:30 to `bigend` (16:00), taken whole,
it went one way: `upbig` or `downbig`, and `bigtrend` for either. From
the open price went at most `bigjudas` (0.2) of the range the other way,
each pullback from the extreme made so far was at most `bigpull` (0.4) of
the range, it closed at most `bigback` (0.25) from the extreme it went to,
and its range was at least `bigsize` (1) times the average of the days
before. It may chop at the open before going; it is about the whole
session. On NQ about one day in eight is one. `day.big` is upbig, downbig
or none.

`day.away` is upaway, downaway or none, and it
works on any period, from its start to its end (`nyam.away`,
`09:30-11:00.away`):

```
share day is trendaway by weekday
dist day.away by month in 2026
dist day.cond where day is upaway
share day is trendaway where day is bigtrend
```

The numbers are the same for every journal: **Conditions…** (in the
Queries window, or in the Advanced part of the Settings) edits
`conditions.txt` in `~/lib/dayjournal`, each one explained; before 4.8
each journal had its own, and the first one opened moves it there. It has them as parts of the range: `against` (0.5, *a* for a reversal),
`back` (0.5, *b* for a consolidation) and `reverse` (0.67, *b* for a
reversal the other way), and `swing` (0.5), the size of the swings counted
by `swings`, with `chop` (4) and `wicks` (0.55) for chopping. It also has `near` (0.02) and `bounce` (0.1) for `rejects`,
as parts of the average range of a day, those of trending away, and
the hours of the `premarket` gap (7 and 9). A
line left out takes its default, and the ones not understood are said
when saving. A change is used by the next query.

They work on any period: `asia.cond`, `week.cond`, `h9.cond`,
`08:30-10:00.cond`, `macro.cond`. On m1 the order of the high and the low
is found to the minute; on m15 a short window has few candles.

#### Conditions, to pick periods

After **where**, and in `share`, a condition says yes or no for each
period:

| Write | Yes when |
|---|---|
| `asia consolidating`, `london not trending` | Asia's state is that (below); `not` before it for the opposite |
| `asia is consolidation`, `asia is not consolidation` | the same, by the name of the condition |
| `mon up`, `day.dir is down` | the direction |
| `day.high.session is london` | any value, by its name |
| `day.range > 300`, `nyam.high >= london.high`, `day.rel < 0.6` | a comparison: `>`, `<`, `>=`, `<=`, `=`, `!=` |
| `day takes asia.low` | in the day, after Asia, price went below Asia's low |
| `nyam takes prev day.high` | in New York's morning, price went above the day before's high |
| `nyam above london.mid`, `day below prev day.close` | price went past any level |
| `day closes above asia.high` | a candle closed past it |
| `day soups asia.low` | a turtle soup: price went below Asia's low, a candle closed back above it, and price did not go below the low of that take again in the day |
| `nyam touches rthog.ce` | a candle traded at the level, from either side |
| `day fills rthog`, `nyam fills london.lastfvg5` | price traded all the way across a gap or an FVG after it was made: down to the low of a gap up or a bullish FVG, up to the high of a gap down or a bearish one; a quarter (`fills rthog.q4`) is crossed from the side price is on |
| `nyam rejects rthog.ce`, `day rejects prev day.high` | price came to the level, wicking past it or stopping very near it, did not close past it, and then went away from it (a bounce) before any close past it |
| `asia.high inside prev day`, `day.close inside rthog.q4` | the price is within a period's range, a gap, an FVG or a quarter of one |
| `day takes asia.low then asia.high` | first one, later the other |

`rejects` works out the side from where price is when the search starts:
above the level it is a support tested from above, below it a resistance.
"Very near" is 0.02 of the average range of the days before (`near` in
`conditions.txt`) and the bounce 0.1 of it (`bounce`); on NQ, with days of
about 550 points in 2026, some 11 and 55 points. The time of a reject, for `when`
and `then`, is the candle that came to the level.

`takes` goes above a high and below a low; `soups` is a take that failed:
price went past the level, closed back on the other side, and never went
past what it reached again (the first take of the level is the one that
counts; the soup happens when it closes back). `above` and `below` take
any level. A level of a period is looked for after that period ends: `day takes
asia.low` looks from 00:00, when Asia is over. `then` puts things one after
another, each after the candle of the one before: `day takes asia.low then
asia.high` is the Asia low taken first and its high later, the same day;
`london takes asia.high then nyam takes london.low` changes where the next
is looked for. With m1 candles (`on m1`) what came first is found to the
minute.

A state is said right after the period, as you'd think it, or after
`is` (`asia is trending` is `asia trending`):

| State | Is |
|---|---|
| `trending`, `uptrending`, `downtrending` | `is trend` (either way), `is uptrend`, `is downtrend` |
| `consolidating`, `ranging` | `is consolidation` (consolidation or chopping) |
| `choppy` | `is chopping` |
| `reversing`, `upreversing`, `downreversing` | `is reversal` (either way), `is upreversal`, `is downreversal` |
| `away`, `upaway`, `downaway` | trending away from the open: `is trendaway`, `is upaway`, `is downaway` |
| `big`, `upbig`, `downbig` | a big trend: `is bigtrend`, `is upbig`, `is downbig` |
| `up`, `down` | its direction: `is up`, `is down` |

Conditions join with `and`, `or`, `not` and parentheses:

    where asia consolidating and not london takes asia.high
    where (mon uptrending or mon upreversing) and tue down

`limit` is the high or the low: `day soups asia.limit` is `day soups
asia.high or day soups asia.low`. Each limit in a condition is either one
(two of them make four ways, all with `or`); `time when day takes
asia.limit` is the first one taken. It is for what happened and for
conditions only: `dist asia.limit` says to pick one.

`when` gives when something happened (the last of a `then`): `time`,
`hour`, `minute`, `session`, `day` or `date` before it says what of that
moment: `session when day takes asia.low` is the session in which the Asia
low went; a day it didn't is counted as `none`. What happened goes on up
to the next `of`, `for`, `where`, `by`, `in` or `on`.

#### Opening gaps

The gaps ICTlevels draws, worked out from the candles (nothing of
TradingView is needed):

| Write | The gap between |
|---|---|
| `rthog` | the close at 16:15 of the day before (the last candle before it) and the open at 09:30 |
| `ndog` | the close before 17:00 of the day before and the open at 18:00; there is none on Mondays |
| `nwog` | Friday's close before 17:00 and the open of the week, Sunday 18:00 |
| `premarket` | the low and the high of the premarket, 07:00 to 09:00 (`premarketstart`, `premarketend` in `conditions.txt`); it has `open`, `close` and `dir` (`up` when it closes above its open) in place of `settle` and `open` |

They are of the day being counted: `rthog`, `prev day.rthog`,
`mon.rthog`, `week.nwog`. A query about `nwog` alone counts weeks. A gap
has:

| Write | It is |
|---|---|
| `high`, `low` | its top and bottom |
| `ce` | half way, the consequent encroachment |
| `dq`, `uq` | a quarter and three quarters of the way up |
| `q1`, `q2`, `q3`, `q4` | its quarters, from the bottom: zones of their own, with `high`, `low` and `ce` |
| `settle`, `open` | the close it starts from and the open it goes to |
| `dir` | `up` when the open is above the close, `down` below |
| `size` | high minus low |
| `start` | when it was made, with `.hour`, `.time`… |

A price followed by a gap says where it is in it: `above`, `q4` (the top
quarter) down to `q1`, or `below`. So `dist day.close.rthog` is where
days close, from the day's gap, and `nyam.open.rthog is above` picks
mornings opening over it. `inside` stands for any of the quarters,
`upper` for q3 and q4, `lower` for q1 and q2.

A level of a gap is looked for after the gap is made: `day touches
rthog.ce` looks from 09:30, `day takes nwog.high` from the open of the
week, `day takes premarket.high` from 09:00.

    list day where 09:00-09:30 takes premarket.high   its high taken before 09:30
    list day soups premarket.limit                    a turtle soup of either side

#### Fair value gaps

An FVG is three candles where the third's low is above the first's high
(bullish, the gap between them) or its high below the first's low
(bearish). As the FVGs indicator does, it takes in the volume imbalances
next to it: when the body of the first candle ends below the body of the
second (a bullish one), the FVG goes down to the first's body, and when the
third's body starts above the second's, up to the third's body. A period has them:

| Write | It is |
|---|---|
| `fvg` | the first FVG made in the period |
| `lastfvg` | the last |
| `bullfvg`, `bearfvg`, `lastbullfvg`, `lastbearfvg` | of one kind only |
| `fvgs`, `bullfvgs`, `bearfvgs` | how many there are |

They have `high`, `low`, `ce`, `dq`, `uq`, `q1`…`q4`, `size`, `start` and
`dir` (`bull` or `bear`), as gaps do. A number after the name is the time
frame they are found in, whatever the query's: `fvg5` on m5, `fvg1` on m1,
`fvgh1` on h1; with none, the query's. So `london.lastbullfvg5.ce` is the
half way of the last bullish m5 FVG of London, and `nyam touches
london.lastbullfvg5.ce` asks if New York's morning came back to it, looking
from the third candle of that FVG.

#### Stats

| Stat | It gives |
|---|---|
| `count` *periods* | how many there are (with where: that pass it) |
| `list` *periods* | them, one a row; clicking one shows it in the data view |
| `share` *condition* | the part of them where it holds, in % |
| `dist` *value* | how many had each value: conditions, days, sessions, hours; numbers in ranges |
| `avg`, `median`, `min`, `max`, `sum` *number* | of the number, over them |

A condition right after what `count` or `list` count is a `where`, and
when it goes on as from a period (a verb, a state, `is`) it is about
them: `list day soups asia.high` is `list days where day soups
asia.high`, `count days trending` is `count days where day trending`.

#### of, where, by, in, on

- **of** or **for** *periods* (`days`, `weeks`, `months`, `years`,
  `sessions`, `macros`) says what the stat is worked out over.
- **where** *condition* keeps the periods where it holds; the stat is over
  those only.
- **by** *key* makes a row for each value of the key; **by** *key*, *key* a
  grid. Keys: `weekday`, `month` (2025-03), `monthname` (Mar, for seasons
  across years), `year`, `quarter`, `session` (its name, when counting
  sessions), or any value: `by asia.cond`, `by
  day.high.session`, `by mon.dir`.
- **in** `2025`, `2025-03`, `2025-03-14`, `2024-03..2025-06`, `last 6
  months` (or days, weeks, years).
- **on** `m5`, `m1`, `m2`, `h1` (or `tf 5`): the candles the query uses,
  made from the lowest time frame kept in the journal that fits (m1 makes
  m2, m3 and m5; m15 makes h1). The box by **Run** sets it when the query has
  no time frame. Highs, lows, their times and what was taken are found in those
  candles. The data under m15 often starts later, and only the periods it
  has are counted.

#### Examples

    dist day.cond                                     how days go
    dist day.cond by weekday                          and by day of the week
    dist day.cond by monthname in 2022..2026          by month of the year
    dist week.cond by year
    share day consolidating by weekday                consolidating week days
    dist week.high.day where mon uptrending           the day of the week's high, when Monday went up
    dist week.low.day where mon downtrending and tue down
    dist london.cond where asia consolidating         London, when Asia was quiet
    dist day.cond by asia.cond                        a grid: the day by its Asia
    share day takes asia.low then asia.high on m5     took Asia's low, then its high
    share day takes asia.high then asia.low by weekday on m5
    dist session when day takes asia.low on m5        when Asia's low goes
    share day soups asia.low by weekday on m5         turtle soups of the Asia low
    dist session when day soups prev day.high on m5   when the day before's high is souped
    dist time when nyam takes london.high on m1 where london uptrending
    share nyam takes london.high where asia consolidating and london uptrending
    share day closes above prev day.high by weekday
    dist day.high.hour in last 12 months              the hour of the day's high
    dist day.low.session where day uptrending
    avg nyam.range by weekday in last 6 months
    avg day.range / prev day.range by weekday
    dist day.swings on m5                             how much days go back and forth
    dist session.cond by session                      every session, by its name
    share session takes prev session.high by session on m5
    avg session.range by session, weekday
    count days where day.rel < 0.6                    small days
    list days where day downreversing and asia consolidating in 2026
    list weeks where mon upreversing and fri uptrending
    count days where nyam upreversing by weekday
    dist macro.cond by macro on m5                    how the macros go
    share macro takes prev macro.high by macro on m5
    avg macro.range by macro on m5

With the opening gaps and FVGs:

    dist rthog.dir                                    gaps up and down
    avg rthog.size by weekday                         how big the 09:30 gap is
    dist day.close.rthog                              where days close, from their gap
    dist day.close.rthog where rthog.dir is up
    share nyam touches rthog.ce                       the gap's half way, filled in the morning
    dist time when day touches rthog.ce on m5         and when
    share nyam touches rthog.ce where nyam.open.rthog is above
    share day fills rthog                             the gap filled, all of it
    share nyam fills rthog by weekday
    dist hour when day fills rthog on m5              and when
    share day fills rthog where rthog.size > 100      the big ones
    share week fills nwog by year
    share nypm fills nyam.lastbullfvg5 on m5          the morning's last bullish FVG, filled after noon
    share day touches rthog.ce where not day fills rthog
    share nyam rejects rthog.ce then fills rthog
    share nyam rejects rthog.ce by weekday            the gap's half way held
    dist time when nyam rejects rthog.ce on m5
    share nyam rejects prev day.high on m5            the day before's high, rejected
    share nyam rejects asia.high then takes asia.low on m5
    share week rejects nwog.ce by year
    share nyam rejects london.lastbullfvg5.ce on m5   London's last bullish FVG held
    share day takes rthog.low where rthog.dir is up   the gap up filled all the way
    share asia.high inside rthog                      Asia's high within the gap
    share day closes above rthog.uq by weekday
    dist nyam.high.rthog where nyam uptrending        where a rising morning tops
    avg ndog.size by weekday
    share day touches ndog.ce where ndog.size > 10
    dist week.close.nwog                              where weeks close, from theirs
    share week touches nwog.ce by year
    share mon takes nwog.high then nwog.low
    share rthog.dir is up where prev day.rthog.dir is up
    avg nyam.fvgs5                                    how many m5 FVGs in the morning
    dist nyam.fvg5.dir where asia consolidating       the kind of the first one
    share nyam touches london.lastbullfvg5.ce on m5   back to London's last bullish FVG
    share nyam takes london.lastbearfvg.high
    dist hour when nypm touches nyam.lastfvg5.ce on m5
    avg day.fvgs by day.cond                          FVGs in trending days and the rest
    list days where day.close inside rthog.q4 and day uptrending in 2026


#### Names

A line `name := text` gives text a name, for any query after it:

    early := 07:00-09:00
    dist premarket.cond
    bigday := day.range > 400
    share nyam uptrending where bigday
    dipped := london takes asia.low
    dist time when nyam takes asia.high where dipped on m5

The name stands for the text as it is, in parentheses when it has more than
one word, so it can be a period, a number or a condition. The names are
kept in the journal's `definitions.txt`, one a line, and `name :=` with
nothing after it removes one. A word of the language (day, asia, takes…)
can't be a name.

#### Typing

The line offers words as they are typed: periods, stats, keywords and the
names defined, and after a dot what the thing before has. **Tab** takes the
word picked in the list, completes the only word that fits, or offers the
ones that do.

#### More

A query can also be typed in the search box of the main window, after a
**?**: `? share day takes asia.low` and Return runs it here, leaving the
search as it was (and the days it leaves still count).

A wrong query turns red, saying what was expected and where. With a search
in the list, only the days and weeks it leaves count, as in Swing Times:
search `CPI` to ask about CPI days. The text below the chart says how many
periods were counted and from when to when: a share of five weeks says
little. When **where** or a search leaves only some of them, it says how
many of how many: "on 60 of 256 weeks".

**Save…** keeps a query with a name in the journal's `queries.txt`
(`name: query` a line); the list shows examples until there is one.

The same queries run from a terminal in the source folder:

    python3 query.py ~/u/trade/DayJournalNQ "dist week.high.day where mon is uptrend"

#### Grammar of queries

The grammar of what the line takes, where `'x'` is the text x, `[a]` is a or nothing, `a*` none or more of a,
`a+` one or more, `a | b` either, `( )` group and `#` starts a comment. Case is ignored. It names every word a query can use, and where;
the sections above say what each one means.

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

### From RoadBook

The **Journal** button of RoadBook's graphics window shows the day of its
trade here: DayJournal finds, among the journals open and the recent ones,
the one with data of the trade's instrument (by its name, or the other
names RoadBook has for it: `MNQ*`, `NQ*`), opens it if it is not open,
and shows the day in the data view, zoomed on the trade. With its points
out, to the stop and to the target, it is drawn as a trade position (see
Trade positions). When RoadBook has its prices (see its Infer Prices) those
are used; otherwise its entry is found in the candle of its
time (on the lowest time frame imported, m1 when there is), where the exit
candle is its points out away, and where the candles between them don't
reach its stop or target; its middle, when that leaves a range. Without
them, a dashed line marks its entry and one its exit. If DayJournal is not
running, RoadBook
starts it. A journal not opened lately is not found: open it once with
File ▸ Open Journal (DayJournal says so in a window it shows, without
waiting on it). A trade with no instrument goes to the journal open, else
the last one used.

### Importing operations

**File ▸ Import Operations…** (or dropping the CSV on the window) reads the
trades of a CSV exported from TradingView, in Spanish or English: the
history of orders of paper trading (*Order History ▸ Export*), which also
has the stop and the target of each trade, or a list of trades (the
Strategy Tester's or paper trading's *List of Trades ▸ Export*). Of the
orders, those filled open and close each position, and the stop and the
limit (or take profit) placed while it is open are its stop and its target
(as they were last, if they were moved). It reads too Tradovate's
*Performance.csv*: a row per trade, with its buy and its sell (a short
one was sold first), their prices and times (month/day/year) and its
result (`$(1.40)` is a loss). A trade of the nano Nasdaq (NNQ) is shown
with the journal of the micro (MNQ).

**Several files together.** Dropping (or picking) several CSVs at once
combines them: one list of trades, and files that only add its stops.
With TradingView's list of trades (or history of orders), its *activity
log* of paper trading (*Registro de actividad*, every "Modify position ...
with SL x and TP y" by time) gives each trade the stop and target it was
entered with: the first after its entry fill, not those it was moved to.
With Tradovate's *Performance.csv* or *Position History.csv* (read alike),
its *Orders.csv* gives the bracket stop and target of each trade; that is
the last stop the trade had, so it may have been moved, and its notes say
`(TDV#n, last stop)`. A history of orders dropped with a list of trades
gives its last stops the same way. The other files TradingView exports
(balances, positions, orders) are not needed. The window says how many
trades got a stop so. A trade with no stop known gets the usual one: 20
points for the Nasdaq (5 for the S&P, 40 for the Dow, 20 for the DAX...,
else 0.075% of its price), unless it lost, so it was stopped at its exit;
on the chart, DayJournal places it past the worst price before the exit
when the price went further than that.

**Type** above the list is the type every trade sent gets in RoadBook:
demo for TradingView's (paper trading), real for Tradovate's, unless
another one is picked there.

A window lists them, kept above DayJournal's (also when it is full
screen): their day, direction, entry and exit times and prices, stop,
target, points and result, and the trade of RoadBook each one is, when
RoadBook is running and has it. **Times in** is the time zone of the
TradingView account (picked as the one where the prices of the file are in
the candles), and **Roadbook** the roadbook the trades go to: RoadBook's
last one (or `~/u/trade/rb`) until you pick another with **Change…**,
which is kept for the next times. While RoadBook is running, the trades go
to the roadbook it has open, shown as "(open in RoadBook)". Send to
RoadBook also sends the texts drawn on the panes (text boxes, labels, the
names of fib sets such as OTE), and RoadBook runs AutoFeatures on them and
the notes.

The one selected (clicking it, the arrows, **Previous** and **Next**) is
shown in the multi-TF view up to a while after its exit, with the pane of the lowest
time frame (m1) selected, wherever the CSV was dropped. There the trade is
a position object of the drawing (see Trade positions): drag its stop and
its target to where they were, and those are the trade's (in the list and
in what goes to RoadBook); its entry and exit stay at the trade's. Its
zones span six candles at least, so a trade of a minute or two is seen;
its exit dot stays at its exit. Every
pane has dashed lines across at its entry and exit prices, labelled IN and OUT
on the right, and the other panes lines up and down through the middle of
the candles of its entry and exit (IN at the top, OUT at the bottom), so
their candles are seen. Above h1 the panes have no lines between days. They
are drawings like any other: **Clear** takes them away with the position. A trade with no stop known
(see Several files together) starts with the usual one, 20 points for
the Nasdaq (or a little past the worst price before its exit if that was
further, or at its exit when it lost) and its target at its exit (twice the
stop when it lost), for you to move. Draw anything else you want on the
panes too.

Under the list, as in RoadBook's trade form, **Setup** (the setups of the
roadbook, or a new one; the last one sent is offered for the next) and
**Notes** are those of the trade selected, kept for each one as you go
from one to another; RoadBook ends them with the trade's number in the
file, as in `(TV#44)`. **Take Capture** adds the multi-TF view as it is to
the captures of its day, as the camera of the toolbar does. **Send to RoadBook** makes a capture of the multi-TF
view as it is then (the six panes as you left them, with what you drew on
them, and the indicators run up to the exit, the same image you see,
with nothing re-drawn or re-zoomed, even after clearing the position or
moving with Later; a capture RoadBook asks for, with Captures from
DayJournal, of the trade shown is the same) and sends that trade to
RoadBook, with its setup and notes and the capture as its graph. RoadBook
adds it (if it hasn't it already; then Send is off for it), and saves it
when it had nothing else unsaved, without coming to the front; if RoadBook
has another roadbook open it says so and adds nothing. If it isn't
running, DayJournal asks first: **Start RoadBook** starts it with the
roadbook named, and **Other Roadbook…** lets you pick another. The
position leaves the drawing when you go to another trade or close the
window, so there is nothing to save.

### Editing a trade for RoadBook's import

Going to a trade in RoadBook's **File ▸ Import Operations** window shows
it here on one chart, in m1 (the multi-TF view is left while editing),
with its position, and the notes form below the chart holds the trade's
notes, not the day's; notes written in RoadBook's window for it show up
there too. Draw on the chart, move its stop and target on its position
and write its notes. Going to another trade from RoadBook takes this one
as you left it: the chart as it is goes to RoadBook, with its notes, the
texts drawn (for AutoFeatures) and its stop and target, and what you drew
is kept here, to find it again when you go back to it. RoadBook's Import
Checked takes the one being edited as it is then. Nothing of it is kept in
the journal: once RoadBook's window is closed (or **File ▸ Stop Editing
for RoadBook**), the drawings go back to what they were and the view to
what it was (the multi-TF view, if it was on).

## Taking captures

In the data view, the camera of the toolbar (**Capture**, File ▸ Take
Capture, ⌥⌘K) adds what is shown to the captures of its day: in the
multi-TF view, the six panes as they are, with what is drawn on them and
the indicators run; with one chart, that chart, as Add Chart as Capture.

## Exporting

**File ▸ Export All…** (⇧⌘E) saves the captures shown in the list, as the
search and the Days and Weeks boxes leave them, in one zip file you pick.
**File ▸ Export Selected…** (⌘E) saves only the capture selected in the
list, or, with a year, month or week selected, the captures shown in it.
Each one is a PNG with its drawings on it, at the image's size, named as
the capture (`day261014.png`); drawings not saved yet are included, and so
are hidden ones. A capture with nothing drawn goes as it is.

In the data view, the same two save its studies instead, one PNG for each,
drawn as picking its chip shows it, in its time frame, the indicators run,
and always as one chart, also in the multi-TF view, to share them: **Export All…** those of every day,
week and HTF row of the list, **Export Selected…** those of the row shown,
or its chart as it is when it has none. They are named as the row's
captures, with the study after a dash (`day261202-london.png`). The study
shown before comes back when it is done. From a pane of the multi-TF view
they do the same, and with nothing to export a message says so.

## Notes

Write under the image. Notes are kept as you type them, also when you go
to other images, and File ▸ Save writes them (the title says unsaved
until then; quitting asks: **Save & Quit**, **Quit Without Saving** or
**Cancel**, the same for unsaved drawings), in a file with the
image's name and a `.txt` extension (`day261014.txt`). Emptying the notes
removes the file. The days and weeks of the data view have notes too, kept
in the journal's `m15draw` folder (`d261117.txt`, `w261116.txt`), marked ¶
in the data list; their tags are their news (CPI, FOMC...) and, for a day,
its condition as queries find it (`uptrend`, `consolidation`, `chopping`,
which is tagged `consolidation` too…) and `upaway` or `downaway` when it
trended away from 09:30 (tagged `trendaway` too), and `upbig` or `downbig` for a big trend (tagged `bigtrend`; for both, the day going on too,
when it trends away so far), with the groups they
are in (`trend`, `reversal`), shown over the notes with the
summary of the day. The conditions of the days are found once, as their
data comes in (a day once it is over), and kept in the journal's
`moves.txt`; they are found again when `conditions.txt` changes. The search
box works in the data view as well, finding days and weeks by their news,
conditions and notes (`chopping`, `consolidation !news`, `trendaway`). Images with notes or drawings have a ✎ in the list, and
their notes show in its tooltip; a closed week, month or year has the ✎
when an image in it does.

## Settings

**DayJournal ▸ Settings…** (⌘,; File ▸ Settings… elsewhere) has the
settings of every window and journal, each applied at once:

- **Charts**: the look of the candles of the data charts: the colors of
  the up and down candles, of their borders and of their wicks, the width
  of the borders (1 pixel by default, 0 for none) and of the wicks (3
  pixels by default, never wider than the body of a thin candle), and
  **Frame around the chart**, a thin black line around the area of the
  candles (on by default), to see where its edges are: a scroll near the
  left or right one scales the prices, near the top or bottom the times. **Default Look** puts them all back.
  **Keep the candles' width when the time frame changes** (on by
  default): going from m15 to m1, say, shows the candles as wide as they
  were, ending where the chart ended, so 15 times less time (from m1 to
  m15, 15 times more, at most all the day or week); paged or continuous,
  and in the panes of the multi-TF view. Off, the chart shows the same
  times as before, the candles narrower or wider.
  **Crosshair on the middle of the candle** (off by default): the
  vertical line of the crosshair goes to the middle of the candle under
  the mouse, on the chart the mouse is on, and its time tag says that
  candle's time; the synced charts show that time too. Off, it is where
  the mouse is.
- **Data View**: the time frame a day (m5 by default) and a week (m15)
  are shown in when picked coming from the other, and the hours a day is
  shown, New York time: from 18:00 the day before (when its trading day
  starts, the default) or later, up to 17:00 at the latest; check
  **the day before** for an hour of the evening before. Scrolling still
  shows the rest of the day, and Fit shows those hours again.
- **Toolbar**: icons and text, icons only or text only (as View ▸
  Toolbar).
- **Open Recent**: **Hide names**, the patterns of the journal folder names
  left out of Open Recent, separated by commas: `*` is any text, `?` one
  character, `[0-9]` a digit, case ignored; empty, none is. By default
  backups, temporary journals and copies saved before a big change:
  `*back*, *bak*, *bck*, *tmp*, *temp*, *before*, *dump*, *copy*, *.old, *-old`
  and dates like `2026-12-18` in the name. **Default Names** puts them back. The
  journals are still kept as recent ones, so they show again when the
  patterns change.
- **Captures**: moving the files of the captures dropped to the Trash once
  copied (as File ▸ Move Dropped Captures to Trash), and asking before
  deleting one (as Edit ▸ Ask Before Deleting).
- **Import Operations**: the roadbook the trades go to (as **Change…** in
  that window).
- **Indicators**: the folders the indicators are taken from (as
  Indicators ▸ Indicator Folders…), the size of their **Normal text**
  (12 pixels by default; tiny, small, large and huge go with it) and the
  **Bars run on**, the candles of the chart they run on (5000), and
  **More for**, the indicators run on more (NDOGs, NWOGs, on 20000).
- **Journal**: those of the journal of the window, kept in it: its name,
  its data symbol (when it has no data yet), its TradingView symbol, and
  whether its m1 is downloaded from TradingView by itself, every hour.
- **Downloads**: whether DayJournal downloads the m1 data and the news
  dates itself, off by default: TradeBar does it (see TradeBar, the app
  in the menu bar).

## Help

**Help ▸ DayJournal User Guide** (⌘?, F1 elsewhere) opens this guide in a window
of its own: its sections on the left, the text on the right. Type in the
search box to list only the sections that have all the words typed; they
are marked in the text, and Return (⇧Return back) or the arrows go from one
place found to the next. Click a section to go to it, and clear the search
to see all of them again.

**Help ▸ Tutorials** has lessons that show DayJournal by doing things with
it: Getting started, The data view, Drawing on a chart, Studies, The multi-TF view, Indicators, Captures, Asking the data, Windows, and RoadBook, files and settings. A small window that stays on top says what to do at each
step, an orange ring points at the button or the part of the window
meant, and it says where the action is in the menus and its keys. When
you have done it the step ends by itself; **Next** goes on without doing
it, **Back** goes back and **Lessons** picks another lesson. Over a
dialog (the trade form, say) the window stays usable. The lessons are
best followed on the **practice journal** (**Open the Practice Journal**,
in the same menu or on a lesson's first page): three weeks of made-up m1 candles, in a temporary
folder, so nothing of your own changes. It is never a recent journal nor
the one DayJournal opens at start. The lessons are the text file
`doc/TUTORIAL.md`, a section each (see DESIGN.md).

**Help ▸ Guide Topics** lists the sections of the guide; pick one to open
the guide there. On macOS, the search box of the Help menu searches the
guide too: type a word and, besides the menu entries for it, **Help Topics**
lists the sections of the guide that have it (those whose titles have it
first). Pick one to open the guide there, or **Show All Help Topics** to
open it with that search.
