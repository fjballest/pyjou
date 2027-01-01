#
# a day journal: a directory of chart snapshots named dayYYMMDD.png (a day)
# and dayYYMMDDweekprof.png (the week profile), and htfYYMMDD.png (high time
# frames, dated by the first day in it). Weeks start on Monday; a
# week profile dated a Sunday is for the week that starts the day after,
# otherwise it is for the week of its date. A letter after the date (day260916b.png) is another snapshot of
# the same day. Each image may have notes in a .txt file with its name, and
# the words read from it by OCR are its tags, cached in TAGSFILE. What is
# drawn on it (see drawing.py) is kept in a DRAWEXT file with its name.
#
import json
import os
from util.upath import showpath
import re
import shutil
import unicodedata
from dataclasses import dataclass, field
from datetime import date, timedelta

import libfiles
from news import News
from search import parsealiases
from tags import cleantags

NAMERE = re.compile(r"^(day|htf)(\d{2})(\d{2})(\d{2})(weekprof)?([a-z]?)\.png$", re.IGNORECASE)
HTFRE = re.compile(r"^htf([A-Za-z0-9][A-Za-z0-9_.-]*)\.png$")	# htf2022rangos.png, named by its title
TITLEDAY = date.max	# the day of HTF captures named by their title: after the dated ones
TAGSFILE = "tags.txt"
OLDTAGSFILE = ".pyjou-tags.json"	# where they were kept before 3.45 (JSON)
TAGSHEADER = """# the text OCR read from each image (its tags), so it is read once: a
# line with the image and its time, then a line for each piece read, with a
# tab, how sure it is (0 to 1), a tab and the text
"""
ALIASFILE = libfiles.ALIASFILE	# news: NFP, PPI, CPI (see search.parsealiases), in ~/lib/dayjournal
TAGSVERSION = 1		# bump when the cache layout changes
DRAWEXT = ".drw"
UDIRS = ("/u", "~/u")	# where the trade directory is, when there is one
TITLEPFX = "title = "	# the first line of a notes file with a title

def splittitle(text):
	"""the title in the first line of the text of a notes file, and the
	notes after it: ("", text) when it has none"""
	if text.startswith(TITLEPFX):
		first, _, rest = text.partition("\n")
		return first[len(TITLEPFX):].strip(), rest
	return "", text


@dataclass
class Entry:
	"""one image of the journal"""
	name: str			# file name, day261014.png
	day: date
	week: bool = False	# a week profile
	extra: str = ""		# the letter of a second snapshot of the day
	htf: bool = False	# a capture of high time frames (htf260103.png), dated by its first day
	stem: str = ""		# what names an HTF capture instead of a date: 2022rangos in htf2022rangosb.png
	tags: list[str] = field(default_factory=list)
	notes: str = ""
	title: str = ""		# shown in the list instead of its date (HTF captures)
	drawtext: str = ""	# what is written in its text boxes
	drawn: bool = False	# something is drawn on it

	def base(self):
		return os.path.splitext(self.name)[0]

	def notesname(self):
		return self.base() + ".txt"

	def drawname(self):
		return self.base() + DRAWEXT

	def weekmonday(self):
		"""the Monday of the week this entry is about"""
		if self.week and self.day.weekday() == 6:
			return weekstart(self.day + timedelta(days=1))	# a Sunday: the next week
		return weekstart(self.day)

	def groupday(self):
		"""the date used to place the entry: a week profile goes with
		the Monday of its week"""
		return self.weekmonday() if self.week else self.day

	def slot(self):
		"""what the captures of one day (or week profile, or HTF name) share"""
		return (self.day, self.week, self.htf, self.stem)

	def sortkey(self):
		# the HTF captures first; the week profile comes before the days of its week
		return (0 if self.htf else 1, self.groupday(), self.stem.lower(), 0 if self.week else 1, self.extra)

	def label(self):
		if self.htf:
			s = self.title or self.stem or f"HTF from {self.day:%d %b %Y}"
			return f"{s} ({self.extra})" if self.extra else s
		if self.week:
			start = self.weekmonday()
			end = start + timedelta(days=6)
			return f"Week {start.strftime('%d %b')} – {end.strftime('%d %b %Y')}"
		s = self.day.strftime("%a %d %b %Y")
		return f"{s} ({self.extra})" if self.extra else s

