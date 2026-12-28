#!/usr/bin/env python3
"""Course check: is what the Atlas prints about each school's course still right?

Arnaud, 2026-12-28: "have an automatic check for every month to check the next course of
a school to make sure the information i am showing in the webpage are correct."

The night check (scripts/night-check.py) notices that a sentence we quoted has left a
page. It cannot notice that a date we print has simply gone by, that a price we print is
no longer on the school's page, or that nobody has re-read a school for four months.
This script does those three things, once a month, for every school on a shown craft:

  1. THE CALENDAR. Every date printed on the card (course, facts, blurb, the place's
     opening line) is set against today. Over, about to be over, or half over.
  2. THE PRICE. Every price figure in facts.price is looked for on the school's own
     pages (the Visit link and the pages facts.from cites).
  3. THE AGE. facts.read says when a person last read the school's page. Older than
     90 days is listed, oldest first.

For a school whose printed dates are over, it also copies out the future dates its page
mentions today, so whoever re-reads it starts with the evidence.

WHAT IT WILL NEVER DO: edit a claim, re-date an entry, or take one down. It reads and it
reports. A date in the report is a reason to open the school's page, not a correction.

Run:  python3 scripts/course-check.py            (writes docs/ATLAS-COURSECHECK.md)
      python3 scripts/course-check.py --no-fetch (the calendar and the age only)
      python3 scripts/course-check.py --today 2027-04-01   (what the report will say then)
"""
import argparse
import calendar
import concurrent.futures as cf
import datetime as dt
import html as _html
import importlib.util
import re
import sys
import unicodedata
from pathlib import Path

HORIZON_DAYS = 45     # a date that passes before the next check but one
STALE_DAYS = 90       # a school nobody has re-read for this long
MAX_PAGES = 4         # pages read per school: the Visit link, then facts.from

# ── dates in OUR copy (English) ─────────────────────────────────────────────
_MONTHS_EN = {"january": 1, "jan": 1, "february": 2, "feb": 2, "march": 3, "mar": 3,
              "april": 4, "apr": 4, "may": 5, "june": 6, "jun": 6, "july": 7, "jul": 7,
              "august": 8, "aug": 8, "september": 9, "sept": 9, "sep": 9, "october": 10,
              "oct": 10, "november": 11, "nov": 11, "december": 12, "dec": 12}
_MON = (r"(?P<mon>January|February|March|April|May|June|July|August|September|October|"
        r"November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec)\.?")
_DAY = r"(?:3[01]|[12]\d|0?[1-9])"
_ORD = r"(?:st|nd|rd|th)?"
_SEP = r"\s*(?:to|until|through|and|or|&|[-–—])\s*"
_ATOM = re.compile(
    rf"(?:(?<![\d.,/€$£])(?P<d1>{_DAY}){_ORD}(?:{_SEP}(?P<d2>{_DAY}){_ORD})?\s+)?"
    rf"\b{_MON}(?![a-z])"
    rf"(?:\s+(?P<d3>{_DAY}){_ORD}(?:{_SEP}(?P<d4>{_DAY}){_ORD})?(?!\d))?"
    rf"(?:,?\s+(?P<y>20\d\d)(?!\d))?")
_YEAR = re.compile(r"(?<![\d€$£.,/-])(20\d\d)(?![\d/-]|[.,]\d)")
_RANGE_GAP = re.compile(r"^\s*(?:to|until|through|[-–—])\s*$")
_LIST_GAP = re.compile(r"^[\s,;]*(?:(?:to|until|through|and|or|&|[-–—])[\s,;]*)?$")
# The day WE read, wrote or were told. Not a course date.
_READ = re.compile(r"\b(checked|read|as of|seen|wrote to|by e-?mail|confirmed (?:by|on|to)|told us|answered|"
                   r"replied|visited|published on|listed on|sold out on|(?:is|was|are) dated)\b")
# The card itself says this is over. Not a fault: a prompt to look for the next date.
_OVER_BEFORE = re.compile(r"\b(last dated|last ran|last run|last held|last listed|last session|"
                          r"were held|was held|ran in|took place)\b")
_OVER_AFTER = re.compile(r"\b(is over|are over|was over|has ended|have ended|sold out|has passed|have passed)\b")
# History, not a course date.
_HISTORY = re.compile(r"\b(since|founded|opened|established|born|won|champion|medal|prize|award|"
                      r"edition|catalogue|catalog|mof)\b")
