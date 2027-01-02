#!/usr/bin/env python3
"""Build the Atlas — every craft listed, the asked-for ones open, the rest short.

/atlas/ is the one place you browse. Every craft has a page. A craft is OPEN when
somebody in the Circle asked for it (data/atlas-unlocked.json, written by
scripts/refresh-unlocked.mjs): the full sheet, every place, every school. A craft
nobody has asked for yet gets a SHORT sheet — what the craft is, where it is most
alive, and a box to write Arnaud a note. The research is not on that page and
not in the page source: the branch happens here, at build time, so the short sheet
is genuinely short rather than a full page with something hidden over it.

Emits:
  website/atlas/index.html            — the browse home (all crafts, open + short)
  website/atlas/<craft>.html          — one per craft: full sheet, or short sheet
  website/atlas/<craft>--<place>.html — one per place of an OPEN craft;
                                        a short craft's places become noindex
                                        stubs back to the craft, so no URL breaks
  website/js/atlas-index.js           — the thin card data the browse home reads
  website/sitemap.xml, website/robots.txt

Reads data/repertoire.js and data/atlas-ratings.js. Those live OUTSIDE website/ on
purpose: repertoire.js is 1.2 MB of every school, master, price and URL we hold, and
a locked page means nothing if anyone can fetch the research directly.

Prices (2026-06-19 owner override): an open sheet shows a verified, cited price-START
for the best course + cheaper/shorter "Other ways in". Still no on-site booking; every
CTA -> the Circle. Prices are research-verified or "price on request" — never fabricated.

Files listed in data/atlas-extra-sheets.json are NEVER deleted or overwritten — the
hand-written sheets and the redirect stubs that keep already-shared URLs alive.

  python3 scripts/build-atlas-pages.py [--assume-all-open]

--assume-all-open builds every craft full, ignoring the unlock file. It exists so a
regen can be diffed against the live site to prove the fold-in is faithful; never
commit its output.
"""
import datetime as _dt
import json, html, re, sys
from urllib.parse import quote as _q
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import atlas_hub

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://educatedtraveler.app"
OUT = ROOT / "website" / "atlas"
ASSUME_ALL_OPEN = "--assume-all-open" in sys.argv

# Privacy-light, cookieless analytics (no consent banner needed). Keep in sync with the
# hand-built pages — see scripts/add-analytics.py.
ANALYTICS = '<script defer data-domain="educatedtraveler.app" src="https://plausible.io/js/script.js"></script>'

src = (ROOT / "data/repertoire.js").read_text()
DATA = json.loads(src[src.index("{", src.index("window.ET_ATLAS")):src.rindex("}") + 1])
DISC = DATA["disciplines"]

# A duplicate key in JSON is not an error — the last one silently wins. Four rewritten
# blurbs sat in this file, and in git, and on nobody's screen, because an older `blurb`
# followed them in the same object. Nothing failed. Nothing looked wrong. The only
# symptom was a page that did not say what the file said.
#
# So the file is parsed a second time, refusing duplicates. This is the cheapest gate
# on the project and it guards the most expensive failure mode there is: work that is
# committed, reported as done, and not there.
_dups = []
def _no_dup_keys(pairs):
    seen = {}
    for k, v in pairs:
        if k in seen:
            _dups.append((k, str(seen.get("name") or seen.get("id") or "")[:60]))
        seen[k] = v
    return seen


json.loads(src[src.index("{", src.index("window.ET_ATLAS")):src.rindex("}") + 1],
           object_pairs_hook=_no_dup_keys)
if _dups:
    raise SystemExit(
        "build-atlas-pages: data/repertoire.js has duplicate keys. JSON keeps the LAST one "
        "silently, so the other is invisible work:\n  "
        + "\n  ".join(f"{k!r} in {ctx!r}" for k, ctx in _dups))

# ---------- which crafts are open ----------
# The build must never quietly decide that nothing is open. That would publish 112
# short sheets — a site that looks finished and is empty — and delete the real
# research from the working tree in a single commit. Missing or empty file = stop.
MANIFEST = json.loads((ROOT / "data/atlas-extra-sheets.json").read_text())
PRESERVE = set(MANIFEST["preserve"])
PINNED_OPEN = set(MANIFEST.get("pinnedOpen", []))
# ⛔ A RETIRED craft leaves the Atlas entirely: no card, no sheet, no place pages. Arnaud,
# 4 Nov 2026: "pick only one from the new techniques and modern Spanish — keep only modern
# techniques." Its old addresses are hand-written redirect stubs in `preserve`, so every
# URL already shared still lands on the craft that replaced it. The nightly unlock cannot
# bring it back: it is gone from DISC before anything reads OPEN.
RETIRED = MANIFEST.get("retired", {})
DISC[:] = [d for d in DISC if d["id"] not in RETIRED]

# ── learning retreats (Arnaud, 26 Nov 2026) ─────────────────────────────────
# "i think that retreat learning would be great for chef after a busy season."
# A place is a LEARNING RETREAT when its own page says three things: you sleep there,
# you eat there, and the week has room to rest (the setting or the programme says so).
# Several days, culinary only, for now. The proof lives on the place as `retreat`:
#   skill — the ONE skill the week teaches, as the card names it (Arnaud, 18 Dec 2026:
#           "retreat that are one niche skill related to cooking"); 40 characters at most
#   line  — the one sentence the Atlas home prints on the retreat's card
#   stay / meals / rest — a short verbatim quote from the school's own page for each
#   from  — the page(s) those quotes are on · read — the day we read them (YYYY-MM-DD)
# The badge is DERIVED from that record, never typed into `badges` by hand, so a place
# cannot wear "Learning retreat" without its three quotes, and loses it with them.
RETREAT_KEYS = ("skill", "line", "stay", "meals", "rest", "from", "read")
RETREATS = []
for _d in DISC:
    for _x in _d.get("destinations", []):
        _r = _x.get("retreat")
        if not _r:
            if "retreat" in (_x.get("badges") or []):
                raise SystemExit(f'build-atlas-pages: {_x["id"]} wears the retreat badge with no '
                                 '`retreat` record. The badge comes from the record; take it off.')
            continue
        _miss = [k for k in RETREAT_KEYS if not _r.get(k)]
        if _miss:
            raise SystemExit(f'build-atlas-pages: {_x["id"]} retreat record lacks {", ".join(_miss)}. '
                             'A learning retreat needs a quote for stay, meals and rest, the page and the day.')
        if len(_r["skill"]) > 40:
            raise SystemExit(f'build-atlas-pages: {_x["id"]} retreat `skill` is over 40 characters. '
                             'Name the one skill the week teaches, as a card label.')
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(_r["read"])):
            raise SystemExit(f'build-atlas-pages: {_x["id"]} retreat `read` must be YYYY-MM-DD.')
        if _d.get("category") != "culinary":
            raise SystemExit(f'build-atlas-pages: {_x["id"]} is a retreat on a non-culinary craft. '
                             'Learning retreats are culinary only (Arnaud, 26 Nov 2026).')
        if "retreat" not in _x.setdefault("badges", []):
            _x["badges"].append("retreat")
        RETREATS.append((_d, _x))
HUB_CARDS = MANIFEST.get("hubCards", [])

# ── what the Atlas shows (Arnaud, 16 Dec 2026, widened 21 Dec) ──────────────
# The keep-list is data/atlas-extra-sheets.json -> shown; the rule and its reasons are
# beside atlas_hub.hidden_crafts(), which night-check.py asks too. A HIDDEN craft is
# still built in full, so every link already shared lands on the same page: it is only
# kept off the browse home, the A-Z list, the sitemap and the rails of the crafts that
# are shown, and its pages carry noindex. Empty set = nothing is hidden.
HIDDEN = atlas_hub.hidden_crafts(MANIFEST, DISC + HUB_CARDS)

UNLOCK_PATH = ROOT / "data/atlas-unlocked.json"
if not UNLOCK_PATH.exists():
    raise SystemExit("build-atlas-pages: data/atlas-unlocked.json is missing.\n"
                     "  Run `node scripts/refresh-unlocked.mjs` first. Refusing to build:\n"
                     "  assuming nothing is open would close every craft on the site.")
_unlock = json.loads(UNLOCK_PATH.read_text())
HANDS = _unlock.get("open") or {}
if not HANDS:
    raise SystemExit("build-atlas-pages: data/atlas-unlocked.json has no open crafts.\n"
                     "  That is a bad refresh, not an answer. Refusing to build.")

# A hand-written sheet is pinned open: it already carries the full research, so
# printing "not open yet" on it would be a lie on the page itself.
OPEN = set(HANDS) | PINNED_OPEN
UNLOCK_DATE = _unlock.get("generated_at", "")
# The hand-written sheets that are crafts in their own right (not redirect stubs),
# so the craft count includes them.
PRESERVE_SHEET_SLUGS = {s for s in PINNED_OPEN if f"{s}.html" in PRESERVE
                        and not any(d["id"] == s for d in DISC)}


def is_open(disc_id):
    return True if ASSUME_ALL_OPEN else disc_id in OPEN


# ---------- crafts close to this one ----------
# Somebody who opens one craft is rarely after only that craft, so every craft page
# ends with a few neighbours. The grouping is CURATED, in data/atlas-extra-sheets.json,
# and it is curated on purpose: a scored-similarity pass over name/blurb/world/country
# was tried first and paired Muay Thai with Thai MASSAGE on the word "Thai", and
# Self-Sufficiency with Watchmaking on the word "creative". A wrong neighbour is not a
# false claim, but it reads as a machine talking, and nothing on the Atlas may.
CRAFT_FAMILIES = MANIFEST.get("craftFamilies", {})
CRAFT_META = {}
for _d in DISC:
    _top = max(_d["destinations"], key=lambda x: x["communityRank"], default=None) or {}
    CRAFT_META[_d["id"]] = {"name": _d["discipline"], "place": _top.get("place", ""),
                            "country": _top.get("country", ""),
                            "rank": _top.get("communityRank", 0)}
for _h in HUB_CARDS:                        # crafts that live only as a hand-written sheet
    CRAFT_META[_h["id"]] = {"name": _h["discipline"], "place": _h.get("place", ""),
                            "country": _h.get("country", ""),
                            "rank": _h.get("communityRank", 0)}

_named = {c for ids in CRAFT_FAMILIES.values() for c in ids}
if _named - set(CRAFT_META):
    raise SystemExit("build-atlas-pages: craftFamilies names crafts that do not exist: "
                     + ", ".join(sorted(_named - set(CRAFT_META))))
# A craft with no family gets no neighbours and quietly loses the block. Adding a craft
# and forgetting to place it is exactly the kind of miss that ships unnoticed.
if CRAFT_FAMILIES and set(CRAFT_META) - _named:
    raise SystemExit("build-atlas-pages: these crafts are in no family, so they would have "
                     "no neighbours — add them to craftFamilies in data/atlas-extra-sheets.json:\n  "
                     + ", ".join(sorted(set(CRAFT_META) - _named)))


# ---------- the kitchen, sorted into groups (Arnaud, 30 Nov 2026) ----------
# "find a way to organise culinary skills on the atlas by category". The browse page
# shows one world, the kitchen, and 37 cards in one grid read as a pile. So the
# culinary crafts are shelved under a few headings a cook would use: a region of the
# world, or a kind of work (technique, pastry, the land, the glass). CURATED, in
# data/atlas-extra-sheets.json -> culinaryGroups, for the reason craftFamilies is:
# a heading a machine picked reads as a machine talking. This is NOT craftFamilies:
# families are a craft page's neighbours and may overlap; a group is where a card
# sits on the browse page, so every culinary craft sits in exactly ONE of them, and
# the build stops if one is missing or doubled rather than letting a card vanish.
CULINARY_GROUPS = MANIFEST.get("culinaryGroups", [])
GROUP_OF = {}
for _gi, _g in enumerate(CULINARY_GROUPS):
    for _c in _g["crafts"]:
        if _c in GROUP_OF:
            raise SystemExit(f"build-atlas-pages: {_c} sits in two culinaryGroups "
                             f"({GROUP_OF[_c][1]!r} and {_g['name']!r}) — one card, one shelf.")
        GROUP_OF[_c] = (_gi, _g["name"])
if CULINARY_GROUPS:
    _cul = {_d["id"] for _d in DISC if _d.get("category") == "culinary"}
    if set(GROUP_OF) - _cul:
        raise SystemExit("build-atlas-pages: culinaryGroups names crafts that are not culinary "
                         "crafts on the Atlas: " + ", ".join(sorted(set(GROUP_OF) - _cul)))
    if _cul - set(GROUP_OF):
        raise SystemExit("build-atlas-pages: these culinary crafts are in no culinaryGroups "
                         "shelf, so the browse page would have nowhere to put them — add them "
                         "in data/atlas-extra-sheets.json:\n  " + ", ".join(sorted(_cul - set(GROUP_OF))))


# ---------- the immersive line on a place card ----------
# "Learn to work a one-way glass hide, where the technique was invented." — the line
# that makes a card worth reading rather than scanning (Arnaud, 2026-08-26: "things
# like that that make it more immersive just to read it").
#
# CURATED, in data/atlas-extra-sheets.json -> learnLines, keyed by DESTINATION id, for
# the same reason craftFamilies is curated: the obvious build was to compose it from
# the craft blurb plus the destination's `why`, and every version of that reads as a
# machine talking. Worse, compressing a researched sentence is where a claim quietly
# changes — "the most photographed big-cat ground on earth" is not "where the most big
# cats are", and only one of those is true. Each line here is written by hand against
# the `why` it sits above, and says nothing that sentence does not already say.
#
# NOT a hard failure when one is missing, deliberately: a craft opens the moment
# somebody asks for it, unattended, and a refusal here would take the whole nightly
# Atlas build down on the night that happened. A place with no line simply shows none.
# Checks signed by people who actually went, written by scripts/refresh-vouches.mjs
# out of the approved rows in Supabase. Merged onto the destination so the whole
# rule-10 machinery (check_line, _evidence_cap) picks them up unchanged.
# A `check` hand-written in repertoire.js WINS: that is Arnaud's own visit, and a
# member's vouch never overwrites the house's own check of the same room.
_VOUCH_PATH = ROOT / "data/atlas-vouches.json"
VOUCHES_SIGNED = json.loads(_VOUCH_PATH.read_text()) if _VOUCH_PATH.exists() else {}
_applied = 0
for _d in DISC:
    for _x in _d["destinations"]:
        _v = VOUCHES_SIGNED.get(_x["id"])
        if _v and not _x.get("check"):
            _x["check"] = _v
            _applied += 1
if VOUCHES_SIGNED:
    print(f"  {_applied} place(s) carry a check signed by somebody who went")

MEASURE = MANIFEST.get("measure", {})
MEASURE_CAPS = MANIFEST.get("measureCaps", {})
_craft_ids = {d["id"] for d in DISC}
_stray_m = set(MEASURE) - _craft_ids
if _stray_m:
    raise SystemExit("build-atlas-pages: measure names crafts that do not exist: "
                     + ", ".join(sorted(_stray_m)))

LEARN_LINES = MANIFEST.get("learnLines", {})
_dest_ids = {x["id"] for d in DISC for x in d["destinations"]}
_stray = set(LEARN_LINES) - _dest_ids
if _stray:
    raise SystemExit("build-atlas-pages: learnLines names destinations that do not exist: "
                     + ", ".join(sorted(_stray)))

# ── the ladder, and what one course covers of it ──────────────────────────
# The ladder belongs to a body that publishes it, and the coverage belongs to a school
# that publishes its own syllabus. Neither is ours, so both are refused unless they say
# whose they are and where they were read. See atlas_hub.ladder_html for the doctrine.
SKILL_LADDERS = MANIFEST.get("skillLadders", {})
COURSE_COVERAGE = MANIFEST.get("courseCoverage", {})

_stray_l = set(SKILL_LADDERS) - _craft_ids
if _stray_l:
    raise SystemExit("build-atlas-pages: skillLadders names crafts that do not exist: "
                     + ", ".join(sorted(_stray_l)))

for _cid, _lad in SKILL_LADDERS.items():
    _miss = [k for k in ("standard", "body", "url", "read", "rungs") if not _lad.get(k)]
    if _miss:
        raise SystemExit(
            f"build-atlas-pages: the ladder on {_cid} is missing {_miss}.\n"
            "  A ladder is somebody else's published standard, adopted: it ships with the "
            "body's name, the page it was read on, and the day.\n"
            "  If no body publishes one for this craft, it gets no ladder — an invented "
            "rung is this map awarding itself an authority it does not have.")
    for _r in _lad["rungs"]:
        if not (_r.get("id") and _r.get("name") and _r.get("skills")):
            raise SystemExit(f"build-atlas-pages: a rung on {_cid}'s ladder is missing id, "
                             "name or skills. A rung with no skills under it is a label, and "
                             "the skills are the whole point: they say what the rung means.")
    _ids = [r["id"] for r in _lad["rungs"]]
    if len(_ids) != len(set(_ids)):
        _dupe = sorted({i for i in _ids if _ids.count(i) > 1})
        raise SystemExit(f"build-atlas-pages: the ladder on {_cid} repeats rung id(s) "
                         f"{_dupe}. Coverage is keyed on the id, so a repeat silently ticks "
                         "two rungs at once.")

_stray_c = set(COURSE_COVERAGE) - _craft_ids
if _stray_c:
    raise SystemExit("build-atlas-pages: courseCoverage names crafts that do not exist: "
                     + ", ".join(sorted(_stray_c)))

for _cid, _places in COURSE_COVERAGE.items():
    _d = next(d for d in DISC if d["id"] == _cid)
    if _cid not in SKILL_LADDERS:
        raise SystemExit(f"build-atlas-pages: courseCoverage on {_cid} has no ladder to tick "
                         "against. Coverage is a reading of somebody's standard, so the "
                         "standard comes first.")
    _known = {r["id"] for r in SKILL_LADDERS[_cid]["rungs"]}
    _real_places = {x["place"]: x for x in _d["destinations"]}
    for _place, _schools in _places.items():
        if _place not in _real_places:
            raise SystemExit(f"build-atlas-pages: courseCoverage on {_cid} names the place "
                             f"{_place!r}, which is not on this craft. Places here: "
                             + ", ".join(sorted(_real_places)))
        _names = {s["name"] for s in _real_places[_place].get("schoolsInfo") or []}
        for _school, _cov in _schools.items():
            if _school not in _names:
                raise SystemExit(f"build-atlas-pages: courseCoverage on {_cid}/{_place} names "
                                 f"the school {_school!r}, which is not listed there. "
                                 "Schools here: " + ", ".join(sorted(_names)))
            if not (_cov.get("url") and _cov.get("read")):
                raise SystemExit(f"build-atlas-pages: coverage for {_school} ({_cid}/{_place}) "
                                 "needs the url it was read on and the day it was read.")
            for _c in _cov.get("covers", []):
                if _c["id"] not in _known:
                    raise SystemExit(f"build-atlas-pages: coverage for {_school} ticks "
                                     f"{_c['id']!r}, which is not on {_cid}'s ladder.")
                # The tick is not our sentence — it is theirs, and night-check.py re-reads
                # it. A tick nobody is watching is a claim nobody can catch going stale,
                # which is the exact rot this map exists to chase.
                if not _c.get("verify"):
                    raise SystemExit(
                        f"build-atlas-pages: coverage for {_school} ticks {_c['id']!r} with "
                        "no `verify` string. Every tick carries the school's own wording, "
                        "readable on the url above, so the nightly check can watch it.")
            for _m in _cov.get("missing", []):
                if _m["id"] not in _known:
                    raise SystemExit(f"build-atlas-pages: coverage for {_school} marks "
                                     f"{_m['id']!r} missing, which is not on {_cid}'s ladder.")
                if _m.get("why") not in atlas_hub.LADDER_WHY:
                    raise SystemExit(
                        f"build-atlas-pages: coverage for {_school} gives {_m['id']!r} the "
                        f"reason {_m.get('why')!r}. An empty circle always says which it is: "
                        + ", ".join(sorted(atlas_hub.LADDER_WHY)))
            # Every rung is accounted for, or the checklist is telling half a story: a
            # course that quietly drops the rungs it does not reach reads as if the ladder
            # ended where the course did. Same law as the Measure's — the number and the
            # legend have to be the same statement.
            _said = [c["id"] for c in _cov.get("covers", [])] + \
                    [m["id"] for m in _cov.get("missing", [])]
            if sorted(_said) != sorted(_known) or len(_said) != len(set(_said)):
                raise SystemExit(
                    f"build-atlas-pages: coverage for {_school} ({_cid}/{_place}) accounts for "
                    f"{len(set(_said))} rung(s) and the ladder has {len(_known)}.\n"
                    f"  Missing from the list: {sorted(set(_known) - set(_said)) or 'none'}\n"
                    "  Every rung is ticked or given a reason. A rung left out reads as though "
                    "the ladder stopped where the course did.")


# ---------- the first line a card says ----------
# "Learn to photograph big cats" — the card's own title, sitting straight above "in
# Maasai Mara Conservancies, Kenya" (Arnaud, 2026-08-31: "always show what you will
# learn and where... then the specificity of each place, straight simple, clear to
# the point").
#
# At rest a card names the craft: "Learn Wildlife Photography in Pusztaszer, Hungary".
# While it walks its places, the say line takes that slot and the craft's name gives
# way to what you would actually be doing in THAT one. So this is the biggest words on
# the card, which is exactly why it is CURATED and not composed: the same rule as
# LEARN_LINES above, held harder. A say line may say nothing its own `why` does not
# already say, and it is gated by the same learn_line_drift().
#
# It never carries the place — the card prints that on the next line and would say it
# twice. Missing is fine, and is the state 111 of the 116 crafts are in: the card goes
# on naming the craft, which is what it said before any of this existed.
SAY_LINES = MANIFEST.get("sayLines", {})
_stray_say = set(SAY_LINES) - _dest_ids
if _stray_say:
    raise SystemExit("build-atlas-pages: sayLines names destinations that do not exist: "
                     + ", ".join(sorted(_stray_say)))


# ---------- a licensed picture OF THE CRAFT, where no school has sent one ----------
# Five of the 34 open crafts wear a photograph. All five came from a school, and all
# five are keyed to the destination that school stands in — school_shot() above says
# why that can never travel. The other 29 cards are typographic, and Arnaud's ask on
# 15 September was that a reader should understand the craft from the card without
# reading it.
#
# So a SECOND and deliberately different class of picture: a licensed image of the
# CRAFT — Wikimedia, CC, or bought — which belongs to the craft rather than to any one
# place, and may therefore ride a card wherever that card happens to be standing.
#
# ⛔ THE TWO MAY NEVER BE MISTAKEN FOR EACH OTHER. Three things keep them apart:
#   1. a different element and a different custom property — .craftshot / --illus,
#      never .cardshot / --shot — drawn quieter, so the eye separates them too;
#   2. a credit that names its source and its LICENCE and then stops. Never the
#      "Photo: " prefix, which is reserved for a picture a school sent us: no school
#      credit has ever carried a licence and no licensed credit carries that prefix,
#      so the two lines are machine-separable as well as visibly different. ⛔ The
#      negative form is banned outright — "not shot here", "not ours", "from its own
#      site". Arnaud, 16 September 2026: a credit names its source and STOPS.
#   3. the gate below, which refuses a craft image on a craft that already has a
#      school's photograph. The school's picture always wins; a craft image there is
#      dead config waiting to rot into a contradiction the day the school withdraws.
#
# ⛔ IT MUST BE TAKEN WHERE THE CARD STANDS. Arnaud, 27 September 2026: "make sure the
# photo on the skill card of the Atlas matches the location of the card." This map
# used to say the opposite — a picture of the craft "belongs nowhere" and may ride any
# card — and 16 of the 22 pictures were of somewhere else: yoga in Bali under the word
# Mysore, a Namibian farm under Greater Kruger, a Californian surfer under Waikiki. A
# reader cannot tell a picture of the craft from a picture of the town, so every card
# reads as the second. Every entry therefore names `takenAt`, the destination id the
# picture was taken at, and the build refuses it unless that is the destination the
# card rests on. The browse template hides the picture when a filter moves the card to
# another town. No gate can look at a photograph, so `alt` is mandatory and `takenAt`
# is only as good as the evidence on the Commons page: check the description,
# categories or coordinates before writing it, never the title alone.
#
# ⛔ AND NO IMAGE IS BETTER THAN A GENERIC ONE. A craft with no truthful picture keeps
# the typographic card, and that is a finished state, not a debt — the photo-triad law
# of 14 September applied: a weak picture does not fill the slot, it spends it and
# leaves the argument unmade. Lifestyle Medicine is the case that proves the rule. Its
# own sheet says it is "a credential, not a place"; a stock plate of vegetables would
# be the first decorative lie on the Atlas.
CRAFT_IMAGES = MANIFEST.get("craftImages", {})
_craft_ids = {d["id"] for d in DISC}
# ⛔ ONE EXCEPTION TO "THE SCHOOL'S PICTURE ALWAYS WINS", and it is a ruling, never a
# default: photos.onCard = false (Arnaud, 28 December 2026, on French pastry: "Keep
# both"). The school's photographs are then printed on its own row and on its own place
# page, and on NO card — so the craft's card stays on the place it stands on and keeps
# the licensed picture it wears there. Chef Jacquy Pfeiffer's five frames are the case:
# his page in Alsace shows them, and the French pastry card stays on Paris.
#
# It is refused anywhere it would cost a card its picture for nothing: only on a craft
# that has a craftImages entry, and only as the literal `false`. Take it off (and delete
# the craftImages entry, which the gate below will then ask for) the day the school's
# own frame should front the craft.
for _d in DISC:
    for _x in _d["destinations"]:
        for _s in (_x.get("schoolsInfo") or []):
            _ph = _s.get("photos") or {}
            if "onCard" not in _ph:
                continue
            if _ph["onCard"] is not False:
                raise SystemExit(
                    f'build-atlas-pages: {_s["name"]!r} has photos.onCard = '
                    f'{_ph["onCard"]!r}. The only value it takes is false; to put the '
                    "photographs back on the card, delete the key.")
            if _d["id"] not in CRAFT_IMAGES:
                raise SystemExit(
                    f'build-atlas-pages: {_s["name"]!r} keeps its photographs off the card '
                    f'(photos.onCard = false) and {_d["id"]} has no craftImages entry, so '
                    "the card would go without a picture for nothing. Delete the key.")
# "Photographed" here means: a school's photograph can ride this craft's card.
_photographed = {d["id"] for d in DISC
                 for x in d["destinations"]
                 for s_ in (x.get("schoolsInfo") or [])
                 if (s_.get("photos") or {}).get("items")
                 and (s_.get("photos") or {}).get("onCard") is not False}
for _cid, _im in sorted(CRAFT_IMAGES.items()):
    if _cid not in _craft_ids and _cid not in {h["id"] for h in MANIFEST.get("hubCards", [])}:
        raise SystemExit(f"build-atlas-pages: craftImages names {_cid}, which is not a craft.")
    # ⛔ the separation rule, and the only one of these that is about judgement rather
    # than syntax: a school's own photograph always wins, so a craft image on a
    # photographed craft is config that can never render and will drift.
    if _cid in _photographed:
        raise SystemExit(
            f"build-atlas-pages: {_cid} has a school's own photograph, and craftImages "
            "gives it a licensed one too. The school's picture always wins — a craft "
            "image here can never render, and the day it could it would be showing a "
            "stranger's frame where a school sent us its own room. Delete the entry.")
    for _k in ("src", "alt", "credit", "licence", "sourceUrl", "takenAt"):
        if not (_im.get(_k) or "").strip():
            raise SystemExit(
                f"build-atlas-pages: the craft image for {_cid} has no {_k}. A licensed "
                "picture ships with all six: where the file is, what is in the frame, "
                "who made it, under what licence, the page that says so, and the place "
                "it was taken. A licence "
                "with no source is not checkable, and being checkable is this map's "
                "whole claim.")
    _src = _im["src"].strip()
    # It rides inside an unquoted CSS url(), exactly as a school photograph does —
    # same single kind of quote on the one line that writes it, so the same characters
    # stop the build here rather than silently breaking one card in a browser.
    if any(_ch in _src for _ch in "()'\" ,\\") or _src != _im["src"]:
        raise SystemExit(f"build-atlas-pages: {_src!r} is not safe in an unquoted CSS "
                         "url(). Rename the file without brackets, quotes or spaces.")
    if not (ROOT / "website" / _src.lstrip("/")).exists():
        raise SystemExit(f"build-atlas-pages: the craft image for {_cid} is not in the "
                         f"repo: {_src}. A background that never paints raises no error "
                         "in any browser, which is why this one stops the build.")
    # ⛔ "Photo: " belongs to a school. Reserving it is what keeps the two credit lines
    # telling a reader apart at a glance and a gate apart by pattern.
    if _im["credit"].strip().lower().startswith("photo:"):
        raise SystemExit(
            f'build-atlas-pages: the craft image credit for {_cid} starts with "Photo:", '
            "which is reserved for a photograph a school sent us. A licensed picture "
            "names its maker and its licence and stops there.")
    _focal = (_im.get("focal") or "").strip()
    if _focal and not re.fullmatch(r"[a-z0-9 .%]+", _focal):
        raise SystemExit(f"build-atlas-pages: the craft image for {_cid} has a focal of "
                         f"{_focal!r}. Only a plain CSS position is allowed here "
                         '(e.g. "50% 22%", "center", "left top").')


# The deed each licence name points at. A CC credit that names a licence without linking
# to it asks a reader to take the licence on trust, which is the opposite of the point.
LICENCE_URL = {
    "CC0": "https://creativecommons.org/publicdomain/zero/1.0/",
    "CC BY 2.0": "https://creativecommons.org/licenses/by/2.0/",
    "CC BY 3.0": "https://creativecommons.org/licenses/by/3.0/",
    "CC BY 4.0": "https://creativecommons.org/licenses/by/4.0/",
    "CC BY-SA 2.0": "https://creativecommons.org/licenses/by-sa/2.0/",
    "CC BY-SA 3.0": "https://creativecommons.org/licenses/by-sa/3.0/",
    "CC BY-SA 4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
}


def craft_picture_credit(cid):
    """The attribution line for the licensed picture this craft's CARD wears.

    ⛔ IT LIVES HERE BECAUSE THE CARD NO LONGER CARRIES IT. Arnaud, 22 September 2026:
    "ne met pas de credit sur les images du skill card". CC BY and CC BY-SA still require
    attribution — but §3(a)(2) lets it be satisfied "in any reasonable manner based on the
    medium", explicitly including a link to a resource that carries it. The card is one
    stretched link to this page, so this page is that resource. Take this line away and 20
    of the 22 pictures are published with no attribution at all, which is a breach, not a
    tidier card.

    ⚠ The picture is not shown on this page. That is fine — the obligation follows the
    PUBLICATION, and the card that publishes it opens this page in one click.
    """
    im = CRAFT_IMAGES.get(cid)
    if not im:
        return ""
    lic, url = im["licence"], LICENCE_URL.get(im["licence"], "")
    lic_html = (f'<a href="{e(url)}" target="_blank" rel="noopener license">{e(lic)}</a>'
                if url else e(lic))
    return ('<p class="piccredit">The picture on this craft&#39;s card: '
            f'{e(im["credit"].split(" · ")[0])} &middot; {lic_html} &middot; '
            f'<a href="{e(im["sourceUrl"])}" target="_blank" rel="noopener">'
            'the file on Wikimedia Commons</a></p>')


def craft_image(cid):
    """(src, credit, focal) for the licensed picture of this craft, or three blanks.

    Keyed by craft, but taken at ONE place, the same as school_shot() one screen up:
    the card wears it only while it rests on `takenAt`. Everything above has already
    refused it on a craft a school has photographed, so the two can never both be true
    of one card.

    `credit` is printed verbatim and already carries its licence — see the credit law
    in the block above. `takenAt` is the destination the picture was taken at; the
    card may wear it only while it stands there (see _add_craft_image).
    """
    im = CRAFT_IMAGES.get(cid)
    if not im:
        return "", "", "", ""
    return (im["src"].strip(), im["credit"].strip(), (im.get("focal") or "").strip(),
            im["takenAt"].strip())


# ---------- the closed cell: on the record, not a place to learn ----------
# The Standard asks two questions of every place — is the craft alive there, and can a
# serious stranger get in — and the CLOSED cell (alive, unreachable) is what proves this
# map is a record rather than a shop. Roses / Cala Montjoi is the case that forced the
# flag: elBulli shut in 2011 and the cove now holds elBulli1846, a museum you buy a
# ticket for. The page still said "Learn Modernist Spanish Cuisine in Roses", starred it
# "Best place to go", promised "who teaches", and filed a Basque Culinary Center course
# 450 km away under "Schools in Roses". Every one of those was assembled out of true
# parts, and the picture they made was false.
#
# A destination marked closedToLearners keeps its research and loses every verb that
# promises teaching: no "Learn ... in" title, no star, no featured course, no credential,
# no honest-level line, no "the course and what it costs" or "who teaches" on its door.
# In exchange it owes the reader one thing — closedNote, what is actually there and where
# to go instead — and the build refuses to run without it.
def is_closed(x):
    return bool(x.get("closedToLearners"))


for _d in DISC:
    for _x in _d["destinations"]:
        if is_closed(_x) and not (_x.get("closedNote") or "").strip():
            raise SystemExit(f'build-atlas-pages: {_x["id"]} is closedToLearners and needs a '
                             "closedNote — what is actually there, and where to go instead.")
    _fid = (_d.get("featured") or {}).get("id")
    if _fid and any(is_closed(_x) for _x in _d["destinations"] if _x["id"] == _fid):
        raise SystemExit(f'build-atlas-pages: the featured course of {_d["id"]} is filed under '
                         f"{_fid}, which is closedToLearners. A pick has to be somewhere you can go.")

# ---------- saying it when we are not a neutral party ----------
# Rule 9 of the Standard prints the way around EducatedTraveler on the entry itself.
# Where we ALSO have a commercial relationship with a school, that belongs above the
# recommendation, not in a footnote under it. Marking a school etRelationship:true
# without writing the craft's disclosure fails the build, so a conflict cannot ship by
# being forgotten.
for _d in DISC:
    _rel = sorted({s_["name"] for _x in _d["destinations"]
                   for s_ in (_x.get("schoolsInfo") or []) if s_.get("etRelationship")})
    if _rel and not (_d.get("disclosure") or "").strip():
        raise SystemExit(f'build-atlas-pages: {_d["id"]} names a school we have a relationship '
                         f'with ({", ".join(_rel)}) and carries no disclosure.')


TODAY = _dt.date.today().isoformat()

# A malformed sweep is worse than no sweep: it reads as diligence and is not. So a
# sweep that exists must be well-formed or the build stops. A craft with NO sweep is
# a backlog item, not an error — 34 crafts opened before this rule existed and
# failing on all of them would just mean the rule gets deleted. The backlog is
# printed instead, the way rule 10's is, so it stays visible until it is empty.
_sweep_bad, SWEEP_MISSING, SWEEP_STALE = [], [], []
for _d in DISC:
    _sw = _d.get("sweep")
    if _sw is None:
        if is_open(_d["id"]):
            SWEEP_MISSING.append(_d["id"])
        continue
    _sweep_bad += atlas_hub.sweep_problems(_d["id"], _sw, TODAY)
    if atlas_hub.sweep_stale(_sw, TODAY):
        SWEEP_STALE.append(_d["id"])
if _sweep_bad:
    raise SystemExit("build-atlas-pages: the worldwide sweep on these crafts is not "
                     "usable —\n  " + "\n  ".join(_sweep_bad))


def sibling_line(d):
    """The neighbouring craft this one is most often confused with, and the difference.

    Modernist Spanish Cuisine and New culinary techniques share a toolkit, an origin
    story and a city, and a reader who lands on one has no way to know the other
    exists or why. Curated per craft — a machine cannot say what the difference is,
    only that two pages look alike.
    """
    sib = d.get("sibling")
    if not sib:
        return ""
    return ('<p class="meta" style="margin-top:14px;padding-top:12px;'
            'border-top:1px solid var(--line);max-width:62ch">'
            f'{e(sib["line"])} <a href="/atlas/{e(sib["id"])}" style="color:var(--sea);'
            'text-decoration:none;border-bottom:1px solid rgba(78,123,120,.32)">'
            f'{e(sib["label"])} &rarr;</a></p>')




def _vouches(d):
    """Every check on this craft's places where somebody was actually in the room."""
    out = []
    for x in d["destinations"]:
        c = x.get("check") or {}
        if c.get("state") in CHECKED_STATES:
            out.append((x, c))
    return out


def _host(u):
    m = re.match(r"https?://([^/]+)", str(u or ""), re.I)
    return m.group(1).lower().removeprefix("www.") if m else ""


def _selling_hosts(d):
    """Every host that is selling a course on this craft.

    Nothing published on one of these can be third-party evidence that the craft is
    alive in the town: a school's own page saying the place lives and breathes this is
    the brochure sentence the cap exists to refuse. A festival's own site, a guild
    register, a trade body or a public listing is a different kind of witness — it is
    not selling you the week.
    """
    hosts = set()
    for x in d["destinations"]:
        for s in x.get("schoolsInfo") or []:
            hosts.add(_host(s.get("url")))
    f = d.get("featured") or {}
    hosts.add(_host(f.get("url")))
    for a in f.get("alternatives") or []:
        hosts.add(_host(a.get("url")))
    return {h for h in hosts if h}


def _public_evidence(d, mm):
    """Is the fourth question carried by somebody who is not selling the course?

    Arnaud, 2026-09-03: "most of the places the craft is alive their." He is right, and
    the old cap over-applied — it held the fourth dot dark on the grounds that only a
    visit could settle it, when a guild register, a world-tour stop, a weekly market or
    a UNESCO listing settles it in public and from a desk. So THIS one dot can now be
    filled without going. The fifth cannot: a ceiling is not a fact anybody publishes.
    """
    if not mm:
        return False
    q4 = mm["conditions"][3]
    if not q4.get("on"):
        return False
    return any(_host(ev.get("url")) and _host(ev.get("url")) not in _selling_hosts(d)
               for ev in q4.get("evidence") or [])