def drawtext(data):
	"""the words written in the text boxes and the labels of a drawing"""
	return shapestext((data or {}).get("shapes", []))

TEXTKINDS = ("text", "rect", "line", "arrow", "circle", "fib")	# the shapes with words: a text box's, the others' label

def shapestext(shapes):
	"""the words written in shapes: their texts and labels"""
	return " ".join(str(s.get("text") or s.get("label") or "") for s in shapes
		if isinstance(s, dict) and s.get("kind") in TEXTKINDS)

def setdrawing(e, data):
	"""note in e what its drawing data has: its words, and whether it has any"""
	e.drawtext = drawtext(data)
	e.drawn = bool((data or {}).get("shapes"))

def parsename(name):
	"""the Entry for a file name, or None when it isn't a journal image"""
	m = NAMERE.match(name)
	if not m:
		t = HTFRE.match(name)
		return Entry(name, TITLEDAY, htf=True, stem=t.group(1)) if t else None
	htf = m.group(1).lower() == "htf"
	if htf and m.group(5):
		return None	# no week profiles of high time frames
	try:
		d = date(2000 + int(m.group(2)), int(m.group(3)), int(m.group(4)))
	except ValueError:
		return None
	return Entry(name, d, week=m.group(5) is not None, extra=m.group(6).lower(), htf=htf)

MONTHRE = re.compile(r"^\d{4}$")	# the folders of the captures of a month: 2611
CAPEXTS = (".png", ".txt", DRAWEXT)	# the files of a capture: image, notes, drawing

def monthdir(name):
	"""the folder of the journal where the file of a capture goes (its
	image, notes or drawing, day261117b.txt, or one being written,
	day261117.png.tmp): that of its month, 2611; "" (the journal's own)
	for those named by their title and any other file"""
	e = parsename(name.split(".")[0] + ".png")
	if e is None or e.day == TITLEDAY:
		return ""
	return f"{e.day:%y%m}"

def capturepath(dir, name):
	"""the path of the file of a capture name in journal dir"""
	return os.path.join(dir, monthdir(name), name)

def tidy(dir):
	"""move the files of captures in journal dir itself (where they were
	before 4.8) into the folders of their months, those not there already,
	and remove month folders left empty. The number moved"""
	n = 0
	for f in os.listdir(dir):
		m = monthdir(f)
		if m and f.endswith(CAPEXTS) and os.path.isfile(os.path.join(dir, f)):
			os.makedirs(os.path.join(dir, m), exist_ok=True)
			dst = os.path.join(dir, m, f)
			if not os.path.exists(dst):
				os.rename(os.path.join(dir, f), dst)
				n += 1
		elif MONTHRE.match(f) and os.path.isdir(os.path.join(dir, f)) and not os.listdir(os.path.join(dir, f)):
			os.rmdir(os.path.join(dir, f))
	return n

def capturenames(dir):
	"""the names of the files in journal dir and its month folders"""
	names = []
	for f in os.listdir(dir):
		if MONTHRE.match(f) and os.path.isdir(os.path.join(dir, f)):
			names += os.listdir(os.path.join(dir, f))
		else:
			names.append(f)
	return names

def htfstem(title):
	"""the name for HTF captures with that title, fine for the shell: its
	letters and digits, without accents, blanks as -, nothing else
	(2022 rangos → 2022-rangos); "" for none. One that would read as a
	date gets a - after it"""
	t = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
	t = re.sub(r"[\s/]+", "-", t.strip())
	t = re.sub(r"[^A-Za-z0-9_.-]", "", t)
	t = re.sub(r"-{2,}", "-", t).strip("-._")
	if re.fullmatch(r"\d{6}(weekprof)?[a-z]?", t, re.I):
		t += "-"
	return t

def readnotes(path):
	"""the text of the notes file at path, "" when there is none"""
	try:
		with open(path, encoding="utf-8") as f:
			return f.read()
	except FileNotFoundError:
		return ""

def readdrawing(path):
	"""the drawing saved at path (a .drw file), or None"""
	try:
		with open(path, encoding="utf-8") as f:
			d = json.load(f)
		return d if isinstance(d, dict) else None
	except (FileNotFoundError, ValueError):
		return None