# "2027 dates 14–19 March, 20–25 March": a year that labels the dates after it.
_LABEL = re.compile(r"^\s*(?:\w+\s+){0,2}(dates?|starts?|sessions?|courses?|programmes?|programs?|calendar|"
                    r"season|intakes?|classes|terms?|weeks?|editions?)\b", re.I)


def _last_day(y, m):
    return calendar.monthrange(y, m)[1]


def _mk(y, m, d):
    return dt.date(y, m, min(d, _last_day(y, m)))


def _clause(text, pos, back=120):
    """The clause that leads up to `pos`, lower-cased."""
    seg = text[max(0, pos - back):pos]
    cut = max(seg.rfind(". "), seg.rfind("; "), seg.rfind(" — "))
    return (seg[cut + 1:] if cut >= 0 else seg).lower()


def _is_read(text, pos):
    if _READ.search(_clause(text, pos)):
        return True
    return text[max(0, pos - 3):pos] == "On " and (pos <= 3 or text[pos - 5:pos - 3] in (". ", "; "))


def _is_over(text, s0, s1):
    return bool(_OVER_BEFORE.search(_clause(text, s0)) or _OVER_AFTER.search(text[s1:s1 + 48].lower()))


def _is_history(text, pos):
    return bool(_HISTORY.search(text[max(0, pos - 34):pos].lower()))


def _words_around(text, p, q):
    a = text.rfind(" ", 0, max(0, p - 18))
    b = text.find(" ", min(len(text), q + 24))
    return text[(a + 1 if a >= 0 else 0):(b if b >= 0 else len(text))].strip(" ,.;(")


def spans(text, strong, today):
    """Every dated thing in one field: [{start, end, quote, over}].

    `strong` fields (course, facts) may carry a bare year ("2025 UK price"); in prose a
    bare year is usually history, so there only a month or a day counts.
    """
    if not text:
        return []
    atoms = []
    for m in _ATOM.finditer(text):
        g = m.groupdict()
        atoms.append({"m": m, "g": g, "bare": not (g["d1"] or g["d3"] or g["y"])})
    years = [(y.start(), int(y.group(1))) for y in _YEAR.finditer(text)]
    atom_years = {a["m"].start("y") for a in atoms if a["g"]["y"]}
    lent = set()                                              # year tokens that dated a neighbour
    for i, a in enumerate(atoms):
        if a["g"]["y"]:
            a["year"] = int(a["g"]["y"])
            continue
        a["year"] = None
        j = i
        while j + 1 < len(atoms):                             # "24 to 29 January or 21 to 26 February 2027"
            gap = text[atoms[j]["m"].end():atoms[j + 1]["m"].start()]
            if len(gap) > 14 or not _LIST_GAP.match(gap):
                break
            j += 1
            if atoms[j]["g"]["y"]:
                a["year"] = int(atoms[j]["g"]["y"])
                break
        if a["year"] is None and not a["bare"]:
            # look back, nearest first, inside the sentence: "30 Nov 2026, answers by 10 Dec"
            # takes the date before it; "2027 dates 14–19 March, 20–25 March" takes the label.
            s0 = a["m"].start()
            for p, y in reversed([t for t in years if t[0] < s0 and s0 - t[0] <= 260]):
                between = text[p + 4:s0]
                if re.search(r"\.\s+[A-Z]", between):
                    break
                if (p in atom_years and len(between) <= 40) or _LABEL.match(between):
                    a["year"] = y
                    lent.add(p)
                    break
    out, used = [], []
    i = 0
    while i < len(atoms):
        a = atoms[i]
        if a["year"] is None:
            i += 1
            continue
        g, y = a["g"], a["year"]
        mon = _MONTHS_EN[g["mon"].lower()]
        d_first = g["d1"] or g["d3"]
        d_last = g["d2"] or g["d4"] or d_first
        start = _mk(y, mon, int(d_first)) if d_first else dt.date(y, mon, 1)
        end = _mk(y, mon, int(d_last)) if d_last else dt.date(y, mon, _last_day(y, mon))
        s0, s1 = a["m"].start(), a["m"].end()
        # "30 July–4 August 2027", "February to July 2027": one span
        if i + 1 < len(atoms) and atoms[i + 1]["year"] is not None \
                and _RANGE_GAP.match(text[s1:atoms[i + 1]["m"].start()]):
            b = atoms[i + 1]
            bm = _MONTHS_EN[b["g"]["mon"].lower()]
            bd = b["g"]["d2"] or b["g"]["d4"] or b["g"]["d1"] or b["g"]["d3"]
            end = _mk(b["year"], bm, int(bd)) if bd else dt.date(b["year"], bm, _last_day(b["year"], bm))
            if start > end and a["g"]["y"] is None:           # "November to February 2027"
                start = start.replace(year=start.year - 1)
            s1 = b["m"].end()
            i += 1
        used.append((s0, s1))
        i += 1
        if _is_read(text, s0) or (_is_history(text, s0) and end < today):
            continue
        out.append({"start": start, "end": end, "quote": text[s0:s1].strip(" ,."),
                    "over": _is_over(text, s0, s1)})
    if strong:
        for p, y in years:
            if p in lent or any(s0 <= p < s1 for s0, s1 in used) or y < today.year - 1:
                continue
            if _is_read(text, p) or _is_history(text, p):
                continue
            out.append({"start": dt.date(y, 1, 1), "end": dt.date(y, 12, 31),
                        "quote": _words_around(text, p, p + 4), "over": _is_over(text, p, p + 4)})
    return out