def _evidence_cap(d, mm=None):
    """How far the evidence lets this craft's dots go, and why.

    A craft is held at the desk cap until a person has stood in one of its rooms, with
    the one exception above: public evidence about the town, from somebody with nothing
    to sell, lifts the desk cap by one. Two visitors — or somebody who went back — is
    what a place holding up looks like, and only that reaches five.
    Returns (cap, reason-or-empty).
    """
    v = _vouches(d)
    if not v:
        cap = MEASURE_CAPS.get("researched, not checked", 3)
        if _public_evidence(d, mm):
            cap = max(cap, MEASURE_CAPS.get("public evidence on the place", cap))
        return cap, ""
    if len(v) >= 2:
        return MEASURE_CAPS.get("twoOrReturn", 5), ""
    x, c = v[0]
    cap = MEASURE_CAPS.get(c["state"], 4)
    return cap, (f'{e(c["by"])} stood in the room at {e(x["place"])} on {e(c["date"])}. '
                 'One visit is one week and one cohort, so the last dot waits for a second.')


# ── where else the craft lives: named, and nothing more ────────────────────
# Arnaud, 2026-09-05: "add all the places possible that could be interested. even if
# its in one line."
#
# He is right about the failure. A craft sheet that lists five places implies the craft
# happens in five places, and for rock climbing or surfing that is simply false — the
# Atlas was reading as a map of the world when it was a map of what we had got round to.
#
# ⛔ SO THE ENTRY IS A PLACE, NEVER A BUSINESS, AND THE GATE ENFORCES IT. No url, no
# school name, no price, no dates. The reason is not tidiness: a place does not close.
# Espai Sucre was listed here as "operating and enrollable" for two years after it shut,
# and Revere Academy — closed since 2017 — was paired with another school's address by a
# scrape. Both were BUSINESS facts rotting inside a listing. "Kalymnos is a sport-climbing
# island" does not rot, which is what makes a one-line place entry safe to publish at a
# volume no one could keep checked.
#
# The label is the Atlas's own lowest evidence state, not a new one: `measureCaps` already
# says "catalogued, not checked" earns NO meter at all — an absence, not a zero. These are
# that, and the page says so above them rather than in a footnote.
def also_here_block(d):
    """Delegates to atlas_hub, so the generated pages and the hand-written sheets
    draw the identical block from one function rather than two that drift.
    """
    return atlas_hub.also_here_html(d)

def measure_gate(d):
    """The evidence cap on a craft's Measure. It still runs; the block no longer draws.

    ⛔ THE MEASURE DOES NOT GO ON A CRAFT PAGE (Arnaud, 11 September 2026: "dont put
    [the verdict] / HOW THIS WAS GRADED on the skill page, this relevant only for
    schools/instructor"). He had already taken the eyebrow and the count off this same
    block on 10 September, and the fault both times is the UNIT, not the wording: a
    grade is signed for a CRAFT and worded across every one of its places at once —
    sushi's verdict says "we have still not stood at any of these counters", meaning
    Tokyo, Kyoto, Osaka and Torrance together — while the thing a traveller is choosing
    is one school, in one town, with one teacher in the room. Two of the five questions
    are place questions already. So the block waits for the surface that can answer it.

    ⭐ NOTHING IS DELETED AND NOTHING IS UNGRADED. All 31 signed grades stay in
    data/atlas-extra-sheets.json -> measure, sign-measure.py still signs, preview-measure.py still
    renders one exactly as it would ship, night-check.py still re-reads every evidence
    link nightly, and atlas_hub.measure_html() is still the single renderer — a
    per-school Measure is a caller away, not a rebuild.

    ⛔ AND THE CAP STILL FIRES, which is why this is a function and not a deleted line.
    It refuses to build when a grade claims more dots than its evidence carries. A gate
    that only ran while the block was visible would have quietly stopped being a gate
    the moment the block came off.
    """
    mm = MEASURE.get(d["id"])
    if not mm:
        return
    dots, cap = int(mm["dots"]), _evidence_cap(d, mm)[0]
    if dots > cap:
        raise SystemExit(
            f'build-atlas-pages: measure on {d["id"]} claims {dots} dots but the evidence '
            f'only carries {cap}. Nobody has stood in a room here yet, and whether the craft is '
            'alive in its place and whether there is enough there to keep you going are exactly '
            'what a brochure claims. Lower the dots or add the check.')

def craft_intro(d):
    """A short paragraph under the lead: where the craft was born and how alive it is
    in the world. On the craft page AND on every place page of the craft (Arnaud,
    5 Oct 2026: "make sure all the skills open have this intro on every pages") — a
    reader who lands on a place from a search meets the craft's story first. Never on a
    locked craft's page, which says WHAT a craft is and nothing about WHERE. Hand-written in data/atlas-extra-sheets.json -> craftIntros. Every fact
    in it must have its source in the data, but the sources are NOT printed: Arnaud,
    4 Oct 2026, "Don't put sources in the intro." The paragraph is the first read on the
    craft and has to carry itself. Nothing renders where nothing is written."""
    ci = MANIFEST.get("craftIntros", {}).get(d["id"])
    if not ci:
        return ""
    for k in ("p", "sources"):
        if not ci.get(k):
            raise SystemExit(f"build-atlas-pages: craftIntros[{d['id']!r}] has no {k}. "
                             "A paragraph about where a craft came from keeps its sources in the data.")
    return f'<p style="opacity:.85;font-size:16px;max-width:62ch;margin-top:14px">{e(ci["p"])}</p>'


def in_depth_block(d):
    """The craft itself, at length. A different thing from the overall, and mostly not
    written yet.

    Arnaud, 2026-09-01, pointing at /atlas/modern-new-technique-cuisine: "this is the
    in depth... 'Read the craft in depth' — it's actually the overall. Add the in-depth
    after the overall." He is right, and most of the fix is the rename above: what the
    generated pages called "in depth" is `ceiling` + `room`, a summary of what a trip
    gives you. That is the overall, and it now says so.

    The real in-depth is what the hand-written sheets carry — what the craft actually
    is, where it came from, what is technique and what is theatre. No generated craft
    holds a word of it, so this renders only where the prose exists and prints NOTHING
    where it does not. No heading over a blank, and nothing assembled by machine to
    fill the space: a composed in-depth would be the Atlas talking without having read
    anything, which is the one voice it may never use.
    """
    dp = d.get("inDepth")
    if not dp:
        return ""
    body = ""
    for sec in dp["sections"]:
        body += (f'<h3 style="font-family:\'Fraunces\',Georgia,serif;font-weight:400;'
                 f'font-size:19px;margin:24px 0 8px">{e(sec["h"])}</h3>')
        body += "".join(f'<p style="opacity:.82;font-size:15px;margin-bottom:12px">{e(t)}</p>'
                        for t in sec["p"])
    src = (f'<p class="meta" style="margin-top:18px">Sources: {e(dp["sources"])}</p>'
           if dp.get("sources") else "")
    return ('<section id="in-depth-long"><div class="wrap prose">'
            '<details class="fold"><summary>'
            '<span class="mono" style="color:var(--sea)">The long way round</span>'
            f'<h2 style="margin:6px 0 0">{e(d["discipline"])} in depth</h2>'
            f'</summary><div class="foldbody">{body}{src}</div></details></div></section>')


def sweep_block(d):
    """What we looked at and did not list — the Standard's own wedge, printed.

    Rivals publish what cleared. A panel cannot chase decay and a marketplace will not
    print the route around itself, and neither will print the places that failed: the
    count of what was checked and did not clear is the one thing only a record can
    say. It sits under the destinations, in plain type, with the day it was done.
    """
    sw = d.get("sweep")
    if not sw:
        return ""
    rows = ""
    for r in sw.get("rejected") or []:
        nm = e(r["name"])
        if r.get("url"):
            nm = (f'<a class="school-url" rel="nofollow noopener" target="_blank" '
                  f'href="{e(r["url"])}">{nm} \u2197</a>')
        where = f' <span class="meta">{e(r["place"])}</span>' if r.get("place") else ""
        rows += (f'<li><strong style="font-weight:500">{nm}</strong>{where}'
                 f'<div style="font-size:14px;opacity:.75;margin-top:4px">{e(r["why"])}</div></li>')
    nreg = len(sw.get("regions") or [])
    bounded = atlas_hub.sweep_bounded(sw)
    scope = (f'Searched on {e(sw["date"])}. {e(bounded)}' if bounded else
             f'Searched in {nreg} of {len(atlas_hub.SWEEP_REGIONS)} regions of the world, '
             f'on {e(sw["date"])}.')
    gaps = atlas_hub.sweep_gaps(sw)
    gap_html = (f'<p class="meta" style="margin-top:12px">Not searched yet: '
                f'{e(", ".join(gaps))}. If you know this craft in one of those, '
                'write and say so — that is how the next sweep gets pointed.</p>'
                ) if gaps else ""
    stale = ('<p class="meta" style="margin-top:10px;color:var(--ember)">This sweep is over a '
             'year old. Treat it as a record of what was true then, not of what is true now.</p>'
             ) if atlas_hub.sweep_stale(sw, TODAY) else ""
    nrej = len(sw.get("rejected") or [])
    return ('<section><div class="wrap prose">'
            '<details class="fold"><summary>'
            '<span class="mono" style="color:var(--sea)">Checked and not listed</span>'
            f'<h2 style="margin:6px 0 0">What did not clear'
            f'<span style="opacity:.45;font-weight:300"> &middot; {nrej}</span></h2>'
            '</summary><div class="foldbody">'
            f'<p class="meta" style="margin-bottom:14px">{scope} Everything below is real, and '
            'none of it is on this map. The reason sits next to each one, because a place left '
            'off without a reason is just an opinion.</p>'
            f'<ul class="clean" style="font-size:14.5px">{rows}</ul>{gap_html}{stale}'
            "</div></details></div></section>")


# ── rising star: a room too new to have a record, said as a category ──────
# Arnaud, 2026-09-02, on JCMA opening in June: "that's why you can tag it as rising
# star". He is right, and it is the better shape. Burying "it has no alumni" in prose
# reads as a hedge on a recommendation; naming the category turns the same fact into
# the reason to look — a new room with a named teacher is interesting BECAUSE nobody
# has been yet, and the reader can price that themselves.
#
# THE ONE PROPERTY IT MUST HAVE IS AN EXPIRY. A "new" badge that never comes off is a
# lie with a delay on it, and decay is this map's whole wedge. So the tag carries the
# month the room opened, the build works out how new that still is, and past
# RISING_MONTHS it REFUSES TO BUILD until somebody takes the tag off or the school has
# earned a real entry. Nothing here ages quietly.
RISING_MONTHS = 24


def rising_star(s_):
    """The chip, or "" — and a hard stop once the tag has outlived its truth."""
    r = s_.get("risingStar")
    if not r:
        return ""
    since = (r.get("since") or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}", since):
        raise SystemExit(f'build-atlas-pages: {s_["name"]!r} is tagged risingStar and needs '
                         "`since` as YYYY-MM, the month it opened. \"New\" without a date is "
                         "just an adjective.")
    y, m = (int(v) for v in since.split("-"))
    months = (int(TODAY[:4]) - y) * 12 + (int(TODAY[5:7]) - m)
    if months < 0:
        raise SystemExit(f'build-atlas-pages: {s_["name"]!r} says it opened {since}, in the future.')
    if months > RISING_MONTHS:
        raise SystemExit(
            f'build-atlas-pages: {s_["name"]!r} has been "rising" for {months} months. Past '
            f"{RISING_MONTHS} it is not new — it is unproven, or it is established. Take the tag "
            "off and say which. A badge that never expires is a lie with a delay on it.")
    age = ("opened this month" if months < 1 else
           "open one month" if months == 1 else f"open {months} months")
    return ('<div style="margin-top:6px"><span style="display:inline-block;'
            "font-family:'IBM Plex Mono',monospace;font-size:10px;letter-spacing:.14em;"
            'text-transform:uppercase;color:var(--ember);border:1px solid rgba(78,123,120,.45);'
            f'border-radius:99px;padding:2px 9px">Rising star &middot; {e(age)}</span>'
            '<div style="font-size:13.5px;color:var(--muted);margin-top:6px;max-width:62ch">'
            f'{e(r["why"])}</div></div>')


# ── who teaches now, and where it comes from: two different questions ─────
# `masters` is what makes a place page say "who teaches" and a card say "With <name>".
# Across the open Atlas it held 19 entries that are not teachers at all: Pattabhi Jois
# (d. 2009), Sivananda (d. 1963), Krishnamacharya (d. 1989), Duke Kahanamoku (d. 1968),
# Bernard Leach (d. 1979), Pellegrino Artusi (d. 1911), Jacques Mayol, Emil Vodder.
# The same error that put Ferran Adrià on a museum sheet, Jiro Ono on a sushi school
# and Dabiz Muñoz on Madrid — nineteen more times, and nobody could see it because a
# lineage in a "who teaches" field reads like an answer.
#
# So the two questions are two fields. `masters` = people alive and in the room, and
# only that drives the promise. `lineage` = where the craft comes from, which is worth
# printing and is never a teacher. The guard refuses the mixture, because the whole
# failure was that the mixture looked fine.
# ⚠ 2026-09-05: the pattern had `founding` but not `movement`, `est.` or `memorial`,
# and it let four entries through that grading the crafts then found by hand — the
# Compagnie des Guides de Chamonix (a company, on three separate crafts) and
# "Dean Ornish (lifestyle-medicine movement)". `founder` is deliberately NOT in here:
# a living founder who still teaches is a legitimate answer to "who teaches", and
# Lotta Ericson, Tony Moniz and Alan Cadiz are all exactly that. Founder is ambiguity,
# not evidence — it needs a person to judge it, which is what the Measure is for.
#
# ⛔ AND NO REGEX CAN SEE A DEATH. Tatsuzo Shimaoka (d. 2007) and Asokananda (d. 2005)
# sat in `masters` as bare names and this guard was blind to both by construction.
# The only thing that catches those is somebody asking, of each name, "is this person
# alive and will they be in the room" — question one of the Measure.
_LINEAGE_SHAPED = re.compile(r"lineage|school of|tradition|^the\b|founding|formerly|"
                             r"living national treasure|movement|est\.|memorial", re.I)


def lineage_guard(disc):
    bad = []
    for d in disc:
        for x in d["destinations"]:
            for m in x.get("masters") or []:
                if _LINEAGE_SHAPED.search(m):
                    bad.append(f'{d["id"]} / {x["place"]}: {m!r}')
    if bad:
        raise SystemExit(
            "build-atlas-pages: these sit in `masters`, which is the field that makes a page "
            "say WHO TEACHES, and they are lineages rather than people in the room. Move them "
            "to `lineage` on the same destination:\n  " + "\n  ".join(bad))


lineage_guard(DISC)


# ⛔ TWO THINGS NO REGEX OVER A NAME CAN CATCH, WHICH THE DATA ALREADY ANSWERS ITSELF.
#
# _LINEAGE_SHAPED reads the STRING. It cannot see a death and it cannot see a man who
# founded a school he has never taught in — its own comment says so. But in both of the
# cases below the file has already written down the answer somewhere else in the same
# object, and disagreed with itself. Those are checkable, so they are checked.
#
# 1. A destination marked closedToLearners said, in its own closedNote, "There is no
#    course here, no enrolment and nobody teaching" — and carried two names in `masters`.
#    A page cannot say nobody teaches here and then say who teaches here.
# 2. A schoolsInfo blurb that ends "listed for the lineage, not as a class" is the file
#    ruling on its own entry. Five names sat in `masters` beside that sentence, on three
#    published pages. Grep for the sentence and believe it.
_NOT_A_CLASS = "listed for the lineage, not as a class"


def masters_contradiction_guard(disc):
    bad = []
    for d in disc:
        for x in d["destinations"]:
            names = x.get("masters") or []
            if not names:
                continue
            if x.get("closedToLearners"):
                bad.append(f'{d["id"]} / {x["place"]}: closedToLearners, and `masters` names '
                           f'{", ".join(names)}. Nobody teaches at a place with no course.')
            for si in x.get("schoolsInfo") or []:
                if _NOT_A_CLASS in (si.get("blurb") or ""):
                    named = [m for m in names if any(w in si["name"] or w in (si.get("blurb") or "")
                                                     for w in m.split() if len(w) > 3)]
                    if named:
                        bad.append(f'{d["id"]} / {x["place"]}: {si["name"]!r} says "{_NOT_A_CLASS}" '
                                   f'and `masters` still carries {", ".join(named)}.')
    if bad:
        raise SystemExit(
            "build-atlas-pages: `masters` contradicts what this file says elsewhere about the "
            "same destination. `masters` is the field that makes a page say WHO TEACHES:\n  "
            + "\n  ".join(bad)
            + "\n  Move them to `lineage`, or remove them.")


masters_contradiction_guard(DISC)


def has_relationship(x):
    return any(s.get("etRelationship") for s in (x.get("schoolsInfo") or []))


def disclosure_block(d, section=True):
    """Where we stand with a school, said before the reader forms a view."""
    t = (d.get("disclosure") or "").strip()
    if not t:
        return ""
    card = ('<div class="card" style="border-left:3px solid var(--sea);margin-top:24px">'
            '<div class="mono">Where we stand with them</div>'
            f'<p style="opacity:.86;margin-top:8px;max-width:62ch">{e(t)}</p></div>')
    return f'<section><div class="wrap">{card}</div></section>' if section else card


# ── the week we run, on the page of the school we run it with ─────────────────
# ⛔ A Lab Week is NOT a craft-page block (Arnaud, 13 September 2026: "ne parle pas
# de la semaine dans la carte… tu parles de la semaine quand les gens cliquent sur
# l'école de Martin. Et là tu peux parler de la semaine, mais pas dans le skill, ça
# fait trop vendeur"). The craft page answers "where is this alive in the world";
# a week we sell inside that answer turns the answer into a pitch. So it lives one
# click down, on the destination page of the school it actually runs in, where a
# reader has already chosen the place.
#
# ⚠ ONE SOURCE OF TRUTH. website/js/lab-weeks.js says so in its own first line and
# the homepage and /lab-weeks both read it, so this reads the same file rather than
# keeping a second copy in the manifest — a second copy is how the date on one page
# and the date on another stop agreeing. It is JavaScript, so the parse is narrow
# and it FAILS LOUDLY: a week that stops being readable stops the build instead of
# quietly vanishing off the page that sells it.
LAB_WEEKS_JS = ROOT / "website/js/lab-weeks.js"


def _lab_weeks():
    src = LAB_WEEKS_JS.read_text()
    i = src.find("window.LAB_WEEKS")
    if i == -1:
        raise SystemExit("build-atlas-pages: website/js/lab-weeks.js has no window.LAB_WEEKS.")
    body = src[src.index("[", i):src.index("];", i)]
    out = []
    for chunk in re.findall(r"\{(.*?)\n\s*\}", body, re.S):
        w = {}
        for k, v in re.findall(r"(\w+)\s*:\s*'((?:[^'\\]|\\.)*)'", chunk):
            w[k] = v.replace("\\'", "'")
        for k in re.findall(r"(\w+)\s*:\s*null", chunk):
            w[k] = None
        if w.get("id"):
            out.append(w)
    if not out:
        raise SystemExit(
            "build-atlas-pages: could not read a single week out of website/js/lab-weeks.js.\n"
            "  That file is the one source of truth for the weeks and this parser is narrow —\n"
            "  it reads quoted strings and nulls out of object literals. If the file's shape\n"
            "  changed, fix this parser; do NOT copy the week into the manifest.")
    return out


LAB_WEEKS = _lab_weeks()

LABWEEK_CSS = (
    ".labweek{border:1px solid var(--line);border-left:3px solid var(--ember);border-radius:14px;"
    "padding:24px 26px 22px;background:var(--surface)}"
    ".labweek .lockup{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:0 0 14px;"
    "font-family:'Fraunces',Georgia,serif;font-weight:400;font-size:clamp(19px,2.6vw,24px);line-height:1.1}"
    ".labweek .lockup i{font-style:normal;color:var(--ember);font-size:.8em;opacity:.9}"
    ".labweek .lockup .et{color:var(--sea)}"
    ".labweek .lede{font-size:16px;color:rgba(14,22,21,1);max-width:62ch;margin:0}"
    ".labweek .facts{display:flex;flex-wrap:wrap;gap:8px 10px;margin:18px 0 4px}"
    ".labweek .facts span{font-family:'IBM Plex Mono',monospace;font-size:11px;letter-spacing:.06em;"
    "color:var(--muted);border:1px solid var(--line);border-radius:99px;padding:6px 13px}"
    ".labweek .facts b{color:var(--type);font-weight:500}"
    ".labweek .btn{display:inline-block;margin-top:16px;padding:12px 24px;border-radius:99px;font-size:14px;"
    "font-weight:500;color:#ffffff;text-decoration:none;"
    "background:linear-gradient(135deg,var(--sea),var(--ember) 130%)}"
    ".labweek .btn:hover{filter:brightness(1.05)}"
    ".labweek .fine{font-size:13px;color:var(--faint);margin:14px 0 0;max-width:62ch}"
)


def lab_week_block(d, x):
    """The week we run here — on the school's own place page, and nowhere above it.

    Drawn only for a week that is OPEN or CONFIRMED. A `teaser` names no master and
    no dates by its own file's rule, and a week with nothing settled has no business
    on a page whose whole claim is that everything on it is checked.

    It says the week is ours and points at the one commercial page; the prices stay
    there. The disclosure above it on this page already says we are not neutral —
    this block is the thing being disclosed, so it sits below, never above.
    """
    place, craft = x["place"], d["discipline"]
    w = next((w for w in LAB_WEEKS
              if w.get("status") in ("open", "confirmed")
              and (w.get("craft") or "") == craft and (w.get("place") or "") == place), None)
    if not w:
        return ""
    for k in ("master", "dates", "url", "teaser"):
        if not (w.get(k) or "").strip():
            raise SystemExit(
                f'build-atlas-pages: lab week {w["id"]} is "{w["status"]}" and has no {k}.\n'
                "  An open week names its master, its dates and the page that sells it.")
    # The chips this block carried before the move. Each is drawn only when the week's
    # own record holds it — a week with nothing settled prints two chips, not five empty
    # ones. ⛔ The film poster is deliberately NOT restored with them: its line said
    # "Film coming … The Circle sees it first", and the film has been shot and plays on
    # /barcelona since. A stale promise is worse than a missing one.
    facts = [f'<span><b>{e(place)}</b></span>', f'<span><b>{e(w["dates"])}</b></span>']
    for _k in ("hours", "certificate", "cap"):
        if (w.get(_k) or "").strip():
            facts.append(f'<span>{e(w[_k])}</span>')
    fine = (f'<p class="fine">{e(w["note"])}</p>' if (w.get("note") or "").strip() else "")
    return (f'<section><div class="wrap"><style>{LABWEEK_CSS}</style>'
            '<div class="mono">And once a year, we run a week in it</div>'
            f'<h2>Lab Week {e(w.get("number") or "")} &mdash; with {e(w["master"])}, here</h2>'
            '<div class="labweek">'
            f'<p class="lockup"><span>{e(w["master"])}</span><i>&times;</i>'
            '<span class="et">EducatedTraveler</span></p>'
            f'<p class="lede">{e(w["teaser"])}</p>'
            f'<div class="facts">{"".join(facts)}</div>'
            f'<a class="btn" href="{e(w["url"])}">See the week &rarr;</a>'
            f'{fine}'
            '<p class="fine">This is the one week a year we sell, and the reason the note '
            'above says we are not a neutral party about this school. Everything else on '
            'this page is the way in without us.</p>'
            '</div></div></section>')


# ── a school reading its own page, and correcting it ──────────────────────────
# Wave two asked 47 schools one question: is this page right. The Old Medicine
# Hospital school in Chiang Mai answered it on 11 September 2026 with six corrections,
# and this is where that answer is recorded — on the page it changed, under the
# school's own name, with the day it read it.
#
# ⛔ The one rule that keeps it from becoming a badge: a school may correct what a
# page says ABOUT IT. Correcting a page does not move a place up this map, does not
# let a school write a line about anybody else, and does not light or unlight a dot on
# the Measure. If a correction ever changes a grade, the grade gets re-signed by the
# person whose name is on it — that is what the signature is for.
#
# Kept in the manifest rather than in repertoire.js for the reason communityLines is:
# a new per-destination field there is silently dropped by atlas-index-shim.js unless
# it is added to that whitelist too, and this one is keyed by PAGE, not by place — a
# craft sheet gets one as readily as a destination does.
REVIEWED = MANIFEST.get("reviewedBy", {})


def reviewed_block(page_id, section=True):
    """Who read this page, when, and what they made us change."""
    r = REVIEWED.get(page_id) or {}
    if not r:
        return ""
    for k in ("school", "date", "what"):
        if not (r.get(k) or "").strip():
            raise SystemExit(f"build-atlas-pages: reviewedBy[{page_id!r}] has no {k}. A "
                             "review carries a name, the day it was read and what it "
                             "changed — without all three it is a badge, and a badge is "
                             "the one thing this block must never become.")
    who = e(r["school"])
    if r.get("url"):
        who = (f'<a class="school-url" rel="nofollow noopener" target="_blank" '
               f'href="{e(r["url"])}">{who} ↗</a>')
    # A school is an institution; a review is done by a person. Naming them is the
    # whole value of the block — "the school approved this" with nobody behind it is
    # the badge again.
    if r.get("who"):
        who += f' &middot; read by {e(r["who"])}'
    card = ('<div class="card" style="border-left:3px solid var(--sea)">'
            '<div class="mono">Read and corrected by the school</div>'
            f'<p style="opacity:.86;margin-top:8px;max-width:62ch">{e(r["what"])}</p>'
            f'<p class="meta" style="margin-top:10px">{who} &middot; read it on '
            f'{e(r["date"])}. A school corrects what this page says about itself. It does '
            'not move a place up this map, and it writes nothing about anybody else.</p>'
            "</div>")
    return f'<section><div class="wrap">{card}</div></section>' if section else card