def splitletters(entries):
	"""tell the letter of HTF captures named by their title: htf2022rangosb
	is the b of 2022rangos when its title says so, or when htf2022rangos is
	there"""
	plain = {e.stem for e in entries if e.stem}
	for e in entries:
		s = e.stem
		if len(s) > 1 and s[-1] in "bcdefghijklmnopqrstuvwxyz" and (htfstem(e.title) == s[:-1] or s[:-1] in plain):
			e.stem, e.extra = s[:-1], s[-1]

def capturename(d, week=False, letter="", htf=False, stem=""):
	"""the file name of a capture: day261014.png, day261011weekprof.png,
	day261014b.png, or of high time frames, htf220103.png, or, named by
	stem, htf2022rangos.png, htf2022rangosb.png"""
	if htf and stem:
		return f"htf{stem}{letter}.png"
	if htf:
		return f"htf{d:%y%m%d}{letter}.png"
	return f"day{d:%y%m%d}{'weekprof' if week else ''}{letter}.png"

def parsetags(text):
	"""the OCR cache in text (see TAGSHEADER): {image: {"mtime", "raw": [[text, conf]...]}}"""
	d, cur = {}, None
	for l in text.split("\n"):
		if not l or l.startswith("#"):
			continue
		if l.startswith("\t"):
			conf, _, t = l[1:].partition("\t")
			if cur is not None:
				try:
					cur["raw"].append([t, float(conf)])
				except ValueError:
					pass
			continue
		name, _, mt = l.partition("\t")
		try:
			mt = float(mt)
		except ValueError:
			mt = None
		cur = d[name.strip()] = {"mtime": mt, "raw": []}
	return d