# ── the data ────────────────────────────────────────────────────────────────
def schools(nc):
    disc, shown, manifest, hidden = nc.load()
    out = []
    for d in disc:
        if d["id"] not in shown:
            continue
        for x in d.get("destinations") or []:
            for s in x.get("schoolsInfo") or []:
                f = s.get("facts") or {}
                fr = f.get("from")
                pages = [s.get("url")] + ([fr] if isinstance(fr, str) else list(fr or []))
                pages = [u for i, u in enumerate(pages)
                         if u and str(u).startswith(("http://", "https://")) and u not in pages[:i]]
                out.append({
                    "craft": d["id"], "place": x.get("place", ""), "name": s.get("name", ""),
                    "url": s.get("url", ""), "pages": pages[:MAX_PAGES],
                    "strong": [("course", s.get("course"))] + [
                        (f"facts.{k}", f.get(k)) for k in ("length", "format", "class", "price", "priceNote")],
                    "weak": [("blurb", s.get("blurb")), ("place", x.get("why"))],
                    "price": f.get("price") or "", "read": f.get("read") or "",
                    "verify": len(s.get("verify") or []), "has_facts": bool(f)})
    return out, len(shown)


def calendar_verdict(sc, today, horizon):
    found = []
    for label, text in sc["strong"]:
        found += [dict(s, field=label) for s in spans(text if isinstance(text, str) else "", True, today)]
    for label, text in sc["weak"]:
        found += [dict(s, field=label) for s in spans(text if isinstance(text, str) else "", False, today)]
    seen, uniq = set(), []
    for s in found:
        k = (s["start"], s["end"], s["over"])
        if k not in seen:
            seen.add(k)
            uniq.append(s)
    live = [s for s in uniq if not s["over"]]
    future = [s for s in live if s["end"] >= today]
    past = [s for s in live if s["end"] < today]
    said_over = [s for s in uniq if s["over"]]
    if live and not future:
        kind = "over"
    elif future and max(s["end"] for s in future) < today + dt.timedelta(days=horizon):
        kind = "ending"
    elif past and future:
        kind = "partly"
    elif said_over and not future:
        kind = "last-dated"
    elif not uniq:
        kind = "undated"
    else:
        kind = "ahead"
    return kind, uniq, past, future, said_over


# ── their pages ─────────────────────────────────────────────────────────────
_PRICE_NUM = re.compile(r"\d(?:[\d.,'’   ]*\d)?")
_OUR_FIGURE = ("about", "around", "approx", "roughly", "≈", "~")


def price_figures(price):
    """The figures THEY print: three digits or more, and not our own euro conversion."""
    out = []
    for m in _PRICE_NUM.finditer(price or ""):
        raw = m.group(0)
        if any(c in price[max(0, m.start() - 12):m.start()].lower() for c in _OUR_FIGURE):
            continue
        whole = re.split(r"[.,]\d{1,2}$", raw)[0]            # drop cents: "2,300.00"
        digits = re.sub(r"\D", "", whole)
        if len(digits) >= 3 and not (len(digits) == 4 and digits.startswith("20") and raw == digits
                                     and re.search(r"(in|for|from)\s*$", price[:m.start()])):
            if digits not in out:
                out.append(digits)
    return out


