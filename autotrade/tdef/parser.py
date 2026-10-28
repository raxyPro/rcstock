"""
Trade commands -> trade definition JSON (what the dealer reads).

One trade per line:   <tcode> - <description>
    tcs1 - buy-tcs cash amt-50000 price-0 close-wait ac-dhan
    tcs2 - buy-tcs 23-Nov-26-2400-call price-0 and buy-tcs 23-Nov-26-2400-put price-0
    nifty1 - buy-nifty 29-dec-26 21000-put at price-0 and buy-nifty 29-dec-26 21000-call at price-0

A description is one or more legs joined by "and" (or ";" / "&"). Inside a leg:
    buy-<symbol> / sell-<symbol>       side and NSE symbol (tcs, nifty, sbin, banknifty ...)
    cash | eq                          cash (default when no expiry is given)
    <date> fut                         future, e.g. 29-dec-26 fut
    <date> <strike>-call|put|ce|pe     option, e.g. 23-Nov-26-2400-call, 29-dec-26 21000-put, 23nov26 2400ce
    qty-<n>                            quantity in shares / units
    lot-<n> | lots-<n>                 F&O lots (default 1 lot)
    amt-<rupees>                       amount to invest; the dealer works out the quantity at verify
    price-<p> | at price-<p> | @<p>    0 (or mkt) = market, anything else = limit at that price
Trade-wide (anywhere in the description):
    ac-ic | ac-icici | ac-dhan         broker account (default ic)
    close-wait                         hold until you send Exit (default)
    close-eod | close-intraday         square off at 15:15 the same day
    sl-<n> / sl-<n>%                   stop-loss: rupees of combined loss, or % of the entry value
    tgt-<n> / tgt-<n>%                 target: rupees of combined profit, or % of the entry value
"""
from __future__ import annotations

import copy
import datetime as dt
import re

PARSER_VERSION = 1
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
INDEX_SYMBOLS = {"NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "NIFTYNXT50", "SENSEX", "BANKEX"}
SYMBOL_ALIASES = {"NIFTY50": "NIFTY", "BNF": "BANKNIFTY", "NIFTYBANK": "BANKNIFTY", "FINNIFTY": "FINNIFTY", "SBI": "SBIN"}
ACCOUNTS = {"ic": "ic", "icici": "ic", "icicidirect": "ic", "breeze": "ic", "dhan": "dhan"}
CLOSE_MODES = {"wait": "wait", "hold": "wait", "manual": "wait", "eod": "eod", "intraday": "eod", "day": "eod"}
SEGMENTS = ("equity", "future", "option")
SIDES = ("buy", "sell")


class ParseError(ValueError):
    pass


def last_tuesday(y: int, m: int) -> dt.date:
    d = dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)
    return d - dt.timedelta(days=(d.weekday() - 1) % 7)


# ------------------------------------------------------------------ small parsers
_MON = (r"(?P<m>jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t|tember)?"
        r"|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)")
_DATE_RES = [
    # 23-Nov-26 / 23-nov-2026 / 23nov26 / 23 nov 26
    re.compile(r"\b(?P<d>\d{1,2})[-\s/]?" + _MON + r"[-\s/]?(?P<y>20\d{2}|\d{2})\b"),
    # 2026-11-23
    re.compile(r"\b(?P<y>\d{4})-(?P<mn>\d{1,2})-(?P<d>\d{1,2})\b"),
    # 23-11-2026 / 23/11/26
    re.compile(r"\b(?P<d>\d{1,2})[-/](?P<mn>\d{1,2})[-/](?P<y>\d{4}|\d{2})\b"),
]
# month only: nov-26 / nov26 / nov  -> monthly expiry of that month (last Tuesday - the dealer checks it)
_MONTH_ONLY = re.compile(r"\b" + _MON + r"(?:[-\s]?(?P<y>20\d{2}|\d{2})(?!\d))?\b")


def _year(s: str) -> int:
    y = int(s)
    return y + 2000 if y < 100 else y


def take_date(text: str, today: dt.date) -> tuple[str | None, str, list[str]]:
    """Find an expiry in the leg text. Returns (iso date | None, text without it, warnings)."""
    for rx in _DATE_RES:
        m = rx.search(text)
        if m:
            g = m.groupdict()
            month = MONTHS[g["m"][:3]] if g.get("m") else int(g["mn"])
            try:
                d = dt.date(_year(g["y"]), month, int(g["d"]))
            except ValueError as e:
                raise ParseError(f"bad date '{m.group(0)}': {e}") from None
            return d.isoformat(), (text[:m.start()] + " " + text[m.end():]), []
    m = _MONTH_ONLY.search(text)
    if m:
        month = MONTHS[m.group("m")[:3]]
        year = _year(m.group("y")) if m.group("y") else today.year + (month < today.month)
        d = last_tuesday(year, month)
        return d.isoformat(), (text[:m.start()] + " " + text[m.end():]), [
            f"'{m.group(0).strip()}' taken as the monthly expiry {d:%d-%b-%Y} (last Tuesday) - verify checks it"]
    return None, text, []