class Journal:
	def __init__(self, dir):
		self.dir = showpath(dir)	# /u/... rather than $HOME/u/..., as shown
		self.entries: list[Entry] = []
		self.cache = {}		# name -> {"mtime", "raw": [[text, conf]...]}
		libfiles.adopt(self.dir)	# its conditions and aliases, kept in it before 4.8
		self.load()

	def path(self, e: Entry, notes=False):
		return self.file(e.notesname() if notes else e.name)

	def file(self, name):
		"""the path of the file of a capture name (image, notes, drawing)"""
		return capturepath(self.dir, name)

	def makefolder(self, name):
		"""make the folder where the file of a capture name goes"""
		os.makedirs(os.path.dirname(self.file(name)), exist_ok=True)

	def load(self):
		"""scan the directory again, keeping the OCR cache"""
		self.loadcache()
		self.loadaliases()
		self.news = News(self.dir)
		tidy(self.dir)
		entries = []
		for n in capturenames(self.dir):
			e = parsename(n)
			if e is None:
				continue
			e.title, e.notes = splittitle(self.readnotes(e))
			setdrawing(e, self.readdrawing(e))
			e.tags = self.tagsof(e)
			entries.append(e)
		splitletters(entries)
		entries.sort(key=Entry.sortkey)
		self.entries = entries
		self.weekmonths = weekmonths(entries)

	def newname(self, d, week=False, keep=None, htf=False, stem=""):
		"""the name for one more capture of day d (or the week profile dated d):
		the plain name when it is free, else the first letter not in use
		(day261014.png, day261014b.png, day261014c.png...), so the slot
		of a removed capture is used again. None when the letters run out. keep is an entry being moved there:
		it keeps its name if it is there already, and doesn't count."""
		week = week and not htf
		stem = stem if htf else ""
		if stem:
			d = TITLEDAY
		slot = (d, week, htf, stem)
		if keep is not None and keep.slot() == slot:
			return keep.name
		used = {x.extra or "a" for x in self.entries if x.slot() == slot and (keep is None or x.name != keep.name)}
		for c in "abcdefghijklmnopqrstuvwxyz":
			n = capturename(d, week, "" if c == "a" else c, htf, stem)
			if c not in used and not (stem and os.path.exists(self.file(n))):
				return n
		return None

	def rename(self, e, name):
		"""give capture e another name, with its notes, drawing and tags;
		OSError if one of the new files is there already"""
		if name == e.name:
			return
		n = parsename(name)
		if n is None:
			raise OSError(f"{name} is not a capture name")
		moves = [(e.name, name), (e.notesname(), n.notesname()), (e.drawname(), n.drawname())]
		moves = [(a, b) for a, b in moves if os.path.exists(self.file(a))]
		for _, b in moves:
			if os.path.exists(self.file(b)):
				raise OSError(f"{b} is already there")
		for a, b in moves:
			self.makefolder(b)
			os.rename(self.file(a), self.file(b))
		if e.name in self.cache:
			self.cache[name] = self.cache.pop(e.name)
			self.savecache()
		self.load()

	def reorder(self, names):
		"""rename the captures of one day (or week profile), named in the order
		wanted, to the plain name, then b, c..., with their notes, drawings and
		tags, so they are listed in that order. names are all its captures.
		The old name -> new name of each; OSError if it can't be done."""
		es = [self.find(n) for n in names]
		if not es or None in es:
			raise OSError("a capture is not there any more")
		d, week, htf, stem = es[0].slot()
		if {e.name for e in self.capturesof(d, week, htf, stem)} != set(names) or len(set(names)) != len(names):
			raise OSError("not all the captures of that day")
		if len(names) > 26:
			raise OSError("too many captures for one day")
		new = {e.name: capturename(d, week, "" if i == 0 else "abcdefghijklmnopqrstuvwxyz"[i], htf, stem)
			for i, e in enumerate(es)}
		files = []	# (old file, its temporary name, new file)
		for e in es:
			if new[e.name] == e.name:
				continue
			n = parsename(new[e.name])
			for a, b in ((e.name, n.name), (e.notesname(), n.notesname()), (e.drawname(), n.drawname())):
				if os.path.exists(self.file(a)):
					files.append((a, a + ".reorder", b))
		ours = {a for a, _, _ in files}
		for a, t, b in files:
			if os.path.exists(self.file(t)) or (os.path.exists(self.file(b)) and b not in ours):
				raise OSError(f"{b if b not in ours else t} is already there")
		p = self.file
		attemp, atnew = [], []	# what was renamed, to put it back if one fails
		try:
			for a, t, _ in files:
				os.rename(p(a), p(t))
				attemp.append((a, t))
			for a, t, b in files:
				os.rename(p(t), p(b))
				atnew.append((t, b))
		except OSError:
			for t, b in atnew:
				os.rename(p(b), p(t))
			for a, t in attemp:
				os.rename(p(t), p(a))
			self.load()
			raise
		cached = {a: self.cache.pop(a) for a in new if a != new[a] and a in self.cache}
		for a, c in cached.items():
			self.cache[new[a]] = c
		if cached:
			self.savecache()
		self.load()
		return new

	def capturesof(self, d, week=False, htf=False, stem=""):
		"""the captures of day d (or the week profiles dated d, or the HTF
		captures dated d, or named stem)"""
		if stem:
			d = TITLEDAY
		return [x for x in self.entries if x.slot() == (d, week, htf, stem)]

	def delete(self, e):
		"""remove capture e, with its notes, drawing and tags"""
		for n in (e.name, e.notesname(), e.drawname()):
			p = self.file(n)
			if os.path.exists(p):
				os.remove(p)
		if self.cache.pop(e.name, None) is not None:
			self.savecache()
		self.load()

	def paste(self, src, e, move=False):
		"""copy capture e of journal src (it may be this one) here, with its
		notes, drawing and tags, keeping its date but with the next name
		free for it (see newname), so nothing is overwritten. move removes
		it from src. The new name; OSError if it can't be done."""
		name = self.newname(e.day, e.week, htf=e.htf, stem=e.stem)
		if name is None:
			raise OSError(f"no names left for {e.day:%d %b %Y}")
		n = parsename(name)
		todo = [(a, b) for a, b in zip((e.name, e.notesname(), e.drawname()), (name, n.notesname(), n.drawname()))
			if os.path.exists(src.file(a))]
		if not todo or todo[0][0] != e.name:
			raise OSError(f"{e.name} is not in {os.path.basename(src.dir)} any more")
		for _, b in todo:
			if os.path.exists(self.file(b)):
				raise OSError(f"{b} is already there")
		done = []
		try:
			for a, b in todo:
				dst = self.file(b)
				self.makefolder(b)
				shutil.copy2(src.file(a), dst + ".tmp")
				os.replace(dst + ".tmp", dst)
				done.append(dst)
		except OSError:
			for d in done + [self.file(b) + ".tmp" for _, b in todo]:
				if os.path.exists(d):
					os.remove(d)
			raise
		c = src.cache.get(e.name)
		if c is not None:	# the same text: no need to read it again
			self.cache[name] = {"mtime": os.path.getmtime(self.file(name)), "raw": c["raw"]}
			self.savecache()
		if move:
			for a, _ in todo:
				os.remove(src.file(a))
			if src.cache.pop(e.name, None) is not None:
				src.savecache()
			src.load()
		self.load()
		return name

	# ---- aliases ----
	def readaliases(self):
		return libfiles.read(ALIASFILE)

	def loadaliases(self):
		"""read the aliases again (they may be changed in another window)"""
		self.aliases, self.badaliases = parsealiases(self.readaliases())

	def savealiases(self, text):
		"""write the aliases file (for every journal); empty text removes it"""
		libfiles.write(ALIASFILE, text)
		self.aliases, self.badaliases = parsealiases(text)

	# ---- notes ----
	def readnotes(self, e):
		return readnotes(self.path(e, notes=True))

	def settitle(self, e, title):
		"""set the title of e, kept as the first line of its notes file"""
		e.title = " ".join(title.split())
		self.savenotes(e, e.notes)

	def savenotes(self, e, text):
		"""write the notes of e, after its title if it has one; nothing to
		write removes the file"""
		p = self.path(e, notes=True)
		if e.title:
			text = f"{TITLEPFX}{e.title}\n{text}"
		if text.strip() == "":
			if os.path.exists(p):
				os.remove(p)
		else:
			tmp = p + ".tmp"
			with open(tmp, "w", encoding="utf-8") as f:
				f.write(text)
			os.replace(tmp, p)
		e.title, e.notes = splittitle(text)

	# ---- drawings ----
	def readdrawing(self, e):
		"""the drawing of e as saved, or None"""
		return readdrawing(self.file(e.drawname()))

	def savedrawing(self, e, data):
		"""write the drawing of e; None or no shapes (nor parts hidden of
		the chart it was taken from, see hides.py) removes the file"""
		p = self.file(e.drawname())
		if not data or not (data.get("shapes") or data.get("hides")):
			if os.path.exists(p):
				os.remove(p)
		else:
			tmp = p + ".tmp"
			with open(tmp, "w", encoding="utf-8") as f:
				json.dump(data, f, ensure_ascii=False, indent=1)
			os.replace(tmp, p)
		setdrawing(e, data)

	# ---- tags ----
	def loadcache(self):
		"""read the cache file, keeping what was read meanwhile and is not saved yet"""
		try:
			with open(os.path.join(self.dir, TAGSFILE), encoding="utf-8") as f:
				disk = parsetags(f.read())
		except OSError:
			disk = None
		if disk is None:	# the old one, made the new one
			try:
				with open(os.path.join(self.dir, OLDTAGSFILE), encoding="utf-8") as f:
					c = json.load(f)
				disk = c.get("images", {}) if c.get("version") == TAGSVERSION else {}
				if disk:
					self.cache = {**disk, **self.cache}
					self.savecache()
			except (OSError, ValueError, AttributeError):
				disk = {}
		self.cache = {**disk, **self.cache}

	def savecache(self):
		p = os.path.join(self.dir, TAGSFILE)
		tmp = p + ".tmp"
		with open(tmp, "w", encoding="utf-8") as f:
			f.write(TAGSHEADER)
			for name in sorted(self.cache):
				c = self.cache[name]
				f.write(f"{name}\t{c.get('mtime')!r}\n")
				for t, conf in c.get("raw", []):
					f.write(f"\t{conf}\t{' '.join(str(t).split())}\n")
		os.replace(tmp, p)
		try:
			os.remove(os.path.join(self.dir, OLDTAGSFILE))
		except OSError:
			pass

	def mtime(self, e):
		try:
			return os.path.getmtime(self.path(e))
		except OSError:
			return None

	def needsocr(self, e):
		c = self.cache.get(e.name)
		return c is None or c.get("mtime") != self.mtime(e)

	def tagsof(self, e):
		c = self.cache.get(e.name)
		return self.withnews(e, cleantags(c["raw"]) if c else [])

	def withnews(self, e, tags):
		"""tags with the news of the day of e (FOMC, CPI, PPI) first"""
		news = getattr(self, "news", None)
		if news is None or e.week:
			return tags
		names = news.names(e.day)
		low = {n.lower() for n in names}
		return names + [t for t in tags if t.lower() not in low]

	def settext(self, e, raw):
		"""record the OCR results [(text, confidence)...] for e"""
		self.cache[e.name] = {"mtime": self.mtime(e), "raw": [[t, round(float(c), 3)] for t, c in raw]}
		e.tags = self.withnews(e, cleantags(self.cache[e.name]["raw"]))

	def forget(self, e):
		"""drop the tags of e, so they are read again"""
		self.cache.pop(e.name, None)
		e.tags = self.withnews(e, [])

	# ---- navigation ----
	def index(self, e):
		for i, x in enumerate(self.entries):
			if x.name == e.name:
				return i
		return -1

	def find(self, name):
		for x in self.entries:
			if x.name == name:
				return x
		return None

	def nearest(self, d, entries=None):
		"""the first entry of day d, or the closest one after it, or the last"""
		entries = self.entries if entries is None else entries
		best = None
		for x in entries:
			if x.day >= d and not x.week and not x.htf:
				return x
			best = x
		for x in entries:
			if x.day >= d and not x.htf:
				return x
		return best

	def weekof(self, e):
		"""the week profile for the week of day entry e, or None"""
		start = weekstart(e.day)
		for x in self.entries:
			if x.week and x.weekmonday() == start:
				return x
		return None

	def daysof(self, w):
		"""the days of week profile w"""
		start = w.weekmonday()
		return [x for x in self.entries if not x.week and not x.htf and weekstart(x.day) == start]

	def days(self):
		return {x.day for x in self.entries if not x.htf}

	def weeks(self):
		"""the Mondays of the weeks with images, in order"""
		return sorted({weekstart(x.groupday()) for x in self.entries if not x.htf})