def page_text(body):
    t = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", body)
    t = _html.unescape(re.sub(r"<[^>]+>", " ", t))
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = t.replace(" ", " ").replace(" ", " ").replace(" ", " ").replace("’", "'")
    return re.sub(r"\s+", " ", t)


def digits_text(t):
    """Glue thousands together so 2,300 · 2.300 · 2 300 · 2'300 all read 2300."""
    return re.sub(r"(?<=\d)[.,' ](?=\d{3}(?!\d))", "", t)


_PAGE_MONTH_NUM = {}
for _n, _names in enumerate((
        "january janvier enero gennaio januar gener janeiro jan",
        "february fevrier febrero febbraio februar febrer fevereiro feb",
        "march mars marzo marz maerz marc marco mar",
        "april avril abril aprile apr",
        "may mai mayo maggio maig maio",
        "june juin junio giugno juni juny junho jun",
        "july juillet julio luglio juli juliol julho jul",
        "august aout agosto agost aug",
        "september septembre septiembre settembre setembre setembro sept sep",
        "october octobre octubre ottobre oktober outubro oct okt",
        "november novembre noviembre novembro nov",
        "december decembre diciembre dicembre dezember desembre dezembro dec dez"), 1):
    for _w in _names.split():
        _PAGE_MONTH_NUM[_w] = _n
_PAGE_MONTHS = "|".join(sorted(_PAGE_MONTH_NUM, key=len, reverse=True))


def future_mentions(text, today):
    """Dates from this month on that their page prints, copied out, never interpreted."""
    ys = "|".join(str(today.year + k) for k in range(0, 3))
    pat = re.compile(rf"(?:\b\d{{1,2}}\.?(?:\s*(?:-|–|—|to|au|al|bis|a|y|et|e|und)\s*\d{{1,2}}\.?)?\s+(?:de\s+|d')?)?"
                     rf"\b(?P<mon>{_PAGE_MONTHS})\b\.?(?:\s+\d{{1,2}}(?:\s*-\s*\d{{1,2}})?,?)?(?:\s+de)?\s+(?P<y>{ys})\b"
                     rf"|\b\d{{1,2}}[./](?P<m2>\d{{1,2}})[./](?P<y2>{ys})\b")
    out = []
    for m in pat.finditer(text):
        y = int(m.group("y") or m.group("y2"))
        mon = _PAGE_MONTH_NUM[m.group("mon")] if m.group("mon") else int(m.group("m2"))
        if not 1 <= mon <= 12 or (y, mon) < (today.year, today.month):
            continue
        key = re.sub(r"\s+", " ", m.group(0)).strip()
        if key not in out:
            out.append(key)
        if len(out) >= 5:
            break
    return out


_MONEY = re.compile(r"(?:€|£|\$|¥|₹|\b(?:eur|chf|usd|gbp|cad|aud|thb|mxn|inr|jpy)\b)\s?\d{2,7}(?:[.,]\d{2})?(?!\d)"
                    r"|(?<!\d)\d{2,7}(?:[.,]\d{2})?\s?(?:€|£|\b(?:eur|euros?|chf|usd|gbp|ttc|ht|baht|pesos?|yen)\b)")


def money_on_page(text):
    out = []
    for m in _MONEY.finditer(text):
        k = re.sub(r"\s+", " ", m.group(0)).strip()
        if k not in out:
            out.append(k)
        if len(out) >= 6:
            break
    return out


def _path(u):
    u = re.sub(r"^https?://(www\.)?", "", u).split("#")[0].split("?")[0].rstrip("/").lower()
    return re.sub(r"^([^/]+):(?:443|80)(?=/|$)", r"\1", u)