_STRIKE_RIGHT = re.compile(r"(?:^|[\s-])(?P<k>\d+(?:\.\d+)?)[-\s]?(?P<r>call|put|ce|pe)\b")
_KV = re.compile(r"^(?P<k>qty|quantity|lot|lots|amt|amount|price|at|sl|tgt|target|ac|close)[-:=](?P<v>\S+)$")


def _num(v: str, what: str) -> float:
    v = v.replace(",", "").rstrip("%")
    try:
        return float(v)
    except ValueError:
        raise ParseError(f"{what}: '{v}' is not a number") from None


def _level(v: str, what: str) -> dict:
    """sl-3000 -> rupees, sl-40% -> percent of the entry value."""
    n = _num(v, what)
    if n <= 0:
        raise ParseError(f"{what} must be more than 0")
    return {"type": "pct" if v.endswith("%") else "rs", "value": n}


def norm_symbol(s: str) -> str:
    s = re.sub(r"[^A-Za-z0-9&_-]", "", s).upper()
    return SYMBOL_ALIASES.get(s, s)


# ------------------------------------------------------------------ the parser
def split_line(line: str) -> tuple[str, str]:
    """'Tcs1 - buy-tcs ...' -> ('tcs1', 'buy-tcs ...'). The tcode is the part before ' - ' (or ':')."""
    m = re.match(r"^\s*(?P<code>[A-Za-z0-9_.-]+?)\s*(?:\s-\s|:|\s—\s|\s–\s)\s*(?P<desc>.+)$", line)
    if not m:
        raise ParseError("write it as  <tcode> - <description>,  e.g.  tcs1 - buy-tcs cash qty-10 price-0")
    return clean_tcode(m.group("code")), m.group("desc").strip()


def clean_tcode(code: str) -> str:
    c = "-".join(str(code or "").strip().lower().split())
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{0,39}", c):
        raise ParseError(f"tcode '{code}': use letters, digits, - _ . (max 40)")
    return c


def parse_description(desc: str, tcode: str = "", today: dt.date | None = None) -> dict:
    """Description text -> definition dict (raises ParseError with a readable message)."""
    today = today or dt.date.today()
    text = " " + desc.strip().lower() + " "
    if not desc.strip():
        raise ParseError("the description is empty")
    # normalise spellings: "at price-0" / "at-0" / "@0" -> price-0 ; "price 0" -> price-0
    text = re.sub(r"\bat\s+price[-\s:=]*", " price-", text)
    text = re.sub(r"@\s*", " price-", text)
    text = re.sub(r"\b(price|qty|quantity|lots?|amt|amount|sl|tgt|target|ac|close)\s*[:=]\s*", r"\1-", text)
    text = re.sub(r"\b(price|qty|quantity|lots?|amt|amount)\s+(\d)", r"\1-\2", text)
    text = re.sub(r"\bat-(\d|mkt|market)", r"price-\1", text)
    raw_legs = [p.strip() for p in re.split(r"\s+(?:and|&)\s+|;|\n", text) if p.strip()]
    if not raw_legs:
        raise ParseError("no legs found")

    trade = {"account": None, "close": None, "sl": None, "target": None}
    warnings: list[str] = []
    legs = []
    for n, raw in enumerate(raw_legs, 1):
        legs.append(_parse_leg(raw, n, trade, warnings, today))

    # duplicates (same instrument + side twice) are kept but flagged
    seen = {}
    for L in legs:
        key = (L["side"], L["symbol"], L["segment"], L["expiry"], L["strike"], L["right"])
        if key in seen:
            warnings.append(f"leg {L['leg']} is the same as leg {seen[key]} ({leg_label(L)}) - check this is what you meant")
        seen.setdefault(key, L["leg"])
    syms = {L["symbol"] for L in legs}
    if len(syms) > 1:
        warnings.append(f"legs on different underlyings: {', '.join(sorted(syms))}")
    if trade["account"] is None:
        trade["account"] = "ic"
        warnings.append("no account given (ac-ic / ac-dhan) - using ic (ICICI)")
    d = {
        "tcode": tcode,
        "description": desc.strip(),
        "account": trade["account"],
        "close": trade["close"] or "wait",
        "sl": trade["sl"],
        "target": trade["target"],
        "legs": legs,
        "warnings": warnings,
        "generated_at": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "parser": PARSER_VERSION,
    }
    validate(d)
    return d


