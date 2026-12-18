#
# tests: python3 tests/test_tvlogin.py
# without a login TradingView sends only daily candles of CME futures
# (CME_MINI_EOD:MNQ1!): tvfeed says to put the login in ~/lib/tvbars,
# which it reads; other errors are told as they come
#
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ["HOME"] = tempfile.mkdtemp()
os.environ.pop("TV_USER", None)
os.environ.pop("TV_PASS", None)

import tvfeed

def check(cond, what):
	if not cond:
		raise AssertionError(what)
	print("ok", what)

EOD = ["cs_x", "s1", "s1", "unsupported resolution: CME_MINI_EOD:MNQ1!, 1"]

check(tvfeed.credentials() == (None, None) and tvfeed.token() == tvfeed.ANONYMOUS,
	"no login without ~/lib/tvbars")
msg = tvfeed.errmsg("CME_MINI:MNQ1!", "series_error", EOD, tvfeed.ANONYMOUS)
check("login" in msg and tvfeed.TVLOGIN in msg, "daily candles only: says where the login goes")
msg = tvfeed.errmsg("CME_MINI:MNQ1!", "series_error", EOD, "a token")
check("unsupported resolution" in msg, "logged in: TradingView's error as it is")
msg = tvfeed.errmsg("X:Y", "symbol_error", ["cs_x", "symbol_1", "invalid symbol"], tvfeed.ANONYMOUS)
check(msg == "TradingView: X:Y: symbol_error ['invalid symbol']", "other errors as they come")

os.makedirs(os.path.join(os.environ["HOME"], "lib"))
with open(os.path.expanduser(tvfeed.TVLOGIN), "w", encoding="utf-8") as f:
	f.write("TV_USER=someone\nexport TV_PASS='secret'\n")
check(tvfeed.credentials() == ("someone", "secret"), "the login read from ~/lib/tvbars")
print("all ok")