def read_school(sc, nc, timeout, today, want_dates):
    r = {"readable": [], "blocked": [], "gone": [], "unreachable": [], "moved": [],
         "price_missing": [], "money": [], "mentions": []}
    texts = []
    for u in sc["pages"]:
        status, final, body = nc.fetch(u, timeout)
        if status == 0:
            r["unreachable"].append(u)
            continue
        if status in nc.BLOCKED:
            r["blocked"].append(u)
            continue
        if status in nc.GONE:
            r["gone"].append(u)
            continue
        if status >= 400:
            r["unreachable"].append(u)
            continue
        t = page_text(body)
        if len(t) < 2500 and any(w in t for w in nc._WALL):
            r["blocked"].append(u)
            continue
        r["readable"].append(u)
        if final and _path(final) != _path(u):
            r["moved"].append((u, final))
        texts.append(t)
    if texts:
        glued = [digits_text(t) for t in texts]
        for fig in price_figures(sc["price"]):
            if not any(re.search(rf"(?<!\d){fig}(?!\d)", g) for g in glued):
                r["price_missing"].append(fig)
        if r["price_missing"]:
            for g in glued:
                for k in money_on_page(g):
                    if k not in r["money"] and len(r["money"]) < 6:
                        r["money"].append(k)
        if want_dates:
            for t in texts:
                for q in future_mentions(t, today):
                    if q not in r["mentions"] and len(r["mentions"]) < 5:
                        r["mentions"].append(q)
    return r


# ── the report ──────────────────────────────────────────────────────────────
def _who(sc):
    return f"**{sc['craft']} · {sc['place']} · {sc['name']}**"


def _d(d):
    return f"{d.day} {d.strftime('%b %Y')}"