def _parse_leg(raw: str, n: int, trade: dict, warnings: list[str], today: dt.date) -> dict:
    m = re.match(r"^(?P<side>buy|sell|b|s)[-\s]+(?P<sym>[a-z0-9&_]+)\b(?P<rest>.*)$", raw)
    if not m:
        raise ParseError(f"leg {n} '{raw}': start with buy-<symbol> or sell-<symbol>")
    side = "buy" if m.group("side").startswith("b") else "sell"
    symbol = norm_symbol(m.group("sym"))
    rest = " " + m.group("rest") + " "
    leg = {"leg": n, "side": side, "symbol": symbol, "segment": None, "expiry": None, "strike": None, "right": None,
           "qty": None, "lots": None, "amount": None, "order": "market", "price": 0.0}

    # key-value tokens first (qty-10, price-0, ac-dhan, close-wait, sl-5%) so their numbers don't look like strikes
    left = []
    for tok in rest.split():
        kv = _KV.match(tok)
        if not kv:
            left.append(tok)
            continue
        k, v = kv.group("k"), kv.group("v")
        if k in ("qty", "quantity"):
            leg["qty"] = int(_num(v, "qty"))
        elif k in ("lot", "lots"):
            leg["lots"] = int(_num(v, "lots"))
        elif k in ("amt", "amount"):
            leg["amount"] = _num(v, "amt")
        elif k in ("price", "at"):
            if v in ("0", "mkt", "market", "m"):
                leg["order"], leg["price"] = "market", 0.0
            else:
                p = _num(v, "price")
                leg["order"], leg["price"] = ("market", 0.0) if p == 0 else ("limit", p)
        elif k == "ac":
            acc = ACCOUNTS.get(v)
            if not acc:
                raise ParseError(f"ac-{v}: use ac-ic or ac-dhan")
            if trade["account"] and trade["account"] != acc:
                raise ParseError(f"two accounts in one trade (ac-{trade['account']} and ac-{acc})")
            trade["account"] = acc
        elif k == "close":
            mode = CLOSE_MODES.get(v)
            if not mode:
                raise ParseError(f"close-{v}: use close-wait or close-eod")
            trade["close"] = mode
        elif k == "sl":
            trade["sl"] = _level(v, "sl")
        elif k in ("tgt", "target"):
            trade["target"] = _level(v, "tgt")
    rest = " " + " ".join(left) + " "

    expiry, rest, w = take_date(rest, today)
    warnings += [f"leg {n}: {x}" for x in w]
    sr = _STRIKE_RIGHT.search(rest)
    if sr:
        leg["segment"] = "option"
        leg["strike"] = float(sr.group("k"))
        if leg["strike"].is_integer():
            leg["strike"] = int(leg["strike"])
        leg["right"] = "call" if sr.group("r") in ("call", "ce") else "put"
        rest = rest[:sr.start()] + " " + rest[sr.end():]
    words = [w for w in re.split(r"[\s-]+", rest) if w]
    for wd in list(words):
        if wd in ("fut", "futs", "future", "futures"):
            if leg["segment"] == "option":
                raise ParseError(f"leg {n}: both an option strike and 'fut'")
            leg["segment"] = "future"
            words.remove(wd)
        elif wd in ("cash", "eq", "equity", "stock", "delivery"):
            if leg["segment"] in ("option", "future"):
                raise ParseError(f"leg {n}: '{wd}' together with an expiry/strike")
            leg["segment"] = "equity"
            words.remove(wd)
    if words:
        raise ParseError(f"leg {n}: don't understand '{' '.join(words)}'")

    if leg["segment"] is None:
        leg["segment"] = "future" if expiry and not sr else "equity"
        if expiry:
            warnings.append(f"leg {n}: an expiry without a strike - taken as a FUTURE")
    if leg["segment"] == "equity":
        if expiry:
            raise ParseError(f"leg {n}: cash leg with an expiry date")
        if symbol in INDEX_SYMBOLS:
            raise ParseError(f"leg {n}: {symbol} is an index - it has no cash leg (use fut or an option)")
        if leg["lots"]:
            raise ParseError(f"leg {n}: lots are for F&O - use qty-<n> or amt-<rupees> for cash")
        if not leg["qty"] and not leg["amount"]:
            raise ParseError(f"leg {n}: cash needs qty-<n> or amt-<rupees>")
    else:
        if not expiry:
            raise ParseError(f"leg {n}: F&O leg needs an expiry, e.g. 23-Nov-26")
        leg["expiry"] = expiry
        if dt.date.fromisoformat(expiry) < today:
            raise ParseError(f"leg {n}: expiry {expiry} is in the past")
        if not leg["qty"] and not leg["lots"] and not leg["amount"]:
            leg["lots"] = 1
    if sum(bool(leg[k]) for k in ("qty", "lots", "amount")) > 1:
        raise ParseError(f"leg {n}: give only one of qty / lots / amt")
    return leg