# ── what someone who knows the craft told us (Arnaud, 2 Dec 2026) ─────────
# data/atlas-extra-sheets.json -> expertWords, keyed by craft id. The words are
# theirs, copied from the reply; the question is ours, as it was sent. Nothing is
# paraphrased here, so the block prints no sentence of its own about the craft.
EXPERT_WORDS = MANIFEST.get("expertWords") or {}
_NUMW = {1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five"}


def expert_words_block(craft_id):
    people = EXPERT_WORDS.get(craft_id) or []
    out = ""
    for p in people:
        for k in ("name", "role", "from", "on", "said"):
            if not p.get(k):
                raise SystemExit(f"build-atlas-pages: expertWords[{craft_id!r}] {p.get('name')!r} "
                                 f"has no {k}. A quote carries who said it, what they are, the "
                                 "page that says so, the day, and the words.")
        for s in p["said"]:
            if not (s.get("asked") or "").strip() or not (s.get("text") or "").strip():
                raise SystemExit(f"build-atlas-pages: expertWords[{craft_id!r}] {p['name']!r}: "
                                 "every answer needs the question it answers and the words.")
        # A later answer to a follow-up carries its own 'on' (Pieroni, 10 Dec 2026);
        # the line under the card then names every day they wrote, never only the first.
        _days = []
        for _on in [p["on"]] + [s["on"] for s in p["said"] if s.get("on")]:
            try:
                _d = _dt.date.fromisoformat(_on)
            except ValueError:
                raise SystemExit(f"build-atlas-pages: expertWords[{craft_id!r}] {p['name']!r}: "
                                 f"'on' must be YYYY-MM-DD, got {_on!r}.")
            if _d not in _days:
                _days.append(_d)
        _days.sort()
        if len(_days) == 1:
            day = f"in a reply to our questions, {_days[0].day} {_days[0].strftime('%B')} {_days[0].year}"
        else:
            _fmt = [f"{x.day} {x.strftime('%B')} {x.year}" for x in _days]
            day = "in replies to our questions, " + ", ".join(_fmt[:-1]) + " and " + _fmt[-1]
        # ── the look (Arnaud, 22 Dec 2026: "make the design of the section … cooler
        # and more interesting, so people are interested to learn what an expert has
        # to say"). One line of theirs set large, then the questions as a numbered
        # ledger with every answer in the serif. Nothing here writes a word for them:
        # the large line is cut from an answer, verbatim, and the build checks it.
        pull = p.get("pull")
        pull_html = ""
        if pull:
            try:
                src = p["said"][int(pull["answer"]) - 1]["text"]
            except (KeyError, IndexError, ValueError, TypeError):
                raise SystemExit(f"build-atlas-pages: expertWords[{craft_id!r}] {p['name']!r}: "
                                 "pull needs 'answer' (1-based, an answer quoted here) and 'text'.")
            cut = (pull.get("text") or "").strip()
            at = src.find(cut) if cut else -1
            if at < 0:
                raise SystemExit(f"build-atlas-pages: expertWords[{craft_id!r}] {p['name']!r}: "
                                 f"pull text {cut!r} is not, word for word, in answer "
                                 f"{pull['answer']}. The large line is theirs or it is nothing.")
            # An ellipsis wherever the cut leaves words out, so the large line never
            # passes for the whole answer.
            lead = "…" if src[:at].strip() else ""
            tail = "…" if src[at + len(cut):].strip(" .") else ""
            pull_html = (f'<blockquote class="xw-pull"><p>“{lead}{e(cut)}{tail}”</p></blockquote>')
        # A portrait only when one is on file; never a placeholder face, never stock
        # (ruling 18, 25 Sept 2026).
        face = ""
        ph = p.get("photo") or {}
        if ph.get("src") and (ROOT / "website" / ph["src"].lstrip("/")).is_file():
            face = (f'<img class="xw-face" src="{e(ph["src"])}" alt="{e(p["name"])}" '
                    f'width="72" height="72" loading="lazy">')
        qa = "".join(
            f'<li class="xw-item"><p class="xw-q"><span class="xw-n">{i:02d}</span>'
            f'<span class="xw-ql">We asked</span> {e(s["asked"])}</p>'
            f'<blockquote class="xw-a{" xw-a--short" if len(s["text"]) <= 40 else ""}">'
            f'<p>“{e(s["text"])}”</p></blockquote></li>'
            for i, s in enumerate(p["said"], 1))
        n = len(p["said"])
        # "Two answers" alone would read as everything they said (keel, 2 Dec 2026):
        # 'answered' is how many questions they answered, and the line says so.
        tot = int(p.get("answered") or n)
        if tot < n:
            raise SystemExit(f"build-atlas-pages: expertWords[{craft_id!r}] {p['name']!r}: "
                             f"answered={tot} but {n} answers are quoted.")
        many = (f'{_NUMW.get(n, str(n))} of the {_NUMW.get(tot, str(tot)).lower()} answers'
                if tot > n else (f'{_NUMW.get(n, str(n))} answers' if n > 1 else "The answer"))
        who = (f'<a class="school-url" rel="nofollow noopener" target="_blank" '
               f'href="{e(p["from"])}">{e(p["name"])} ↗</a>')
        out += ('<article class="xw">'
                '<div class="mono xw-kicker">Asked about this craft</div>'
                f'{pull_html}'
                f'<div class="xw-who">{face}<div><h2 class="xw-name">{e(p["name"])}</h2>'
                f'<p class="xw-role">{e(p["role"])}</p></div></div>'
                f'<ol class="xw-qa">{qa}</ol>'
                f'<p class="meta xw-foot">{who} &middot; {e(day)}. '
                f'{many}, word for word.'
                # An answer that put a place on the map says so in its lead note instead.
                + ('' if (p.get("lead") or {}).get("note") else ' It does not move any place on this map.')
                + '</p></article>')
    return f'<section class="xw-sec" id="asked"><div class="wrap">{out}</div></section>' if out else ""


def expert_lead(craft_id):
    """One whole answer of the expert's, directly under the places, linked to the rest.
    Drawn only for a person whose record carries 'lead'. The places still come first."""
    for p in EXPERT_WORDS.get(craft_id) or []:
        ld = p.get("lead")
        if not ld:
            continue
        txt = p["said"][int(ld["answer"]) - 1]["text"]
        return ('<div class="xl"><p class="xl-k">' + e(ld["asks"]) + " We asked " + e(p["name"]) + ", "
                + e(ld["who"]) + ".</p>"
                f'<blockquote><p>“{e(txt)}”</p></blockquote>'
                + (f'<p class="xl-k">{e(ld["note"])}</p>' if ld.get("note") else "")
                + '<a class="xl-m" href="#asked">Read every answer &darr;</a></div>')
    return ""


def learn_line(x):
    """The immersive line, under the place name. Absent until somebody writes it."""
    line = (LEARN_LINES.get(x["id"]) or "").strip()
    if not line:
        return ""
    return ('<p style="font-family:\'Fraunces\',Georgia,serif;font-size:17px;line-height:1.4;'
            'color:var(--sea);margin:8px 0 10px;max-width:54ch">' + e(line) + "</p>")


CARD_COMPANY = MANIFEST.get("cardCompany", {})


def with_whom(d, x):
    """Who you would actually be with, and for how long — both already published on the
    sheet this card opens, neither of them previously anywhere on the craft page.

    Craft page only (link=True). The place's own sheet already carries a Masters &
    lineage section a few centimetres below, and this would just say it twice."""
    if is_closed(x):
        return ""          # you would be with nobody, for as long as the tour lasts
    bits = []
    ms = [m for m in (x.get("masters") or []) if m]
    if CARD_COMPANY.get(x["id"]):
        bits.append(e(CARD_COMPANY[x["id"]]))
    elif ms:
        bits.append("With <strong style=\"font-weight:500\">" + e(ms[0]) + "</strong>"
                    + (f" and {len(ms) - 1} more" if len(ms) > 1 else ""))
    if x.get("tripLength"):
        # "Starter — about a week": the tripType reads as a label, so it keeps its capital.
        bits.append(e(str(x.get("tripType") or "").strip() or "A trip") + " — " + e(x["tripLength"]))
    if not bits:
        return ""
    return ('<p class="meta" style="margin:10px 0 0">' + " &middot; ".join(bits) + "</p>")


def related_crafts(craft_id, n=4):
    """Up to n neighbours, taken one at a time from each family the craft belongs to.

    Round-robin rather than family-by-family: a craft in two families should show both,
    not four from the first one. Open crafts come first — they are the ones with
    somewhere to go today.
    """
    pools = []
    for label, ids in CRAFT_FAMILIES.items():
        if craft_id not in ids:
            continue
        # A shown craft does not send its reader to a craft the Atlas does not show.
        # A hidden craft's own page keeps every neighbour it had.
        sibs = [c for c in ids if c != craft_id and c in CRAFT_META
                and (c not in HIDDEN or craft_id in HIDDEN)]
        sibs.sort(key=lambda c: (0 if is_open(c) else 1, -CRAFT_META[c]["rank"],
                                 CRAFT_META[c]["name"]))
        if sibs:
            pools.append([label, sibs])
    out, seen = [], {craft_id}
    while pools and len(out) < n:
        for pool in list(pools):
            label, sibs = pool
            while sibs and sibs[0] in seen:
                sibs.pop(0)
            if not sibs:
                pools.remove(pool)
                continue
            c = sibs.pop(0)
            seen.add(c)
            out.append((c, label))
            if len(out) >= n:
                break
    return out


def related_block(craft_id):
    rel = related_crafts(craft_id)
    if not rel:
        return ""
    items = []
    for c, label in rel:
        m = CRAFT_META[c]
        # Only an OPEN craft names its place here. A locked neighbour printing its
        # town on this card would publish exactly what its own page withholds.
        place = f'{e(m["place"])}, {e(m["country"])}' if (m["place"] and is_open(c)) else ""
        state = "<b>open</b> &middot; where to learn it" if is_open(c) else "not open yet"
        items.append((f"/atlas/{c}", e(label), e(m["name"]), place, state))
    return atlas_hub.rail_section(
        "If this one pulls you", "Close to this on the map",
        "Grouped by hand, not by an algorithm — same hands, same instinct, a different craft. "
        "Drag, or use the arrows.",
        atlas_hub.rail_cards(items), len(items))


# ---------- the day each craft opened ----------
# data/atlas-unlocked.json holds WHICH crafts are open and off how many hands; it does
# not hold WHEN, and it is rewritten in full on every refresh. So the dates live here,
# in their own append-only file: seeded from `git log data/atlas-unlocked.json` (the
# record refresh-unlocked.mjs was written to leave) and grown by this build, which
# stamps a craft the first time it turns up open. A date, once written, is never
# rewritten — it is the day it happened, and /atlas prints it.
#
# Missing file is not fatal: the band simply has nothing to show and the rest of the
# Atlas builds exactly as before. Wrong dates would be worse than no band.
OPENED_PATH = ROOT / "data/atlas-opened.json"
_opened_doc = json.loads(OPENED_PATH.read_text()) if OPENED_PATH.exists() else {"opened": {}}
OPENED = dict(_opened_doc.get("opened") or {})
_fresh = [s for s in HANDS if s not in OPENED]
if _fresh and UNLOCK_DATE and not ASSUME_ALL_OPEN:
    for s in _fresh:
        OPENED[s] = UNLOCK_DATE
    _opened_doc["opened"] = {k: OPENED[k] for k in sorted(OPENED, key=lambda s: (OPENED[s], s))}
    OPENED_PATH.write_text(json.dumps(_opened_doc, indent=2, ensure_ascii=False) + "\n")
    print(f"atlas-opened.json: {len(_fresh)} craft(s) stamped {UNLOCK_DATE} — "
          + ", ".join(sorted(_fresh)))

_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def pretty_date(iso):
    """2026-08-23 -> 23 Aug 2026. Anything unexpected comes back as it went in."""
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", iso or "")
    if not m:
        return iso or ""
    y, mo, d = int(m[1]), int(m[2]), int(m[3])
    return f"{d} {_MONTHS[mo - 1]} {y}" if 1 <= mo <= 12 else iso

# Real, cited public ratings (window.ET_RATINGS) — the trust layer. Keyed by discipline id;
# each entry names the matched school + destId. We show a star NUMBER only for clean
# first-party sources with a working link; self-flagged aggregated/indirect sources render
# as the qualitative reason only. Never fabricated; always linked so readers can verify.
RSRC = ROOT / "data/atlas-ratings.js"
RATINGS = {}
if RSRC.exists():
    _rt = RSRC.read_text()
    RATINGS = json.loads(_rt[_rt.index("{", _rt.index("ET_RATINGS")):_rt.rindex("}") + 1])

def _clean_source(s):
    s = (s or "").lower()
    return bool(s) and not any(w in s for w in ["via", "aggreg", "not ", "company-wide", "directory", "syncs"])

def rating_block(d, x, wrap=True):
    r = RATINGS.get(d["id"])
    if not r or r.get("destId") != x["id"]:
        return ""
    why = r.get("whyPick") or ""
    school = r.get("school") or "this school"
    # Multiple cited sources per school (TripAdvisor + Google + craft-respected).
    # Back-compat: synthesize from legacy single fields if no sources[].
    srcs = r.get("sources")
    if srcs is None:
        srcs = ([{"source": r["source"], "stars": r["stars"], "count": r.get("count"), "url": r["url"]}]
                if r.get("stars") and r.get("url") and _clean_source(r.get("source")) else [])
    rows = []
    for s in srcs:
        if not (s.get("stars") and s.get("url")):
            continue
        cnt = f' · {s["count"]} reviews' if s.get("count") else ""
        rows.append(f'<li><span class="dots">★</span> <strong style="font-weight:500">{e(str(s["stars"]))}/5</strong>{e(cnt)} on '
                    f'<a class="school-url" rel="nofollow noopener" target="_blank" href="{e(s["url"])}">{e(s["source"])} ↗</a></li>')
    line = ""
    if rows:
        verify = "— don't take my word, check them yourself" if len(rows) > 1 else "— don't take my word, check it yourself"
        line = f'<ul class="clean" style="margin-bottom:12px">{"".join(rows)}</ul><p class="meta" style="margin:-4px 0 12px">{verify}</p>'
    if not (line or why):
        return ""
    head = "Why this school — real and cited, not my opinion dressed up"
    body = f'{line}<p style="opacity:.82">{e(why)}</p>'
    if not wrap:
        # "Why this school" is about ONE school, so it belongs behind that school's own
        # click rather than in a section of its own. Arnaud, 14 September 2026. The card
        # already prints the name in its summary, so the h2 goes.
        return (f'<div class="mono" style="margin:14px 0 6px">{head}</div>{body}')
    return (f'<section><div class="wrap prose"><div class="mono">{head}</div>'
            f'<h2 style="margin:6px 0 10px">Why {e(school)}</h2>{body}</div></section>')

CORES = {
    "wellness": ("Wellness", "Breath, stillness, the body as instrument"),
    "adventure": ("Adventure", "Wind, water, rock, snow — competence outdoors"),
    "creative": ("Creative", "Hands, material, lineage — the maker crafts"),
    "culinary": ("Culinary", "Fire, ferment, knife — cooking at the source"),
}
BADGE_LABELS = {
    "source": "Birthplace", "scene": "Living scene", "mecca": "Mecca",
    "master": "Named masters", "school": "Verified schools", "gold-cred": "Gold credential",
    "heritage": "Heritage", "record": "Record holder", "lineage": "Unbroken lineage",
    "master-lab": "Takes students directly",
    # ⚠ Walchsee's fourth badge printed as the bare slug "english" the first time a
    # craft page drew its card — for three years it lived only on a preserved sheet
    # that never rendered one, so nothing ever read it out loud. dest_card now refuses
    # a slug it has no label for, rather than printing the slug.
    "english": "Taught in English",
    # lifestyle-medicine's one entry. Written out the day its sheet started drawing a
    # card; the slugs had sat unrendered since the craft was added.
    "evidence-based": "Evidence-based", "board-recognised": "Board-recognised",
    "movement": "A movement, not a place",
    # derived from a place's `retreat` record (see RETREATS), never typed by hand
    "retreat": "Learning retreat",
}
ROLE_LABELS = {"source": "Birthplace of the discipline", "scene": "Strong living community",
               "both": "Birthplace & living capital",
               # ⚠ lifestyle-medicine's one entry is a country and a professional board.
               # Filed as "scene", its card printed STRONG LIVING COMMUNITY directly above
               # its own line saying "there is no local community to weigh… no room here you
               # could stand in". The label has to be able to say that.
               "credential": "A credential, not a place"}

e = html.escape

# Founder-voice trust block — appears small at the bottom of every Atlas page.
# Voice: Arnaud, first person, plain, no hype. No fabricated ratings — only what
# we can stand behind. The reader's 5 questions sit in <details> to stay compact.
TRUST_HTML = ("""<section style="border-top:1px solid var(--line);background:var(--surface)">
<div class="wrap prose">
<details class="fold">
<summary>
<span class="mono" style="color:var(--sea)">Why you can trust this map</span>
<h2 style="font-size:20px;margin:6px 0 0">How a place gets on here, and what we do when it stops being true</h2>
</summary>
<div class="foldbody">
<p style="opacity:.82;font-size:15px;margin-bottom:16px">There is a real difference between a school that teaches you and a good-looking website, and too much of the internet is the second kind. Four instruments do the work, and every one of them is visible on the page you are already on.</p>
<ul class="clean" style="font-size:14.5px">"""
+ "".join(f'<li><strong style="font-weight:500">{h}</strong> {b}</li>'
          for h, b in atlas_hub.TRUST_ITEMS)
+ """__BLANK_LI__
</ul>
<details style="margin-top:18px">
<summary style="cursor:pointer;color:var(--sea);font-size:14px">Before you trust any school — mine or anyone else's — ask these five things</summary>
<ol style="font-size:14px;opacity:.84;margin:14px 0 0 18px;line-height:1.75">"""
+ "".join(f"<li>{q}</li>" for q in atlas_hub.TRUST_ASK)
+ """</ol>
<p style="font-size:13px;opacity:.6;margin-top:12px">If a place dodges these, that's your answer. It costs you nothing to ask, and it tells you everything.</p>
<p style="font-size:13px;opacity:.6;margin-top:10px">This is the short version. <a href="/journal/how-to-find-the-best-school-online" style="color:var(--sea)">The full method is here</a> — the six questions, in order, for any craft anywhere.</p>
</details>
</div>
</details>
</div>
</section>""")

# Currency switcher (Original / EUR / USD principally) — converts every .price[data-amt]
# span client-side at fixed approximate rates; the original price stays the source of truth.
CUR_TOGGLE = """<div class="cur-toggle" id="cur-toggle" hidden title="Show prices in your currency — converted at live ECB rates; the original is the source of truth">
<span class="lab">Prices</span><button data-c="orig">Original</button><button data-c="EUR">€ EUR</button><button data-c="USD">$ USD</button></div>
<script>
(function(){
  var R={USD:1,EUR:0.92,GBP:0.79,CAD:1.37,JPY:150,CHF:0.88,AUD:1.52,NZD:1.66,THB:36,SGD:1.34,INR:84,MXN:18};
  var SYM={USD:"$",EUR:"€",GBP:"£",CAD:"CA$",JPY:"¥",CHF:"CHF ",AUD:"A$",NZD:"NZ$",THB:"฿",SGD:"S$",INR:"₹",MXN:"MX$"};
  var prices=document.querySelectorAll(".price[data-amt]");
  var bar=document.getElementById("cur-toggle");
  if(!prices.length){ if(bar) bar.remove(); return; }
  bar.hidden=false;
  function fmt(cur,amt){ var n=Math.round(amt); return (SYM[cur]||cur+" ")+n.toLocaleString("en-US"); }
  var sel=localStorage.getItem("et_cur")||"orig";
  function apply(){
    prices.forEach(function(el){
      var cur=el.getAttribute("data-cur"), amt=parseFloat(el.getAttribute("data-amt")), orig=el.getAttribute("data-orig");
      if(sel==="orig"||sel===cur||!R[cur]||!R[sel]||isNaN(amt)){ el.textContent=orig; return; }
      el.textContent="≈ "+fmt(sel, amt/R[cur]*R[sel]);
    });
    bar.querySelectorAll("button").forEach(function(b){ b.classList.toggle("on", b.dataset.c===sel); });
  }
  bar.addEventListener("click",function(e){ var b=e.target.closest("button"); if(!b)return; sel=b.dataset.c; localStorage.setItem("et_cur",sel); apply(); });
  // Live FX (ECB via Frankfurter, no key, CORS). Cache 6h; fall back to the fixed table above if offline/down.
  function setRates(r,date){ R=r; if(date) bar.title="Prices shown at live ECB rates as of "+date+" — converted, the original is the source of truth"; apply(); }
  function useRates(rates,date){ rates.USD=rates.USD||1; localStorage.setItem("et_fx",JSON.stringify({r:rates,t:Date.now(),date:date})); setRates(rates,date); }
  (function loadFX(){
    try{ var c=JSON.parse(localStorage.getItem("et_fx")||"null"); if(c&&c.r&&c.t&&(Date.now()-c.t<21600000)){ setRates(c.r,c.date); return; } }catch(e){}
    fetch("https://api.frankfurter.dev/v1/latest?base=USD").then(function(x){return x.json();}).then(function(d){
      if(d&&d.rates){ useRates(d.rates,d.date); } else { throw 0; }
    }).catch(function(){
      fetch("https://open.er-api.com/v6/latest/USD").then(function(x){return x.json();}).then(function(d){
        if(d&&d.rates){ useRates(d.rates,(d.time_last_update_utc||"").slice(0,16)); }
      }).catch(function(){});
    });
  })();
  apply();
})();
</script>"""

# ---------- markup every live page carries ----------
# These four blocks were added to the 480 built pages by hand after a build, so every
# regeneration silently stripped the sign-in state and the save button off the whole
# Atlas. They live here now: the generator owns the page again.
NAV_AUTH = ('<div id="et-nav-auth"><a href="/circle" id="et-nav-join" class="cta" '
            'style="margin:0;padding:8px 18px;font-size:13px;" '
            'title="The people who have told me which craft they want to learn. One note joins it.">Join the Circle</a>'
            '<a href="/you" id="et-nav-profile" class="cta" '
            'style="margin:0;padding:8px 18px;font-size:13px;display:none;">Your place</a></div>')

NAV_AUTH_TOGGLE = """<!-- et-nav-auth-toggle -->
<script>
(function(){
  function reflect(session){
    var j=document.getElementById('et-nav-join'), p=document.getElementById('et-nav-profile');
    if(!j||!p) return;
    if(session){ j.style.display='none'; p.style.display='inline-block'; }
    else { j.style.display='inline-block'; p.style.display='none'; }
  }
  function wait(n){
    if(window.supabaseClient){
      window.supabaseClient.auth.getSession().then(function(r){reflect(r.data.session);});
      window.supabaseClient.auth.onAuthStateChange(function(_e,s){reflect(s);});
    } else if(n<120){ setTimeout(function(){wait(n+1);},50); }
  }
  wait(0);
})();
</script>"""

# skill-save.js needs auth.js + database.js, and hooks form.intent[data-discipline].
# Only an open craft page has one — a short sheet must not grow a "save this skill"
# button for a craft that has no sheet behind it yet.
AUTH_SCRIPTS = '<script src="/js/auth.js"></script>\n<script src="/js/database.js"></script>'
SKILL_SAVE = '<script src="/js/skill-save.js" defer></script>'


RAIL_CSS = atlas_hub.RAIL_CSS
RAIL_JS = atlas_hub.RAIL_JS


# Every Atlas page links this one stylesheet (Nov 2026). It used to be inlined in each
# page, 24 KB x 548 pages. The build writes it, so a change here reaches every page.
ATLAS_CSS = (":root { --ground:#ffffff; --surface:#ffffff; --type:#0e1615; --sea:#4e7b78; --ember:#4e7b78; --line:rgba(14,22,21,.09);\n         --muted:rgba(14,22,21,.72); --faint:rgba(14,22,21,.6); }\n* { margin:0; padding:0; box-sizing:border-box; }\nbody { font-family:'Inter',system-ui,sans-serif; background:var(--ground); color:var(--type); font-weight:300; line-height:1.65; -webkit-font-smoothing:antialiased; }\n.serif { font-family:'Fraunces',Georgia,serif; }\n.mono { font-family:'IBM Plex Mono',monospace; font-size:12px; letter-spacing:.08em; text-transform:uppercase; color:var(--sea); }\na { color:inherit; }\n" + atlas_hub.FOLD_CSS + '\n' + RAIL_CSS + '\n.wrap { max-width:880px; margin:0 auto; padding:0 24px; }\n/* Prose sections keep the page\'s one spine (880px) and cap the READING MEASURE\n   instead of the container — same 62ch as .lead. Narrowing the container is what\n   used to jog the left edge 80px mid-scroll. */\n.wrap.prose > * { max-width:62ch; }\nnav.top { position:sticky; top:0; background:rgba(255,255,255,.85); backdrop-filter:blur(14px); border-bottom:1px solid var(--line); z-index:50; }\nnav.top .wrap { display:flex; justify-content:space-between; align-items:center; height:60px; }\nnav.top a { text-decoration:none; opacity:.7; font-size:14px; } nav.top a:hover { opacity:1; color:var(--sea); }\n/* the three doors in the bar, as on the Atlas front page; on a phone they take their own row (Arnaud, 9 Dec 2026) */\nnav.top .links { display:flex; gap:24px; align-items:center; } nav.top .links a.here { opacity:1; color:var(--sea); }\n@media (max-width:820px) { nav.top .wrap { flex-wrap:wrap; height:auto; padding-top:9px; padding-bottom:5px; row-gap:2px; } nav.top .brand { order:1; } #et-nav-auth { order:2; } #et-nav-auth .cta { padding:6px 13px !important; } nav.top .links { order:3; width:100%; justify-content:space-between; gap:10px; padding:2px 0 4px; } nav.top .links a { font-size:13px; } }\n@media (max-width:380px) { nav.top .brand { font-size:13px; letter-spacing:.07em; gap:8px; } #et-nav-auth .cta { padding:5px 10px !important; font-size:12px !important; } nav.top .links a { font-size:12px; } }\n.brand{display:inline-flex;align-items:center;gap:10px;font-family:\'Fraunces\',Georgia,serif;font-weight:400;font-size:16px;letter-spacing:.16em;color:var(--type);opacity:1!important;text-decoration:none;white-space:nowrap}.brand-mark{width:22px;height:22px;display:block}\nheader.hero { padding:72px 0 40px; border-bottom:1px solid var(--line); }\nh1 { font-family:\'Fraunces\',Georgia,serif; font-weight:400; font-size:clamp(30px,5vw,46px); line-height:1.12; margin:14px 0 18px; }\nh2 { font-family:\'Fraunces\',Georgia,serif; font-weight:400; font-size:24px; margin-bottom:14px; }\n.lead { font-size:17px; opacity:.78; max-width:62ch; }\nsection { padding:44px 0; border-bottom:1px solid var(--line); }\n.card { background:var(--surface); border:1px solid var(--line); border-radius:10px; padding:22px 24px; margin-bottom:14px; position:relative; transition:border-color .25s; }\n.card a.t { text-decoration:none; } .card a.t:hover { color:var(--sea); }\n/* ── the whole card is the door ──────────────────────────────────────────────\n   The heading\'s link stretches over the card with ::after, so a reader can press\n   anywhere on it — the sentence, the dots, the badges — and land on that place\'s\n   own sheet. Only the place name was clickable before, which is a 90-character\n   target on a card 700px wide.\n   ONE anchor does it: no invisible second link to tab through, and the accessible\n   name is the sentence itself. Everything else that is genuinely its own\n   destination — the place name, the full-sheet line, a school\'s URL — sits above\n   the stretch on z-index 2 and still works. */\n.card h2 a { color:inherit; text-decoration:none; }\n.card h2 a:hover { color:var(--sea); }\n.card:hover { border-color:color-mix(in srgb, var(--sea) 30%, var(--line)); }\n.card h2 a::after { content:""; position:absolute; inset:0; z-index:1; border-radius:10px; }\n.card h2 a:focus-visible::after { outline:2px solid var(--sea); outline-offset:3px; }\n.card .dwhere a, .card p a, .card ul a, .card .school-url { position:relative; z-index:2; }\n/* A school\'s photograph, in its own band at the top of its place card.\n   It was BEHIND the card until 2026-09-10, under a scrim heavy enough to keep\n   every line legible — and Arnaud\'s verdict on that was "readers can\'t really\n   see it now", which the measurements agreed with: at any scrim light enough to\n   show the room, the sea-coloured place line (a mid-tone at 17px) fell under\n   4.5:1 first, exactly as the browse card\'s own note predicted. One layer cannot\n   be a photograph and a page background at once. So the picture gets its own\n   space at full brightness, the words go back onto flat ink at the contrast they\n   were designed for, and nothing has to be traded against anything.\n   The fade at the bottom is to --ink2, the card\'s own ground, so the photograph\n   ends in the card rather than against a hard edge. */\n/* ⚠ width:100% is load-bearing. aspect-ratio + max-height on an auto-width block\n   makes Chrome SHRINK THE WIDTH to keep the ratio once the height cap bites — the\n   band came out 498px wide in an 832px card, a photograph with a gap beside it. A\n   definite width pins the box and lets the cap simply crop the height, which is all\n   it was ever for. */\n/* max-height 280 -> 460: Arnaud, 4 Oct 2026, on the Boot cupping photo: "too zoomed in".\n   At 280px a 3:2 frame in an 880px band kept barely half its height and cut the\n   students\' heads off. 460 keeps ~85% of it; a phone never reaches the cap. */\n.cardshot { width:calc(100% + 48px); aspect-ratio:16/9; max-height:460px; margin:-22px -24px 18px;\n  border-radius:10px 10px 0 0;\n  background-image:linear-gradient(180deg,rgba(255,255,255,0) 60%,var(--surface) 100%),var(--shot);\n  background-size:cover; background-position:var(--focal,center); background-repeat:no-repeat; }\n/* The places compared. The first table on this site, and it earns the form: five\n   long cards is five scrolls and no comparison, and what a reader is choosing\n   between here is when they can go, at what level, for how long and in which\n   language. Hairlines and mono headers, no zebra and no borders — the page\'s own\n   register. It scrolls inside its own box on a narrow screen so the page itself\n   never scrolls sideways, and tabindex+role make that box reachable by keyboard,\n   which a scrollable region has to be. */\n.cmp { overflow-x:auto; margin:0 0 26px; border-top:1px solid var(--line); }\n.cmp table { border-collapse:collapse; width:100%; font-size:13.5px; }\n.cmp th, .cmp td { text-align:left; vertical-align:top; padding:10px 18px 10px 0;\n  border-bottom:1px solid var(--line); }\n.cmp thead th { font-family:\'IBM Plex Mono\',monospace; font-size:10px; letter-spacing:.13em;\n  text-transform:uppercase; color:var(--muted); font-weight:400; padding-top:14px; }\n.cmp tbody th { font-weight:500; white-space:nowrap; }\n.cmp .c-season, .cmp .c-howlong, .cmp .c-tier { white-space:nowrap; }\n.cmp tbody th a { color:var(--sea); text-decoration:none; }\n.cmp tbody th a:hover { text-decoration:underline; }\n.cmp td { color:rgba(14,22,21,.72); }\n.cmp .gone { font-family:\'IBM Plex Mono\',monospace; font-size:9.5px; letter-spacing:.1em;\n  text-transform:uppercase; color:var(--muted); font-weight:400; margin-left:6px; }\n.cmp tbody tr:last-child th, .cmp tbody tr:last-child td { border-bottom:none; }\n/* Whose picture it is. Same words as the browse card, and the :empty rule keeps a\n   card with no photograph from printing a blank line. */\n.shotcredit { font-family:\'IBM Plex Mono\',monospace; font-size:10px; letter-spacing:.1em;\n  text-transform:uppercase; opacity:.5; margin:12px 0 0; }\n.shotcredit:empty { display:none; }\n.dwhere { font-size:17px; font-weight:500; color:var(--sea); line-height:1.3; margin:2px 0 10px; }\n.dwhere .in { font-size:13px; font-weight:400; opacity:.62; }\n.badge { display:inline-block; font-family:\'IBM Plex Mono\',monospace; font-size:11px; letter-spacing:.06em; border:1px solid rgba(14,22,21,.18); border-radius:99px; padding:3px 10px; margin:0 6px 6px 0; opacity:.85; }\n.dots { color:var(--sea); letter-spacing:3px; }\n.meta { font-size:13px; opacity:.6; }\nul.clean { list-style:none; } ul.clean li { padding:10px 0; border-bottom:1px solid var(--line); }\n.schoolshot { float:right; width:92px; height:92px; object-fit:cover; border-radius:10px;\n  border:1px solid var(--line); margin:2px 0 8px 14px; shape-outside:inset(0 round 10px); }\n@media (max-width:560px) { .schoolshot { width:66px; height:66px; margin-left:11px; } }\nul.clean li:last-child { border-bottom:none; }\n/* A school is a card, like a place (16 Sept 2026). One column, full spine, the same\n   ground and radius as a place card, so the two read as the same kind of thing. */\n/* ⚠ A CSS GRID item is NOT like a flex one: its default min-width is `auto`, which\n   resolves to its CONTENT\'s min-content size — so an implicit column sized `auto`\n   (the default) can grow past the container to fit one long unbroken word, pushing\n   the whole page into a horizontal scroll. An explicit minmax(0,1fr) track says the\n   column may shrink to 0 before it grows; min-width:0 on the item says the same for\n   the box itself. A documented, intermittent 12px overflow on this card (glass FAILs\n   on it some runs, PASSes on others — not reproducible on demand, consistent with a\n   font-swap-timing race, not a fixed piece of content) is the exact shape this fixes:\n   whatever the proximate cause on a given run, the grid can no longer grow past the\n   phone to accommodate it. overflow-wrap is the matching safety net on the card\n   itself — a last resort, only when a genuinely unbroken run of characters would\n   otherwise overflow; it does not touch how normal multi-word text wraps. */\nul.schools { list-style:none; display:grid; grid-template-columns:minmax(0,1fr); gap:14px; }\nli.school { background:var(--surface); border:1px solid var(--line); border-radius:10px; padding:22px 24px; min-width:0; overflow-wrap:anywhere; }\nli.school .stags { margin:0 0 10px; }\n.stag { display:inline-block; font-family:\'IBM Plex Mono\',monospace; font-size:10px; letter-spacing:.12em;\n  text-transform:uppercase; border:1px solid var(--line); border-radius:6px; padding:3px 9px; margin:0 6px 6px 0;\n  color:var(--muted); }\n.stag.gold { color:#ffffff; font-weight:600; border-color:transparent; background:linear-gradient(135deg,#4e7b78,#4e7b78); }\n.stag.ember { color:var(--ember); border-color:rgba(78,123,120,.45); }\n.stag.sea { color:var(--sea); border-color:rgba(78,123,120,.4); }\n.sname { font-family:\'Fraunces\',Georgia,serif; font-weight:400; font-size:24px; line-height:1.24; margin:2px 0 4px; }\n.scourse { font-size:15px; color:var(--sea); margin:0 0 14px; max-width:62ch; }\ndl.sfacts { display:grid; grid-template-columns:repeat(auto-fill,minmax(180px,1fr)); gap:10px 18px;\n  margin:0 0 16px; padding:14px 0; border-top:1px solid var(--line); border-bottom:1px solid var(--line); }\ndl.sfacts dt { font-family:\'IBM Plex Mono\',monospace; font-size:10px; letter-spacing:.12em; text-transform:uppercase; color:var(--faint); }\ndl.sfacts dd { font-size:14px; line-height:1.45; margin-top:3px; }\n.snote { font-size:12.5px; color:var(--muted); }\n.sblurb { font-size:15px; opacity:.82; max-width:62ch; }\n.sstand { font-size:14.5px; max-width:62ch; margin:0 0 10px; padding:10px 14px; border-radius:8px;\n  border-left:2px solid var(--ember); background:rgba(78,123,120,.06); }\n.steach { font-size:14px; line-height:1.55; max-width:62ch; margin:0 0 12px; }\n.steach .school-url { word-break:normal; white-space:nowrap; }\n.sfoot .school-url { word-break:normal; overflow-wrap:anywhere; }\n.steachlab { display:block; font-family:\'IBM Plex Mono\',monospace; font-size:10px; letter-spacing:.12em;\n  text-transform:uppercase; color:var(--faint); margin-bottom:3px; }\ndetails.smore { margin-top:12px; }\nli.school[data-cover] { padding:0 0 20px; overflow:hidden; }\n.prail > li.school { align-self:flex-start; }\nli.school[data-cover] > :not(.scover) { margin-left:22px; margin-right:22px; }\n.scover { position:relative; aspect-ratio:4/5; max-height:560px; width:100%; margin:0 0 16px; }\n.scover img { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; }\n.scover::after { content:""; position:absolute; inset:0; background:linear-gradient(180deg,rgba(14,22,21,0) 40%,rgba(14,22,21,.62) 68%,rgba(14,22,21,.96) 100%); }\n.scap { position:absolute; left:0; right:0; bottom:0; z-index:1; padding:0 22px 18px; }\n.scap .sname, .scap .sname a { color:#fff; }\n.scap .scourse { color:#fff; opacity:.85; margin:0; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }\n.scap .stag { background:rgba(14,22,21,.45); color:#fff; border-color:rgba(255,255,255,.5); }\nli.school .scourse { display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }\ndetails.sall .smh { font-family:\'IBM Plex Mono\',monospace; font-size:10px; letter-spacing:.12em; text-transform:uppercase; color:var(--faint); margin:18px 0 6px; font-weight:400; }\ndetails.sall > dl.sfacts { margin-top:12px; }\ndetails.smore > summary { cursor:pointer; list-style:none; font-family:\'IBM Plex Mono\',monospace; font-size:11px;\n  letter-spacing:.1em; text-transform:uppercase; color:var(--sea); }\ndetails.smore > summary::-webkit-details-marker { display:none; }\ndetails.smore > summary::before { content:"+ "; }\ndetails.smore[open] > summary::before { content:"− "; }\ndetails.smore > p { font-size:14.5px; opacity:.82; max-width:62ch; margin-top:10px; }\n.sfoot { display:flex; flex-wrap:wrap; align-items:center; gap:8px 20px; margin-top:16px; }\n.svisit { font-size:14px; }\n.sinterest { font-size:14px; color:var(--ember); }\n.srate { font-size:13px; color:var(--muted); }\n/* ── the top of a craft page: two taps, then the places ─────────────────────\n   "About this skill" opens a panel with no script at all (:target); "I\'m interested"\n   is taken over by skill-save.js / intent-capture.js and falls back to the note. */\n.hero-acts { display:flex; flex-wrap:wrap; gap:10px; margin-top:22px; }\n.hbtn { display:inline-flex; align-items:center; gap:.5em; font-family:\'IBM Plex Mono\',monospace; font-size:12.5px;\n  letter-spacing:.06em; color:var(--type); text-decoration:none; background:rgba(14,22,21,.04);\n  border:1px solid rgba(78,123,120,.5); border-radius:99px; padding:11px 22px; transition:border-color .2s,background .2s; }\n.hbtn:hover { border-color:var(--sea); background:rgba(78,123,120,.10); }\n.hbtn:focus-visible, .about-x:focus-visible, .sinterest:focus-visible, .pr-arrow:focus-visible { outline:2px solid var(--sea); outline-offset:3px; }\n.hbtn.go { color:#ffffff; font-weight:500; border-color:transparent; background:linear-gradient(135deg,var(--sea) 0%,var(--ember) 130%); }\n.hbtn.go:hover { filter:brightness(1.05); background:linear-gradient(135deg,var(--sea) 0%,var(--ember) 130%); }\n.about-pop { display:none; }\n.about-pop:target { display:flex; position:fixed; inset:0; z-index:2300; align-items:center; justify-content:center;\n  padding:22px; background:rgba(255,255,255,.78); -webkit-backdrop-filter:blur(3px); backdrop-filter:blur(3px); }\n.about-back { position:absolute; inset:0; }\n.about-card { position:relative; width:min(640px,100%); max-height:calc(100vh - 44px); overflow:auto; overscroll-behavior:contain; outline:none; background:var(--surface);\n  border:1px solid var(--line); border-radius:16px; padding:28px 26px 24px; box-shadow:0 30px 70px -20px rgba(0,0,0,.75); }\n.about-card h2 { font-size:28px; }\n.about-x { position:absolute; top:10px; right:12px; font-size:22px; line-height:1; text-decoration:none; color:var(--muted); padding:6px; }\n.about-x:hover { color:var(--type); }\n/* The place cards on a rail. The TRACK bleeds to the screen edge on a phone so the\n   next card peeks in; the cards keep their own padding so the scroll-snap lands\n   flush under the edge, not under the arrows. Two abreast on a desktop. The cards\n   themselves are untouched. */\n.prail-track { position:relative; margin:0 -24px; }\n.prail { padding:6px 24px 18px; scroll-padding-inline:24px; scroll-snap-type:x mandatory; align-items:stretch; }\n.prail > .card, .prail > li.school { flex:0 0 auto; width:min(86vw,420px); margin-bottom:0; scroll-snap-align:start; }\n/* ⭐ Arnaud, 4 Nov 2026: "same for the school in the place card, make another way of\n   swiping or seeing them that is direct when you click on the place" — the schools\n   of a town get the identical rail + arrows the places got, on the page the place\n   card\'s own "Learn more" door opens onto (schools_rail(), beside schools_list()).\n   ⚠ `ul.schools{display:grid}` is MORE specific than `.crail{display:flex}`\n   (type+class beats class alone), so grid would silently win the cascade and the\n   rail would never scroll — this re-asserts flex at a specificity that beats it\n   regardless of source order. One school needs no rail at all and keeps the full\n   width it already had (schools_rail() returns the plain list, untouched). */\nul.schools.crail { display:flex; }\n.prail.one > .card { width:100%; }\n@media (min-width:900px) { .prail-track { margin:0; } .prail { padding:6px 2px 18px; scroll-padding-inline:0; scroll-snap-type:x proximity; } }\n/* The swipe arrows: a visible pair at every width, not just a desktop pointer\'s\n   header row (see places_rail()). Disabled rather than hidden at each end of the\n   rail — a dimmed arrow says "no further", a vanished one reads as a glitch.\n   ⚠ NOT vertically centred on the card: a card\'s own body (facts, teachers, the\n   blurb, "what the course covers") routinely runs past a thousand pixels, so a\n   true 50% centre sits far below the fold and nobody sees it on the first screen.\n   A fixed offset near the top — inside the ribbon/heading band every card shares,\n   photographed or not — is visible the instant the card scrolls into view. */\n.pr-arrow { position:absolute; top:118px; z-index:4;\n  display:flex; align-items:center; justify-content:center; width:38px; height:38px;\n  border-radius:99px; border:1px solid rgba(14,22,21,.22); background:rgba(255,255,255,.74);\n  -webkit-backdrop-filter:blur(6px); backdrop-filter:blur(6px); color:var(--type);\n  font-size:19px; line-height:1; cursor:pointer; box-shadow:0 6px 18px rgba(0,0,0,.35);\n  transition:opacity .2s,border-color .2s,background .2s; }\n.pr-arrow:hover { border-color:rgba(78,123,120,.55); background:rgba(255,255,255,.9); }\n.pr-arrow[disabled] { opacity:.22; cursor:default; }\n.pr-prev { left:6px; } .pr-next { right:6px; }\n/* Desktop\'s rail has almost no inner gutter (2px, vs the phone\'s 24px scroll-padding),\n   so a 6px inset sits ON the heading. Push the arrow out into the .wrap\'s own margin\n   instead — the same bleed trick .cardshot already uses — clear of the card\'s text. */\n@media (min-width:900px) { .pr-prev { left:-19px; } .pr-next { right:-19px; } }\n@media (prefers-reduced-motion:reduce) { .pr-arrow { transition:none; } }\n/* On a phone the two taps share one row and the hero gives back what it can, so the\n   first place card is on the screen that opens. */\n@media (max-width:560px) { header.hero { padding-top:48px; padding-bottom:30px; } .hero-acts { gap:8px; margin-top:18px; }\n  .hbtn { padding:10px 16px; font-size:12px; } #other-places { padding-top:32px; } }\n.sread { font-family:\'IBM Plex Mono\',monospace; font-size:10px; letter-spacing:.08em; text-transform:uppercase; color:var(--faint); margin-top:12px; }\n@media (max-width:560px) { li.school { padding:18px 18px; } dl.sfacts { grid-template-columns:1fr 1fr; } }\n.school-url { font-size:13px; color:var(--sea); text-decoration:none; word-break:break-all; } .school-url:hover { text-decoration:underline; }\n.cta { display:inline-block; margin-top:18px; padding:13px 26px; border-radius:99px; text-decoration:none; color:var(--surface); font-size:14px; font-weight:400; background:linear-gradient(135deg,var(--sea) 0%,var(--ember) 130%); }\n.cta:hover { opacity:.92; }\n.grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(250px,1fr)); gap:12px; }\n.shots { display:grid; grid-template-columns:repeat(auto-fill,minmax(min(340px,100%),1fr)); gap:18px 14px; align-items:start; }\n.shots figure { margin:0; }\n.shots figure.wide { grid-column:1/-1; }\n.shots img { width:100%; height:auto; display:block; border-radius:10px; border:1px solid var(--line); background:var(--surface); }\n.shots figcaption { font-size:13px; opacity:.6; margin-top:8px; line-height:1.55; }\n.intent { border:1px solid var(--line); border-radius:12px; padding:20px 22px; background:rgba(14,22,21,.02); margin:18px 0 0; }\n.intent-q { font-size:15px; opacity:.82; margin-bottom:12px; max-width:56ch; }\n.intent-go { border:none; border-radius:99px; padding:11px 22px; font-size:14px; font-weight:500; color:#ffffff; cursor:pointer; background:linear-gradient(135deg,var(--sea) 0%,var(--ember) 130%); }\n.intent-go:hover { filter:brightness(1.05); } .intent-go:disabled { opacity:.5; cursor:default; }\n.intent-msg { font-size:13.5px; margin-top:10px; } .intent-msg.ok { color:var(--sea); } .intent-msg.err { color:#4e7b78; }\n.intent-fine { font-size:12px; opacity:.5; margin-top:8px; }\nfooter { padding:40px 0 60px; font-size:13px; color:rgba(14,22,21,.72); }\n.piccredit { font-family:\'IBM Plex Mono\',monospace; font-size:11px; letter-spacing:.04em;\n  color:rgba(14,22,21,.6); margin:0 0 14px; line-height:1.6; }\n.piccredit a { color:rgba(14,22,21,.72); }\nfooter a { color:var(--sea); }\n.cur-toggle { position:fixed; right:14px; bottom:14px; z-index:60; display:flex; align-items:center; gap:6px;\n  background:rgba(255,255,255,.92); backdrop-filter:blur(10px); border:1px solid var(--line); border-radius:99px; padding:5px 7px 5px 12px; box-shadow:0 8px 24px rgba(0,0,0,.4); }\n.cur-toggle .lab { font-family:\'IBM Plex Mono\',monospace; font-size:9.5px; letter-spacing:.12em; text-transform:uppercase; opacity:.5; }\n.cur-toggle button { font-family:\'IBM Plex Mono\',monospace; font-size:11px; color:var(--type); opacity:.6; background:none; border:none; cursor:pointer; border-radius:99px; padding:4px 9px; transition:all .18s; }\n.cur-toggle button:hover { opacity:1; }\n.cur-toggle button.on { opacity:1; background:linear-gradient(135deg,var(--sea),var(--ember) 130%); color:#ffffff; font-weight:500; }\n.price[data-amt] { cursor:default; }\n@media(max-width:560px) { .cur-toggle .lab { display:none; } .cur-toggle { right:10px; bottom:10px; } }\n')
ATLAS_CSS += "@media (max-width:480px){.brand{font-size:13px;letter-spacing:.12em;gap:8px}.brand-mark{width:18px;height:18px}}\n"

# What someone who knows the craft told us (expert_words_block), 22 Dec 2026.
# The page's own system only: white, ink, sea; Fraunces light for their words,
# Plex Mono for the ledger, Inter for our questions; hairlines, no tint, no gradient.
ATLAS_CSS += """
.xw { padding:8px 0 4px; }
.xw + .xw { margin-top:44px; padding-top:44px; border-top:1px solid var(--line); }
.xw-kicker { letter-spacing:.3em; }
.xw-pull { margin:20px 0 28px; }
.xw-pull::before { content:""; display:block; width:40px; height:1px; background:var(--sea); margin:0 0 22px; }
.xw-pull p { font-family:'Fraunces',Georgia,serif; font-weight:300; font-size:clamp(30px,5.6vw,46px);
  line-height:1.12; letter-spacing:-.01em; color:var(--type); max-width:20ch; text-wrap:balance; }
.xw-who { display:flex; align-items:center; gap:16px; margin:0 0 30px; }
.xw-face { width:72px; height:72px; object-fit:cover; border-radius:50%; border:1px solid var(--line); flex:0 0 auto; }
.xw-name { font-size:22px; margin:0 0 2px; line-height:1.2; }
.xw-role { font-size:14px; font-weight:400; color:var(--muted); line-height:1.5; max-width:56ch; }
.xw-qa { list-style:none; border-top:1px solid var(--line); }
.xw-item { display:grid; grid-template-columns:minmax(0,1fr); padding:22px 0 24px; border-bottom:1px solid var(--line); }
.xw-q { font-size:14px; font-weight:400; line-height:1.55; color:var(--muted); max-width:62ch; }
.xw-n { font-family:'IBM Plex Mono',monospace; font-size:12px; letter-spacing:.08em; color:var(--sea); margin-right:12px; }
.xw-ql { font-family:'IBM Plex Mono',monospace; font-size:10.5px; letter-spacing:.2em; text-transform:uppercase; color:var(--sea); margin-right:6px; }
.xw-a { margin:12px 0 0; max-width:58ch; }
.xw-a p { font-family:'Fraunces',Georgia,serif; font-weight:300; font-size:21px; line-height:1.45; color:var(--type); }
.xw-a--short p { font-size:clamp(26px,4.4vw,32px); line-height:1.2; }
.xw-foot { margin-top:20px; }
/* one answer of the expert's, directly under the places */
.xl { border-left:3px solid var(--sea); padding:4px 0 4px 20px; margin:28px 0 34px; max-width:62ch; }
.xl-k { font-size:14px; color:var(--muted); margin:0 0 8px; }
.xl blockquote { margin:0 0 10px; }
.xl blockquote p { font-family:'Fraunces',Georgia,serif; font-weight:300; font-size:clamp(21px,3.4vw,27px); line-height:1.35; color:var(--type); }
.xl-m { font-size:14px; color:var(--sea); }
#asked { scroll-margin-top:96px; }
@media (min-width:760px) {
  .xw-item { grid-template-columns:240px minmax(0,1fr); column-gap:36px; }
  .xw-q { font-size:13.5px; }
  .xw-q { grid-column:1; }
  .xw-a { grid-column:2; grid-row:1; margin-top:0; }
  .xw-n { display:block; margin:0 0 6px; }
}
@media (max-width:560px) { .xw-a p { font-size:19px; } .xw-who { margin-bottom:24px; } }
"""

def page(title, desc, canonical_path, body, breadcrumbs=None, jsonld=None,
         saveable=True, extra_head="", extra_scripts="", body_attrs=""):
    # A quiet way to tell me a sheet has gone stale. The subject carries the page
    # so a report is triaged before I open it — "something is wrong" with no URL
    # is unusable. mailto, not a form: no table, no policy, no moderation queue,
    # and it still works with JavaScript off.
    _clean = title.split(" — ")[0].replace("Learn ", "", 1)
    report_link = (
        '<p style="margin:0 0 14px"><a href="mailto:arnaudcallier@pm.me'
        '?subject=' + _q("Atlas — " + _clean) +
        '&amp;body=' + _q("What looked wrong:\n\n\n(page: " + SITE + canonical_path + ")") +
        '" style="color:var(--sea);text-decoration:none;border-bottom:1px solid rgba(78,123,120,.3)">'
        'Something here out of date? Tell me &mdash; corrections go straight to my inbox.</a></p>'
    )
    # The licensed picture this craft's card wears is credited here, because the card
    # itself no longer carries a credit (Arnaud, 22 Sept 2026) and a CC BY / BY-SA
    # picture may not be published with no attribution anywhere. Derived from the path,
    # so every craft page gets it without a caller having to remember.
    _cid = canonical_path.strip("/").split("/")[-1] if canonical_path.startswith("/atlas/") else ""
    pic_credit = craft_picture_credit(_cid)
    # A craft the Atlas does not show keeps its pages for anyone holding the link, and
    # asks not to be indexed: the same line a place stub carries. Craft page, place
    # pages and the generated in-depth page alike.
    _robots = ('\n<meta name="robots" content="noindex, follow">'
               if atlas_hub.craft_of(canonical_path) in HIDDEN else "")
    crumbs = ""
    if breadcrumbs:
        items = [{"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + u} for i, (n, u) in enumerate(breadcrumbs)]
        crumbs = '<script type="application/ld+json">%s</script>' % json.dumps(
            {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": items})
    extra = '<script type="application/ld+json">%s</script>' % json.dumps(jsonld) if jsonld else ""
    # NAV_AUTH_TOGGLE only swaps the HEADER pair. Every open craft sheet also closes
    # on a "Join the Circle" button, and a member reading it was still being asked to
    # join something they are already in — member-nav.js turns that one into "Your
    # portrait". It touches nothing else and no-ops for a visitor.
    tail = ['<script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2"></script>',
            '<script src="/js/supabase-config.js"></script>',
            '<script src="/js/member-nav.js" defer></script>',
            NAV_AUTH_TOGGLE]
    if saveable:
        tail.append(AUTH_SCRIPTS)
    tail.append('<script src="/js/intent-capture.js" defer></script>')
    # The comment box on each school. It no-ops on any page with no li[data-school],
    # so it costs a craft page nothing and only does work on a place page.
    tail.append('<script src="/js/school-note.js" defer></script>')
    if saveable:
        tail.append(SKILL_SAVE)
    if extra_scripts:
        tail.append(extra_scripts)
    tail_scripts = "\n".join(tail)
    fonts = (atlas_hub.LETTER_FONTS if extra_head else
             "https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,300..600&family=Inter:wght@300;400;500&family=IBM+Plex+Mono:wght@400;500&display=swap")
    _page_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{e(title)}</title>{_robots}
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{SITE}{canonical_path}">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{SITE}{canonical_path}">
<meta property="og:image" content="{SITE}/images/logo-et-full.png">
<meta property="og:site_name" content="EducatedTraveler">
<link rel="icon" type="image/svg+xml" href="/favicon.svg?v=2">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="{fonts}" rel="stylesheet">
{crumbs}{extra}
{ANALYTICS}{extra_head}
<link rel="stylesheet" href="/css/atlas.css">
</head>
<body{body_attrs}>
<nav class="top"><div class="wrap">
<a class="brand" href="/"><img class="brand-mark" src="/images/mark/spark.svg" width="22" height="22" alt="">EDUCATED TRAVELER</a>
<div class="links" aria-label="Site"><a href="/atlas/" class="here" aria-current="page">Atlas of Skills</a><a href="/collaborations">Collaborations</a><a href="/about">The Story</a></div>
{NAV_AUTH}
</div></nav>
{body}
{TRUST_HTML}
{tail_scripts}
<footer><div class="wrap">{pic_credit}{report_link}<p style="opacity:.82;margin:0 0 16px;max-width:60ch;line-height:1.7;">One page of a larger map. <a href="/atlas/" style="color:var(--sea);">Wander the rest of the Atlas</a> for the other crafts and where they're alive, and read <a href="/letters/" style="color:var(--sea);">Founder&#39;s Notes</a>. <a href="/circle" style="color:var(--sea);">The Circle</a> is the people who have told me which craft they want to learn; what it asks for decides which craft I open on the Atlas next, and which week I build. No week has been built that way yet. <a href="/circle" style="color:var(--sea);">Write me a note.</a></p><div class="et-foot-nav" style="display:flex;gap:20px;flex-wrap:wrap;font-family:'IBM Plex Mono',monospace;font-size:12px;letter-spacing:.06em;text-transform:uppercase;margin:0 0 16px;"><a href="/atlas/" style="color:var(--sea);text-decoration:none;">Atlas of Skills</a><a href="/letters/" style="color:var(--sea);text-decoration:none;">Founder&#39;s Notes</a><a href="/collaborations" style="color:var(--sea);text-decoration:none;">Collaborations</a><a href="/about" style="color:var(--sea);text-decoration:none;">Meet the founder of EducatedTraveler</a><a href="/circle" style="color:var(--sea);text-decoration:none;">The Circle</a><a href="/you" data-visitor-only style="color:var(--sea);text-decoration:none;">Already in? Sign in</a></div>EducatedTraveler — we connect you to the skill, the place, the person, and your people — then get out of the way. <a href="/#circle">Join the Circle</a>.<br><span style="opacity:.75">We use privacy-light, cookieless analytics — no personal data, no tracking cookies.</span></div></footer>
{CUR_TOGGLE}
<script>{RAIL_JS}</script>
<script>(function(){{var o=document.getElementById('about-open'),k=document.querySelector('.about-card');
var c=function(){{location.replace('#about-closed');if(o)o.focus();}};
var f=function(){{if(location.hash==='#about'&&k)setTimeout(function(){{k.focus();}},30);}};
window.addEventListener('hashchange',f);f();
document.addEventListener('keydown',function(e){{if(e.key==='Escape'&&location.hash==='#about')c();}});
document.querySelectorAll('.about-back,.about-x').forEach(function(a){{a.addEventListener('click',function(e){{e.preventDefault();c();}});}});}})();</script>
</body>
</html>"""
    # The blank-line credo belongs only where there IS a blank — the not-open sheets.
    _blank = ('<li><strong style="font-weight:500">An honest blank outranks a plausible name.</strong></li>'
              if 'class="notyet"' in body else '')
    return _page_html.replace("__BLANK_LI__", _blank)

def circle_cta(line):
    return (f'<p style="margin-top:8px;opacity:.78;max-width:60ch">{e(line)}</p>'
            '<a class="cta" href="/#circle">Tell us this pulls you — join the Circle</a>'
            '<p class="meta" style="margin-top:10px">Prices are a verified starting point — no checkout, no hard sell. We introduce; you decide.</p>')

def intent_form(source, discipline=None, place=None, label=None):
    """The note, on a craft or a place sheet.

    An empty shell on purpose: /js/intent-capture.js replaces what is inside it with
    the sheet, the signature and one button, and asks for the address afterwards in a
    dialog — the note first, the form never. What the page contributes is the craft
    and the place, through the data-* attributes, so the note already knows what it
    is about. What is written here is only what a reader whose scripts never arrived
    would see, and it has to reach me too: a mailto does, with nothing in the way.
    """
    data = f' data-discipline="{e(discipline)}"' if discipline else ""
    data += f' data-place="{e(place)}"' if place else ""
    data += f' data-label="{e(label)}"' if label else ""
    # id="letter" is the DOM id every "write me about this one" jump on the Atlas uses
    # (check-vocabulary §3). The "I'm interested" links fall back to it when no script
    # arrives: the tap then lands on the note, which is the same ask the long way.
    return (f'<form class="intent" id="letter"{data} data-source="{e(source)}">'
            '<p class="intent-q">Write me a note about this one &mdash; how you&#39;d love to learn '
            'it, and where.</p>'
            '<p class="intent-fine">If this box never loads, the same note reaches me at '
            '<a href="mailto:arnaudcallier@pm.me" style="color:var(--sea)">arnaudcallier@pm.me</a>.</p>'
            '</form>')



# The few rules a short sheet needs that the shared Atlas stylesheet doesn't carry:
# the state badge and the "most alive" line. The note's own button is drawn by
# /js/intent-capture.js, so there is no .btn here to keep in step with it.
SHORT_CSS = """
.notyet { display:inline-block; font-family:'IBM Plex Mono',monospace; font-size:11px; letter-spacing:.14em; text-transform:uppercase; color:var(--ember); border:1px solid rgba(78,123,120,.34); border-radius:99px; padding:4px 11px; }
.opensby { font-size:13.5px; opacity:.62; white-space:nowrap; }
@media (max-width:520px) { .opensby { display:block; margin-top:8px; white-space:normal; } }
.alive { font-size:15px; opacity:.82; margin-top:14px; }
.alive b { font-weight:500; opacity:1; }
.eyebrow { font-family:'IBM Plex Mono',monospace; font-size:11px; letter-spacing:.3em; text-transform:uppercase; color:var(--sea); }
.serif { font-family:'Fraunces',Georgia,serif; }
"""


def short_sheet(d, total):
    """A craft nobody has asked for yet: what it is, and the note box.

    Everything else — the places, the schools, the teachers, the credential, the
    prices, and since 1 Sep 2026 the place itself — is deliberately absent from
    this page and from its source.
    """
    # Arnaud, 1 Sep 2026: a locked craft says WHAT it is and nothing about WHERE.
    # This page used to name the strongest community and its country, which is the
    # single most valuable line of the research and was being given away on the one
    # page that exists because the research is not published yet.
    alive = ""
    return f"""<header class="hero"><div class="wrap">
<div class="mono"><a href="/atlas/" style="text-decoration:none">Atlas of Skills</a> / {e(CORES[d['category']][0])}</div>
<p style="margin:16px 0 0"><span class="notyet">Not open yet</span> <span class="opensby">&mdash; a note to Arnaud opens it</span></p>
<h1>{e(d['discipline'])}</h1>
<p class="lead">{e(d['blurb'])}</p>{alive}
</div></header>
<section><div class="wrap prose">
<div class="mono">Why there's nothing more on this page</div>
<h2 style="margin:6px 0 14px">The map grows where someone is actually going</h2>
<p style="opacity:.82;font-size:15px;max-width:62ch">That's all I'll put up for now. The rest of it — every place, the schools, the teachers, what the credential is actually worth — is researched and sitting in my files. I open a craft on the Atlas when a member writes to me about it &mdash; or, now and then, when one pulls at me hard enough that I go and check it myself.</p>
<p style="opacity:.82;font-size:15px;max-width:62ch;margin-top:14px">That isn't a tease. It's how I keep this honest: I publish a sheet when someone is genuinely going to use it, so I can check it properly before you read it, instead of checking {total} things badly.</p>
<p style="opacity:.82;font-size:15px;max-width:62ch;margin-top:14px">So the key to this one is a note, and the note comes to me — Arnaud. Not a form and not a team inbox: my own, and I'm the only one who reads it. Write it below and I'll answer you.</p>
</div></section>
{atlas_hub.note_section(
    "Write me a note about " + e(d["discipline"]) + ".",
    "A note to <b>Arnaud</b> &mdash; me &mdash; is what opens this craft. "
    "Not a form: it lands in my inbox and I read every one myself. Tell me why this one pulls at "
    "you, how you\'d want to learn it, and who you\'d want to be in it a year from now.",
    discipline=d["id"], label=d["discipline"])}
{related_block(d["id"])}"""


# Lets the next build recognise its own place stubs. Without it the preserve sweep
# treats all 310 of them as pages somebody else wrote, and the one warning that
# matters — a real hand-written sheet missing from the manifest — is buried.
STUB_MARK = "<!-- et:place-stub -->"


def dest_stub(dest_id, parent_id, parent_name, place, country):
    """A place page for a craft that isn't open yet.

    It carries no research — just a way back to the craft. It exists so that the
    375 place URLs already in inboxes, captions and search results keep landing
    somewhere true instead of 404ing.
    """
    url = f"/atlas/{parent_id}"
    return f"""<!DOCTYPE html>
<html lang="en">
{STUB_MARK}
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{e(parent_name)} in {e(place)} — EducatedTraveler</title>
<meta name="robots" content="noindex, follow">
<link rel="canonical" href="{SITE}{url}">
<meta http-equiv="refresh" content="0; url={url}">
<script>window.location.replace({json.dumps(url)});</script>
</head>
<body style="background:#ffffff;color:#0e1615;font-family:system-ui,sans-serif;padding:40px">
<p>{e(parent_name)} isn't open on the Atlas yet, so there's no sheet for {e(place)}, {e(country)} — a note to me, Arnaud, is what opens it.</p>
<p><a href="{url}" style="color:#4e7b78">Go to {e(parent_name)} &rarr;</a></p>
</body>
</html>"""


def ceiling_line(x, d=None):
    if is_closed(x):
        return ""          # "how far can you get" has no answer where nothing is taught
    c = x.get("ceiling") or (d.get("ceiling") if d else None)
    if c:
        return f'<p style="opacity:.82;font-size:15px;margin:14px 0 0;max-width:62ch"><strong style="font-weight:500">What you can realistically reach:</strong> {e(c)}</p>'
    if x.get("level"):
        return f'<p class="meta" style="margin:14px 0 0">Honest level: {e(x["level"])} — ask the school exactly how far that goes in the time you have.</p>'
    return ""

def room_block(x, d=None):
    r = x.get("room") or (d.get("room") if d else None) or {}
    items = []
    if r.get("ratio"): items.append(f'<li><strong style="font-weight:500">Group</strong> — {e(r["ratio"])}</li>')
    if r.get("day"):   items.append(f'<li><strong style="font-weight:500">A normal day</strong> — {e(r["day"])}</li>')
    if r.get("who"):   items.append(f'<li><strong style="font-weight:500">Who comes</strong> — {e(r["who"])}</li>')
    # What is beside the room and not in the course. Added 11 Sep 2026 for Chiang Mai:
    # the Old Medicine Hospital school told us its founder's last personal student
    # still practises in the clinic next door. That is a real reason to go and it is
    # not a class, so it cannot be a schoolsInfo row — it would inflate the school
    # count the same school had just asked us to correct.
    if r.get("nearby"): items.append(f'<li><strong style="font-weight:500">Next door</strong> — {e(r["nearby"])}</li>')
    if not items:
        return ""
    return ('<section><div class="wrap"><div class="mono">What the days are like</div>'
            f'<h2>The room</h2><ul class="clean" style="font-size:14.5px">{"".join(items)}</ul>'
            '<p class="meta" style="margin-top:10px">This describes the craft as it is taught here, '
            'not one school — we hold it for the town rather than per room. Want the rest for the one '
            'you pick, first hour to last? Ask them; a serious school answers in two minutes.</p>'
            '</div></section>')

# ── a school's photograph, used where the page is standing on that school's place ──
# The pictures belong to ONE school in ONE place. So they may only ever appear on a
# surface that is already talking about that place: the school's own row, and a card
# at the moment it is standing on that destination. Kitesurfing's featured place is
# Maui and the photographs are from Tarifa — put them on the craft card as it rests
# and the page shows Tarifa's water under the word Maui, which is the same species of
# lie as composing a place sentence. Hence per-destination, never per-craft.
#
# `card` and `thumb` name which frame does which job; both fall back to the first
# picture, so a school that sends photographs and picks nothing still works.
def school_shot(x, key):
    """(src, credit, focal) for the first school at this destination with photographs.

    ⚠ `credit` carries the relationship when there is one. A photograph from a school we
    are in business with is the relationship appearing on a surface, and the disclosure
    is keyed to the RELATIONSHIP, not to the layout — the craft sheet and the place page
    print it in full, but a browse card has no room for a paragraph and would otherwise
    wear our own partner's picture saying nothing. Four words in the credit line is what
    that surface can afford, and check 14 refuses the build without them.

    `focal` is an optional CSS background-position for the card band — the photograph is
    cropped to 16/9 there, and a frame whose subject sits high loses it to a centre crop
    (Matos Tarifa's jump lost the rider's head). Absent on a photograph that centres
    well, which is most of them.
    """
    for s_ in x.get("schoolsInfo") or []:
        ph = s_.get("photos") or {}
        items = ph.get("items") or []
        if not items:
            continue
        # photos.onCard = false: on the school's row and its place page, on no card.
        # The ruling and its two guards are beside CRAFT_IMAGES, near the top.
        if ph.get("onCard") is False:
            continue
        src = (ph.get(key) or "").strip() or items[0]["src"]
        if src not in {i["src"] for i in items}:
            raise SystemExit(f'build-atlas-pages: {s_["name"]!r} names a photos.{key} that is '
                             f'not one of its own pictures: {src}')
        # The card carries this inside an unquoted CSS url(), which is what keeps the
        # one line that writes it down to a single kind of quote. So the characters
        # that would end the url() early, or the attribute around it, stop the build
        # here rather than silently breaking one card's background in the browser.
        if any(ch in src for ch in "()\'\" ,\\") or src.strip() != src:
            raise SystemExit(f'build-atlas-pages: {src!r} is not safe in an unquoted CSS '
                             "url(). Rename the file without brackets, quotes or spaces.")
        focal = (ph.get("focal") or "").strip()
        # It goes into a style attribute next to a url(); the same characters that
        # would end that attribute early stop the build here rather than breaking one
        # card's crop in a browser nobody is looking at.
        if focal and not re.fullmatch(r"[a-z0-9 .%]+", focal):
            raise SystemExit(f'build-atlas-pages: {s_["name"]!r} has a photos.focal of '
                             f'{focal!r}. Only a plain CSS position is allowed here '
                             '(e.g. "50% 22%", "center", "left top").')
        credit = s_["name"] + (" · we work together" if s_.get("etRelationship") else "")
        return src, credit, focal
    return "", "", ""


# ── photographs a school sent us, credited to it ──────────────────────────
# The wave-one and wave-two letters asked every school two things: is this page
# right, and do you have footage. Matos Tarifa answered both on 4 September 2026.
# Publishing what a school sends creates an obvious hazard — the page starts to
# look like a favour returned — so the block says the opposite out loud, in the
# same words the email used: sending pictures does not move a school up the page.
# It is also an open offer, printed where the other schools on the page can read
# it, which is what keeps this a record rather than a shop window.
#
# The pictures hang off the SCHOOL, never off the place, so the credit cannot
# drift onto somebody else's work when a destination is re-sorted.
def photo_block(x, only=None):
    """Photographs supplied by the schools here, credited to each.

    `only` renders one school's set, unwrapped, for its own card. Arnaud, 15 September
    2026: the page was naming the same school twice — once as a card and again as a
    section headed "What a lesson here looks like". The pictures belong to the school,
    so they go behind its click with everything else that is its own.
    """
    _asked_ix = set()
    blocks = []
    for s_ in (([only] if only else []) or x.get("schoolsInfo") or []):
        ph = s_.get("photos") or {}
        items = ph.get("items") or []
        if not items:
            continue
        figs = ""
        for im in items:
            # A caption is optional. A file that is not there, and alt text that is
            # not written, are both build stoppers: a broken image on a page whose
            # whole claim is that it was checked by hand is worse than no picture.
            f = ROOT / "website" / im["src"].lstrip("/")
            if not f.exists():
                raise SystemExit(f'build-atlas-pages: {s_["name"]!r} lists a photograph '
                                 f'that is not in the repo: {im["src"]}')
            if not (im.get("alt") or "").strip():
                raise SystemExit(f'build-atlas-pages: {im["src"]} has no alt text. Someone '
                                 "reading this page with their eyes shut gets nothing. "
                                 "Describe what is in the frame.")
            cls = ' class="wide"' if im.get("wide") else ""
            cap = (f'<figcaption>{e(im["caption"])}</figcaption>'
                   if im.get("caption") else "")
            figs += (f'<figure{cls}><img src="{e(im["src"])}" alt="{e(im["alt"])}" '
                     f'width="{int(im["w"])}" height="{int(im["h"])}" loading="lazy" '
                     f'decoding="async">{cap}</figure>')
        name = e(s_["name"])
        credit = (f'<a class="school-url" rel="nofollow noopener" target="_blank" '
                  f'href="{e(s_["url"])}">{name}</a>') if s_.get("url") else name
        # A school is an address; a person answered it. `by` names whoever actually
        # sent the pictures, in the form they signed themselves — no surname we were
        # not given, no initial we invented. Present but blank is a mistake, not a
        # choice, so it stops the build rather than printing "sent by ,".
        if "by" in ph and not (ph.get("by") or "").strip():
            raise SystemExit(f'build-atlas-pages: {s_["name"]!r} has an empty photo credit. '
                             "Name the person who sent them, or drop the field.")
        # HOW WE CAME BY THEM, and this is not a detail. Two schools attached files to a
        # reply; a third wrote "you can take pictures by website" and pointed at its own
        # gallery. "Sent these" is true of the first two and false of the third, and a
        # page whose whole claim is that it was checked by hand cannot print a false
        # sentence about its own provenance to save a branch. `source: "site"` says what
        # actually happened. Anything else stops the build rather than guessing.
        src_kind = (ph.get("source") or "sent").strip()
        # "asked" (8 Dec 2026, École V): the school's own website photographs, credited to it,
        # while the question "may we use them?" is still unanswered. "site" would print
        # "gave me permission", which is not true yet. When the school says yes, the data
        # changes to "site"; if it says no, the pictures come down.
        _asked = src_kind == "asked"
        if _asked:
            src_kind = "site"
        # "student" (4 Nov 2026): somebody who learnt here took them and sent them to me.
        # `by` is then the student, never the school, and `given` is the day they reached me,
        # NOT the day they were taken (Alix's were from a class a year earlier), so the credit
        # says "sent to me" and never dates the visit.
        if src_kind not in ("sent", "site", "student"):
            raise SystemExit(f'build-atlas-pages: {s_["name"]!r} has photos.source '
                             f'{src_kind!r}. It is "sent" (the school attached them) or '
                             '"site" (the school gave permission to use its own site\'s).')
        if src_kind == "student" and not (ph.get("by") or "").strip():
            raise SystemExit(f'build-atlas-pages: {s_["name"]!r} has student photographs '
                             "with no `by`. Name the student who took them.")
        got = (f"{name} sent these when I wrote to ask whether this page described the "
               "school correctly."
               if src_kind == "sent" else
               f"{e(ph.get('by', ''))} learnt here, took these on the day and sent them to me "
               "for this page."
               if src_kind == "student" else
               f"{name} gave me permission to use the photographs on its own website when "
               "I wrote to ask whether this page described the school correctly.")
        by = (f', {"sent by" if src_kind == "sent" else "permission given by"} '
              f'{e(ph["by"])}') if ph.get("by") and src_kind != "student" else ""
        whose = ("They are her photographs, not the school's, and credited to her"
                 if src_kind == "student" else
                 "They are the school's own photographs, published with its permission and "
                 "credited to it")
        if _asked:
            got = (f"These are {name}'s own photographs, from its website. I have asked the "
                   "school whether I may show them here; if it says no, they come down.")
            whose = "They are the school's photographs, credited to it"
            _asked_ix.add(len(blocks))
        credit_line = (f'{e(ph["by"])} at {credit}' if src_kind == "student" else f'{credit}{by}')
        given = ((f', sent to me {e(pretty_date(ph["given"]))}' if src_kind == "student"
                  else f', {e(pretty_date(ph["given"]))}') if ph.get("given") else "")
        blocks.append(
            f'<div class="mono" style="margin-top:14px">{ {"sent": "Sent by the school", "site": "Published by the school", "student": "Taken by a student"}[src_kind] }</div>'
            + ("" if only else '<h2>What a lesson here looks like</h2>')
            + f'<p class="meta" style="margin:8px 0 18px;max-width:62ch">{got} {whose} — and '
            "they do not move it up the page: where it sits was decided from its own course "
            + ("pages. " if src_kind == "student" else "pages, before I wrote. ")
            + "Any school on this page can have the same space, on the same terms.</p>"
            f'<div class="shots">{figs}</div>'
            f'<p class="meta" style="margin-top:14px">Photographs: {credit_line}{given}. '
            + ("Used with her permission; all rights remain hers.</p>" if src_kind == "student"
               else "Used with permission; all rights remain theirs.</p>"))
    for _i in _asked_ix:
        blocks[_i] = (blocks[_i].replace("Used with permission; all rights remain theirs.",
                                         "All rights remain theirs.")
                                .replace("pages, before I wrote. ", "pages. "))
    if not blocks:
        return ""
    if only:
        return "".join(blocks)
    return "".join(f'<section><div class="wrap">{b}</div></section>' for b in blocks)


def craft_depth(d):
    """The craft itself, past the one-line lead — what a trip can honestly give you,
    and what the days are actually like.

    A craft page led with a sentence and then went straight to the places, so the
    only in-depth reading on the Atlas was buried one click further down, on a place
    sheet (Arnaud, 2026-08-25: "I don't see the in-depth description"). This is the
    craft-level research we already hold, at the level it was written for. It sits
    BELOW the places on purpose: where the craft is most alive stays the point of
    the page, and this is what you read once that has pulled you.

    Renders only from rows that exist. 12 of the 34 open crafts carry it today; the
    rest get no section and no link to one, rather than a heading over a blank.
    """
    ceiling, room = d.get("ceiling"), d.get("room") or {}
    lad = SKILL_LADDERS.get(d["id"])
    if not ceiling and not room and not lad:
        return ""
    out = ('<section id="in-depth"><div class="wrap prose">'
           '<div class="mono">If this one pulls you</div>'
           f'<h2>{e(d["discipline"])} &mdash; the overall</h2>')
    if ceiling:
        out += ('<p style="opacity:.82;font-size:15px;margin-bottom:16px">'
                '<strong style="font-weight:500">What you can realistically reach:</strong> '
                f'{e(ceiling)}</p>')
    rows = [(lbl, room[k]) for k, lbl in
            (("ratio", "Group"), ("day", "A normal day"), ("who", "Who comes")) if room.get(k)]
    if rows:
        out += ('<ul class="clean" style="font-size:14.5px">'
                + "".join(f'<li><strong style="font-weight:500">{lbl}</strong> — {e(v)}</li>'
                          for lbl, v in rows) + "</ul>")
    out += atlas_hub.ladder_html(lad)
    return out + ('<p class="meta" style="margin-top:12px">This is the craft, not one school\'s '
                  'version of it. What each place does with it is on that place\'s own sheet.</p>'
                  "</div></section>")


def in_depth_preserved(d):
    """The essay, on a page of its own.

    Arnaud, 2026-09-11, on /atlas/modern-new-technique-cuisine: "this is an in-depth
    analyse of the skill. That should be on another page… not on the landing page after
    clicking on the skill card." And 2026-10-07, on the eight sheets still drawn by hand:
    "make sure all the skills card look like the new update… you can add link for a more
    in depth but in a separate page." So a hand-written essay moves WHOLE to
    <craft>-in-depth.html (preserved, never regenerated), the craft page is drawn here
    like every other, and these two doors are the way between them. Keyed on the file
    being in `preserve`, so there is no door to a page that does not exist.
    """
    return f'{d["id"]}-in-depth.html' in PRESERVE


def in_depth_generated_body(d):
    """What a craft page used to print BELOW its places, on a page of its own.

    Arnaud, 4 Nov 2026: "when they click on the skills it should directly show them
    the card with the different places… then if they want to read about the skill
    they can click on something and it pops up, then an in depth if they want to
    dive deeper." So the overall and the long read leave the craft page for
    <craft>-in-depth.html — the same two functions, in the same order, nothing
    composed. The sweep and the catalogued places are record, not reading: they stay
    on the craft page, folded, under the places, for every craft alike. A craft with
    nothing written gets no page and no door, exactly as craft_depth() prints no
    heading over a blank. A craft whose essay is hand-written keeps that page and
    gets nothing generated over it.
    """
    if in_depth_preserved(d):
        return ""
    return craft_depth(d) + in_depth_block(d)


def in_depth_page(d):
    """Is there a page behind the door — hand-written or generated."""
    return in_depth_preserved(d) or bool(in_depth_generated_body(d))


def overall_on_page(d):
    """For a craft whose essay is hand-written, the overall stays on the craft page,
    under the door, where it always was: the preserved page is never regenerated and
    cannot take it, and a block printed nowhere is a block lost."""
    if not in_depth_preserved(d):
        return ""
    return craft_depth(d) + in_depth_block(d)


def about_panel(d):
    """'About this skill': the intro, the credential, what to hold before going aboard
    and the sibling line — everything that used to stand between the title and the
    places — in a panel that opens on a tap.

    No script: the link targets #about, :target draws it as an overlay, and the two
    close links target an id nothing carries, so they close it without scrolling the
    page. The text stays in the HTML for a search engine and for a reader whose
    scripts never arrived. Returns (link, panel); both empty when nothing is written.
    """
    cred = (f'<p class="meta" style="margin-top:10px">Gold credential: <strong style="opacity:.9">'
            f'{e(d.get("goldCredential", ""))}</strong>'
            f'{" · " + e(d["certBody"]) if d.get("certBody") else ""}</p>'
            if d.get("goldCredential") else "")
    inner = craft_intro(d) + cred + before_aboard_block(d) + sibling_line(d)
    if not inner.strip():
        return "", ""
    link = '<a class="hbtn" href="#about" id="about-open">About this skill</a>'
    panel = ('<div class="about-pop" id="about" role="dialog" aria-modal="true" aria-labelledby="about-h">'
             '<a class="about-back" href="#about-closed" aria-label="Close"></a>'
             '<div class="about-card" tabindex="-1">'
             '<a class="about-x" href="#about-closed" aria-label="Close">&times;</a>'
             '<div class="mono">About this skill</div>'
             f'<h2 id="about-h" style="margin:6px 0 4px">{e(d["discipline"])}</h2>'
             f'{inner}</div></div>')
    return link, panel


def interest_link(d):
    """One tap. skill-save.js takes it over for a Circle member (save to the profile)
    and opens the address dialog for everyone else; with no script it is a jump to
    the note at the foot of the places, which is the same ask the long way."""
    return (f'<a class="hbtn go" href="#letter" data-save-skill data-interest '
            f'data-skill-id="{e(d["id"])}" data-skill-name="{e(d["discipline"])}">'
            "I&rsquo;m interested</a>")


def place_about_panel(d, x):
    """'About this place': the craft's history and the town's own paragraph — the two
    long reads a place page used to print before a single school — in the same
    no-script pop-up as about_panel() on the craft page.

    Arnaud, 4 Nov 2026, on clicking a place card's own written line: "should be
    direct the school card, no big writing! The big writing come when if people
    want to learn more about it." Same law as the craft page, one tap later: the
    hero stays thin (title, the one-line why, the closure note if any), the schools
    are the next thing on the page, and the prose is a tap away, not a scroll past.
    """
    inner = craft_intro(d) + place_intro(x)
    if not inner.strip():
        return "", ""
    link = '<a class="hbtn" href="#about" id="about-open">About this place</a>'
    panel = ('<div class="about-pop" id="about" role="dialog" aria-modal="true" aria-labelledby="about-h">'
             '<a class="about-back" href="#about-closed" aria-label="Close"></a>'
             '<div class="about-card" tabindex="-1">'
             '<a class="about-x" href="#about-closed" aria-label="Close">&times;</a>'
             '<div class="mono">About this place</div>'
             f'<h2 id="about-h" style="margin:6px 0 4px">{e(x["place"])}, {e(x["country"])}</h2>'
             f'{inner}</div></div>')
    return link, panel


def place_interest_link(x):
    """One tap, on a place page, with no school chosen yet. The same dialog the
    school cards open (data-interest, read by intent-capture.js's wireInterestLinks()
    off the note form's own data-* — this link is not inside any li[data-school], so
    the tap carries the craft and the place and no school). Arnaud, 4 Nov 2026:
    "I'm interested about this should appear always with the skill or the place or
    the school." A closed place has no course to want; it stays off that page."""
    if is_closed(x):
        return ""
    return '<a class="hbtn go" href="#letter" data-interest>I&rsquo;m interested</a>'


def places_rail(d, cards, n):
    """The place cards as a swipe rail — the first thing on the page after the title.

    Same cards, same order (community strength, best place first). Arnaud, 4 Nov 2026:
    "make it so people can see they can swap in horizontally… add some arrows on the
    right left." On a phone the next card already peeks in from the edge; the arrows
    sit ON the track itself, at every width, so a thumb sees the signal where it
    already is — the related-crafts rail's header pair stays desktop-only by design,
    and is a different rail. `data-cr` is the hook atlas_hub.RAIL_JS already reads
    (drag, snap, the disabled arrow at each end), so no script change: there is only
    ever one `data-cr` pair inside this wrap, never a second.
    """
    arrows = ('<button type="button" class="pr-arrow pr-prev" data-cr="prev" aria-label="Previous place">&#8249;</button>'
              '<button type="button" class="pr-arrow pr-next" data-cr="next" aria-label="Next place">&#8250;</button>'
              ) if n > 1 else ""
    return ('<div class="crail-wrap"><div class="crail-head"><div>'
            '<div class="mono">Ordered by community strength — not by who pays</div>'
            '<h2>Where the community gathers</h2></div></div>'
            f'<div class="prail-track"><div class="crail prail{" one" if n == 1 else ""}">{cards}</div>{arrows}</div></div>')


def compare_fold(d):
    """The places table, folded under the rail. It still compares (check 18 reads it
    there); it just no longer stands in front of the cards."""
    table = atlas_hub.places_table(d)
    if not table:
        return ""
    return ('<details class="fold"><summary>'
            '<span class="mono" style="color:var(--sea)">Side by side</span>'
            '<h2 style="margin:6px 0 0;font-size:20px">Compare the places</h2>'
            f'</summary><div class="foldbody">{table}</div></details>')


def before_aboard_block(d):
    """Craft card: the few things to hold before going aboard, then the door to the in-depth page."""
    ba = d.get("beforeAboard")
    if not ba:
        return ""
    lis = "".join(f'<li style="margin:6px 0"><strong style="font-weight:500">{e(a)}.</strong> '
                  f'<span style="opacity:.82">{e(t)}</span></li>' for a, t in ba["items"])
    door = (f'<a href="/atlas/{d["id"]}-in-depth#need" style="text-decoration:none;font-size:14px;'
            f'color:var(--sea);border-bottom:1px solid rgba(78,123,120,.32);padding-bottom:2px">'
            f'{e(ba["door"])} &rarr;</a>') if in_depth_preserved(d) and ba.get("door") else ""
    return (f'<div style="margin-top:20px;max-width:62ch"><div class="mono">{e(ba["heading"])}</div>'
            f'<ul style="margin:8px 0 10px;padding-left:18px;font-size:15px;line-height:1.5">{lis}</ul>{door}</div>')


def in_depth_page_door(d):
    """After the places: the one door down. Its line says what is actually behind it —
    the hand-written essay's promise for a hand-written page, and for a generated one
    only the blocks that page holds, so the door never promises a history nobody wrote."""
    if not in_depth_page(d):
        return ""
    if in_depth_preserved(d):
        sub = ('Its history, what nobody tells you, what is true and what is sold, what to read '
               'next, and how we checked it. A page of its own.')
    else:
        parts = []
        if craft_depth(d):
            parts.append("what a trip can give you, and what the days are like")
        if in_depth_block(d):
            parts.append("the craft at length")
        sub = parts[0][0].upper() + parts[0][1:] + "".join(" · " + p for p in parts[1:]) + ". A page of its own."
    return ('<section><div class="wrap prose"><div class="mono">If this one pulls you</div>'
            f'<h2><a href="/atlas/{d["id"]}-in-depth" style="text-decoration:none">'
            f'{e(d["discipline"])} in depth &rarr;</a></h2>'
            f'<p class="meta" style="margin-top:8px">{e(sub)}</p>'
            '</div></section>')


def credential_section(d, x=None):
    # goldCredential is a CRAFT field printed on every destination page of that craft,
    # so a page where nothing is taught must not print "what you walk away with".
    if x is not None and is_closed(x):
        return ""
    if not d.get("goldCredential"):
        return ""
    # ⚠ 25 Dec 2026: on a PLACE page this block read as what the school on that page
    # gives. A school that teaches WSET Level 2 found "Level 4 Diploma" under "What you
    # walk away with" on its own page, and wrote to say so. The craft's top credential
    # stays on the place page, named as the top of the craft; what a school gives is on
    # its own card ("You leave with"), and the block says so where a card carries it.
    # A craft whose line starts "None" claims nothing, so it keeps the old heading.
    if x is None or d["goldCredential"].lstrip().lower().startswith("none"):
        label, head, here = "What you walk away with", "The credential that counts here", ""
    else:
        label, head = "The top of this craft", "The credential that counts most"
        here = ('<p class="meta" style="margin-top:10px">This is the top of the craft, not a '
                'description of the courses on this page. What you leave with is on a '
                'school\u2019s card, above, where the school states it.</p>'
                if any((s_.get("facts") or {}).get("credential") for s_ in x.get("schoolsInfo") or [])
                else "")
    body = (f'<p style="opacity:.82;font-size:15px;max-width:62ch"><strong style="font-weight:500">{e(d["goldCredential"])}</strong>'
            + (f' · Certifying body: {e(d["certBody"])}' if d.get("certBody") else "") + '</p>' + here +
            '<p class="meta" style="margin-top:10px">That is the one an outside body sets and marks, '
            'which is what separates it from a certificate a school prints itself \u2014 that proves you '
            'attended. We name which of the two a course actually gives you; ask the school the same '
            'question before you pay, and judge the answer yourself.</p>')
    return f'<section><div class="wrap prose"><div class="mono">{label}</div><h2>{head}</h2>{body}</div></section>'

def coverage_block(d, x):
    """What each course here says it covers, against the craft's ladder.

    Under the credential, which answers the other half of the same question: that one
    says what you walk away holding, this one says what you would actually do. A place
    with no coverage read yet shows nothing — the same rule as the Measure, because a
    heading over an empty list is a promise the page has not kept.

    ⛔ The order is the order the schools are already listed in, and there is no total
    and no comparison between them. Sorting these by how many ticks each has is the one
    edit that would turn a record into a ranking.
    """
    if is_closed(x):
        return ""
    lad = SKILL_LADDERS.get(d["id"])
    covs = (COURSE_COVERAGE.get(d["id"], {}) or {}).get(x["place"], {})
    if not lad or not covs:
        return ""
    blocks = ""
    for s in x.get("schoolsInfo") or []:
        cov = covs.get(s["name"])
        if cov:
            blocks += atlas_hub.coverage_html(cov, lad, s["name"])
    if not blocks:
        return ""
    n_read, n_all = len(covs), len(x.get("schoolsInfo") or [])
    rest = ("" if n_read >= n_all else
            f' The other {atlas_hub.num_word(n_all - n_read)} '
            f'{"school on this page" if n_all - n_read == 1 else "schools on this page"} had '
            'nothing we could read on the day we looked, so nothing is said about them here.')
    return ('<section><div class="wrap prose">'
            '<div class="mono">What you would actually do</div>'
            '<h2>What these schools teach</h2>'
            f'<p class="meta" style="margin-bottom:16px">Read off each school\'s own pages '
            f'against {e(lad["standard"])} &mdash; not our list, and not a score. '
            '<strong style="font-weight:500">A school that publishes its syllabus in detail '
            'looks fuller here than one that does not, and that is a fact about their website '
            'rather than their teaching.</strong> A short course is not a worse course, so '
            f'every empty circle says which kind of empty it is. Nobody of ours has been, so '
            f'all of this is what they publish, not what we watched happen.{rest}</p>'
            f'{atlas_hub.ladder_html(lad, compact=True)}'
            '<p class="meta" style="margin:18px 0 14px">And here is who says they teach '
            'which:</p>'
            f'{blocks}</div></section>')


COMMUNITY_TIER = {
    "Legendary":  ("#4e7b78", "Legendary living community"),
    "Thriving":   ("#a3cdc9", "Thriving living community"),
    "Strong":     ("rgba(14,22,21,.72)", "Strong living community"),
    "Growing":    ("rgba(14,22,21,.72)", "Growing community"),
    "Hidden-gem": ("rgba(14,22,21,.72)", "Hidden-gem community"),
    # the closed cell — see is_closed(). Not a weak community: no community.
    "Gone":       ("rgba(14,22,21,.6)", "The community is gone"),
}

# ── what the dots mean, in this town, in words ────────────────────────────
# Arnaud, 10 September 2026: "I would like to have a small paragraph for each school
# explaining is the community their is strong."
#
# The five dots and a one-word label — LEGENDARY, THRIVING, STRONG — have sat on every
# place card since the Atlas began with NOTHING UNDER THEM. A reader met "●●●●● LEGENDARY
# COMMUNITY" and had to take it on faith, which is the one thing this map asks nobody to
# do. The `why` underneath is a reason to GO; it is not an account of who is already there.
#
# ⛔ THIS PARAGRAPH DESCRIBES, IT DOES NOT GRADE. It says what the record already holds
# about the town and what that rests on — a body, a season, a fleet, a market, a school
# count — and where the record holds nothing it says so. A second verdict in different
# words is exactly the "two meanings behind one mark" the Measure's own migration note
# warns about, and it would be a grade nobody signed.
#
# ⚠ Kept in the manifest rather than repertoire.js, beside sayLines and learnLines, for
# the reason those are: a new per-destination field in repertoire.js is silently dropped
# by atlas-index-shim.js unless it is added to that whitelist too.
COMMUNITY_LINES = MANIFEST.get("communityLines", {})


def community_line(x):
    """The paragraph under the dots. Silent when nothing has been written for a place —
    an absence is honest and a filler sentence is not."""
    t = (COMMUNITY_LINES.get(x["id"]) or "").strip()
    if not t:
        return ""
    return (f'<p style="margin:0 0 12px;font-size:14.5px;line-height:1.6;color:var(--muted);'
            f'max-width:62ch">{t}</p>')


def _shared_run(a, b, n=8):
    """The longest run of words two sentences share, if it reaches n. Words only — the
    punctuation and the capital letter are what a copy-paste changes first."""
    wa = re.findall(r"[a-z0-9']+", (a or "").lower())
    wb = set(tuple(w) for w in _windows(re.findall(r"[a-z0-9']+", (b or "").lower()), n))
    for w in _windows(wa, n):
        if tuple(w) in wb:
            return " ".join(w)
    return ""


def _windows(words, n):
    return [words[i:i + n] for i in range(len(words) - n + 1)] if len(words) >= n else []


# The two paragraphs sit four lines apart and answer different questions, so a run of
# eight words in both means one of them was written by copying the other. The first draft
# of these did exactly that on all five places, and it reads as padding on a card whose
# whole argument is that nothing here is padding.
for _dd in DISC:
    for _x in _dd["destinations"]:
        _cl = (MANIFEST.get("communityLines", {}).get(_x["id"]) or "").strip()
        if not _cl:
            continue
        _run = _shared_run(_cl, _x.get("why"))
        if _run:
            raise SystemExit(
                f'build-atlas-pages: the community line on {_x["id"]} repeats its own `why`:\n'
                f'  "\u2026{_run}\u2026"\n'
                "  They sit four lines apart on the card. The `why` is the reason to go; the "
                "community line is how we know who is already there and how far that knowledge "
                "goes. Say what the other one does not.")


def community_pill(x):
    """communityRank is an INPUT now, not a displayed rating. Migrated 10 Sep 2026.

    It still orders these cards, still orders the comparison table, still picks the
    place a browse card shows, still feeds the Measure's third question and still
    drives the closed-place flag. What it no longer does is print itself as a score
    beside a second five-dot meter on the same page.

    What survives is the WARNING, never the compliment: at rank 2 or lower the label
    says the community is going or gone, and that is the cell no rival publishes.
    Above that the meter only ever said we thought well of the place - on a scale
    where 66 of 85 culinary destinations sat at 4 or 5 and 55 of 85 named no teacher
    at all. A mark that flatters four places in five is not a rank.

    This is the rule the browse card already applied - `p.rank<=2 && p.label` in
    scripts/atlas-hub-template.html. All three surfaces agree from here; change one,
    change the others. NOTE for whoever owns the stretch-link CSS above: its comment
    still lists "the dots" among the things a reader can press on a card.
    """
    if (x.get("communityRank") or 0) > 2:
        return ""
    col, text = COMMUNITY_TIER.get(x.get("communityLabel"), ("rgba(14,22,21,.72)", (x.get("communityLabel") or "") + " community"))
    return (f'<span style="font-family:\'IBM Plex Mono\',monospace;font-size:11px;letter-spacing:.1em;'
            f'text-transform:uppercase;color:{col};font-weight:500">{e(text)}</span>')

def price_is_approx(f):
    """True when the number we are about to print was read out of a loose note
    rather than a floor the school itself published. price_start() strips a
    leading "~", so "~EUR895" was being printed as "from EUR895" on the same page
    as the note it came from: "from" promises nothing costs less, "~" is a shrug.
    """
    if not f or f.get("priceFrom"):
        return False
    n = f.get("priceNote") or ""
    return bool(re.search(r"~|approx", n, re.I))


def price_start(f):
    if not f:
        return None
    pf = f.get("priceFrom")
    if pf:
        return pf.strip()
    n = f.get("priceNote") or ""
    if not n or n == "—":
        return None
    if re.search(r"donation", n, re.I):
        return "Donation-based"
    m = re.search(r"(?:from\s*)?(?:~|approx\.?\s*)?(€|£|\$|¥|USD|EUR|GBP|CHF|AUD|CAD|NZD|JPY)\s?~?\s?(\d[\d.,]*)", n, re.I)
    if m:
        cur = m.group(1).upper()
        return cur + ("" if cur in "€£$¥" else " ") + m.group(2)
    # "3,320 EUR" and "2.310 EUR" — the order a European school writes it in.
    m = re.search(r"(?:~|approx\.?\s*)?(\d[\d.,]*)\s?(€|£|\$|¥|USD|EUR|GBP|CHF|AUD|CAD|NZD|JPY)\b", n, re.I)
    if m:
        cur = m.group(2).upper()
        return cur + ("" if cur in "€£$¥" else " ") + m.group(1)
    return None

_SYM2ISO = {"€": "EUR", "£": "GBP", "$": "USD", "¥": "JPY"}

def parse_money(text):
    """Extract (iso_currency, amount) from a price-start string, or None.
    Handles symbol-prefix ($5,995 / €600), code-prefix (USD 2,100) and code-suffix (529 CAD)."""
    if not text:
        return None
    t = str(text)
    cur = None
    cm = re.search(r"\b(USD|EUR|GBP|CHF|AUD|CAD|NZD|JPY|THB|SGD|INR|MXN)\b", t, re.I)
    if cm:
        cur = cm.group(1).upper()
    else:
        sm = re.search(r"[€£$¥]", t)
        if sm:
            cur = _SYM2ISO[sm.group(0)]
    if not cur:
        return None
    nm = re.search(r"(\d[\d,]*(?:\.\d+)?)", t)
    if not nm:
        return None
    try:
        amt = float(nm.group(1).replace(",", ""))
    except ValueError:
        return None
    return (cur, amt)

def money_html(text, style=""):
    """A price span carrying data-amt/data-cur so the client-side currency toggle can convert it."""
    p = parse_money(text)
    if p:
        iso, amt = p
        amt_s = ("%g" % amt)
        return f'<span class="price" data-amt="{amt_s}" data-cur="{iso}" data-orig="{e(text)}" style="{style}">{e(text)}</span>'
    return f'<span class="price" style="{style}">{e(text)}</span>'

def best_dest_id(d):
    # A closed destination is never the pick, however strong its community: the ribbon
    # reads "best place to go" and there is nothing there to go and do.
    dests = [x for x in d["destinations"] if not is_closed(x)]
    f = d.get("featured") or {}
    # A craft may DECLINE to name a pick. Until this existed the fallback below
    # always returned the top-ranked destination, so a sheet could not say what
    # the hand-written lifestyle-medicine sheet says — "the pick that used to sit
    # here was withdrawn" — and fourteen crafts whose own Measure names no
    # teacher still printed "Best place to go". An honest blank outranks a
    # plausible name (law 4). Set `"withdrawn": true` on a craft's `featured`
    # block to use it; which crafts deserve it is a judgement, not a default,
    # so nothing in the data sets it yet.
    # ⭐ THE BEST PLACE AND THE BEST COURSE ARE DIFFERENT QUESTIONS, and `featured` only
    # ever answered the second one. On freediving they have different answers and the
    # page said so in its own words long before this field existed: `featured` is Apnea
    # Academy's instructor course in Italy (rank 3, gated on a 4:30 static), while the
    # sheet's own "where we'd send you" is Dahab (rank 5) — deliberately naming the
    # WATER and no school, because the syllabus belongs to the agencies and instructors
    # move between schools. The ribbon on a place card reads "Best place to go", so it
    # has to be able to answer the place question on its own.
    # ⚠ Build-time only. It is a craft-level field, so it never travels through
    # atlas-index-shim.js's per-destination whitelist.
    if bp := (d.get("bestPlace") or "").strip():
        if not any(x["id"] == bp for x in dests):
            raise SystemExit(
                f'build-atlas-pages: {d["id"]} names bestPlace {bp!r} and no open '
                "destination on this craft has that id.")
        return bp
    # A withdrawn COURSE declines the course question only; a bestPlace above still
    # answers the place question (coffee, 4 Oct 2026: the course pick was withdrawn,
    # Melbourne is where Arnaud sends you).
    if f.get("withdrawn"):
        return None
    if f.get("id"):
        for x in dests:
            if x["id"] == f["id"]:
                return x["id"]
    if f.get("place"):
        for x in dests:
            if x["place"] == f["place"]:
                return x["id"]
    best = max(dests, key=lambda x: x["communityRank"], default=None)
    return best["id"] if best else None

# Rule 10 of the Standard: a name and a date on the check itself — "who checked this,
# what they actually did, and when. No house voice. If nobody will put their name on
# it, it does not go up." The `state` must be one of the Standard's sanctioned strings
# (18 Aug 2026 amendment): "catalogued, not checked" · "researched, not checked" · a
# CHECKED form. Anything else is a label climbing, which is what the amendment exists
# to stop — desk research is NOT a check, however carefully it was done.
# The three CHECKED forms were missing here until 2 Sept 2026, so rule 10 could not
# actually be written down: the builder could only ever say "not checked". A vouch
# carries the witness's TRADE, because a named yacht chef's word is what another
# yacht chef can weigh — membership of anything is not evidence (Arnaud, 2 Sept).
# A day as it is written on a grade — "5 September 2026" — and nothing else. The month
# names are spelled out on every signature on this map, so a parser that also accepted
# 09/05/2026 would only be guessing which half is the month.
_DATE_IN_PROSE = re.compile(
    r"\b\d{1,2} (?:January|February|March|April|May|June|July|August|September|October"
    r"|November|December) \d{4}\b")


def _grade_day(s):
    try:
        return _dt.datetime.strptime(str(s).strip(), "%d %B %Y").date()
    except ValueError:
        return None


CHECK_STATES = {"catalogued, not checked", "researched, not checked"}
CHECKED_STATES = {"stood in it", "checked it", "a named person vouched"}
ROUTES = {"with-us": "came on a week we sold",
          "direct":  "went on their own, nothing through us"}

# A Measure is a GRADE with a name on it, so the fields that make it one are not
# optional. The checker especially: an unsigned grade is a house voice, which rule 10
# exists to forbid, and it is the one field a script must never fill in for a person.
# So a draft grade simply cannot ship — the build stops until a human signs it.
for _mid, _mm in MEASURE.items():
    _missing = [k for k in ("dots", "verdict", "state", "checker", "date", "conditions")
                if not _mm.get(k)]
    if _missing:
        raise SystemExit(f"build-atlas-pages: the Measure on {_mid} is missing {_missing}. "
                         "A grade ships with a name and a date on it, or it does not ship.")
    if len(_mm["conditions"]) != 5:
        raise SystemExit(f'build-atlas-pages: the Measure on {_mid} has '
                         f'{len(_mm["conditions"])} conditions; the meter is five questions.')
    # The five are a legend, and a legend only works if it is the same five, in the same
    # words, in the same order, on every craft — a reader learns it once on the first sheet
    # they open and never again. It is also where the old nouns would grow back one grade at
    # a time, which is what put "The stretch." on a live page above a paragraph that never
    # said what a stretch was. So the wording is not a grader's choice.
    if tuple(_c["n"] for _c in _mm["conditions"]) != atlas_hub.MEASURE_QUESTIONS:
        raise SystemExit(
            f'build-atlas-pages: the Measure on {_mid} asks its own questions.\n'
            '  The five are fixed, in this order, and a traveller reads them, so they are '
            'plain English and never the instrument\'s shorthand:\n'
            + "".join(f"    {_q}\n" for _q in atlas_hub.MEASURE_QUESTIONS)
            + '  Found:\n' + "".join(f'    {_c["n"]}\n' for _c in _mm["conditions"]))
    if int(_mm["dots"]) != sum(1 for _c in _mm["conditions"] if _c.get("on")):
        raise SystemExit(f'build-atlas-pages: the Measure on {_mid} says {_mm["dots"]} dots but '
                         f'{sum(1 for _c in _mm["conditions"] if _c.get("on"))} conditions are on. '
                         "The number and the legend have to be the same statement.")
    # Two keys grew on every grade and nothing has ever read either: `ceiling`, a number
    # from the instrument's first sketch that the evidence cap replaced, and `register`,
    # a taxonomy that never shipped. Dead fields on a signed judgement are not harmless —
    # nobody reading this file can tell which of them the page is standing on — and this
    # pair has already GROWN BACK once: deleted on 5 September, and nineteen new grades
    # landed carrying both again mid-rebase. So the deletion and the refusal ship
    # together, or the next rebase schedules the next regrowth.
    # ⚠ `ceilingNote` is a different field, it is rendered, and it stays.
    _dead = [_k for _k in ("ceiling", "register") if _k in _mm]
    if _dead:
        raise SystemExit(
            f'build-atlas-pages: the Measure on {_mid} carries {_dead}, and nothing reads '
            'either one — `ceiling` was a cap the evidence rules replaced, `register` a '
            'taxonomy that never shipped. Take them off the grade; the note the page '
            'prints is `ceilingNote`, which is alive and is not this.')
    # The evidence block prints under one hardcoded sentence — "Evidence, from people with
    # nothing to sell you" (atlas_hub.measure_html) — and that attribution is true of the
    # FOURTH question only, because the fourth is the only one _public_evidence refuses
    # sellers on. The first question's evidence would be a school's own faculty page: a
    # host that by definition sells the course. Until the sentence is written per question,
    # evidence anywhere else prints a false attribution under somebody's signature, which
    # is the one thing an instrument about honesty cannot do.
    for _i, _c in enumerate(_mm["conditions"]):
        if _c.get("evidence") and _i != 3:
            raise SystemExit(
                f'build-atlas-pages: the Measure on {_mid} hangs evidence on question '
                f'{_i + 1}, and the block can only label the fourth.\n'
                '  It prints "Evidence, from people with nothing to sell you", and only the '
                'fourth question is checked against the hosts selling this craft. On the '
                'first question that sentence would sit over the school\'s own faculty page.\n'
                '  Put the finding in the answer text, or write the label per question first.')
    # A grade's `date` is the day somebody put their name on what this page now says, so
    # nothing inside the grade may be dated after it. Three grades shipped reading
    # "Amended 5 September 2026, the day after signing" beside "date": "5 September 2026" —
    # an amendment claiming to postdate a signature it shares a day with. Two were found by
    # an audit; the third (surfing) was found by nobody, and no guard would have seen it.
    # An amendment made after the signature is not a footnote: it is a change published
    # under a name that was given to different words, so it moves the date or it does not
    # go up. Same-day is legal and is worth saying — "after signing" without a day stays.
    _signed = _grade_day(_mm["date"])
    if not _signed:
        raise SystemExit(f'build-atlas-pages: the Measure on {_mid} is dated {_mm["date"]!r}, '
                         'which is not a day this can read. Use "5 September 2026".')
    for _where, _txt in ([("the basis line", _mm.get("check") or "")]
                         + [(f'evidence on question {_i + 1}', _ev.get("date") or "")
                            for _i, _c in enumerate(_mm["conditions"])
                            for _ev in (_c.get("evidence") or [])]):
        for _hit in _DATE_IN_PROSE.finditer(_txt):
            _d = _grade_day(_hit.group(0))
            if _d and _d > _signed:
                raise SystemExit(
                    f'build-atlas-pages: the Measure on {_mid} names {_hit.group(0)} in '
                    f'{_where}, and the grade is signed {_mm["date"]}.\n'
                    '  Nothing in a grade can be dated after the day its name went on it. '
                    'Re-sign it with the later day, or the sentence comes out.')
    if re.search(r"days? (?:after|before) signing", _mm.get("check") or "", re.I):
        raise SystemExit(
            f'build-atlas-pages: the Measure on {_mid} claims a change a day away from its '
            'own signature.\n'
            '  The `date` field IS the signing day. An amendment on another day moves that '
            'date; it cannot be published under the old one. Re-sign it, or say "after '
            'signing" without the day.')
    # The two questions a desk cannot answer on its own, each with its own way out.
    _dd = next(d for d in DISC if d["id"] == _mid)
    if _mm["conditions"][3].get("on") and not _public_evidence(_dd, _mm):
        raise SystemExit(
            f"build-atlas-pages: the Measure on {_mid} says the craft is alive in the place, "
            "with no evidence from anybody who is not selling the course.\n"
            "  Give the fourth condition an `evidence` list — a festival, a guild register, a "
            "market, a trade body, a listing — each with its url and the day it was read.\n"
            "  A school's own page is not evidence about its town: every host that sells a "
            "course on this craft is refused here.")
    if _mm["conditions"][4].get("on") and not _vouches(_dd):
        raise SystemExit(
            f"build-atlas-pages: the Measure on {_mid} says there is enough here to keep you "
            "learning for years, and nobody has been.\n"
            "  A published ladder shows the rungs exist; only somebody who climbed part of it "
            "can say the room above you is real. This one waits for a check.")



def check_line(x):
    c = x.get("check") or {}
    if not c:
        return ""
    if not (c.get("by") and c.get("date") and c.get("state")):
        raise SystemExit(f'build-atlas-pages: check on {x["id"]} needs by + date + state.')
    st = c["state"]
    if (st not in CHECK_STATES and st not in CHECKED_STATES
            and not st.lower().startswith("checked ")):
        raise SystemExit(
            f'build-atlas-pages: check state {st!r} on {x["id"]} is not a sanctioned string.\n'
            '  Use "catalogued, not checked", "researched, not checked", '
            '"stood in it", "checked it", "a named person vouched", or a "Checked <date>" form.')
    if st in CHECKED_STATES and not c.get("trade"):
        raise SystemExit(
            f'build-atlas-pages: the check on {x["id"]} says somebody was there, so it needs '
            'a `trade` — a name alone is not weighable by a reader who does the same job.')
    route = c.get("route")
    if route and route not in ROUTES:
        raise SystemExit(f'build-atlas-pages: route {route!r} on {x["id"]} is not with-us or direct.')
    who = e(c["by"]) + (f', {e(c["trade"])}' if c.get("trade") else "")
    what = f' &mdash; {e(c["what"])}' if c.get("what") else ""
    # The interest goes at the point of the judgement, never in a log.
    disc = (f'<br><span style="color:var(--ember)">&#9888; {e(ROUTES[route])}. '
            'Read it knowing that.</span>') if route == "with-us" else (
           f'<br>{e(ROUTES[route])}.' if route else "")
    return ('<p style="font-family:\'IBM Plex Mono\',monospace;font-size:11px;line-height:1.65;'
            'letter-spacing:.02em;color:rgba(14,22,21,.72);margin:14px 0 0;padding-top:10px;'
            'border-top:1px dashed rgba(78,123,120,.28)">'
            f'{e(st)} &middot; {who} &middot; {e(c["date"])}{what}{disc}</p>')


ON_PAGE_ANCHOR = "the-full-entry"


def dest_is_stub(x):
    """True when this place's own URL is a redirect back to the craft page.

    Two one-place crafts (japanese-knife-making, self-sufficiency) were deliberately given
    redirect stubs instead of place sheets: with a single destination the place page would
    have repeated the craft page word for word. That decision still holds — and it means a
    place card on those crafts must NOT wear the usual "The full sheet on X →" door,
    because that door is a loop: it lands the reader on the page they are already reading.

    Read off the file rather than a list, so a stub that becomes a real page stops being
    treated as one on the next build with nothing to remember. Size first: a real sheet is
    tens of kilobytes and a stub is one and a half.
    """
    f = OUT / f'{x["id"]}.html'
    if not f.exists() or f.stat().st_size > 2000:
        return False
    return 'http-equiv="refresh"' in f.read_text()


def sheet_link(d, x, href=None, on_page=False):
    """The door to a place's own sheet, written as a door.

    The place name in the card heading has always been a link and nothing about it
    said there was a whole page behind it, so the reason-to-go read as the end of
    the story instead of the first line of it (Arnaud, 2026-08-25: "have the link
    somewhere where it reads nice"). Same href, said out loud.

    It names only what that page actually carries, off the row rather than off a
    template: a sheet with no named master must not promise one.
    """
    has = []
    n = len(x.get("schoolsInfo") or x.get("schools") or [])
    if n:
        has.append(("what is there" if is_closed(x) else "the school") if n == 1
                   else f"all {n} schools")
    if not is_closed(x):
        if any(s.get("course") for s in (x.get("schoolsInfo") or [])):
            has.append("the course and what it costs")
        if x.get("masters"):
            has.append("who teaches")
    if x.get("room") or d.get("room"):
        has.append("how the days run")
    if not has:
        return ""
    if len(has) > 1:
        has[-1] = "and " + has[-1]
    what = (", " if len(has) > 2 else " ").join(has)
    # On a one-place craft the whole entry is further down THIS page, so the door says
    # so and points at it. Same promise, an honest destination.
    label = (f'The full entry on {e(x["place"])}, further down this page &darr;' if on_page
             else f'The full sheet on {e(x["place"])} &rarr;')
    target = href or f'/atlas/{x["id"]}'
    return ('<p style="margin:14px 0 0;padding-top:12px;border-top:1px solid rgba(14,22,21,.09)">'
            f'<a href="{target}" '
            'style="text-decoration:none;font-size:14px;color:var(--sea);'
            'border-bottom:1px solid rgba(78,123,120,.32);padding-bottom:2px">'
            f'{label}</a>'
            f'<span class="meta" style="display:block;margin-top:7px">{what.capitalize()}.</span></p>')


COMMUNITY_LABELS = MANIFEST.get("communityLabels", {})


def role_label(x):
    """The card's first line. An unnamed role stops the build rather than raising a
    KeyError three frames down in a template."""
    if COMMUNITY_LABELS.get(x["id"]):
        return COMMUNITY_LABELS[x["id"]]
    try:
        return ROLE_LABELS[x["role"]]
    except KeyError:
        raise SystemExit(
            f'build-atlas-pages: {x["id"]} has role {x.get("role")!r}, which has no label '
            f'in ROLE_LABELS ({", ".join(sorted(ROLE_LABELS))}).')


# ---------- one headline per place, so no card looks abandoned ----------
# Arnaud, 15 September 2026: "for each place to go add label, for example the best place
# to go, but put other tags so the other places shine also and are not abandoned."
#
# Only the pick had a headline, so every other place on a craft read as an also-ran. Now
# each one carries a line saying what IT is, drawn from fields the record already holds.
#
# ⛔ THREE RULES KEEP IT FROM BECOMING A SECOND RANKING:
#   1. A label is ALLOCATED, once per craft, to the place with the strongest claim. Three
#      places all captioned "Where it began" is what the first version did, and it tells
#      a reader nothing.
#   2. A label true of EVERY place on that craft is dropped — the same law the comparison
#      table runs on: a column whose values never differ is not a comparison.
#   3. The pick is excluded. It already says "Best place to go"; a second caption on the
#      same card would be the house talking twice.
#
# ⚠ "Taught in English" was in the first draft and came out: 327 of 387 destinations are
# taught in English, so it distinguished almost nothing. What is worth saying is the
# INVERSE — the twenty places where the room is not in English — and that is what the
# language label does now.
PLACE_LABELS = (
    "Where it began", "Where the world comes", "Takes students directly",
    "Teachers we can name", "An unbroken line", "A gold credential", "Record holder",
    "Most schools listed here", "Year-round", "Heritage",
    "A mastery track", "An immersion", "A taster", "A first week", "A deep dive",
)
_TRIP_LABEL = {"Mastery track": "A mastery track", "Immersion": "An immersion",
               "Taster": "A taster", "Starter": "A first week", "Deep-dive": "A deep dive"}


def _lang_label(x):
    """Taught in something other than English, or "" — the rare, useful direction."""
    il = (x.get("instructionLanguage") or "").strip()
    m = re.match(r"([A-Z][a-z]+)", il)
    return f"Taught in {m.group(1)}" if m and m.group(1) != "English" else ""


_PLACE_LABEL_RULES = [
    ("Where it began",           lambda s: "source" in s.get("badges", []),     lambda s: s["communityRank"]),
    ("Where the world comes",    lambda s: "mecca" in s.get("badges", []),      lambda s: s["communityRank"]),
    ("Takes students directly",  lambda s: "master-lab" in s.get("badges", []), lambda s: s["communityRank"]),
    (None,                       lambda s: bool(_lang_label(s)),                lambda s: s["communityRank"]),
    ("Teachers we can name",     lambda s: bool(s.get("masters")),              lambda s: len(s.get("masters") or [])),
    ("An unbroken line",         lambda s: "lineage" in s.get("badges", []),    lambda s: s["communityRank"]),
    ("A gold credential",        lambda s: "gold-cred" in s.get("badges", []),  lambda s: s["communityRank"]),
    ("Record holder",            lambda s: "record" in s.get("badges", []),     lambda s: s["communityRank"]),
    ("Most schools listed here", lambda s: len(s.get("schoolsInfo") or []) >= 2, lambda s: len(s.get("schoolsInfo") or [])),
    # ⚠ 27 Nov 2026: was `"year" in bestSeason`, which printed "Year-round" on "Once a year",
    # "One week a year" and "academic year" (six places, Tokyo sake live for a day).
    ("Year-round",               lambda s: bool(re.search(r"year[- ]?round|all[- ]year|all the year",
                                                          s.get("bestSeason") or "", re.I)), lambda s: s["communityRank"]),
    ("Heritage",                 lambda s: "heritage" in s.get("badges", []),   lambda s: s["communityRank"]),
    ("__trip",                   lambda s: s.get("tripType") in _TRIP_LABEL,    lambda s: s["communityRank"]),
    ("__season",                 lambda s: bool((s.get("bestSeason") or "").strip()), lambda s: s["communityRank"]),
]

_PLACE_LABEL_CACHE = {}


def place_labels(d):
    """{destination id: headline} for one craft. Deterministic, and never the pick."""
    if d["id"] in _PLACE_LABEL_CACHE:
        return _PLACE_LABEL_CACHE[d["id"]]
    dests = [x for x in d["destinations"] if x.get("place")]
    pick = best_dest_id(d)
    out, used = {}, set()
    # ties break on the id, so a rebuild never reshuffles the captions
    key = lambda fn: (lambda s: (fn(s), s["id"]))
    pool0 = [x for x in dests if x["id"] != pick and not x.get("closedToLearners")]
    for name, ok, rank in _PLACE_LABEL_RULES:
        pool = [x for x in pool0 if x["id"] not in out and ok(x)]
        # ⚠ The "true of everyone ⇒ drop" test belongs on the VALUE, not the predicate.
        # __trip and __season are true of every place by construction — every place has a
        # season — while the values differ place by place, which is exactly what makes them
        # worth printing. Applying the flag test to them dropped both rules outright and
        # left six yacht-crew cards with three blanks. Same law the comparison table runs
        # on: a column is drawn when its VALUES hold two or more distinct strings.
        _value_rule = name in ("__trip", "__season")
        if not pool or (not _value_rule and len([x for x in dests if ok(x)]) == len(dests)):
            continue
        if name == "__trip":
            for x in sorted(pool, key=key(rank), reverse=True):
                t = _TRIP_LABEL[x["tripType"]]
                if t not in used:
                    out[x["id"]] = t
                    used.add(t)
            continue
        if name == "__season":
            for x in sorted(pool, key=key(rank), reverse=True):
                w = re.split(r"[,(]", (x.get("bestSeason") or ""), 1)[0].strip()
                if w and w not in used and "year" not in w.lower():
                    out[x["id"]] = w
                    used.add(w)
            continue
        x = max(pool, key=key(rank))
        lab = _lang_label(x) if name is None else name
        if lab and lab not in used:
            out[x["id"]] = lab
            used.add(lab)
    for lab in out.values():
        if (not lab.startswith("Taught in ") and lab not in PLACE_LABELS
                and not re.fullmatch(r"[A-Z][a-z]{2}\s*[–-]\s*[A-Z][a-z]{2}", lab)):
            raise SystemExit(f"build-atlas-pages: {d['id']} drew a place label that is not in "
                             f"PLACE_LABELS: {lab!r}. The set is closed on purpose.")
    _PLACE_LABEL_CACHE[d["id"]] = out
    return out

def dest_card(d, x, link=True, is_best=False, href=None, on_page=False):
    # A slug with no label used to print ITSELF — a lowercase "english" sitting in a
    # row of written labels. Silent, because the four crafts carrying one were all
    # preserved sheets that never drew a card until 14 Sept 2026.
    if _unlabelled := [b for b in x["badges"] if b not in BADGE_LABELS]:
        raise SystemExit(
            f'build-atlas-pages: {x["id"]} carries badge(s) with no label in '
            f'BADGE_LABELS: {", ".join(sorted(_unlabelled))}.\n'
            "  A badge is a written label, not a slug. Name it, or take it off the place.")
    badges = "".join(f'<span class="badge">{e(BADGE_LABELS[b])}</span>' for b in x["badges"])
    place = f'{e(x["place"])}, {e(x["country"])}'
    target = href or f'/atlas/{x["id"]}'
    if link:
        place = f'<a class="t" href="{target}">{place}</a>'
    # THE SENTENCE LEADS, and the place goes on the line under it (Arnaud, 2026-08-31:
    # "instead of putting Pusztaszer, Hungaria put first: Learn to work a one-way glass
    # hide, on the farm where the technique was invented"). Under it, and not folded
    # into it: 43 of the 87 written lines already carry their own "in..." or "here", and
    # a second one collides — "...every authorised Ashtanga teacher on earth traces home
    # in Mysore (Gokulam), India." One shape holds all 87, and it is the shape the
    # browse card and the places panel now use too.
    #
    # A craft that opened unattended has no written line yet, so it keeps the old head:
    # the place as the title, with nothing pretending to be a sentence above it.
    # THE SHORT LINE WHEN THERE IS ONE. `learn` is `say` plus a clause, and the `why`
    # printed four lines below already carries both — "Learn to work a one-way glass
    # hide, on the farm where the technique was invented." over "One-way glass hide
    # photography was invented here. Bence Máté... built over 25 hides on the family
    # farm". Three tiers, one fact. The say line and the untouched `why` say everything
    # the middle tier said, in less, so the middle tier goes (Arnaud, 2026-08-31: "more
    # concise without losing substance"). Verified place by place before cutting: every
    # one of the five is a compression of the `why` beneath it.
    written = (SAY_LINES.get(x["id"]) or "").strip() or (LEARN_LINES.get(x["id"]) or "").strip()
    if written and link:
        # a sentence, not a place name: it needs a headline's leading, not the body's.
        # And the sentence IS the door (Arnaud, 2026-09-10: "make it so people can click
        # to open the page not only on the place"). One anchor, on the heading, whose
        # ::after covers the whole card — so the card is clickable everywhere, the
        # keyboard gets ONE tab stop rather than a second empty one, and a screen reader
        # hears the line it is actually opening instead of "link, link, link".
        head = (f'<h2 style="margin:6px 0 4px;line-height:1.24">'
                f'<a href="{target}">{e(written)}</a></h2>'
                f'<div class="dwhere"><span class="in">in</span> {place}</div>')
    else:
        head = f'<h2 style="margin:6px 0 4px">{place}</h2>{learn_line(x)}'
    ribbon = ('<div style="display:inline-block;font-family:\'IBM Plex Mono\',monospace;font-size:10px;'
              'letter-spacing:.14em;text-transform:uppercase;color:#ffffff;font-weight:600;'
              'background:linear-gradient(135deg,#4e7b78,#4e7b78);border-radius:6px;padding:3px 9px;'
              'margin-bottom:10px">★ Best place to go</div>') if is_best else ""
    border = 'border-left:3px solid #4e7b78;' if is_best else ""
    # A closed place gets the opposite of a ribbon: the plainest possible label, and the
    # honest note sits ABOVE the badges so nobody reads "Birthplace · Mecca · Heritage"
    # and arrives at a school that is not there.
    # link=False is the place's own page, whose hero already carries the note a few
    # centimetres above. Only the craft page, where the card is all a reader gets, needs it.
    note = ""
    # Every other place gets its own headline in the same slot, quieter than the pick's:
    # no star, no ember rule down the side. The card then says what this place IS rather
    # than leaving it to read as the one that lost.
    if not is_best and not is_closed(x):
        _pl = place_labels(d).get(x["id"], "")
        if _pl:
            ribbon = ('<div style="display:inline-block;font-family:\'IBM Plex Mono\',monospace;'
                      'font-size:10px;letter-spacing:.14em;text-transform:uppercase;'
                      'color:var(--sea);border:1px solid var(--line);border-radius:6px;'
                      f'padding:3px 9px;margin-bottom:10px">{e(_pl)}</div>')
    if is_closed(x):
        ribbon = ('<div style="display:inline-block;font-family:\'IBM Plex Mono\',monospace;font-size:10px;'
                  'letter-spacing:.14em;text-transform:uppercase;color:var(--muted);'
                  'border:1px solid var(--line);border-radius:6px;padding:3px 9px;'
                  'margin-bottom:10px">Where it started · nothing is taught here</div>')
        border = ""
        if link:
            note = ('<p style="opacity:.9;margin:0 0 12px;color:var(--ember);max-width:62ch">'
                    f'{e(x["closedNote"])}</p>')
    _pill = community_pill(x)
    meta = f'{_pill} · Season: {e(x["bestSeason"])}' if _pill else f'Season: {e(x["bestSeason"])}'
    if not is_closed(x):
        meta += f' · {e(x["level"])}'
    # ── the school's photograph, behind the card that is already saying this place ──
    # Same rule as the browse card, for the same reason: the pictures belong to ONE
    # school in ONE place and cannot travel, so they may only sit under words that
    # already name that place. On the craft sheet that is exactly this card — the ★ is
    # elsewhere and it does not matter, the picture goes where it was taken.
    # link=False is the place's OWN page, which prints the whole set at full size a
    # few centimetres below; a background there would be the same frame twice in one
    # screen. Same reasoning as `note` above: the craft sheet is where the card is all
    # a reader gets. (Arnaud, 2026-09-10: "i want the yoga card on the yoga skill".)
    shot, shot_by, focal = school_shot(x, "card") if link else ("", "", "")
    credit = f'<p class="shotcredit">Photo: {e(shot_by)}</p>' if shot else ""
    # The band. An empty div because the picture is decorative HERE: this frame is
    # published at full size, with its own alt text and caption, on the place page
    # this card links to — announcing it twice would be noise, not access.
    band = '<div class="cardshot"></div>' if shot else ""
    return (f'<div class="card"{" data-shot" if shot else ""} '
            f'style="{border}{f"--shot:url({shot});" if shot else ""}'
            f'{f"--focal:{focal};" if focal else ""}">'
            f'{band}{ribbon}<div class="mono">{e(role_label(x))}</div>'
            f'{head}'
            f'<div class="meta" style="margin-bottom:{"4px" if community_line(x) else "10px"}">{meta}</div>'
            # the mark, then what it rests on, then the reason to go: a dot with its
            # sentence directly under it is the shape every other judgement on this map
            # already uses, and the one the pill has been missing since the beginning.
            f'{community_line(x)}'
            # link=False is the place's own page, whose hero lead IS this sentence, two
            # centimetres higher. Printed twice on every place page until 16 Sept 2026.
            + (f'<p style="opacity:.82;margin-bottom:12px">{e(x["why"])}</p>' if link else "")
            + f'{note}{badges}'
            + (f'{with_whom(d, x)}{sheet_link(d, x, href=href, on_page=on_page)}' if link else "")
            + f'{check_line(x)}{credit}</div>')

# ── the places, at the top of a sheet we never regenerate ─────────────────────
# ⭐⭐ THE PLACES COME FIRST, and a hand-written sheet has to obey it the same way a
# generated one does (Arnaud, 11 September 2026, and again on the 13th: "ça va être
# comme toutes les autres cartes où en premier tu as les endroits où soit c'est le
# plus vivant, soit ça a été inventé là-bas… et après tu peux développer").
#
# The nine preserved sheets are the deepest pages on the Atlas and the ones people
# land on, and every one of them opened with a single school instead. This draws the
# generated craft page's opening section — the same table, the same cards, from the
# same functions — into whichever preserved sheet carries the marker, so the two
# cannot drift. It carries its own <style>: the generator's stylesheet never reaches
# these sheets, which is the gap that left six craft pages rendering the browser's
# default fold triangle in September.
#
# ⚠ It is drawn HERE rather than in inject-related-handwritten.py because dest_card
# and everything under it live in this file. The injector knows: it stands off the
# photograph and the comparison table on any sheet carrying this marker, because
# this block already owns both.
# The craft intro on a preserved sheet: same mechanism, a marker pair the hand-written
# page carries in its hero and this build fills from craftIntros (5 Oct 2026: "all the
# skills open have this intro on every page" — eight open crafts are hand-written).
CRAFT_INTRO_OPEN = "<!-- et:craft-intro -->"
CRAFT_INTRO_CLOSE = "<!-- /et:craft-intro -->"
PLACES_FIRST_OPEN = "<!-- et:places-first -->"
PLACES_FIRST_CLOSE = "<!-- /et:places-first -->"

# Scoped to the section so it cannot reach the sheet's own hand-written cards. Copied
# from the generated stylesheet on purpose, not imported: a preserved sheet defines its
# own palette in its own tokens, and these rules are written against those tokens.
PLACES_FIRST_CSS = (
    "#other-places .card{background:var(--surface);border:1px solid var(--line);border-radius:10px;"
    "padding:22px 24px;margin-bottom:14px;position:relative;transition:border-color .25s}"
    "#other-places .card:hover{border-color:color-mix(in srgb,var(--sea) 30%,var(--line))}"
    "#other-places .card h2{font-family:'Fraunces',Georgia,serif;font-weight:400;font-size:24px;"
    "line-height:1.24;letter-spacing:0;margin:6px 0 4px}"
    "#other-places .card h2 a,#other-places .card a.t{color:inherit;text-decoration:none}"
    "#other-places .card h2 a:hover,#other-places .card a.t:hover{color:var(--sea)}"
    # the whole card is the door: one anchor, stretched. Same rule as a generated sheet.
    "#other-places .card h2 a::after{content:\"\";position:absolute;inset:0;z-index:1;border-radius:10px}"
    "#other-places .card h2 a:focus-visible::after{outline:2px solid var(--sea);outline-offset:3px}"
    "#other-places .card .dwhere a,#other-places .card p a,#other-places .card ul a,"
    "#other-places .card .school-url{position:relative;z-index:2}"
    "#other-places .card p{font-size:16px;max-width:62ch}"
    # ⚠ width:100% is load-bearing — aspect-ratio + max-height on an auto-width block
    # makes Chrome shrink the WIDTH once the height cap bites.
    "#other-places .cardshot{width:calc(100% + 48px);aspect-ratio:16/9;max-height:460px;"
    "margin:-22px -24px 18px;border-radius:10px 10px 0 0;"
    "background-image:linear-gradient(180deg,rgba(255,255,255,0) 60%,var(--surface) 100%),var(--shot);"
    "background-size:cover;background-position:var(--focal,center);background-repeat:no-repeat}"
    "#other-places .shotcredit{font-family:'IBM Plex Mono',monospace;font-size:10px;letter-spacing:.1em;"
    "text-transform:uppercase;opacity:.5;margin:12px 0 0}"
    "#other-places .shotcredit:empty{display:none}"
    "#other-places .dwhere{font-size:17px;font-weight:500;color:var(--sea);line-height:1.3;margin:2px 0 10px}"
    "#other-places .dwhere .in{font-size:13px;font-weight:400;opacity:.62}"
    "#other-places .badge{display:inline-block;font-family:'IBM Plex Mono',monospace;font-size:11px;"
    "letter-spacing:.06em;border:1px solid rgba(14,22,21,.18);border-radius:99px;padding:3px 10px;"
    "margin:0 6px 6px 0;opacity:.85}"
    "#other-places .meta{font-size:13px;opacity:.6;max-width:62ch}"
    "#other-places .mono{color:var(--sea);font-size:12px;letter-spacing:.08em}"
    "#other-places h2.head{font-size:clamp(25px,3.4vw,34px);margin:10px 0 18px}"
)


def places_first_block(d):
    """The generated craft page's opening section, for a sheet the generator preserves."""
    dests = sorted(d["destinations"], key=lambda x: -x["communityRank"])
    if not dests:
        return ""
    bid = best_dest_id(d)
    cards = []
    for x in dests:
        _stub = dest_is_stub(x)
        cards.append(dest_card(d, x, is_best=(x["id"] == bid),
                               href=f"#{ON_PAGE_ANCHOR}" if _stub else None, on_page=_stub))
    cards = "".join(cards)
    return (f"{PLACES_FIRST_OPEN}\n"
            f"<style>{atlas_hub.CMP_CSS}{PLACES_FIRST_CSS}</style>\n"
            '<section id="other-places"><div class="wrap">'
            '<div class="mono">Ordered by community strength &mdash; not by who pays</div>'
            '<h2 class="head serif">Where the community gathers</h2>'
            f'{atlas_hub.places_table(d)}{cards}{disclosure_block(d, section=False)}'
            f"</div></section>\n{PLACES_FIRST_CLOSE}\n")


def alts_block(f):
    alts = f.get("alternatives") or []
    rows = []
    for a in alts:
        if not a.get("course"):
            continue
        name = (f'<a class="school-url" target="_blank" rel="noopener" href="{e(a["url"])}">{e(a["course"])} ↗</a>'
                if a.get("url") else e(a["course"]))
        meta = " · ".join(e(v) for v in [a.get("duration"), a.get("format"), a.get("school"), a.get("place")] if v)
        ps = price_start(a)
        _lead = "about " if price_is_approx(a) else "from "
        price = (_lead + money_html(ps)) if ps and ps != "Donation-based" else (money_html(ps) if ps else "price on request")
        fit = f'<span class="badge">{e(a["fit"])}</span>' if a.get("fit") else ""
        note = f'<div style="font-size:13px;opacity:.6;font-style:italic;margin-top:3px">{e(a["note"])}</div>' if a.get("note") else ""
        rows.append('<li><div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap">'
                    f'<div><strong style="font-weight:500">{name}</strong>'
                    + ((' <span class="meta">' + meta + '</span>') if meta else "") + note + '</div>'
                    f'<div style="text-align:right;white-space:nowrap"><div class="meta">{price}</div>{fit}</div></div></li>')
    if not rows:
        return ""
    return ('<div style="margin-top:24px"><div class="mono">Other ways in</div>'
            '<p class="meta" style="margin:6px 0 10px">Shorter or cheaper options — a lighter immersion, so they fit the '
            'EducatedTraveler philosophy less, but a real first step.</p>'
            f'<ul class="clean">{"".join(rows)}</ul></div>')

_DATEISH = re.compile(r"(\d{4})-(\d{2})(?:-(\d{2}))?")


def future_sessions(f):
    """The sessions that have not already happened, and the count that had.

    "Next sessions: 2026-05-25" printed on the first of September is not a small
    slip — it is the page telling a reader to turn up to something that finished in
    June. Eight open crafts were doing it. A session whose date cannot be parsed is
    KEPT, not hidden: the free-text ones ("19 April 2027 - 9 July 2027") are real, and
    guessing is how you delete a true line.
    """
    keep, gone = [], 0
    for sess in f.get("sessions") or []:
        ms = _DATEISH.findall(str(sess))
        if not ms:
            keep.append(sess)
            continue
        y, mo, dd = ms[-1]                       # the LAST date in a range is its end
        if f"{y}-{mo}-{dd or '28'}" < TODAY:
            gone += 1
        else:
            keep.append(sess)
    return keep, gone


def featured_block(d, x, wrap=True):
    if is_closed(x):
        return ""
    f = d.get("featured") or {}
    if not f.get("course"):
        return ""
    if not (f.get("id") == x["id"] or f.get("place") == x["place"]):
        return ""
    ps = price_start(f)
    if ps and ps != "Donation-based":
        _lead = "about " if price_is_approx(f) else "from "
        price_html = ('<span style="font-family:\'Fraunces\',Georgia,serif;font-size:22px;color:#4e7b78">' + _lead + '</span>'
                      + money_html(ps, style="font-family:'Fraunces',Georgia,serif;font-size:22px;color:#4e7b78"))
    elif ps == "Donation-based":
        price_html = '<span style="color:#4e7b78">Donation-based</span>'
    else:
        price_html = '<span style="opacity:.6;font-style:italic">Price on request</span>'
    chips = " ".join(f'<span class="badge">{e(c)}</span>' for c in
                     [f.get("duration"), f.get("format"),
                      (f.get("certification") if f.get("certification") not in (None, "—") else None)] if c)
    desc = f'<p style="opacity:.82;margin-top:10px">{e(f["description"])}</p>' if f.get("description") else ""
    _future, _gone = future_sessions(f)
    if _future:
        sessions = '<p class="meta" style="margin-top:8px">Next sessions: ' + e(" · ".join(_future[:4])) + "</p>"
    elif _gone:
        # Every date we hold has passed. Say that, rather than print a finished one or
        # silently drop the line as though we never had any.
        sessions = ('<p class="meta" style="margin-top:8px">The dates we hold for this one have '
                    'all run. Ask the school for the next intake — and tell me what they say.</p>')
    else:
        sessions = ""
    fit = f'<p style="font-style:italic;opacity:.72;margin-top:10px">{e(f["fitsBecause"])}</p>' if f.get("fitsBecause") else ""
    link = (f'<a class="school-url" target="_blank" rel="noopener" href="{e(f["url"])}">Visit {e(f.get("school",""))} ↗</a>'
            if f.get("url") else "")
    note = f'<p class="meta" style="margin-top:8px">{e(f["priceNote"])}</p>' if f.get("priceNote") and f.get("priceNote") != "—" else ""
    tag = "Best course · provisional, verifying" if f.get("confidence") == "low" else "Best course for this craft"
    inner = (f'{desc}<div style="margin-top:12px">{chips}</div>{sessions}{fit}'
             f'<div style="display:flex;align-items:center;gap:18px;flex-wrap:wrap;margin-top:14px">{price_html}{link}</div>'
             f'{note}{alts_block(f)}')
    if not wrap:
        # Inside the school's own fold: the card already prints the school, the place and
        # the course name in its summary, so repeating them here is the redite again.
        return inner
    return (f'<section><div class="wrap"><div class="mono" style="color:#4e7b78">★ {e(tag)}</div>'
            f'<h2 style="margin:8px 0 4px">{e(f["course"])}</h2>'
            f'<div class="meta">{e(f.get("school",""))} — {e(f.get("place",""))}'
            f'{", " + e(f["country"]) if f.get("country") else ""}</div>{inner}</div></section>')


# ---------- a school is a card you can open ----------
# Arnaud, 14 September 2026, reading the Tokyo sheet: after the place card he wants
# "directement… where is it taught", every school with what is specific to it, "un tag
# et un label comme rising star", the recommended course marked on the school rather
# than in a section of its own — and who teaches, why this school, and how the days run
# all moved inside, "dès que quelqu'un clique sur une école".
#
# ⛔ THE LIMIT THAT DECIDED THE SHAPE, and it is a data fact, not a design opinion: a
# school entry holds a name, a url, a course, a blurb and a confidence flag. That is all
# 919 of them hold. The teachers are recorded against the TOWN, the room and the
# credential against the CRAFT, and "why this school" exists only for the one featured
# course. Splitting a town's four names across its four schools would be inventing an
# attribution — the fault that put Pierre Hermé against FERRANDI and Jiro Ono against
# counters he teaches at none of. So a card prints what is that school's own, and where
# the record holds nothing it says so in the card rather than borrowing from the town.
#
# The tags are a CLOSED set and every one is earned from a field that already exists.
# A tag nobody can check is a badge, and a badge is the thing this map does not award.
SCHOOL_TAGS = (
    "Best course for this craft",
    "Best course · provisional, verifying",
    "Rising star",
    "We work together",
    "Read and corrected by the school",
    "Photographs from the school",
    "Photographs from a student",
    "Provisional, verifying",
    # What this school is, next to the others in the same town — see school_labels().
    "Taught in English", "Smallest class here", "Shortest course here",
    "Longest training here", "Aims at a national licence",
)


def _same_school(a, b):
    """Two spellings of one school. Parenthetical, case and punctuation only."""
    n = lambda t: re.sub(r"[^a-z0-9]", "", re.sub(r"\(.*?\)", "", (t or "").lower()))
    return bool(n(a)) and n(a) == n(b)


def school_tags(d, x, s_, page_id):
    """Every label this school has earned, in a fixed order. Never a free string."""
    f = d.get("featured") or {}
    # ⛔ A craft whose pick has been withdrawn has no pick. The star came off the block and
    # off the browse card the day `withdrawn` was set; it was still printing on the school's
    # own card, which is the one place a reader would take it for a live recommendation.
    if f.get("withdrawn"):
        f = {}
    # ⚠ NOT an exact string match. The featured course and the school list are written at
    # different times and drift in how they spell the same school — Bologna is listed as
    # "La Vecchia Scuola Bolognese (Alessandra Spisni)" and featured as "…(VSB)". An exact
    # test made the star silently not print on the one school the whole page recommends,
    # which is the worst kind of failure: the page still looks finished. Audited across the
    # map: 108 match exactly, 3 only once the parenthetical is dropped. Comparison ignores
    # a trailing parenthetical, case and punctuation, and nothing looser than that.
    is_pick = (bool(f.get("school")) and _same_school(f["school"], s_["name"])
               and (f.get("id") == x["id"] or f.get("place") == x["place"]))
    out = []
    if is_pick:
        out.append("Best course · provisional, verifying" if f.get("confidence") == "low"
                   else "Best course for this craft")
    if s_.get("risingStar"):
        rising_star(s_)          # re-runs the `since` guard; a stale tag still stops the build
        out.append("Rising star")
    if s_.get("etRelationship"):
        out.append("We work together")
    _rv = REVIEWED.get(page_id) or {}
    if (_rv.get("school") or "").strip().lower() == s_["name"].strip().lower():
        out.append("Read and corrected by the school")
    # ⚠ "Publicly rated" came off, 16 September 2026: the card prints the rating itself
    # two centimetres below, so the chip was the same fact said twice.
    if (s_.get("photos") or {}).get("items"):
        # A student's pictures are not the school's: the chip says whose camera it was.
        out.append("Photographs from a student"
                   if (s_["photos"].get("source") or "sent") == "student"
                   else "Photographs from the school")
    if s_.get("confidence") == "low" and not is_pick:
        out.append("Provisional, verifying")
    for t in out:
        if t not in SCHOOL_TAGS:
            raise SystemExit(f"build-atlas-pages: {s_['name']!r} carries a tag that is not in "
                             f"SCHOOL_TAGS: {t!r}. The set is closed on purpose.")
    return out, is_pick


def school_teachers(s_):
    """Who teaches THIS course, or the blank said out loud.

    ⛔ Never filled from the destination's `masters`. Those are the town's names and the
    record does not say which room any of them stands in.
    """
    # `teachers` (17 September 2026, Arnaud on Tokyo: "look better for the names"): what
    # the school's OWN teacher page says, read on a day, in the form the school prints —
    # names in kanji stay in kanji, because a romanised given name is a reading we would
    # be guessing. Either named groups by what each person teaches, or a count with the
    # page that names them all, when the list is longer than a card can carry.
    t = s_.get("teachers") or {}
    if t:
        if not (t.get("from") and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(t.get("read", "")))):
            raise SystemExit(f'build-atlas-pages: {s_["name"]!r} names teachers with no `from` '
                             "(the school's teacher page) or no `read` (YYYY-MM-DD).")
        page = (f' <a class="school-url" rel="nofollow noopener" target="_blank" '
                f'href="{e(t["from"])}">their teacher page ↗</a>')
        if t.get("groups"):
            # A blurb that already names every one of them says this row already. Tokyo
            # Sushi Academy's names its seven instructors; a row under it would be the
            # redite this card was built to remove.
            if all(n.split(" (")[0] in (s_.get("blurb") or "") for _, ns in t["groups"] for n in ns):
                return ""
            body = " · ".join(f'{e(role)}: {e(", ".join(ns))}' for role, ns in t["groups"])
            return f'<p class="steach"><span class="steachlab">Who teaches it</span>{body}.{page}</p>'
        if t.get("count") and t.get("of"):
            return (f'<p class="steach"><span class="steachlab">Who teaches it</span>'
                    f'{int(t["count"])} {e(t["of"])}, each named on{page}</p>')
        raise SystemExit(f'build-atlas-pages: {s_["name"]!r} has `teachers` with neither groups '
                         "nor a count.")
    names = [n for n in (s_.get("masters") or []) if str(n).strip()]
    if names:
        return ('<p style="margin:0 0 10px"><strong style="font-weight:500">Who teaches it</strong> — '
                + e(" · ".join(names)) + "</p>")
    # ⛔ AND NOTHING WHEN THERE IS NOTHING. The first version printed "we have not
    # established who teaches this course" on every school without the field — and on
    # Tokyo Sushi Academy that sentence landed directly under a blurb naming seven
    # instructors and the day it was checked. That is an ASSERTED NEGATIVE, the fault
    # this standard already carries a public correction for: "failed" requires evidence
    # of failure, and we had not looked, we had simply not stored it in a field.
    # Silence is honest here; a sentence claiming a blank we never verified is not.
    return ""


# ---------- a school is a card, like a place (16 September 2026) ----------
# Arnaud, on the Tokyo sheet: "present the schools for each place of each skill like the
# places cards … dont make it repetitive like it is now quoting school twice etc.. put
# both at the same and each with its uniqueness tags, and informations."
#
# What the fold did wrong, measured on that page: the pick printed FOUR descriptions of
# one school (its blurb, "why this school", the course description and a fit line, three
# of them saying "Japan's first sushi school"), its address twice (a Visit link and a
# Contact link), and its teachers three times (the blurb, "their own page says", and the
# town's names below). The other three schools were a name and one grey line. So:
#
#   · every school is the same open card, at the same size, in the same order of parts;
#   · the facts a reader compares on — where, how long, in what language, how many in
#     the room, what you leave with, what it costs — sit in one labelled row, and a fact
#     that is IDENTICAL on every school in the town is dropped (the comparison table's
#     law: a column that never differs is not a comparison);
#   · what makes a school unlike the others in its town is a TAG, allocated from those
#     facts and only when exactly one school holds it — never typed by hand;
#   · the prose is printed once. The fit line and "why this school" came off the card:
#     the facts row now says what they summarised. The course's own description stays,
#     one click down, because it is the only place the syllabus is written.
#
# ⛔ A FACT CARRIES THE PAGE IT WAS READ ON AND THE DAY. `facts.from` + `facts.read`, or
# the build stops — a chip with no source is a badge, and this map does not award badges.
# ⛔ WHAT A SCHOOL'S OWN PAGE SAYS HAS CHANGED (17 September 2026, after reading 237 of
# them). Some had closed, some no longer run the course we listed, some have lost the
# domain we link. None of that is a reason to delete the name: a reader who comes looking
# for it has to find out what happened, and an entry that quietly vanishes teaches nobody.
# So the card keeps its place and says its standing, in the school's own words where there
# are any — with the page and the day behind it, like every other fact here.
#
# ⛔ And a standing is never inferred. "Closed" means the school says so. A course we can
# no longer find is "course-gone", not "closed" — the difference is the whole standard:
# "failed" requires evidence of failure, and a wall is not a grave.
SCHOOL_STANDING = {
    "closed":      ("Closed", "#4e7b78"),
    "paused":      ("Closed for now", "#4e7b78"),
    "course-gone": ("This course is not listed now", None),
    "site-gone":   ("The site we link is no longer theirs", None),
    # ⚠ Not the same as site-gone: the domain answers nobody at all. Atmavikasa's stopped
    # resolving at every public resolver in September 2026 — and it is the school that
    # asked us to publish that address.
    "site-down":   ("Their site is not answering", None),
    "not-here":    ("Not taught in this town", None),
}


def school_standing(s_):
    st = s_.get("standing") or {}
    if not st:
        return None
    if st.get("state") not in SCHOOL_STANDING:
        raise SystemExit(f'build-atlas-pages: {s_["name"]!r} has standing '
                         f'{st.get("state")!r}, which is not one of {sorted(SCHOOL_STANDING)}.')
    if not ((st.get("what") or "").strip() and st.get("from")
            and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(st.get("read", "")))):
        raise SystemExit(f'build-atlas-pages: {s_["name"]!r} has a standing with no `what`, '
                         "`from` or `read`. Saying a school has stopped is the strongest claim "
                         "on this map; it carries the page it was read on and the day.")
    return st


SCHOOL_FACT_KEYS = (
    ("where", "Where"), ("length", "How long"), ("format", "Format"),
    ("language", "Taught in"), ("class", "Class size"), ("credential", "You leave with"),
    ("price", "Price"),
)
# `corrected`: the day the school itself corrected these facts in writing (25 Dec 2026).
# Without it the line "Facts read on the school's own pages" claims a page as the source
# of a figure that came by mail.
_FACT_META = {"priceNote", "read", "from", "corrected"}


def school_facts(d, x, s_, is_pick):
    """{key: text} for one school. Its own `facts` first; the pick falls back to the
    featured course, which is the same record the old fold printed as chips."""
    f = s_.get("facts") or {}
    if f:
        bad = set(f) - {k for k, _ in SCHOOL_FACT_KEYS} - _FACT_META
        if bad:
            raise SystemExit(f'build-atlas-pages: {s_["name"]!r} has facts the card cannot '
                             f'label: {sorted(bad)}. The keys are SCHOOL_FACT_KEYS, closed.')
        if not (re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(f.get("read", ""))) and f.get("from")):
            raise SystemExit(f'build-atlas-pages: {s_["name"]!r} carries facts with no '
                             "`from` (the school's own pages) or no `read` (YYYY-MM-DD). "
                             "A fact nobody can check is a badge.")
        out = {k: str(f[k]).strip() for k, _ in SCHOOL_FACT_KEYS if str(f.get(k) or "").strip()}
        # ⛔ THE SHAPE IS PART OF THE FACT (17 September 2026, when 237 schools were read at
        # once). The tags compare these strings, so a length that does not start with a
        # number, a class size that is not a number, or a price the currency toggle cannot
        # read would silently fall out of every comparison and the card would still look
        # finished. Each one stops the build instead.
        _shape = {
            "length": (lambda v: _weeks(v) is not None and re.match(r"\d", v), "start with a number and a unit"),
            "class": (lambda v: re.match(r"\d", v), "start with the number"),
            # One amount, currency first. A currency the toggle cannot convert (MAD, IDR, KES…)
            # still prints — as the school wrote it, with no conversion offered.
            "price": (lambda v: len(v) <= 24 and re.search(r"\d", v) and
                      (parse_money(v) is not None or re.match(r"^([A-Z]{3}\s?|[₹฿₩₱₫]\s?)\d", v)),
                      "be one amount with its currency"),
            "where": (lambda v: len(v) <= 40, "be 40 characters or fewer"),
        }
        for k, v in out.items():
            ok, rule = _shape.get(k, (lambda v: True, ""))
            if not ok(v) or len(v) > 90:
                raise SystemExit(f'build-atlas-pages: {s_["name"]!r} fact {k}={v!r} must '
                                 f'{rule or "be 90 characters or fewer"}.')
        return out
    if not is_pick:
        return {}
    ft = d.get("featured") or {}
    out = {}
    if ft.get("duration"):
        out["length"] = ft["duration"]
    if ft.get("format"):
        out["format"] = ft["format"]
    if ft.get("certification") not in (None, "", "—"):
        out["credential"] = ft["certification"]
    return out


def _weeks(text):
    """(shortest, longest) in weeks from "5 weeks", "2 or 3 years", or None."""
    m = re.search(r"(\d+(?:\.\d+)?)(?:\s*(?:or|to|–|-)\s*(\d+(?:\.\d+)?))?\s*-?\s*"
                  r"(hour|night|day|week|month|year)s?\b", text or "", re.I)
    if not m:
        return None
    k = {"hour": 1 / 168, "night": 1 / 7, "day": 1 / 7, "week": 1, "month": 52 / 12, "year": 52}[m.group(3).lower()]
    lo = float(m.group(1)) * k
    return lo, float(m.group(2) or m.group(1)) * k


_SCHOOL_LABEL_RULES = (
    # name, value of a school (None = does not publish it), holder test over all values
    ("Taught in English",
     lambda fa: (fa.get("language") or None) and bool(re.match(r"english\b", fa["language"], re.I)),
     lambda v, vals: v is True and any(o is False for o in vals)),
    ("Smallest class here",
     lambda fa: int(m.group(0)) if (m := re.search(r"\d+", fa.get("class") or "")) else None,
     lambda v, vals: v == min(o for o in vals if o is not None)),
    ("Shortest course here",
     lambda fa: (w[0] if (w := _weeks(fa.get("length"))) else None),
     lambda v, vals: v == min(o for o in vals if o is not None)),
    ("Longest training here",
     lambda fa: (w[1] if (w := _weeks(fa.get("length"))) else None),
     lambda v, vals: v == max(o for o in vals if o is not None)),
    ("Aims at a national licence",
     lambda fa: (fa.get("credential") or None) and bool(re.search(r"licen[cs]e", fa["credential"], re.I)),
     lambda v, vals: v is True and any(o is False for o in vals)),
)


def school_labels(facts_by_school):
    """{school name: [labels]}. A label goes to a school only when it is the ONE school in
    this town it is true of, and at least two schools publish the fact it is read from —
    "smallest class" against nobody is not a comparison."""
    out = {n: [] for n in facts_by_school}
    for name, value, holds in _SCHOOL_LABEL_RULES:
        vals = {n: value(fa) for n, fa in facts_by_school.items()}
        known = [v for v in vals.values() if v is not None]
        if len(known) < 2:
            continue
        holders = [n for n, v in vals.items() if v is not None and holds(v, known)]
        if len(holders) == 1:
            out[holders[0]].append(name)
    return out


def distinct_facts(facts_by_school):
    """Drop, from every card, a fact that reads the same on every school in the town."""
    if len(facts_by_school) < 2:
        return facts_by_school
    for key, _ in SCHOOL_FACT_KEYS:
        vals = [fa.get(key) for fa in facts_by_school.values()]
        if all(vals) and len({v.strip().lower() for v in vals}) == 1:
            for fa in facts_by_school.values():
                fa.pop(key, None)
    return facts_by_school


def school_card(d, x, s_, page_id, facts=None, labels=()):
    """One school, open, the same shape as every other school on the page."""
    tags, is_pick = school_tags(d, x, s_, page_id)
    stand = school_standing(s_)
    tags = tags + [t for t in labels if t not in tags]
    for t in tags:
        if stand and t == SCHOOL_STANDING[stand["state"]][0]:
            continue
        if t not in SCHOOL_TAGS:
            raise SystemExit(f"build-atlas-pages: {s_['name']!r} drew a tag outside SCHOOL_TAGS: {t!r}.")

    if stand:
        tags = [SCHOOL_STANDING[stand["state"]][0]] + [t for t in tags if not t.startswith("Best course")]

    def _chip(t):
        if stand and t == SCHOOL_STANDING[stand["state"]][0]:
            col = SCHOOL_STANDING[stand["state"]][1]
            return (f'<span class="stag" style="color:{col};border-color:rgba(78,123,120,.45)">{e(t)}</span>'
                    if col else f'<span class="stag">{e(t)}</span>')
        if t.startswith("Best course"):
            return f'<span class="stag gold">★ {e(t)}</span>'
        if t == "Rising star":
            return f'<span class="stag ember">{e(t)}</span>'
        if t in _SCHOOL_LABELS:
            return f'<span class="stag sea">{e(t)}</span>'
        return f'<span class="stag">{e(t)}</span>'
    # The face carries only what changes a decision: the pick, a partnership, a standing.
    # The comparison labels (shortest, longest, photographed…) were four chips across the
    # photograph — Arnaud, 4 Nov 2026: "too much writing". The facts they summarised are
    # printed on the card itself.
    tags = [t for t in tags if t.startswith("Best course") or t == "We work together"
            or (stand and t == SCHOOL_STANDING[stand["state"]][0])]
    chips = "".join(_chip(t) for t in tags)

    _sh = (s_.get("photos") or {})
    _thumb = ((_sh.get("thumb") or "").strip() or ((_sh.get("items") or [{}])[0].get("src", "")))
    shot = ""
    if _thumb:
        _alt = next((i.get("alt", "") for i in (_sh.get("items") or []) if i["src"] == _thumb), "")
        if not _alt.strip():
            raise SystemExit(f'build-atlas-pages: the row thumbnail for {s_["name"]!r} has no alt text.')
        shot = (f'<img class="schoolshot" src="{e(_thumb)}" alt="{e(_alt)}" '
                f'width="150" height="150" loading="lazy" decoding="async">')

    facts = dict(facts if facts is not None else school_facts(d, x, s_, is_pick))
    ft = d.get("featured") or {}
    own = s_.get("facts") or {}
    # The price: the school's own fact, or the pick's "from" — never "price on request",
    # which is a claim about the school we did not check.
    price_html = ""
    if facts.get("price"):
        price_html = money_html(facts.pop("price"))
        if own.get("priceNote"):
            price_html += f' <span class="snote">{e(own["priceNote"])}</span>'
    elif is_pick and (ps := price_start(ft)) and ps != "Donation-based":
        price_html = ("about " if price_is_approx(ft) else "from ") + money_html(ps)
    elif is_pick and ps == "Donation-based":
        price_html = "Donation-based"
    # ⭐ Arnaud, 4 Nov 2026: "make the school card more simple, there is too much writing".
    # The face keeps three facts a reader decides on — how long, in what language, what it
    # costs. Every other fact moves into the one fold below; nothing is deleted.
    _FACE = ("length", "language")
    cells = "".join(f'<div><dt>{lab}</dt><dd>{e(facts[k])}</dd></div>'
                    for k, lab in SCHOOL_FACT_KEYS if facts.get(k) and k in _FACE)
    if price_html:
        cells += f'<div><dt>Price</dt><dd>{price_html}</dd></div>'
    facts_html = f'<dl class="sfacts">{cells}</dl>' if cells else ""
    rest = "".join(f'<div><dt>{lab}</dt><dd>{e(facts[k])}</dd></div>'
                   for k, lab in SCHOOL_FACT_KEYS if facts.get(k) and k not in _FACE)
    rest_html = f'<dl class="sfacts">{rest}</dl>' if rest else ""

    blurb = f'<p class="sblurb">{e(s_["blurb"])}</p>' if s_.get("blurb") else ""
    # A school's standing (closed, no longer runs it) stays on the face: it is the one
    # sentence a reader must not miss.
    stand_html = (f'<p class="sstand">{e(stand["what"])} '
                  f'<a class="school-url" rel="nofollow noopener" target="_blank" '
                  f'href="{e(stand["from"])}">read on their site, {e(pretty_date(stand["read"]))} ↗</a></p>'
                  if stand else "")
    teachers = school_teachers(s_)

    more = ""
    if is_pick:
        _future, _gone = future_sessions(ft)
        sessions = ("" if not (_future or _gone) else
                    '<p class="meta" style="margin-top:8px">'
                    + ("Next sessions: " + e(" · ".join(_future[:4])) if _future else
                       "The dates we hold for this one have all run. Ask the school for the "
                       "next intake — and tell me what they say.") + "</p>")
        body = (f'<p>{e(ft["description"])}</p>' if ft.get("description") else "") + sessions + alts_block(ft)
        if body:
            more += f'<h4 class="smh">What the course covers</h4>{body}'
    photos = photo_block(x, only=s_)
    if photos:
        # ⚠ Ruling 5 (25 Sept) had the photographs open by default. Arnaud, 4 Nov 2026,
        # wants the photograph to BE the card: the cover now carries it, and the rest of the
        # school's frames sit in the fold with everything else.
        _who = ("Photographs from a student" if ((s_.get("photos") or {}).get("source") or "sent") == "student"
                else "Photographs from the school")
        more += f'<h4 class="smh">{_who}</h4>{photos}'

    # The rating: the school's own, or the pick's cited sources. One line, never a section.
    rates = []
    if s_.get("rating"):
        rurl = s_.get("ratingUrl") or s_.get("url")
        rates.append((s_["rating"], s_.get("ratingCount"), s_.get("ratingSource", ""), rurl))
    if is_pick:
        r = RATINGS.get(d["id"]) or {}
        if r.get("destId") == x["id"]:
            srcs = r.get("sources")
            if srcs is None:
                srcs = ([{"source": r["source"], "stars": r["stars"], "count": r.get("count"), "url": r["url"]}]
                        if r.get("stars") and r.get("url") and _clean_source(r.get("source")) else [])
            rates += [(s["stars"], s.get("count"), s["source"], s["url"])
                      for s in srcs if s.get("stars") and s.get("url")]
    rating_html = "".join(
        f'<span class="srate"><span class="dots">★</span> {e(str(st))}/5'
        f'{f" · {e(str(c))} reviews" if c else ""} on '
        + (f'<a class="school-url" rel="nofollow noopener" target="_blank" href="{e(u)}">{e(src)} ↗</a>' if u else e(src))
        + "</span>" for st, c, src, u in rates)

    # ONE address. The pick links its course page, where you would book; every other
    # school its own url.
    href = (ft.get("url") if is_pick and ft.get("url") else s_.get("url"))
    visit = (f'<a class="school-url svisit" rel="nofollow noopener" target="_blank" href="{e(href)}">'
             f'Visit {e(s_["name"])} ↗</a>') if href else ""
    # One tap, on the school itself (Arnaud, 4 Nov 2026: "I'm interested by this
    # school… so it's easy for people to reach me"). intent-capture.js opens the
    # address dialog and reads the school, the craft and the place off this card's own
    # li; with no script it is a jump to the note. Not on a room nobody can book: a
    # school with a standing says so in its own line and asks for nothing.
    # A school that asked us for no relationship (Taiwa Gakuen, 12 Nov 2026): the facts
    # stay, read on its own pages, but no lead is collected under its name and the card
    # says plainly that we have no link with it.
    indep = (s_.get("independent") or "").strip()
    interest = ("" if (stand or indep) else
                '<a class="school-url sinterest" href="#letter" data-interest>'
                "I&rsquo;m interested in this school &rarr;</a>")
    indep_html = f'<p class="snote">{e(indep)}</p>' if indep else ""
    foot = (f'<div class="sfoot">{visit}{rating_html}{interest}</div>{indep_html}'
            if (visit or rating_html or interest) else indep_html)
    _corr = (f'; corrected by the school in writing, {e(pretty_date(own["corrected"]))}'
             if own.get("corrected") else "")
    read = (f'<p class="sread">Facts read on the school\'s own pages, {e(pretty_date(own["read"]))}{_corr}.</p>'
            if own.get("read") else "")

    # The fold: everything that is not on the face, in one place, closed.
    _rate = f'<div class="sfoot">{rating_html}</div>' if rating_html else ""
    fold_body = rest_html + teachers + blurb + more + _rate + read
    fold = (f'<details class="smore sall"><summary>More about this school</summary>{fold_body}</details>'
            if fold_body else "")
    foot = (f'<div class="sfoot">{visit}{interest}</div>{indep_html}' if (visit or interest) else indep_html)
    head = ((f'<div class="stags">{chips}</div>' if chips else "")
            + f'<h3 class="sname">{e(s_["name"])}</h3>'
            + (f'<div class="scourse">{e(s_["course"])}</div>' if s_.get("course") else ""))
    if _thumb:
        # ⭐ THE CARD IS THE PHOTOGRAPH (Arnaud, 4 Nov 2026: "the photo taking all the card,
        # same like masterclass presentation"). The school's own frame fills the top of the
        # card edge to edge; its name sits on the foot of the picture, in paper, over a fade.
        _cover = (_sh.get("card") or "").strip() or _thumb
        _calt = next((i.get("alt", "") for i in (_sh.get("items") or []) if i["src"] == _cover), "") or _alt
        _foc = (_sh.get("focal") or "").strip()
        head = (f'<div class="scover"><img src="{e(_cover)}" alt="{e(_calt)}" loading="lazy" decoding="async"'
                + (f' style="object-position:{e(_foc)}"' if _foc else "")
                + f'><div class="scap">{head}</div></div>')
    return (f'<li class="school"{" data-cover" if _thumb else ""} data-school="{e(s_["name"])}" data-craft="{e(d["id"])}" data-dest="{e(x["id"])}">'
            + f'{head}{stand_html}{facts_html}{foot}{fold}</li>')


_SCHOOL_LABELS = {r[0] for r in _SCHOOL_LABEL_RULES}


def schools_list(d, x):
    """The schools of one town as cards: the pick first, then the record's own order."""
    seen, schools = set(), []
    for s in x.get("schoolsInfo", []) or [{"name": n} for n in x["schools"]]:
        if s["name"].lower() in seen:
            continue
        seen.add(s["name"].lower())
        schools.append(s)
    picks = [s for s in schools if school_tags(d, x, s, x["id"])[1] and not school_standing(s)]
    rest = [s for s in schools if s not in picks and not school_standing(s)]
    # A school that has closed, or no longer runs what we listed, goes last and is left out
    # of the comparison: "smallest class here" against a room nobody can book is not a fact
    # about the town, and the label would read as a recommendation.
    schools = picks + rest + [s for s in schools if school_standing(s)]
    facts = distinct_facts({s["name"]: school_facts(d, x, s, s in picks) for s in schools})
    labels = school_labels({n: f for n, f in facts.items()
                            if not school_standing(next(s for s in schools if s["name"] == n))})
    labels = {s["name"]: labels.get(s["name"], []) for s in schools}
    return schools, [school_card(d, x, s, x["id"], facts=facts[s["name"]], labels=labels[s["name"]])
                     for s in schools]


def schools_rail(rows):
    """The schools of a town, as a swipe rail — the same arrows and the same
    no-script fallback as places_rail(), reusing its CSS (.prail-track/.pr-arrow)
    rather than a second set of rules for what is visually the same control.

    Arnaud, 4 Nov 2026: "same for the school in the place card, make another way of
    swiping or seeing them that is direct when you click on the place." One school
    is nothing to swipe between — it keeps the plain list it already had, full width.
    """
    if len(rows) <= 1:
        return f'<ul class="schools">{"".join(rows)}</ul>'
    arrows = ('<button type="button" class="pr-arrow pr-prev" data-cr="prev" aria-label="Previous school">&#8249;</button>'
              '<button type="button" class="pr-arrow pr-next" data-cr="next" aria-label="Next school">&#8250;</button>')
    # ⚠ atlas_hub.RAIL_JS finds a rail by walking `.crail-wrap` ancestors for its
    # `.crail` and its `[data-cr]` pair — a `.prail-track` with no `.crail-wrap`
    # around it renders arrows that do nothing on click (caught by actually clicking
    # one in a render check, not by reading the CSS). places_rail() carries both
    # classes on its own wrapper; this merges them onto the one div rather than
    # nesting a second, since .crail-wrap contributes only position:relative, which
    # .prail-track already sets.
    return f'<div class="prail-track crail-wrap"><ul class="schools crail prail">{"".join(rows)}</ul>{arrows}</div>'


# ---------- the place intro: the town, not the craft ----------
# Arnaud, 13 September 2026, on the gastronomy ranking: "when talking about a place, a
# school, I want all the information regarding it — is there a strong community, the part
# you already checked, but also the culture, the nature, the people, the food, so a reader
# that wants to learn a special skill has the perfect picture of the place."
#
# A destination sheet carried the craft, the school, the teacher, the lineage, the room and
# the credential, and NOTHING about the town it stands in. That is not an oversight: every
# other prose field on this map is fenced to the craft on purpose. `why` is the reason to
# go, a learn line "may say nothing its own why does not already say", a community line is
# how we know who is already there. Not one of them is allowed to say what the place is
# LIKE, so not one of them ever did.
#
# THE FORM IS HIS TOO, and it is the whole brief: "no details, the main things must be the
# craft and the school, but just develop a bit more on the vibe there so people can picture
# it. Dont make beats, I want all to be described in kind of an intro." One paragraph, at
# the top, and then the page goes back to work.
#
# The three prohibitions it inherits from the community line, because they are the same
# three every time:
#   IT DESCRIBES, IT DOES NOT GRADE. The Measure is where a judgement with a name on it
#     lives; a second verdict in different words is a grade nobody signed.
#   IT MAY NOT RESTATE THE `why` — which prints twice on this page already, once as the
#     hero lead and once inside the card — nor the community line four lines below it.
#   A PLACE WITH NO INTRO SHOWS NONE. An absence is honest, a filler sentence is not.
#
# And one that is new, because a place description is exactly where it bites:
#   NO ASSERTED NEGATIVE. "Nothing is open after nine", "there is no scene here" — the
#     standard already says "failed" requires evidence of failure, and it says so in a
#     public correction log on chef-at-sea after that precise fault. An absence is written
#     as an absence, never as a finding.
PLACE_INTROS = MANIFEST.get("placeIntros", {})

# An intro, not an article. The budget IS the form: he asked for "a bit more on the vibe",
# and the school still has to own the page this is printed on.
PLACE_INTRO_MAX_WORDS = 200

# The union of the two houses' banned lists — ET's (CLAUDE.md) and the terroir agent's.
# Terroir keeps its own because a place description is where this vocabulary breeds: every
# word here is an adjective doing the job a fact should be doing.
_INTRO_BANNED = (
    "transformation", "transformational", "life-changing", "vacation", "holiday",
    "luxury", "easy", "journey", "curated", "unlock", "elevate", "elevated", "empower",
    "artisanal", "delicious", "vibrant", "charming", "quaint", "stunning", "breathtaking",
    "hidden gem", "must-try", "must-see", "iconic", "bustling", "paradise", "unspoilt",
    "unspoiled", "world-class", "best-kept",
)

_INTRO_REQUIRED = ("text", "sources", "checker", "date")
_SOURCE_REQUIRED = ("url", "what", "read")


def _intro_hay(d, x, p):
    """Everything an intro may draw a name or a number from.

    This is where the block departs from every prose field before it, and the departure is
    the point. A learn line is provenance-checked against the craft row because it may say
    nothing the craft row does not. An intro about a town's weather, its market and what is
    eaten there introduces nouns that row cannot contain — by construction, not by sloppiness.
    So the sources it CITES become its haystack: a name in the prose that appears in neither
    the record nor a cited source is a name no reader could check, and it does not ship.
    """
    return atlas_hub._prov_norm(" ".join([
        x.get("why", ""), d.get("blurb", ""), x.get("place", ""), x.get("country", ""),
        x.get("region", ""), x.get("bestSeason", ""), x.get("level", ""),
        " ".join(x.get("masters") or []), " ".join(x.get("lineage") or []),
        " ".join((s.get("name") or "") + " " + (s.get("course") or "") + " " + (s.get("blurb") or "")
                 for s in (x.get("schoolsInfo") or [])),
        " ".join((src.get("what") or "") + " " + (src.get("url") or "")
                 for src in (p.get("sources") or [])),
    ]))


def _intro_fail(did, msg):
    raise SystemExit(f"build-atlas-pages: the place intro on {did} {msg}")


_BY_DEST = {x["id"]: (d, x) for d in DISC for x in d["destinations"]}

for _did, _p in sorted(PLACE_INTROS.items()):
    if _did not in _BY_DEST:
        raise SystemExit("build-atlas-pages: placeIntros names destinations that do not "
                         f"exist: {_did}")
    _d, _x = _BY_DEST[_did]
    if not isinstance(_p, dict):
        _intro_fail(_did, "is not an object — it needs text, sources, checker and date.")

    # An intro ships with a name and a day on it, or it does not ship. Same law as a grade:
    # the checker is the one field no script may ever fill in for a person.
    _missing = [k for k in _INTRO_REQUIRED if not _p.get(k)]
    if _missing:
        _intro_fail(_did, "is missing " + ", ".join(_missing)
                    + ".\n  An intro ships with its sources, a checker and a date, or it does not ship.")
    if _grade_day(_p["date"]) is None:
        _intro_fail(_did, f'has a date this build cannot read: {_p["date"]!r} '
                    '(expected e.g. "13 September 2026").')

    _text = str(_p["text"]).strip()
    _words = re.findall(r"[^\s]+", _text)
    if len(_words) > PLACE_INTRO_MAX_WORDS:
        _intro_fail(_did, f"runs to {len(_words)} words, over the {PLACE_INTRO_MAX_WORDS} "
                    "the form allows.\n  It is an intro. The craft and the school own this page.")

    # ⚠ NEVER CENSOR A CITED NAME. The terroir gate learned this by flagging a real
    # newspaper headline it was quoting. "Artisanal talavera of Puebla and Tlaxcala" is
    # the name UNESCO inscribed, and refusing it would force a paragraph to misname the
    # thing it is about. So a banned word is allowed when it also appears in one of this
    # intro's own source `what` strings — which cannot be invented, because a `what` has
    # to be readable verbatim on the page it cites and the night check re-reads it.
    _low = _text.lower()
    _quoted = " ".join((_s.get("what") or "") for _s in _p["sources"]).lower()
    for _w in _INTRO_BANNED:
        _pat = r"(?<![a-z])" + re.escape(_w) + r"(?![a-z])"
        if re.search(_pat, _low) and not re.search(_pat, _quoted):
            _intro_fail(_did, f'uses a banned word: "{_w}".\n'
                        "  Every word on that list is an adjective doing the job a fact should do.\n"
                        "  (If it is part of a name one of your sources publishes, cite that name.)")

    # The sources, and the one rule that decides whether they are evidence at all.
    _sell = _selling_hosts(_d)
    for _src in _p["sources"]:
        _gone = [k for k in _SOURCE_REQUIRED if not (_src.get(k) or "").strip()]
        if _gone:
            _intro_fail(_did, "has a source missing " + ", ".join(_gone)
                        + ".\n  A source is a url, the fact it carries, and the day it was read.")
        if not re.match(r"https?://", _src["url"], re.I):
            _intro_fail(_did, f'has a source that is not a url: {_src["url"]!r}')
        if _grade_day(_src["read"]) is None:
            _intro_fail(_did, f'has a source read on a date this build cannot read: {_src["read"]!r}')
        _h = _host(_src["url"])
        if _h and _h in _sell:
            _intro_fail(_did, f'cites {_h}, which sells a course on this craft.\n'
                        "  A school's own page is not evidence about its town. Cite a market, a\n"
                        "  festival, a trade body, a state listing — somebody with nothing to sell.")

    # Provenance. Numbers and names come from the record or from a cited source, or they
    # come from nowhere a reader can follow.
    _hay = _intro_hay(_d, _x, _p)
    for _n in re.findall(r"\d[\d,–-]*", _text):
        _tok = atlas_hub._prov_norm(_n).strip("-")
        if _tok and _tok not in _hay:
            _intro_fail(_did, f'asserts a number nothing carries: "{_n}".\n'
                        "  Put the fact in a source's `what`, or take the number out.")
    # ⚠ A SENTENCE-INITIAL CAPITAL IS NOT A NAME, and this is the one change the guard
    # needed to work on prose at all. learn_line_drift() gets away without it because a
    # learn line is one clause that starts with "Learn" — a word already on the stop list.
    # A paragraph has five sentences, and "Keep one afternoon for…" would be reported as
    # an unsourced proper noun called "Keep". So a token that opens a sentence is skipped.
    # The residual gap is a real name that only ever appears at the start of a sentence,
    # which is why this guard is a floor under a human read and not a substitute for one.
    for _m in re.finditer(r"\b[A-Z][\w'’À-ɏ-]{2,}", _text):
        _w = _m.group(0)
        _before = _text[:_m.start()].rstrip()
        if not _before or _before[-1] in ".!?:—":
            continue
        _nw = atlas_hub._prov_norm(_w)
        if _nw in atlas_hub._PROV_STOP:
            continue
        if _nw.endswith("'s"):
            _nw = _nw[:-2]
        if _nw not in _hay and _nw.rstrip("s") not in _hay:
            _intro_fail(_did, f'names something nothing carries: "{_w}".\n'
                        "  Put it in a source's `what`, or take the name out.")

    # The redite check, both ways. The `why` is the reason to GO and prints twice on this
    # page already; the community line is how we know who is there. An intro that echoes
    # either is padding on a page whose whole argument is that nothing here is padding.
    for _other, _what in ((_x.get("why"), "its own `why`"),
                          (COMMUNITY_LINES.get(_did), "its own community line")):
        _run = _shared_run(_text, _other)
        if _run:
            _intro_fail(_did, f'repeats {_what}:\n  "…{_run}…"\n'
                        "  Say the thing the other one does not.")


def place_intro(x):
    """The town, in one paragraph, above everything the page says about the craft.

    Silent when nothing has been written for a place. The sources fold underneath because
    citations belong at the foot and never inside the prose — the paragraph has to read as
    somebody talking, and a sentence with a link in its middle never does.
    """
    p = PLACE_INTROS.get(x["id"])
    if not p:
        return ""
    t = str(p.get("text") or "").strip()
    if not t:
        return ""
    # ⛔ THE SOURCES COME OFF THE PAGE. Arnaud, 14 September 2026: "pas besoin de mettre
    # 'where this comes from' — supprime ça." They are still REQUIRED in the data, still
    # refused by the build when missing, still refused when they come from a host selling
    # the course, and still re-read every night by night-check.py. What changed is that a
    # reader no longer sees them. ⚠ That is a real loss and it should be said plainly
    # rather than quietly absorbed: the page now asks to be believed on the paragraph
    # alone, where before it showed its working. The evidence did not weaken; its
    # visibility did.
    return (
        '<section><div class="wrap">'
        f'<div class="mono">{atlas_hub.PLACE_INTRO_MARK}</div>'
        f'<p style="margin:10px 0 0;font-size:16.5px;line-height:1.72;max-width:62ch">{e(t)}</p>'
        # ⚠ The SOURCES came off; the SIGNATURE does not. "Every check carries its date and
        # a named checker" is a standing rule, and it was only ever inside that fold by
        # accident of layout. A dated paragraph with nobody's name on it is a house voice.
        f'<p class="mono" style="margin:12px 0 0;opacity:.6;font-size:11px">'
        f'Last checked \u00b7 {e(p["checker"])} \u00b7 {e(p["date"])}</p>'
        '</div></section>')


# ---------- clear the pages we own, keep the ones we don't ----------
# This used to be shutil.rmtree(OUT). It isn't any more: seven Atlas sheets in here
# were written by hand and exist in no data file, and nine small stubs keep URLs that
# have already been shared alive. A rebuild used to delete all sixteen.
OUT.mkdir(parents=True, exist_ok=True)
# The filenames this script is responsible for: one per craft, one per place.
OWNED = ({f'{d["id"]}.html' for d in DISC}
         | {f'{x["id"]}.html' for d in DISC for x in d["destinations"]}
         | {"index.html"})
_kept, _unknown = 0, []
for f in sorted(OUT.glob("*.html")):
    if f.name in PRESERVE:
        _kept += 1
        continue
    txt = f.read_text(errors="ignore")
    # Our own place stub, from this run's marker or simply by sitting at a slug we own.
    if STUB_MARK in txt or ('http-equiv="refresh"' in txt and 'class="spine"' not in txt
                            and f.name in OWNED):
        f.unlink()
        continue
    if 'class="spine"' in txt or 'http-equiv="refresh"' in txt:
        # Hand-written, or a redirect somebody added deliberately, and nobody recorded
        # it in the manifest — most likely a sheet merged from a skill-sheet PR or
        # published by the nightly concierge. Keep it, AND refuse to overwrite it below.
        _unknown.append(f.name)
        _kept += 1
        continue
    f.unlink()
# Anything we decided to keep is also off-limits to the generators further down. Keeping
# a hand-written sheet and then regenerating over it a hundred lines later would stamp
# "Not open yet" across a page that IS the research.
KEEP = PRESERVE | set(_unknown)
if _unknown:
    print("! kept " + str(len(_unknown)) + " hand-written page(s) missing from data/atlas-extra-sheets.json.")
    print("  They were NOT regenerated. Add them to the manifest so it stays deliberate:")
    for n in _unknown:
        print("    " + n)

urls = ["/atlas/"]

# ---------- destination pages ----------
for d in DISC:
    for x in d["destinations"]:
        if f'{x["id"]}.html' in KEEP:
            continue
        # A craft nobody has asked for keeps its place URLs alive as stubs, and out
        # of the sitemap. The research on those pages is the whole point of the gate.
        if not is_open(d["id"]):
            (OUT / f'{x["id"]}.html').write_text(
                dest_stub(x["id"], d["id"], d["discipline"], x["place"], x["country"]))
            continue
        if is_closed(x):
            title = (f'{d["discipline"]} in {x["place"]}, {x["country"]} — where it started, '
                     "and what is actually there")
        else:
            title = f'Learn {d["discipline"]} in {x["place"]}, {x["country"]} — schools, masters & the community'
        desc = (x["why"][:155] + "…") if len(x["why"]) > 156 else x["why"]
        path = f'/atlas/{x["id"]}'
        urls.append(path)

        schools_html = ""
        _schools, rows = schools_list(d, x)
        if rows:
            feat = d.get("featured") or {}
            if feat.get("confidence") == "low":
                vnote = ('<p class="meta" style="margin-bottom:12px;color:var(--ember);opacity:.85">'
                         'Honest note: this one is still provisional — I\'m verifying it. Treat it as a lead worth checking, not a verdict.</p>')
            else:
                vnote = ('<p class="meta" style="margin-bottom:12px">'
                         'Researched by hand against each school\'s own course pages \u00b7 Arnaud Callier. '
                         'No school paid to be listed.</p>')
            if is_closed(x):
                vnote = ('<p class="meta" style="margin-bottom:12px">'
                         "Checked by hand against each place's own pages. Nothing below is a course "
                         "you can book, and nothing here paid to be listed.</p>")
                schools_html = ('<section><div class="wrap"><div class="mono">What is actually there</div>'
                                f'<h2>On the site today</h2>{vnote}'
                                f'{schools_rail(rows)}</div></section>')
            else:
                schools_html = f'<section><div class="wrap"><div class="mono">Where it is taught — hand-verified</div><h2>Schools in {e(x["place"])}</h2>{vnote}{schools_rail(rows)}</div></section>'

        # Two questions, two sections. A destination with a lineage and no living teacher
        # now says exactly that, instead of printing a dead man under a heading the reader
        # will take for a staff list.
        lin = x.get("lineage") or []
        lineage_html = ""
        if lin:
            # ⚠ Three cases, not two. The third was printing the wrong one of the first
            # two: on a destination that is CLOSED, "we have not been able to name anyone
            # currently teaching here, which is a gap in our work — ask the school who will
            # be in the room" is false twice over. It is not a gap in our work, there is
            # nobody teaching by definition, and there is no school left to ask. elBulli
            # shut in 2011; the page was sending readers to ask it who would be at the bench.
            if is_closed(x):
                tailnote = ("A lineage, not a staff list, and nothing is taught here now — "
                            "these are the names the craft came through, which is the whole "
                            "reason the place is still worth knowing about.")
            elif x["masters"]:
                tailnote = ('A lineage, not a staff list. Nobody on it is teaching today — for '
                            "who is, look just above.")
            else:
                tailnote = ("A lineage, not a staff list. We have not been able to name anyone "
                            "currently teaching here, which is a gap in our work — ask the school "
                            "who will be in the room.")
            # ⛔ NOT A SECTION OF ITS OWN ANY MORE. Arnaud, 15 September 2026: the place
            # page was repeating what the craft page already says. But a lineage is
            # per-DESTINATION data and lives nowhere else — cutting the block outright
            # deleted "the Bolognese sfogline lineage" from the whole site, which is the
            # opposite of de-duplicating. A name is MOVED, never deleted. So it becomes
            # the second half of the town's names, where it answers the same question.
            lineage_html = ('<div class="mono" style="margin-top:22px">Where it came through</div>'
                            '<ul class="clean" style="margin-top:8px">'
                            + "".join(f"<li>{e(m)}</li>" for m in lin)
                            + f'</ul><p class="meta" style="margin-top:10px">{tailnote}</p>')
        masters_html = ""
        # ⛔ A NAME A SCHOOL CARD ALREADY PRINTS IS NOT PRINTED AGAIN (16 September 2026).
        # Tokyo listed its four teachers under "The people this craft is known by here"
        # directly below the two cards that name all four, with their rooms. The name is
        # not deleted — it is on the card, on this page, attached to the school it teaches
        # at, which is more than the list could say. Only the unplaced ones stay listed.
        # Read off the cards as drawn — blurb, course, photo credits and all — so what is
        # tested is what a reader sees, not the fields it was drawn from.
        _on_cards = html.unescape(re.sub(r"<[^>]+>", " ", "".join(rows)))
        town_names = [m for m in x["masters"] if m not in _on_cards]
        if not town_names and lineage_html:
            masters_html = ('<section><div class="wrap"><div class="mono">Named in this town</div>'
                            f'<h2>Where this craft came through here</h2>{lineage_html}'
                            "</div></section>")
            lineage_html = ""
        if town_names:
            # On a closed page these are the people the craft came from, and the heading
            # has to say so: "Masters & lineage" on a page with no teaching reads as a
            # staff list.
            head = ("Named in this town", "The people this craft is known by here")
            tail = ('<p class="meta" style="margin-top:10px">These names belong to the town. '
                    'Where we have been able to tie one to a particular school, it is on that '
                    "school's card above; where we have not, we have not guessed.</p>")
            if is_closed(x):
                head = ("Who it came from", "The names this place gave the craft")
                tail = ('<p class="meta" style="margin-top:10px">Named for the lineage, not as '
                        "teachers — nobody on this list teaches here.</p>")
            masters_html = (f'<section><div class="wrap"><div class="mono">{head[0]}</div>'
                            f'<h2>{head[1]}</h2><ul class="clean">'
                            + "".join(f"<li>{e(m)}</li>" for m in town_names)
                            + f"</ul>{tail}{lineage_html}</div></section>")

        siblings = [s for s in d["destinations"] if s["id"] != x["id"]]
        sib_html = ""
        if siblings:
            links = "".join(f'<div class="card" style="padding:14px 18px"><a class="t" style="text-decoration:none" href="/atlas/{s["id"]}">{e(s["place"])}, {e(s["country"])}</a>{f'<div class="meta">{_sp}</div>' if (_sp := community_pill(s)) else ""}</div>' for s in sorted(siblings, key=lambda s: -s["communityRank"]))
            sib_html = f'<section><div class="wrap"><div class="mono">Same discipline, other sources</div><h2>Also for {e(d["discipline"])}</h2><div class="grid">{links}</div></div></section>'

        jsonld = {"@context": "https://schema.org", "@type": "Place",
                  "name": f'{x["place"]}, {x["country"]}',
                  "description": x["why"],
                  "url": SITE + path,
                  "containedInPlace": {"@type": "Country", "name": x["country"]}}

        _h1 = (f"{e(d['discipline'])} in {e(x['place'])}" if is_closed(x)
               else f"Learn {e(d['discipline'])} in {e(x['place'])}")
        _closed_band = ('<p style="margin:18px 0 0;padding:14px 18px;border:1px solid var(--line);'
                        'border-left:3px solid var(--ember);border-radius:10px;background:var(--surface);'
                        f'max-width:62ch;color:var(--type);opacity:.92">{e(x["closedNote"])}</p>'
                        ) if is_closed(x) else ""

        intent = intent_form(
            source=f'atlas:{x["id"]}', discipline=d["id"], place=x["id"],
            label=f'{d["discipline"]} · {x["place"]}')
        # THE SCHOOLS COME DIRECT, same law as the craft page one door up: a thin
        # hero (title, the one-line why, the closure note if any, two taps), then
        # the place's own compact card (badges and a season/level line — facts, not
        # prose), then the schools. The craft's history and the town's own paragraph
        # move into "About this place", a tap away.
        _p_about_link, _p_about_panel = place_about_panel(d, x)
        body = f"""<header class="hero"><div class="wrap">
<div class="mono"><a href="/atlas/" style="text-decoration:none">Atlas of Skills</a> / <a href="/atlas/{d['id']}" style="text-decoration:none">{e(d['discipline'])}</a></div>
<h1>{_h1}</h1>
<p class="lead">{e(x['why'])}</p>{_closed_band}
<div class="hero-acts">{_p_about_link}{place_interest_link(x)}</div>{_p_about_panel}
</div></header>
<section><div class="wrap">{dest_card(d, x, link=False, is_best=(x["id"] == best_dest_id(d)))}</div></section>
{disclosure_block(d) if has_relationship(x) else ""}
{schools_html}{lab_week_block(d, x)}
{masters_html}
{credential_section(d, x)}{coverage_block(d, x)}{reviewed_block(x["id"])}
<section><div class="wrap">{intent}</div></section>
{sib_html}"""
        # saveable=False: skill-save.js hooks form.intent[data-discipline], which only
        # a craft page carries. The hero's "I'm interested" here is the simpler
        # data-interest link school cards already use (intent-capture.js's own
        # wireInterestLinks()), not skill-save.js's member-save path — a place page
        # loads intent-capture.js regardless of `saveable`, so nothing else to wire.
        (OUT / f'{x["id"]}.html').write_text(page(title, desc, path, body,
            breadcrumbs=[("Atlas", "/atlas/"), (d["discipline"], f'/atlas/{d["id"]}'), (x["place"], path)],
            jsonld=jsonld, saveable=False))

# ---------- discipline pages ----------
# Every craft gets a page and a place in the sitemap — a short sheet is a real page,
# not a holding screen. Only the depth behind it is gated.
# Every craft page on disk: the generated ones plus the hand-written sheets that
# have no data record. The hand-written ones are already live and already indexed.
N_CRAFTS = len(DISC) + len(PRESERVE_SHEET_SLUGS)
for _s in sorted(PRESERVE_SHEET_SLUGS):
    urls.append(f"/atlas/{_s}")

_places_first_drawn = []
for d in DISC:
    path = f'/atlas/{d["id"]}'
    urls.append(path)
    if f'{d["id"]}.html' in KEEP:
        # A preserved sheet is never regenerated — but it can still ask for the one
        # section whose ORDER is the rule (the places, first). Marker in, block drawn;
        # no marker, nothing touched. Re-runnable: it replaces its own block.
        _p = OUT / f'{d["id"]}.html'
        if _p.exists() and CRAFT_INTRO_OPEN in (_ci_txt := _p.read_text()):
            _ci_new = re.sub(re.escape(CRAFT_INTRO_OPEN) + r".*?" + re.escape(CRAFT_INTRO_CLOSE),
                             lambda _m: CRAFT_INTRO_OPEN + craft_intro(d) + CRAFT_INTRO_CLOSE,
                             _ci_txt, flags=re.S)
            if _ci_new != _ci_txt:
                _p.write_text(_ci_new)
        if _p.exists() and PLACES_FIRST_OPEN in (_txt := _p.read_text()):
            _blk = places_first_block(d)
            if not _blk:
                raise SystemExit(
                    f'build-atlas-pages: {d["id"]}.html asks for the places block and this '
                    "craft has no destinations to put in it.")
            _new = re.sub(re.escape(PLACES_FIRST_OPEN) + r".*?" + re.escape(PLACES_FIRST_CLOSE)
                          + r"\n?", lambda _m: _blk, _txt, flags=re.S)
            if _new != _txt:
                _p.write_text(_new)
            _places_first_drawn.append(d["id"])
        continue

    if not is_open(d["id"]):
        desc = (d["blurb"][:155] + "…") if len(d["blurb"]) > 156 else d["blurb"]
        (OUT / f'{d["id"]}.html').write_text(page(
            f'{d["discipline"]} — what it is, and where it\'s most alive',
            desc, path, short_sheet(d, N_CRAFTS),
            breadcrumbs=[("Atlas", "/atlas/"), (d["discipline"], path)],
            saveable=False, extra_head="<style>" + atlas_hub.NOTE_CSS + SHORT_CSS + "</style>",
            extra_scripts='<script defer src="/js/atlas-circle-interest.js"></script>'))
        continue

    title = f'{d["discipline"]} — where to learn it at the source ({len(d["destinations"])} destinations)'
    desc = (d["blurb"][:155] + "…") if len(d["blurb"]) > 156 else d["blurb"]
    measure_gate(d)            # the cap still refuses an over-claimed grade
    _bid = best_dest_id(d)
    _dests = sorted(d["destinations"], key=lambda x: -x["communityRank"])
    cards = "".join(dest_card(d, x, is_best=(x["id"] == _bid)) for x in _dests)
    # THE PLACES COME FIRST, and nothing stands in front of them any more (Arnaud,
    # 4 Nov 2026). The title, the one-line blurb, two taps — "About this skill" opens
    # the panel, "I'm interested" the address — and then the cards, on a rail.
    # Everything the hero used to print between the title and the places is in the
    # panel; everything the page used to print below them is behind the one door.
    _about_link, _about_panel = about_panel(d)
    body = f"""<header class="hero"><div class="wrap">
<div class="mono"><a href="/atlas/" style="text-decoration:none">Atlas of Skills</a> / {e(CORES[d['category']][0])}</div>
<h1>{e(d['discipline'])}</h1>
<p class="lead">{e(d['blurb'])}</p>
<div class="hero-acts">{_about_link}{interest_link(d)}</div>{_about_panel}
</div></header>
<section id="other-places"><div class="wrap">{places_rail(d, cards, len(_dests))}{expert_lead(d["id"])}{compare_fold(d)}{disclosure_block(d, section=False)}{intent_form(source=f'atlas:{d["id"]}', discipline=d["id"], label=d["discipline"])}</div></section>{expert_words_block(d["id"])}{also_here_block(d)}{reviewed_block(d["id"])}{sweep_block(d)}{in_depth_page_door(d)}{overall_on_page(d)}
{related_block(d["id"])}"""
    (OUT / f'{d["id"]}.html').write_text(page(title, desc, path, body,
        breadcrumbs=[("Atlas", "/atlas/"), (d["discipline"], path)]))

    # The page behind the door, for a craft whose essay is not hand-written.
    _idb = in_depth_generated_body(d)
    if _idb:
        _ipath = f'/atlas/{d["id"]}-in-depth'
        urls.append(_ipath)
        _cred = (f'<p class="meta" style="margin-top:10px">Gold credential: <strong style="opacity:.9">'
                 f'{e(d.get("goldCredential", ""))}</strong>'
                 f'{" · " + e(d["certBody"]) if d.get("certBody") else ""}</p>'
                 if d.get("goldCredential") else "")
        _ibody = f"""<header class="hero"><div class="wrap">
<div class="mono"><a href="/atlas/" style="text-decoration:none">Atlas of Skills</a> / <a href="/atlas/{d['id']}" style="text-decoration:none">{e(d['discipline'])}</a></div>
<h1>{e(d['discipline'])} in depth</h1>
<p class="lead">{e(d['blurb'])}</p>{craft_intro(d)}{_cred}
<p style="margin-top:16px"><a href="/atlas/{d['id']}" style="text-decoration:none;font-size:14px;color:var(--sea);border-bottom:1px solid rgba(78,123,120,.32);padding-bottom:2px">Where to learn it &rarr;</a><span class="meta" style="display:block;margin-top:7px">The places come first. This is what you read once one of them has pulled you.</span></p>
</div></header>
{_idb}
{related_block(d["id"])}"""
        (OUT / f'{d["id"]}-in-depth.html').write_text(page(
            f'{d["discipline"]} in depth — what a trip can give you', desc, _ipath, _ibody,
            breadcrumbs=[("Atlas", "/atlas/"), (d["discipline"], path), ("In depth", _ipath)],
            saveable=False))

# ---------- the card data the browse home reads ----------
# Thin on purpose. A short craft contributes what its own page shows and nothing
# more: name, what it is, where it's most alive, how strong that community is. No
# schools, no teachers, no courses, no prices — those ship only for an open craft.
# This is what replaced serving the 1.2 MB repertoire.js to every visitor.
# world_of() and the id lists it reads moved to scripts/atlas_hub.py (27 Dec 2026),
# unchanged, so night-check.py resolves a craft's world with the same function.
world_of = atlas_hub.world_of


def index_card(d):
    top = max(d["destinations"], key=lambda x: x["communityRank"], default=None) or {}
    bid = best_dest_id(d)
    # An OPEN craft's card names our pick, because its page leads with "Best place to
    # go". A SHORT craft's card must name the same place its page does — the strongest
    # community — or the card says Paris and the page you land on says New York.
    best = next((x for x in d["destinations"] if x["id"] == bid), top) if is_open(d["id"]) else top
    card = {"id": d["id"], "name": d["discipline"], "cat": d["category"],
            "world": world_of(d["discipline"], d["category"], d["id"]),
            "blurb": d.get("blurb", ""),
            "place": best.get("place", ""), "country": best.get("country", ""),
            "rank": best.get("communityRank", 0), "rankLabel": best.get("communityLabel", ""),
            "nDest": len(d["destinations"]), "open": 1 if is_open(d["id"]) else 0}
    if d["id"] in GROUP_OF:                 # the browse page's shelf, culinary only
        card["groupN"], card["group"] = GROUP_OF[d["id"]]

    # Places. An OPEN craft ships every place with everything its card shows — the
    # same page already publishes all of it. A craft nobody has asked for ships ONE
    # place, name and country only: exactly what its short sheet says, and no more.
    # Its place id is the craft id, so a card click lands on the craft, not a stub.
    if card["open"]:
        card["dests"] = [{
            "id": x["id"], "place": x["place"], "country": x["country"],
            "region": x.get("region", ""), "rank": x.get("communityRank", 0),
            "rankLabel": x.get("communityLabel", ""), "season": x.get("bestSeason", ""),
            "role": x.get("role", ""), "level": x.get("level", ""),
            "tripTier": x.get("tripTier", 0), "tripType": x.get("tripType", ""),
            "tripLength": x.get("tripLength", ""), "english": x.get("englishTaught") is True,
            "lang": x.get("instructionLanguage", ""), "badges": x.get("badges", []),
            "why": x.get("why", ""),
            # the hand-written immersive line for THIS place — the sentence a card
            # shows while it walks. Written above the `why` beside it and gated by
            # learn_line_drift(); the browse page shows it, it never composes one.
            "learn": (LEARN_LINES.get(x["id"]) or "").strip(),
            # what the card SAYS while it is standing on this place — the title
            # line, above the place, not under it. Same gate, same hand.
            "say": (SAY_LINES.get(x["id"]) or "").strip(),
            "school": ((x.get("schoolsInfo") or [{}])[0]).get("name", ""),
            "nSchools": len(x.get("schoolsInfo") or x.get("schools") or []),
            # the picture a card wears while it is standing on THIS place, and who
            # it belongs to. Empty for every place nobody has sent us photographs of.
            "shot": school_shot(x, "card")[0], "shotBy": school_shot(x, "card")[1],
            # where to sit the 16/9 crop of that frame on the card, when the photograph
            # needs it. ⚠ Also whitelisted in atlas-index-shim.js — a per-destination
            # field not named there is silently dropped and the card quietly loses it.
            "focal": school_shot(x, "card")[2],
        } for x in d["destinations"]]
    else:
        card["dests"] = ([{"id": d["id"], "place": best.get("place", ""),
                           "country": best.get("country", ""), "region": "",
                           "rank": best.get("communityRank", 0), "rankLabel": "",
                           "season": "", "role": "", "level": "", "tripTier": 0,
                           "tripType": "", "tripLength": "", "english": False, "lang": "",
                           "badges": [], "why": "", "learn": "", "say": "",
                           "school": "", "nSchools": 0}]
                        if best else [])
        return card

    r = RATINGS.get(d["id"])
    card.update({
        "destId": best.get("id", ""),
        "cred": d.get("goldCredential") or d.get("certBody") or "",
        "certShort": d.get("certShort", ""),
        "role": best.get("role", ""), "level": best.get("level", ""),
        "season": best.get("bestSeason", ""),
        "why": best.get("why", ""),
        "learn": (LEARN_LINES.get(best.get("id", "")) or "").strip(),
        "say": (SAY_LINES.get(best.get("id", "")) or "").strip(),
        "school": ((best.get("schoolsInfo") or [{}])[0]).get("name", ""),
        "tripType": best.get("tripType", ""), "tripLength": best.get("tripLength", ""),
        "lang": best.get("instructionLanguage", ""), "english": best.get("englishTaught") is True,
        "badges": best.get("badges", []),
        # No craft-level picture. It only ever existed for the band card, which now
        # picks its own resting destination (band_rest) and reads the photograph off
        # THAT — the featured place is not always the photographed one, and a second
        # copy of the field here could only ever disagree with the first.
    })
    if r and r.get("destId") == best.get("id") and r.get("stars"):
        card["star"] = {"v": r["stars"], "n": r.get("count"), "src": r.get("source", ""),
                        "school": r.get("school", ""), "whyPick": r.get("whyPick", "")}
    return card


CARDS = [index_card(d) for d in DISC]
# The licensed picture OF THE CRAFT, where a craft has one. It sits on the card rather
# than down in dests[] beside `shot`, but it was taken at ONE place, `illusAt`, and the
# card wears it only while it stands there.
#
# ⚠ Added ONLY where there is one, unlike almost every other key here. Blanked keys are
# this file's normal habit — the shim reads a shape and a missing key is a different
# class of bug from an empty one — but these three are read with `|| ""` on the other
# side and are empty on all 116 crafts today: carrying them regardless put 4.6 KB of
# nothing into a file every visitor downloads. The index grows when a craft actually
# gains a picture, and not before.
def _add_craft_image(card):
    src, by, focal, at = craft_image(card["id"])
    if not src:
        return
    # ⛔ the picture has to have been taken where the card stands — the same function
    # the band builder, the browse template and check 14c read, so the four agree.
    rest = atlas_hub.resting_dest(card) or {}
    if at != rest.get("id"):
        raise SystemExit(
            f"build-atlas-pages: the craft image for {card['id']} was taken at {at}, and "
            f"the card stands on {rest.get('id') or 'no place'}. A picture under another "
            "town's name is the lie this map exists to refuse: find one taken there, or "
            "delete the entry and let the card go typographic.")
    card["illus"] = src
    card["illusAt"] = at
    card["illusBy"] = by
    if focal:
        card["illusFocal"] = focal


for hc in HUB_CARDS:                       # crafts that live only as a hand-written sheet
    CARDS.append({"id": hc["id"], "name": hc["discipline"], "cat": hc["category"],
                  "world": world_of(hc["discipline"], hc["category"], hc["id"]),
                  "blurb": hc.get("blurb", ""), "place": hc.get("place", ""),
                  "country": hc.get("country", ""), "rank": hc.get("communityRank", 0),
                  "rankLabel": hc.get("communityLabel", ""), "nDest": hc.get("nDest", 1),
                  "open": 1 if is_open(hc["id"]) else 0,
                  # A hand-written sheet IS open, so its card prints the open layout —
                  # "Our pick for this craft", the reason to go, the school. Those fields
                  # have no repertoire.js row to come from, so they are transcribed into
                  # the manifest from the sheet itself and carried through here. Before
                  # this they were hard-coded empty, and the card claimed a pick while
                  # showing neither a reason nor a place to go.
                  "dests": [{"id": hc["id"], "place": hc.get("place", ""),
                             "country": hc.get("country", ""), "region": "",
                             "rank": hc.get("communityRank", 0),
                             "rankLabel": hc.get("communityLabel", ""), "season": "",
                             "role": "", "level": hc.get("level", ""), "tripTier": 0,
                             "tripType": hc.get("tripType", ""),
                             "tripLength": hc.get("tripLength", ""),
                             "english": bool(hc.get("english")), "lang": hc.get("lang", ""),
                             "badges": [],
                             "why": hc.get("why", ""), "school": hc.get("school", ""),
                             "nSchools": 1 if hc.get("school") else 0}]})
# Every card, generated and hand-written alike, once the list is complete. It used to
# run twice — once over the generated cards, once over a slice of CARDS taken on the
# length of DISC for the rest — and a slice keyed to the length of ANOTHER list is
# exactly the coupling that breaks in silence the day either list changes shape.
for _c in CARDS:
    _add_craft_image(_c)
# ⛔ NO TEACHER'S NAME ON A SKILL CARD, and the index may not carry one either (Arnaud,
# 15 September 2026: "never put a teacher name on the skill card only after once you on
# the skill you can"). The reason is the photograph's reason: a teacher belongs to ONE
# school in ONE town, and a craft card spans every place the craft has — naming one
# attributes a person to the whole craft. The name is published on the craft page, per
# place, by with_whom().
#
# `master` shipped to every visitor in atlas-index.js for thirteen crafts, feeding
# nothing: .masterline was built for it and its only emitter has been in _archive since
# July. Dead weight, and a loaded gun — any future card edit could print it without
# anyone deciding to. It is gone from index_card, and this refuses to let it back,
# because the file already records `ceiling` and `register` being deleted and regrowing.
_leaked = sorted({k for c in CARDS for k in c} | {k for c in CARDS for d in c.get("dests", []) for k in d})
if "master" in _leaked:
    raise SystemExit(
        "build-atlas-pages: a `master` key is back in the browse index. A teacher's name "
        "may not travel to a skill card — it belongs to one school in one town and the "
        "card spans every place the craft has. Publish it on the craft page instead, "
        "through with_whom().")

CARDS.sort(key=lambda c: c["name"].lower())
N_OPEN = sum(1 for c in CARDS if c["open"])

# ---------- the band: what the Circle opened, newest first ----------
# Only crafts in data/atlas-unlocked.json get in here. The pinned-open sheets are
# open too, but nobody asked for them — Arnaud wrote them — and a band that mixed
# the two would be claiming an ask that never happened.
# EVERY craft that got here by an ask — not the first four. The band is a rail now
# (.norail in atlas_hub.py), so the row scrolls rather than the list being cut: a
# section headed "the crafts someone asked for" that showed 4 of 28 was not telling
# the truth about its own subject. There is no cap here on purpose; if this list ever
# grows past what a rail can carry, that is a design problem to solve on the page and
# not a reason to quietly stop showing people the craft they asked for.
_by_id = {c["id"]: c for c in CARDS}
_asked = [c for c in CARDS if c["open"] and c["id"] in HANDS]
N_ASKED = len(_asked)
# Newest first; same-day ties read alphabetically, because 26 crafts share the day
# the ledger started and an arbitrary order there would look like a ranking.
_band_slugs = sorted((c["id"] for c in _asked if c["id"] in OPENED),
                     key=lambda s: (_by_id[s]["name"].lower(),))
_band_slugs.sort(key=lambda s: OPENED[s], reverse=True)
# why + blurb: the same two lines the browse cards carry, from the same fields, so a
# band card reads like the card it is. Every craft in this band is open, so `why` is
# always a published reason-to-go — nothing here can print a sentence the craft's own
# sheet does not.
# Where a band card rests. The featured place, as it always has been — unless a
# school has sent photographs, and then the place THEY came from, which is the rule
# restingPlace() follows in the browse template below. The picture cannot travel to
# another destination (see school_shot); so the card travels to the picture, and both
# card builders have to move together — or the band and the grid would stand on
# different places and check 9 would read a line written for the other one.
def band_item(s):
    c, r = _by_id[s], (atlas_hub.resting_dest(_by_id[s]) or {})
    return {"id": s, "name": c["name"],
            "place": r.get("place", c["place"]),
            "country": r.get("country", c["country"]),
            "color": atlas_hub.WORLD_COLOR.get(c["world"], "#4e7b78"),
            "world": c["world"],
            "why": r.get("why", c.get("why", "")), "blurb": c.get("blurb", ""),
            # the written line for the place the card rests on, so the band card at
            # rest says exactly what the first step of its walk says
            "learn": r.get("learn", c.get("learn", "")),
            # how many places the craft is taught in — the card says so, and walks
            # them under the pointer. Counted off the same dests the index ships,
            # so the number on the card and the list it walks cannot disagree.
            "nplaces": sum(1 for x in c.get("dests", []) if x.get("place")),
            # every place this craft is taught, named, strongest community first —
            # the same rule and the same order placesHTML() uses in the browse
            # template, so the two card builders print one list and the gate can
            # compare the names it can actually read against the index
            "places": atlas_hub.place_names(c.get("dests", [])),
            # the picture the card wears AT REST: the photograph taken at the place it
            # is standing on, or none. The walk swaps in the others from PLACES, same
            # as the lines do, so a band card and a grid card wear the same frame.
            "shot": r.get("shot", ""), "shotBy": r.get("shotBy", ""),
            "focal": r.get("focal", ""),
            # and the licensed picture of the craft, which is craft-level and so is read
            # off the card rather than off the place the card rests on. Only one of the
            # two can ever be set — the separation gate in craftImages sees to that.
            "illus": c.get("illus", ""), "illusBy": c.get("illusBy", ""),
            "illusFocal": c.get("illusFocal", ""),
            "opened": pretty_date(OPENED[s])}


OPENED_BAND = [band_item(s) for s in _band_slugs]

# The learning retreats, for the row on the Atlas home. Open crafts only — a locked
# craft publishes no places — and never a place where nothing is taught.
RETREAT_ROW = [
    {"href": f"/atlas/{x['id']}", "skill": x["retreat"]["skill"],
     "place": f"{x['place']}, {x['country']}", "line": x["retreat"]["line"],
     "length": next((si.get("facts", {}).get("length", "") for si in (x.get("schoolsInfo") or [])
                     if si.get("facts", {}).get("length")), "")}
    for d, x in RETREATS if is_open(d["id"]) and not is_closed(x)]

# ---------- a locked craft publishes a description, and nothing else ----------
# Arnaud, 1 Sep 2026. Locking the PAGE was never enough: the browse card reads this
# file, so all 82 closed crafts were still printing "in <town>" and a "N places →"
# walk, with the whole destination list sitting in view-source. The card template
# guards on `o.place` and on `PLACES[o.did]`, and the shim builds PLACES out of
# `dests` — so a record with neither renders as name + description, which is the
# whole intent. Values are blanked rather than deleted: the shim reads these keys
# positionally and a missing one is a different class of bug from an empty one.
_n_locked = 0
for _c in CARDS:
    if not _c.get("open"):
        _n_locked += 1
        _c["place"] = ""
        _c["country"] = ""
        _c["dests"] = []
        _c["nDest"] = 0
        _c["rank"] = 0
        _c["rankLabel"] = ""
print(f"  {_n_locked} locked craft(s) carry a description only — no place, no destinations")

(ROOT / "website/js/atlas-index.js").write_text(
    "// EducatedTraveler — the Atlas browse index. GENERATED by scripts/build-atlas-pages.py.\n"
    "// Deliberately thin: a craft nobody has asked for yet contributes only what its own\n"
    "// page shows. The full research lives in data/repertoire.js, which is NOT served.\n"
    "window.ET_ATLAS_INDEX = " + json.dumps(
        {"generatedAt": UNLOCK_DATE, "total": len(CARDS), "open": N_OPEN, "crafts": CARDS},
        ensure_ascii=False, separators=(",", ":")) + ";\n")

# ---------- the browse home ----------
# /atlas/ is where you browse now. It used to be a flat list of links while the real
# browsing lived at /browse; that page has moved here and /browse redirects to it.
# The hub renders its results with JavaScript, so a crawler that does not run JS
# sees /atlas/ and nothing beyond it — verified: the built page carried exactly one
# /atlas/ href, its own. This is a real <a href> to every craft, always in the HTML.
# A generated craft page already links its own place sheets, so craft links alone
# complete the crawl graph. Kept in a <details> so it is a quiet index rather than
# 112 links of visual noise; <details> content is in the DOM and is crawled.
# Shown crafts only (HIDDEN above): the list is this page's own index, and a hidden
# craft's pages carry noindex, so a crawler has no business being sent to them.
_shown_cards = [c for c in CARDS if c["id"] not in HIDDEN]
_nav_items = "".join(
    '<li><a href="/atlas/{sl}">{nm}</a>{shut}</li>'.format(
        sl=c["id"], nm=html.escape(c["name"]),
        shut="" if c.get("open") else ' <span class="shut">· not open yet</span>')
    for c in sorted(_shown_cards, key=lambda c: c["name"].lower()))
CRAFT_NAV = (
    '<div class="wrap"><details class="craftnav">'
    '<summary>Every craft on the Atlas, A\u2013Z ({n})</summary>'
    '<ul>{items}</ul></details></div>'
).format(n=len(_shown_cards), items=_nav_items)

(OUT / "index.html").write_text(atlas_hub.build(
    analytics=ANALYTICS, site=SITE, total=len(_shown_cards),
    n_open=sum(1 for c in _shown_cards if c["open"]),
    generated_at=UNLOCK_DATE, craft_nav=CRAFT_NAV,
    opened=OPENED_BAND, n_asked=N_ASKED, retreats=RETREAT_ROW,
    shown=MANIFEST.get("shown") if HIDDEN else None))

# A hand-written sheet that is not a craft record — the long read behind a craft, say —
# has no row in DISC, so neither loop above put it in the sitemap. It was published,
# linked, and invisible to search, which is the same hole the journal had. Discover them
# the same way: anything in `preserve` that is a real page (it carries the spine) and
# does not ask to be left out. The redirect stubs carry noindex, so they stay out.
for _n in sorted(PRESERVE):
    _f = OUT / _n
    if not _f.exists():
        continue
    _t = _f.read_text(encoding="utf-8", errors="ignore")
    if 'class="spine"' not in _t or re.search(r'name="robots"[^>]*noindex', _t):
        continue
    _u = f"/atlas/{_n[:-5]}"
    if _u not in urls:
        urls.append(_u)

# ---------- sitemap + robots ----------
# Hand-added statics used to be wiped by every rebuild — they live here now.
# /browse is deliberately absent: it is a redirect, and a redirect has no business
# in a sitemap. The place stubs of a craft that isn't open are absent for the same
# reason; they carry noindex and exist only so shared URLs still land somewhere true.
static_urls = ["/", "/about", "/community", "/collaborations", "/circle", "/barcelona", "/instructors", "/letters/", "/teach", "/privacy"]

# The journal was written, published, and then invisible: no note has ever been in
# this sitemap. Discover them instead of listing slugs, so publishing the next one is
# one file and no edit here. A note still in review carries noindex — that is the
# gate, and a page that asks not to be indexed does not go in the sitemap.
journal_dir = ROOT / "website/journal"
if journal_dir.is_dir():
    static_urls.append("/journal/")
    for f in sorted(journal_dir.glob("*.html")):
        if f.name == "index.html":
            continue
        if re.search(r'name="robots"[^>]*noindex', f.read_text(encoding="utf-8")):
            continue
        static_urls.append(f"/journal/{f.stem}")

sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
seen_url = set()
for u in static_urls + urls:
    # A hidden craft's pages ask not to be indexed, so none of them is listed here:
    # its craft page, its places, its in-depth page, hand-written or generated.
    if u in seen_url or atlas_hub.craft_of(u) in HIDDEN:
        continue
    seen_url.add(u)
    sm.append(f"<url><loc>{SITE}{u}</loc></url>")
sm.append("</urlset>")
(ROOT / "website/sitemap.xml").write_text("\n".join(sm))
(ROOT / "website/css/atlas.css").write_text("/* written by scripts/build-atlas-pages.py (ATLAS_CSS); edit it there */\n" + ATLAS_CSS)
# This file is GENERATED, so a rule hand-added to website/robots.txt is silently
# clobbered by the next rebuild — that is how /_archive/ nearly went back into
# search. Add new rules HERE, never to the output.
(ROOT / "website/robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: /admin\nDisallow: /cmd\nDisallow: /_archive/\nSitemap: {SITE}/sitemap.xml\n")

n_short = len(CARDS) - N_OPEN
n_dest_full = sum(len(d["destinations"]) for d in DISC if is_open(d["id"]) and f'{d["id"]}.html' not in PRESERVE)
n_dest_stub = sum(len(d["destinations"]) for d in DISC if not is_open(d["id"]))
print(f"{len(CARDS)} crafts — {N_OPEN} open, {n_short} short (unlock file dated {UNLOCK_DATE or 'unknown'})")
print(f"  {n_dest_full} place pages · {n_dest_stub} place stubs · {_kept} pages preserved · browse home rebuilt")
if _places_first_drawn:
    print("  places-first drawn into: " + ", ".join(sorted(_places_first_drawn)))
print(f"  website/js/atlas-index.js written · sitemap.xml: {len(seen_url)} URLs · robots.txt written")
if HIDDEN:
    print(f"  {len(HIDDEN)} craft(s) not shown on the Atlas (`shown` in data/atlas-extra-sheets.json): "
          f"off the browse home and the sitemap, their pages kept and marked noindex · "
          f"{len(CARDS) - len(HIDDEN)} shown")

# Rule 10 debt, said out loud on every build. An open sheet with no name and no date on
# it does not meet the Standard, and a count that nobody prints is a count nobody fixes.
_open_disc = [d for d in DISC if is_open(d["id"])]
_no_check = sorted(d["id"] for d in _open_disc
                   if not any(x.get("check") for x in d["destinations"]))
if _no_check:
    print(f"  ⚠ rule 10 — {len(_no_check)} of {len(_open_disc)} open crafts carry no name-and-date "
          f"check line yet: {', '.join(_no_check[:6])}"
          + (f", +{len(_no_check) - 6} more" if len(_no_check) > 6 else ""))

# ── the gate on `alsoHere` ────────────────────────────────────────────────
# Three refusals, and the middle one is the whole point of the field.
for _d in DISC:
    _seen = {x["place"].lower() for x in _d["destinations"]}
    for _r in _d.get("alsoHere") or []:
        for _k in ("place", "country", "note"):
            if not (_r.get(_k) or "").strip():
                raise SystemExit(f'build-atlas-pages: alsoHere on {_d["id"]} has an entry with no '
                                 f'{_k}. A place with no line about it is a name, not an entry.')
        # ⛔ A one-line entry may never become a recommendation. Nothing here is checked,
        # so a link would be us pointing at a business we have not looked at — which is
        # exactly what the rest of this file spends its gates refusing to do.
        if any(k in _r for k in ("url", "school", "schools", "price")):
            raise SystemExit(f'build-atlas-pages: alsoHere on {_d["id"]} carries a url, a school or '
                             f'a price on {_r.get("place")!r}. These places are catalogued and NOT '
                             'checked; naming a business here would recommend something nobody has '
                             'looked at. Put it in `destinations` and research it, or leave the line.')
        if _r["place"].lower() in _seen:
            raise SystemExit(f'build-atlas-pages: alsoHere on {_d["id"]} repeats {_r["place"]!r}, '
                             'which is already a checked destination on this craft.')
_n_also = sum(len(_d.get("alsoHere") or []) for _d in DISC)
if _n_also:
    print(f"  · {_n_also} place(s) catalogued but not checked, across "
          f"{sum(1 for _d in DISC if _d.get('alsoHere'))} craft(s)")

# ── THE MEASURE IS THE STANDARD NOW (Arnaud, 2 Sept 2026) ────────────────────
# "make it the standard of ET any skill sheet that comes out."
#
# Failing on the crafts that opened before the Measure existed would just mean the
# rule gets deleted, which is how every good rule dies here. So the backlog is
# printed like rule 10's — and the DEBT MAY NOT GROW. A new sheet without a grade
# raises the count and stops the build; grading one lowers it and the floor can be
# tightened. That is what makes it the standard for what comes out, without
# pretending the archive is already there.
_no_measure = sorted(d["id"] for d in _open_disc if d["id"] not in MEASURE)
_floor = MANIFEST.get("measureDebtFloor")
if _no_measure:
    print(f"  ⚠ the Measure — {len(_no_measure)} of {len(_open_disc)} open crafts carry no grade "
          f"yet: {', '.join(_no_measure[:6])}"
          + (f", +{len(_no_measure) - 6} more" if len(_no_measure) > 6 else ""))
if _floor is not None:
    if len(_no_measure) > _floor:
        _new = [c for c in _no_measure if c not in set(MANIFEST.get("measureDebtKnown", []))]
        raise SystemExit(
            f'build-atlas-pages: {len(_no_measure)} open crafts have no Measure, and the floor is '
            f'{_floor}. Every sheet that comes out carries one — that is the standard.\n'
            + (f'  New without a grade: {", ".join(_new)}\n' if _new else "")
            + '  Add it to data/atlas-extra-sheets.json -> measure, or preview one first with '
              'scripts/preview-measure.py.')
    if len(_no_measure) < _floor:
        # DEBT + 1, and the hint has to say the number, because it used to say the debt and
        # the debt is the one value that arms the bomb: atlas-build.yml opens whatever the
        # Circle asked for and rebuilds in the same unattended job, so a floor with no
        # headroom stops the nightly rebuild the first morning a craft opens. That is why
        # this floor was raised 0 → 1 in the first place, and the ladder's 28 → 29 on
        # 7 September after it sat at exactly its own debt. One opening survives and is
        # graded that day; two stop the build and the message names the two.
        print(f"  ✓ the Measure debt fell to {len(_no_measure)} — set measureDebtFloor to "
              f"{len(_no_measure) + 1} in data/atlas-extra-sheets.json (debt + 1, so one "
              "Circle opening still builds) and it can never drift back up")

# ── the ladder debt, on the same ratchet ─────────────────────────────────────
# Same shape as the Measure's and for the same reason: a craft whose body publishes a
# ladder and whose sheet does not carry it is telling a reader less than the school's
# own homepage does. The archive is printed, not fatal; the debt may not grow.
#
# ⚠ A craft with NO published ladder is not debt — photography's own certBody says
# "no universal body", and inventing rungs for it is the failure, not the gap. Those
# are declared in laddersNotPublished and counted as done.
_none_published = set(MANIFEST.get("laddersNotPublished", []))
_no_ladder = sorted(d["id"] for d in _open_disc
                    if d["id"] not in SKILL_LADDERS and d["id"] not in _none_published)
_lfloor = MANIFEST.get("ladderDebtFloor")
if _no_ladder:
    print(f"  ⚠ the ladder — {len(_no_ladder)} of {len(_open_disc)} open crafts carry no skill "
          f"ladder yet: {', '.join(_no_ladder[:6])}"
          + (f", +{len(_no_ladder) - 6} more" if len(_no_ladder) > 6 else ""))
if _lfloor is not None:
    if len(_no_ladder) > _lfloor:
        _newl = [c for c in _no_ladder if c not in set(MANIFEST.get("ladderDebtKnown", []))]
        raise SystemExit(
            f"build-atlas-pages: {len(_no_ladder)} open crafts have no ladder, and the floor is "
            f"{_lfloor}.\n"
            + (f'  New without one: {", ".join(_newl)}\n' if _newl else "")
            + "  Add the body's published ladder to data/atlas-extra-sheets.json -> "
              "skillLadders, or — if no body publishes one — say so in laddersNotPublished.")
    if len(_no_ladder) < _lfloor:
        # Debt + 1, for the reason spelled out on the Measure's floor above — and this one
        # is not hypothetical: this floor sat at exactly its own debt on 7 September 2026
        # and the next Circle opening would have stopped the nightly rebuild at 04:05,
        # unattended, on a craft nobody had failed at anything.
        print(f"  ✓ the ladder debt fell to {len(_no_ladder)} — set ladderDebtFloor to "
              f"{len(_no_ladder) + 1} in data/atlas-extra-sheets.json (debt + 1, so one "
              "Circle opening still builds) and it can never drift back up")

# ── the picture credit reaches the HAND-WRITTEN sheets too ───────────────────
# page() prints it for every sheet the generator writes. Three crafts carrying a licensed
# picture — freediving, pottery-and-ceramics and sailing-and-yachtmaster — are hand-written
# sheets it never regenerates, and their footers are their own. So the credit is injected,
# the way inject-related-handwritten.py injects its blocks.
#
# ⛔ This is not tidiness. CC BY and CC BY-SA require attribution, the card no longer
# carries any (Arnaud, 22 Sept 2026), and these three pages are where the obligation now
# lands. Without this they would be the only three pictures on the Atlas published with no
# attribution anywhere — and check 14c fails the build if that ever happens again.
_PIC_CSS = (".piccredit{font-family:'IBM Plex Mono',monospace;font-size:11px;letter-spacing:.04em;"
            "color:rgba(14,22,21,.6);margin:0 0 14px;line-height:1.6}"
            ".piccredit a{color:rgba(14,22,21,.72)}")
#
# ⚠ A credit already on the sheet is REPLACED, not kept: the picture behind it can change
# (27 Sept 2026, every picture re-sourced at the card's own place), and a kept line would
# credit the old maker under the new frame. A sheet whose craft no longer has a picture
# loses the line, or it would credit a picture nobody is shown.
_PIC_RE = re.compile(r'<p class="piccredit">.*?</p>', re.S)
_injected = 0
for _pg in sorted((ROOT / "website/atlas").glob("*.html")):
    if _pg.stem in CRAFT_IMAGES:
        continue
    _h = _pg.read_text()
    if '<p class="piccredit">' in _h:
        _pg.write_text(_PIC_RE.sub("", _h))
        print(f"  ✓ picture credit removed from {_pg.name} — its craft no longer has a picture")
for _cid in sorted(CRAFT_IMAGES):
    _pg = ROOT / f"website/atlas/{_cid}.html"
    if not _pg.is_file():
        continue
    _h = _pg.read_text()
    _line = craft_picture_credit(_cid)
    if '<p class="piccredit">' in _h:
        _new = _PIC_RE.sub(lambda _m: _line, _h, count=1)
        if _new != _h:
            _pg.write_text(_new)
        continue                                   # page() wrote it, or it is now current
    _anchor = '<footer><div class="wrap">'
    if _anchor not in _h:
        raise SystemExit(
            f"build-atlas-pages: {_cid}.html carries a licensed picture and has no "
            f"{_anchor!r} to credit it in. Add the credit by hand, or the picture is "
            "published with no attribution anywhere.")
    _h = _h.replace(_anchor, _anchor + _line, 1)
    if ".piccredit{" not in _h:
        _h = _h.replace("</style>", _PIC_CSS + "</style>", 1)
    _pg.write_text(_h)
    _injected += 1
if _injected:
    print(f"  ✓ picture credit injected into {_injected} hand-written sheet(s)")

# ── the photograph debt, on the same ratchet ─────────────────────────────────
# What the Atlas actually owes here is a picture from the SCHOOL — the room a reader
# would be standing in, sent by the people who teach in it. 88 outreach letters have
# produced five. So the debt counted is open crafts with no school photograph, and a
# licensed craft image does NOT pay it off: a stranger's frame of the craft is a way
# to make the card legible, not a school opening its door. Count it as paid and the
# ratchet would congratulate us for buying stock, and the number would stop meaning
# anything the day it mattered.
#
# It falls only when a school sends pictures, which is the only thing that should
# move it. The breakdown is printed beside it so the stand-ins stay visible rather
# than quietly becoming the norm.
_no_shot = sorted(d["id"] for d in _open_disc if d["id"] not in _photographed)
_stand_in = [c for c in _no_shot if c in CRAFT_IMAGES]
_sfloor = MANIFEST.get("schoolShotDebtFloor")
if _no_shot:
    print(f"  ⚠ photographs — {len(_no_shot)} of {len(_open_disc)} open crafts have no "
          f"school photograph ({len(_stand_in)} wearing a licensed picture of the craft, "
          f"{len(_no_shot) - len(_stand_in)} typographic): {', '.join(_no_shot[:6])}"
          + (f", +{len(_no_shot) - 6} more" if len(_no_shot) > 6 else ""))
if _sfloor is not None:
    if len(_no_shot) > _sfloor:
        _news = [c for c in _no_shot if c not in set(MANIFEST.get("schoolShotDebtKnown", []))]
        raise SystemExit(
            f"build-atlas-pages: {len(_no_shot)} open crafts have no school photograph, and "
            f"the floor is {_sfloor}.\n"
            + (f'  New without one: {", ".join(_news)}\n' if _news else "")
            + "  Ask the school for pictures of the room, the instructor and the students "
              "(the three legs), add them to schoolsInfo[].photos in data/repertoire.js — "
              "or, if the craft can carry an honest licensed picture of itself instead, add "
              "one to craftImages and raise the floor deliberately, because a stand-in does "
              "not pay this debt.")
    if len(_no_shot) < _sfloor:
        # Debt + 1, for the reason the Measure's floor spells out: a Circle opening adds a
        # craft, and a craft opens without a photograph, so a floor set to exactly its own
        # debt stops the unattended nightly rebuild on a craft nobody has failed at.
        print(f"  ✓ the photograph debt fell to {len(_no_shot)} — set schoolShotDebtFloor to "
              f"{len(_no_shot) + 1} in data/atlas-extra-sheets.json (debt + 1, so one "
              "Circle opening still builds) and it can never drift back up")

# Which open places still have no intro — the town a reader lands on and learns nothing
# about. Printed every night, and it may never grow.
_intro_dests = [x["id"] for d in _open_disc for x in d["destinations"]]
_no_intro = sorted(i for i in _intro_dests if i not in PLACE_INTROS)
_ifloor = MANIFEST.get("placeIntroDebtFloor")
# ⚠ THE HEADROOM IS NOT 1 HERE, and that is the whole reason this block is written out
# instead of copied from the two above. Those count CRAFTS: one craft opens overnight and
# the debt grows by exactly one, which is what their "debt + 1" absorbs. This one counts
# DESTINATIONS, and a craft opening at 04:05 brings every one of its places with it —
# ashtanga would arrive with four, hatha with four. One place of headroom would stop the
# unattended nightly for everybody on a night nobody had failed at anything, which is the
# precise failure the ladder floor already walked into on 7 September. So the headroom is
# the largest number of places any still-locked craft could bring, and the build PRINTS it
# rather than leaving the next person to guess.
_intro_headroom = max([len(d["destinations"]) for d in DISC if not is_open(d["id"])] or [1])
if _no_intro:
    print(f"  ⚠ the place intro — {len(_no_intro)} of {len(_intro_dests)} open places say "
          f"nothing about the town: {', '.join(_no_intro[:5])}"
          + (f", +{len(_no_intro) - 5} more" if len(_no_intro) > 5 else ""))
if _ifloor is not None:
    if len(_no_intro) > _ifloor:
        _newi = [i for i in _no_intro if i not in set(MANIFEST.get("placeIntroDebtKnown", []))]
        raise SystemExit(
            f"build-atlas-pages: {len(_no_intro)} open places have no intro, and the floor is "
            f"{_ifloor}.\n"
            + (f'  New without one: {", ".join(_newi)}\n' if _newi else "")
            + "  Write it into data/atlas-extra-sheets.json -> placeIntros, or raise the floor\n"
              "  deliberately. It is one paragraph about the town, sourced and dated.")
    # The nudge fires only once the debt has fallen far enough that a new floor would
    # still leave the headroom below intact — otherwise it would ask, every single
    # night, for the number it already has.
    if len(_no_intro) + _intro_headroom < _ifloor:
        print(f"  ✓ the place intro debt fell to {len(_no_intro)} — set placeIntroDebtFloor to "
              f"{len(_no_intro) + _intro_headroom} in data/atlas-extra-sheets.json "
              f"(debt + {_intro_headroom}, the most places any locked craft could bring on one "
              "night) and it can never drift back up")
if PLACE_INTROS:
    print(f"  · the place intro: {len(PLACE_INTROS)} place(s) say what it is like to be there")


# The recommended course points at a school by name. Where that name reaches no school on
# its own destination, the star cannot be drawn on anything and the page recommends a
# course from nobody. Printed rather than raised: three of these are destinations with an
# empty school list, which is a research gap and not a build error.
# ⚠ OPEN CRAFTS ONLY (Arnaud, 15 September 2026: "only for the open crafts"). A locked
# craft draws no place card and no star, so nobody can see the fault — reporting it every
# night is noise that teaches the reader of this output to skip it. All three of the
# crafts this caught on 15 Sept were locked.
_orphan_pick = []
for _d in _open_disc:
    _f = _d.get("featured") or {}
    if not _f.get("school"):
        continue
    for _x in _d["destinations"]:
        if not (_f.get("id") == _x["id"] or _f.get("place") == _x["place"]):
            continue
        if not any(_same_school(_f["school"], _s["name"]) for _s in _x.get("schoolsInfo") or []):
            _orphan_pick.append(f'{_d["id"]} -> {_f["school"]}')
if _orphan_pick:
    print(f"  \u26a0 the recommended course names a school its own place does not list, on "
          f"{len(_orphan_pick)} craft(s): " + ", ".join(_orphan_pick[:4])
          + (f", +{len(_orphan_pick) - 4} more" if len(_orphan_pick) > 4 else ""))


# A blurb that stops mid-word, on a craft a reader can actually open. The 31 on the map are
# a one-off truncation at exactly 200 characters and the lost text lives only on each
# school's own page — so this is a backlog, printed, never fatal. What it may not do is
# GROW: a new one stops the build and names itself. Same ratchet as the Measure's.
_cut_blurbs = sorted(
    f'{_x["id"]} -> {_s["name"]}'
    for _d in _open_disc for _x in _d["destinations"] for _s in _x.get("schoolsInfo") or []
    if (_s.get("blurb") or "").strip()
    and not _s["blurb"].rstrip().endswith((".", "!", "?", '"', "'", ")")))
_bfloor = MANIFEST.get("blurbTruncatedFloor")
if _cut_blurbs:
    print(f"  \u26a0 {len(_cut_blurbs)} school blurb(s) on open crafts stop mid-sentence: "
          + ", ".join(b.split(" -> ")[1] for b in _cut_blurbs[:3])
          + (f", +{len(_cut_blurbs) - 3} more" if len(_cut_blurbs) > 3 else ""))
if _bfloor is not None and len(_cut_blurbs) > _bfloor:
    raise SystemExit(
        f"build-atlas-pages: {len(_cut_blurbs)} truncated blurbs on open crafts, floor is "
        f"{_bfloor}.\n  " + "\n  ".join(_cut_blurbs)
        + "\n  Finish the sentence from the school's own page, or raise the floor on purpose.")
if _bfloor is not None and len(_cut_blurbs) < _bfloor:
    print(f"  \u2713 truncated blurbs fell to {len(_cut_blurbs)} \u2014 lower blurbTruncatedFloor to match")

_n_cov = sum(len(s) for p in COURSE_COVERAGE.values() for s in p.values())
if SKILL_LADDERS:
    print(f"  · the ladder: {len(SKILL_LADDERS)} craft(s) carry one, {_n_cov} course(s) read "
          f"against it")

# ── a `featured` that names a place the craft no longer has ──────────────────
# featured_block() renders only when the featured id or place matches a destination, so
# a pointer left dangling by a move does not crash and does not print anything wrong —
# it just silently takes the "Best course for this craft" block off the whole craft.
# Modernist Spanish Cuisine lost its on 14 Sept 2026 when San Sebastián moved to New
# Basque Cuisine, and nothing said so. Printed rather than raised: which course should
# replace it is an editorial judgement, and a build must not force one at 04:05.
_orphan_featured = []
for _d in DISC:
    _f = _d.get("featured") or {}
    if not (_f.get("course") and (_f.get("id") or _f.get("place"))) or _f.get("withdrawn"):
        continue
    _ids = {x["id"] for x in _d["destinations"]}
    _pls = {x["place"] for x in _d["destinations"]}
    if _f.get("id") not in _ids and _f.get("place") not in _pls:
        _orphan_featured.append((_d["id"], _f.get("id") or _f.get("place")))
if _orphan_featured:
    print(f"  ⚠ {len(_orphan_featured)} craft(s) name a `featured` course at a place they no "
          "longer have, so no best-course block renders for them:")
    for _c, _w in _orphan_featured:
        print(f"      {_c} -> {_w}")

# Which place cards are still missing their immersive line. Printed rather than
# raised: a craft opens unattended the moment somebody asks for it, and a refusal
# here would take the nightly build down on exactly that night. Visible, not fatal.
_want_line = [x["id"] for d in DISC if is_open(d["id"]) and f'{d["id"]}.html' not in PRESERVE
              for x in d["destinations"]]
_no_line = [i for i in _want_line if not (LEARN_LINES.get(i) or "").strip()]
if _no_line:
    print(f"  ⚠ {len(_no_line)} of {len(_want_line)} open place cards have no learnLines entry "
          f"yet: {', '.join(_no_line[:5])}"
          + (f", +{len(_no_line) - 5} more" if len(_no_line) > 5 else ""))
else:
    print(f"  ✓ all {len(_want_line)} open place cards carry an immersive line")
# Drift, not typos: a line that names something its own research does not. Warned
# here (the nightly must survive it) and FAILED in scripts/check-atlas-hub.py.
_drift = atlas_hub.learn_line_drift(LEARN_LINES, DISC)
if _drift:
    print(f"  ⚠ {len(_drift)} learnLines token(s) not traceable to the research they sit above:")
    for _did, _kind, _tok, _ in _drift[:6]:
        print(f"      {_did}: {_kind} {_tok!r}")
# The say line is the card's title, so it is held to the same standard by the same
# gate — a title that overclaims is worse than a caption that does.
_drift_say = atlas_hub.learn_line_drift(SAY_LINES, DISC)
if _drift_say:
    print(f"  ⚠ {len(_drift_say)} sayLines token(s) not traceable to the research they sit above:")
    for _did, _kind, _tok, _ in _drift_say[:6]:
        print(f"      {_did}: {_kind} {_tok!r}")
if SAY_LINES:
    print(f"  ✓ {len(SAY_LINES)} place(s) say what you would be doing there, not just where it is")
# The worldwide-sweep backlog. An open craft with no sweep is one where nobody has
# written down where they looked — which is exactly how Le Cordon Bleu Madrid stayed
# off Modernist Spanish Cuisine while the sheet carried a star and four places.
_swept = [d["id"] for d in DISC if is_open(d["id"]) and d.get("sweep")]
if SWEEP_MISSING:
    print(f"  ⚠ worldwide sweep — {len(SWEEP_MISSING)} of {len(SWEEP_MISSING) + len(_swept)} open "
          f"crafts have no record of where they were searched: {', '.join(sorted(SWEEP_MISSING)[:5])}"
          + (f", +{len(SWEEP_MISSING) - 5} more" if len(SWEEP_MISSING) > 5 else ""))
if _swept:
    print(f"  ✓ {len(_swept)} craft(s) publish what they checked and did not list")
if SWEEP_STALE:
    print(f"  ⚠ {len(SWEEP_STALE)} sweep(s) older than a year, re-sweep due: {', '.join(sorted(SWEEP_STALE))}")

# What the night check found and could not resolve. Read from disk rather than
# fetched: the build must never depend on the network, and it must never quietly
# publish a claim the night has been failing to confirm.
_vstate = ROOT / "data/atlas-verify-state.json"
if _vstate.exists():
    _vs = json.loads(_vstate.read_text()).get("entries", {})
    # A hidden craft is no longer re-read at night, so its last count stands still:
    # it is left in the file and left out of this line.
    _sick = sorted(k for k, v in _vs.items() if v.get("failing", 0) >= 3
                   and k.split("|")[0] not in HIDDEN)
    if _sick:
        # The reason comes with the name. This line once said "re-verify or take them down"
        # about two entries and gave no reason for either; both were a request that never
        # became a response — one a timeout on the runner's own network, one a certificate
        # issued for a different hostname — and neither school had closed. night-check.py
        # no longer counts those against an entry, and this line no longer asks for a
        # decision without showing what the decision would rest on.
        print(f"  ⚠⚠ {len(_sick)} claim(s) the night check has failed to confirm 3+ times "
              "running — re-verify by hand before touching anything:")
        for _k in _sick[:4]:
            print(f"      {_k} — {(_vs[_k].get('why') or 'no reason recorded')[:110]}")
        if len(_sick) > 4:
            print(f"      +{len(_sick) - 4} more in data/atlas-verify-state.json")

_stale_sessions = []
for _d in DISC:
    if not is_open(_d["id"]):
        continue
    _f = _d.get("featured") or {}
    _k, _g = future_sessions(_f)
    if _g:
        _stale_sessions.append((_d["id"], _g, len(_k)))
if _stale_sessions:
    print(f"  ⚠ {len(_stale_sessions)} open craft(s) hold session dates that have already run "
          "(hidden from the page, still in the data — replace them): "
          + ", ".join(f"{i} ({g} past" + (f", {k} to come)" if k else ", none left)")
                      for i, g, k in _stale_sessions[:5]))

# Drafted grades waiting for a signature. Counted, never read: the build must be able
# to say how many are pending without being able to publish one.
_dpath = ROOT / "data/atlas-measure-drafts.json"
if _dpath.exists():
    _drafts = json.loads(_dpath.read_text()).get("drafts", {})
    if _drafts:
        print(f"  ⚠ {len(_drafts)} Measure(s) drafted and unsigned — not on the site. "
              f"Read and sign with scripts/sign-measure.py: {', '.join(sorted(_drafts)[:4])}"
              + (f", +{len(_drafts) - 4} more" if len(_drafts) > 4 else ""))
_graded = len(MEASURE)
_openn = sum(1 for d in DISC if is_open(d["id"]))
print(f"  · the Measure: {_graded} of {_openn} open crafts graded and signed — "
      "held, not published: the block came off the craft pages on 11 Sept and lands "
      "next on the school")

if ASSUME_ALL_OPEN:
    print("  !! --assume-all-open: this output is for diffing only. Do not commit it.")