def report(today, rows, n_crafts, fetched, horizon, stale):
    by = {}
    for sc in rows:
        by.setdefault(sc["kind"], []).append(sc)
    L = ["# Atlas course check", "",
         f"_{today.isoformat()} — {len(rows)} schools on {n_crafts} shown crafts: what the Atlas prints about "
         f"each school's course, set against today's date"
         + (" and against the school's own pages._" if fetched else "._ (Pages not read on this run.)"), "",
         "This file is written by `scripts/course-check.py`. It changes nothing on the site: a line here "
         "is a reason to open the school's page, re-read it, and re-date the entry by hand.", ""]

    def quotes(ss):
        return "; ".join(f"\"{s['quote']}\" ({s['field']}, ends {_d(s['end'])})" for s in ss)

    def their(sc):
        m = (sc.get("net") or {}).get("mentions") or []
        return ["  - dates their pages print from this month on: " + " · ".join(m)] if m else []

    def section(title, intro, kind, line):
        got = by.get(kind) or []
        L.extend([f"## {title} ({len(got)})", ""])
        if not got:
            L.extend(["_none._", ""])
            return
        L.extend([intro, ""])
        for sc in sorted(got, key=lambda s: (s["sort"], s["craft"], s["name"])):
            L.append(f"- {_who(sc)} — {line(sc)}")
            L.extend(their(sc))
            L.append(f"  - {sc['url']}")
        L.append("")

    section("Every date we print is over",
            "The card shows only dates that have passed. Find the next course on the school's page, "
            "or take the date off the card.", "over", lambda sc: quotes(sc["past"]))
    section(f"The last date we print passes within {horizon} days",
            "Still true today, over before the next check but one.", "ending",
            lambda sc: quotes(sc["future"]))
    section("One printed date has passed, others are still ahead",
            "The card lists several dates; the ones below are behind us.", "partly",
            lambda sc: quotes(sc["past"]))
    section("The card says a course was last dated in the past",
            "Honest as written. Worth a look each month: has the school dated the next one?", "last-dated",
            lambda sc: quotes(sc["said_over"]))

    pm = seen_other = hidden_price = gone = moved = un = []
    if fetched:
        pm = [sc for sc in rows if (sc.get("net") or {}).get("price_missing")]
        seen_other = [sc for sc in pm if sc["net"]["money"]]
        hidden_price = [sc for sc in pm if not sc["net"]["money"]]

        def cannot(sc):
            bad = [(u, "refused a script") for u in sc["net"]["blocked"]] + \
                  [(u, "gone") for u in sc["net"]["gone"]] + [(u, "no answer") for u in sc["net"]["unreachable"]]
            return ["  - not read: " + " · ".join(f"{u} ({w})" for u, w in bad)] if bad else []

        L.extend([f"## The price we print is not on the school's pages, and other prices are ({len(seen_other)})", ""])
        if seen_other:
            L.extend(["The figure was looked for on the Visit link and on the pages the entry cites. "
                      "The prices copied out below are what those pages print today; they may belong to "
                      "another course, so open the page before changing anything.", ""])
            for sc in sorted(seen_other, key=lambda s: (s["craft"], s["name"])):
                L.append(f"- {_who(sc)} — we print \"{sc['price']}\"; not found: "
                         + ", ".join(sc["net"]["price_missing"]))
                L.append("  - their pages print today: " + " · ".join(sc["net"]["money"]))
                L.append("  - read: " + " · ".join(sc["net"]["readable"]))
                L.extend(cannot(sc))
        else:
            L.append("_none._")
        L.append("")
        L.extend([f"## The price we print could not be seen by a script ({len(hidden_price)})", ""])
        if hidden_price:
            L.extend(["No price at all was visible on the pages read: it sits behind a booking button, in a "
                      "PDF, or the page is drawn by a script. Nothing is known either way.", ""])
            for sc in sorted(hidden_price, key=lambda s: (s["craft"], s["name"])):
                L.append(f"- {sc['craft']} · {sc['name']} — we print \"{sc['price']}\" — {sc['url']}")
                L.extend(cannot(sc))
        else:
            L.append("_none._")
        L.append("")
        moved = [sc for sc in rows if (sc.get("net") or {}).get("moved")]
        L.extend([f"## A link we cite now lands on another page ({len(moved)})", ""])
        if moved:
            L.extend(["Often the sign that a course page rolled over to the next year or the next session.", ""])
            for sc in sorted(moved, key=lambda s: (s["craft"], s["name"])):
                L.append(f"- {_who(sc)}")
                L.extend(f"  - {u} → {f}" for u, f in sc["net"]["moved"])
        else:
            L.append("_none._")
        L.append("")
        gone = [sc for sc in rows if (sc.get("net") or {}).get("gone")]
        L.extend([f"## A page we cite is gone ({len(gone)})", ""])
        if gone:
            L.extend(["The server says the page does not exist (404 or 410).", ""])
            for sc in sorted(gone, key=lambda s: (s["craft"], s["name"])):
                L.append(f"- {_who(sc)} — " + " · ".join(sc["net"]["gone"]))
        else:
            L.append("_none._")
        L.append("")
        un = [sc for sc in rows if sc.get("net") and not sc["net"]["readable"] and not sc["net"]["gone"]]
        L.extend([f"## Schools none of whose pages could be read ({len(un)})", ""])
        if un:
            L.extend(["Nothing below says anything about the school. The night check follows these every night.", ""])
            for sc in sorted(un, key=lambda s: (s["craft"], s["name"])):
                why = "refused a script" if sc["net"]["blocked"] else "no answer"
                L.append(f"- {sc['craft']} · {sc['name']} — {why} — {sc['url']}")
        else:
            L.append("_none._")
        L.append("")

    old = sorted([sc for sc in rows if sc["age"] is not None and sc["age"] > stale], key=lambda s: -s["age"])
    L.extend([f"## Not re-read by a person for more than {stale} days ({len(old)})", "", ])
    if old:
        L.extend(["Oldest first. `facts.read` is the day someone last read the school's own page.", ""])
        for sc in old:
            L.append(f"- {sc['read']} ({sc['age']} days) · {sc['craft']} · {sc['place']} · {sc['name']}")
    else:
        L.append("_none._")
    L.append("")
    nr = [sc for sc in rows if sc["age"] is None]
    L.extend([f"## No reading date on file ({len(nr)})", ""])
    L.extend([f"- {sc['craft']} · {sc['place']} · {sc['name']}" for sc in sorted(nr, key=lambda s: (s['craft'], s['name']))]
             or ["_none._"])
    L.append("")
    und = by.get("undated") or []
    L.extend([f"## No date printed on the card ({len(und)})", "",
              "Not a fault by itself: many cards name a course that runs on request or all year. "
              "Listed so the count is known.", ""])
    crafts = {}
    for sc in und:
        crafts.setdefault(sc["craft"], []).append(sc["name"])
    L.extend([f"- {c}: " + " · ".join(sorted(n)) for c, n in sorted(crafts.items())] or ["_none._"])
    L.extend(["", "## Totals", "",
              "| | Schools |", "|---|---|"])
    for label, kind in (("Every printed date is over", "over"), (f"Last date passes within {horizon} days", "ending"),
                        ("One date passed, others ahead", "partly"), ("Card says last dated in the past", "last-dated"),
                        ("Dates printed, all ahead", "ahead"), ("No date printed", "undated")):
        L.append(f"| {label} | {len(by.get(kind) or [])} |")
    L.append(f"| Not re-read for more than {stale} days | {len(old)} |")
    L.append(f"| No reading date on file | {len(nr)} |")
    if fetched:
        L.append(f"| Our price not on their pages, other prices are | {len(seen_other)} |")
        L.append(f"| Our price not visible to a script | {len(hidden_price)} |")
        L.append(f"| A cited link lands on another page | {len(moved)} |")
        L.append(f"| A cited page is gone | {len(gone)} |")
        L.append(f"| No page could be read | {len(un)} |")
    L.append(f"| Not covered by the night check (no quoted sentence on file) | {sum(1 for sc in rows if not sc['verify'])} |")
    L.append("")
    return "\n".join(L)