# ------------------------------------------------------------------ validation (also for hand-edited JSON)
LEG_KEYS = {"leg", "side", "symbol", "segment", "expiry", "strike", "right", "qty", "lots", "amount", "order", "price",
            "product", "icici_code", "dhan_security_id", "dhan_segment"}   # the last four: closing a broker position


def validate(d: dict) -> dict:
    """Raise ParseError if the definition is not something the dealer can run."""
    if not isinstance(d, dict):
        raise ParseError("the definition must be a JSON object")
    if d.get("account") not in ("ic", "dhan"):
        raise ParseError("account must be 'ic' or 'dhan'")
    if d.get("close") not in ("wait", "eod"):
        raise ParseError("close must be 'wait' or 'eod'")
    for k in ("sl", "target"):
        v = d.get(k)
        if v is not None and (not isinstance(v, dict) or v.get("type") not in ("rs", "pct")
                              or not isinstance(v.get("value"), (int, float)) or v["value"] <= 0):
            raise ParseError(f"{k} must be null or {{\"type\": \"rs\"|\"pct\", \"value\": <number > 0>}}")
    legs = d.get("legs")
    if not isinstance(legs, list) or not legs:
        raise ParseError("legs must be a non-empty list")
    for i, L in enumerate(legs, 1):
        if not isinstance(L, dict):
            raise ParseError(f"leg {i} must be an object")
        extra = set(L) - LEG_KEYS
        if extra:
            raise ParseError(f"leg {i}: unknown field(s) {', '.join(sorted(extra))}")
        if L.get("side") not in SIDES:
            raise ParseError(f"leg {i}: side must be buy or sell")
        if not L.get("symbol"):
            raise ParseError(f"leg {i}: symbol missing")
        if L.get("segment") not in SEGMENTS:
            raise ParseError(f"leg {i}: segment must be equity, future or option")
        if L["segment"] != "equity":
            try:
                dt.date.fromisoformat(str(L.get("expiry")))
            except ValueError:
                raise ParseError(f"leg {i}: expiry must be YYYY-MM-DD") from None
        if L["segment"] == "option":
            if L.get("right") not in ("call", "put"):
                raise ParseError(f"leg {i}: right must be call or put")
            if not isinstance(L.get("strike"), (int, float)) or L["strike"] <= 0:
                raise ParseError(f"leg {i}: strike must be a number")
        if L.get("order") not in ("market", "limit"):
            raise ParseError(f"leg {i}: order must be market or limit")
        if L["order"] == "limit" and not (isinstance(L.get("price"), (int, float)) and L["price"] > 0):
            raise ParseError(f"leg {i}: a limit order needs price > 0")
        sizes = [k for k in ("qty", "lots", "amount") if L.get(k)]
        if len(sizes) != 1:
            raise ParseError(f"leg {i}: give exactly one of qty / lots / amount")
        for k in sizes:
            if not isinstance(L[k], (int, float)) or L[k] <= 0:
                raise ParseError(f"leg {i}: {k} must be a number > 0")
        if L["segment"] == "equity" and L.get("lots"):
            raise ParseError(f"leg {i}: lots are for F&O legs")
    return d


def leg_label(L: dict) -> str:
    if L["segment"] == "equity":
        return f"{L['symbol']} CASH"
    exp = dt.date.fromisoformat(L["expiry"]).strftime("%d%b%y").upper()
    if L["segment"] == "future":
        return f"{L['symbol']} {exp} FUT"
    return f"{L['symbol']} {exp} {L['strike']:g} {'CE' if L['right'] == 'call' else 'PE'}"


def summary(d: dict) -> str:
    parts = []
    for L in d["legs"]:
        size = (f"{L['qty']} qty" if L.get("qty") else f"{L['lots']} lot" if L.get("lots") else f"₹{L['amount']:,.0f}")
        px = "mkt" if L["order"] == "market" else f"@{L['price']:g}"
        parts.append(f"{L['side'].upper()} {leg_label(L)} {size} {px}")
    return " + ".join(parts)


def parse_lines(text: str, today: dt.date | None = None) -> list[dict]:
    """Several 'tcode - description' lines -> [{line, tcode, description, definition | error}]."""
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.strip().startswith("#"):
            continue
        item = {"line": i, "text": line.strip(), "tcode": None, "description": None, "definition": None, "error": None}
        try:
            code, desc = split_line(line)
            item["tcode"], item["description"] = code, desc
            item["definition"] = parse_description(desc, code, today)
            item["summary"] = summary(item["definition"])
        except ParseError as e:
            item["error"] = str(e)
        out.append(item)
    return out
