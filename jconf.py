#
# The settings of a journal, kept in it (journal.json), so they go with it:
# its name (NQ), the symbol its data files are named after (MNQ, as in
# MNQ-260102.m1.csv.gz), the TradingView symbol its m1 candles come from
# (CME_MINI:MNQ1!), and whether they are downloaded by themselves, at the
# start and every hour (autofeed.py). A journal without the file gets them
# from its folder's name and its data. PRESETS are the instruments File ▸
# New Journal… offers: the micro continuous futures for the US indices and
# commodities, as the NQ journal has always used MNQ, and CFDs for the
# European indices, whose futures TradingView won't send without an account.
#
import json
import os
import re

FILE = "journal.json"

# (name, data symbol, TradingView symbol, what it is)
PRESETS = [
	("NQ", "MNQ", "CME_MINI:MNQ1!", "Nasdaq 100, Micro E-mini future"),
	("ES", "MES", "CME_MINI:MES1!", "S&P 500, Micro E-mini future"),
	("YM", "MYM", "CBOT_MINI:MYM1!", "Dow Jones, Micro E-mini future"),
	("RTY", "M2K", "CME_MINI:M2K1!", "Russell 2000, Micro E-mini future"),
	("CL", "MCL", "NYMEX:MCL1!", "Crude oil, Micro WTI future"),
	("GC", "MGC", "COMEX_MINI:MGC1!", "Gold, Micro future"),
	("SI", "SIL", "COMEX_MINI:SIL1!", "Silver, Micro future"),
	("DAX", "DAX", "PEPPERSTONE:GER40", "DAX 40, CFD"),
	("ESTX50", "ESTX50", "PEPPERSTONE:EUSTX50", "Euro Stoxx 50, CFD"),
	("FTSE", "FTSE", "PEPPERSTONE:UK100", "FTSE 100, CFD"),
	("CAC", "CAC", "PEPPERSTONE:FRA40", "CAC 40, CFD"),
	("IBEX", "IBEX", "PEPPERSTONE:SPA35", "IBEX 35, CFD"),
	("AEX", "AEX", "PEPPERSTONE:NETH25", "AEX 25, CFD"),
	("MIB", "MIB", "CAPITALCOM:IT40", "FTSE MIB, CFD"),
]

def preset(name):
	"""the preset of name (or of its data symbol), or None"""
	n = (name or "").upper()
	return next((p for p in PRESETS if n in (p[0], p[1])), None)

def nameof(dir):
	"""the name of journal dir from its folder: NQ for DayJournalNQ"""
	b = os.path.basename(os.path.normpath(dir))
	return re.sub(r"^DayJournal[-_ ]?", "", b, flags=re.I) or b

def read(dir):
	"""the settings saved in journal dir, {} if none"""
	try:
		with open(os.path.join(dir, FILE), encoding="utf-8") as f:
			d = json.load(f)
		return d if isinstance(d, dict) else {}
	except (OSError, ValueError):
		return {}

def load(dir, legacy=None):
	"""{name, symbol, tvsymbol, auto} of journal dir: those saved, else
	guessed from its folder and data; legacy(symbol), when given, is the
	TradingView symbol used for it before (kept in the program's settings)"""
	import link
	import tvfeed
	d = read(dir)
	name = d.get("name") or nameof(dir)
	p = preset(name)
	sym = d.get("symbol") or link.symbolof(dir, conf=False) or (p[1] if p else name)
	tv = d.get("tvsymbol") or (legacy(sym) if legacy else "") or (p[2] if p else "") or tvfeed.guess(sym)
	auto = d.get("auto", True) not in (False, "false", 0)
	return {"name": name, "symbol": sym, "tvsymbol": tv, "auto": auto}

def save(dir, conf):
	"""keep conf ({name, symbol, tvsymbol, auto}) in journal dir"""
	keep = {k: conf[k] for k in ("name", "symbol", "tvsymbol", "auto") if k in conf}
	tmp = os.path.join(dir, FILE + ".tmp")
	with open(tmp, "w", encoding="utf-8") as f:
		json.dump(keep, f, indent=1)
		f.write("\n")
	os.replace(tmp, os.path.join(dir, FILE))

def update(dir, **kw):
	"""change some settings of journal dir, keeping the others"""
	conf = load(dir)
	conf.update(kw)
	save(dir, conf)
	return conf