def main():
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", help="a checkout of the site (default: the one this script sits in)")
    ap.add_argument("--out", help="where to write the report (default: docs/ATLAS-COURSECHECK.md in the checkout)")
    ap.add_argument("--today", help="YYYY-MM-DD, to see what the report will say on another day")
    ap.add_argument("--craft")
    ap.add_argument("--no-fetch", action="store_true", help="the calendar and the age only; read no page")
    ap.add_argument("--timeout", type=float, default=25.0)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--horizon", type=int, default=HORIZON_DAYS)
    ap.add_argument("--stale", type=int, default=STALE_DAYS)
    a = ap.parse_args()

    root = Path(a.root).resolve() if a.root else here.parent
    spec = importlib.util.spec_from_file_location("night_check", root / "scripts" / "night-check.py")
    nc = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(root / "scripts"))
    spec.loader.exec_module(nc)                               # same loader, same keep-list, same fetch

    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    rows, n_crafts = schools(nc)
    if a.craft:
        rows = [r for r in rows if r["craft"] == a.craft]
    for sc in rows:
        kind, uniq, past, future, said_over = calendar_verdict(sc, today, a.horizon)
        sc.update(kind=kind, spans=uniq, past=past, future=future, said_over=said_over)
        ends = [s["end"] for s in (past if kind in ("over", "partly") else future or said_over)]
        sc["sort"] = min(ends) if ends else dt.date.max
        try:
            sc["age"] = (today - dt.date.fromisoformat(sc["read"][:10])).days if sc["read"] else None
        except ValueError:
            sc["age"] = None

    if not a.no_fetch:
        def one(sc):
            return read_school(sc, nc, a.timeout, today, sc["kind"] in ("over", "ending", "last-dated"))
        with cf.ThreadPoolExecutor(max_workers=a.workers) as ex:
            for sc, net in zip(rows, ex.map(one, rows)):
                sc["net"] = net

        # A run that reached almost nobody says nothing about the schools: the runner's own
        # network fails this way. Writing "0 prices changed" over last month's report would
        # be a lie, so nothing is written and the run fails.
        dark = sum(1 for sc in rows if sc["pages"] and not sc["net"]["readable"])
        if len(rows) >= 8 and dark > len(rows) / 2:
            print(f"course check {today.isoformat()}: could not read the pages of {dark} of {len(rows)} "
                  f"schools. That is the runner's network, not the schools. No report written.")
            return 3

    text = report(today, rows, n_crafts, not a.no_fetch, a.horizon, a.stale)
    out = Path(a.out) if a.out else root / "docs" / "ATLAS-COURSECHECK.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")

    n = lambda k: sum(1 for sc in rows if sc["kind"] == k)
    old = sum(1 for sc in rows if sc["age"] is not None and sc["age"] > a.stale)
    line = (f"course check {today.isoformat()}: {len(rows)} schools · {n('over')} with every date over · "
            f"{n('ending')} ending within {a.horizon} days · {n('partly')} half over · "
            f"{n('last-dated')} last dated in the past · {old} not re-read for {a.stale} days")
    if not a.no_fetch:
        line += (f" · {sum(1 for sc in rows if sc['net']['price_missing'] and sc['net']['money'])} prices that look changed"
                 f" · {sum(1 for sc in rows if sc['net']['moved'])} links that moved"
                 f" · {sum(1 for sc in rows if sc['net']['gone'])} pages gone")
    print(line)
    print(f"report: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