def weekno(monday, first):
	"""the number of the week of monday, in calendar weeks since the one of
	first, which is 1"""
	return (monday - first).days // 7 + 1

def weekstart(d):
	"""the Monday that starts the week of d"""
	return d - timedelta(days=d.weekday())

def weekmonth(days):
	"""the (year, month) a week with these days goes in: a week that
	spans two months is listed in one only, the one with more of its
	days. On a tie it stays in the month of its first day, so a week
	doesn't move as its days are added until a day makes the other
	month win. None when there are no days."""
	count = {}
	for d in sorted(set(days)):
		count[(d.year, d.month)] = count.get((d.year, d.month), 0) + 1
	return max(count, key=count.get) if count else None	# the first one on a tie

def weekmonths(entries):
	"""the month each week with days in entries goes in, as {monday: (year, month)}"""
	days = {}
	for e in entries:
		if not e.week and not e.htf:
			days.setdefault(weekstart(e.day), []).append(e.day)
	return {monday: weekmonth(ds) for monday, ds in days.items()}

def groupkeys(e, months=None):
	"""the year, month and week groups of entry e, as [(key, label)...].
	A week profile goes in the week it is for. A week goes in the month
	months gives for it (see weekmonths), or in the month of its Monday.
	The HTF captures go in a group of their own (first in the list)."""
	if e.htf:
		return [(("h",), "HTF")]
	w = weekstart(e.groupday())
	y, mo = (months or {}).get(w, (w.year, w.month))
	return [(("y", y), str(y)),
		(("m", y, mo), date(y, mo, 1).strftime("%B")),
		(("w", y, mo, w), f"Week {w.strftime('%d %b')}")]

def documents():
	"""the user's documents directory for this system (~/Documents on macOS,
	the Documents folder on Windows, the XDG one on Linux)"""
	from PySide6.QtCore import QStandardPaths
	return QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation) \
		or os.path.expanduser("~")

def tradedirs():
	"""where journals are kept: /u/trade, or ~/u/trade, and when there is no
	u directory, trade in the documents directory and the documents
	directory itself"""
	for u in map(os.path.expanduser, UDIRS):
		if os.path.isdir(u):
			return [os.path.join(u, "trade")]
	return [os.path.join(documents(), "trade"), documents()]

def tradedir():
	"""the directory to start looking for journals in"""
	for d in tradedirs():
		if os.path.isdir(d):
			return d
	return documents()

def defaultjournals():
	"""journal directories found where they usually are: DayJournal* in
	the tradedirs"""
	import glob
	found = []
	for base in tradedirs():
		for d in sorted(glob.glob(os.path.join(base, "DayJournal*"))):
			d = os.path.realpath(d)
			if os.path.isdir(d) and d not in found:
				found.append(d)
	return found
