#!/usr/bin/env python3
"""Gate on the built /atlas home. Run it after scripts/build-atlas-pages.py.

    python3 scripts/check-atlas-hub.py

Every check here is one that would otherwise fail silently — the page still 200s,
still looks finished, and is wrong. That is the failure mode this file exists for.

  1. the band is in the HTML at all, below the browse, with cards in it, and it is
     a rail that carries EVERY craft somebody asked for — not the first few;
  2. every craft in the band is one somebody actually asked for — a slug in
     data/atlas-unlocked.json, never a pinned sheet Arnaud wrote himself;
  3. the band is in date order, newest first, and every date is the one in
     data/atlas-opened.json — printed, not invented;
  4. IF the hero facts are present their counts equal the counts in the data —
     they were cut on 2026-09-03, so absence is allowed — and either way the band
     has not grown a copy of them;
  5. the five world colours in atlas_hub.WORLD_COLOR still match the WORLDS map
     the page itself draws with, so a band card is the colour of its world;
  6. every card links to a craft page that exists on disk;
  7. every immersive learnLines sentence stays inside the research it sits above —
     no number and no proper noun that destination's own row does not already carry;
  8. a card that says "N places" is a card with N places to walk. The cue is
     rendered from one field and placeWalk() builds its list from another; if they
     drift, the card counts off "3 / 5" against a list of four and nothing else
     ever complains;
  9. the line a resting band card prints under its place is the written line for
     THAT place; 10. the line ABOVE the place — the card's resting title — is the
     craft's own name, in the same words the grid's cardInner() builds it from;
     11. the band's title and where stacks hold exactly the places the index says it
     walks, in order, so the two card builders cannot drift and no card can change
     height under the pointer; 12. no sheet card folds its place into its sentence, it leads with the shortest
     written line there is for that place, and this check actually found the headings
     it was meant to read (it silently matched none once, and reported OK). The band is static HTML from Python and the walk is JS reading
     ET_ATLAS; if the two ever disagree the card changes its sentence the instant a
     pointer touches it, which reads as a lie and looks like a bug;
  13. the hub carries the static [data-visitor-only] sign-in link to /you AND loads
     member-nav.js to hide it again — the only way a signed-out member gets back
     into their account from the Atlas, and nothing at runtime would miss it.
  19. a school that read its own page and corrected it is SAID SO on that page,
      by name and with the day it read it. The record lives in one JSON key and the
      page is regenerated nightly; a block that silently stops rendering would leave
      us quietly taking the credit for a correction somebody else made.
  21. a place page says each thing once: every school is an open card with its own
      heading, the place's reason to go prints once, and a name a school card already
      carries is not listed again under the town's names.
  14. the skill ladder and the coverage ticks actually reach the page — the rungs
     and the circles counted off the built HTML against the data they came from,
     because a block that renders its heading and drops its list is the failure
     this file has now caught three times.
  22. a craft the Atlas does not show (data/atlas-extra-sheets.json -> shown) is off
      the sitemap and the A–Z list, and every page the build writes for it carries
      noindex: a hidden craft that is still indexed is not hidden.

Exit 0 = all clear. Exit 1 = do not ship it.
"""
import html as html_mod
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import atlas_hub

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "website/atlas/index.html"
fails = []


def bad(msg):
    fails.append(msg)


if not PAGE.exists():
    sys.exit("check-atlas-hub: website/atlas/index.html is missing — build first.")

html = PAGE.read_text()
hands = json.loads((ROOT / "data/atlas-unlocked.json").read_text())["open"]
opened = json.loads((ROOT / "data/atlas-opened.json").read_text())["opened"]

# ── 1. the band exists, below the browse ───────────────────────────────────
band = re.search(r'<section class="newopen".*?</section>', html, re.S)
if not band:
    sys.exit("check-atlas-hub: FAIL — no band on the page. The Circle's crafts are not shown.")
band = band.group(0)
if html.index(band) < html.index('<main class="studio"'):
    bad("the band is above the browse. Since 2026-09-03 the hero is one line and "
        "the rotating card, and the reader goes straight to the catalogue; the "
        "band belongs after it")

# ⚠ The attribute list is not fixed, and this has now bitten TWICE. A card standing on
# a place a school has photographed carries `data-shot` and a second custom property in
# the same style attribute; a card wearing a licensed picture of its craft carries
# `data-illus` and a different one. This pattern used to pin `style="--sc:#xxxxxx"`
# exactly, so the two photographed cards stopped parsing the day the picture arrived —
# and the check reported that the band had lost two crafts rather than that it had
# stopped reading them. It said the same thing about the first craft image on
# 17 September, which is why the marker is now a list and not a single optional word:
# ⛔ add the new attribute HERE the moment you add one to either card builder.
cards = re.findall(r'<article class="gcard[^"]*"(?: data-shot)?(?: data-illus)? style="--sc:(#[0-9a-f]{6})[^"]*"[^>]*>.*?'
                   r'href="/atlas/([a-z0-9-]+)".*?'
                   r'<div class="openedon">Opened <b>([^<]+)</b></div>', band, re.S)
if not cards:
    sys.exit("check-atlas-hub: FAIL — the band has no cards.")
if len(cards) != band.count("<article"):
    bad(f"{band.count('<article')} cards in the band but only {len(cards)} parse — "
        "the card markup changed and this check no longer reads it")

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def iso(pretty):
    m = re.fullmatch(r"(\d{1,2}) ([A-Z][a-z]{2}) (\d{4})", pretty.strip())
    return f"{m[3]}-{MONTHS.index(m[2]) + 1:02d}-{int(m[1]):02d}" if m and m[2] in MONTHS else None


# ── 2 + 3 + 6. every card, one at a time ───────────────────────────────────
seen = []
for color, slug, date in cards:
    if slug not in hands:
        bad(f"{slug} is in the band but not in data/atlas-unlocked.json — the band would be "
            "claiming an ask that never happened")
    d = iso(date)
    if not d:
        bad(f"{slug}: date '{date}' is not a date this check can read")
    elif opened.get(slug) != d:
        bad(f"{slug}: the page says {d}, data/atlas-opened.json says {opened.get(slug)}")
    else:
        seen.append(d)
    if not (ROOT / f"website/atlas/{slug}.html").exists():
        bad(f"{slug}: the card links to /atlas/{slug}, which is not on disk")

if seen != sorted(seen, reverse=True):
    bad(f"the band is not newest-first: {seen}")

# ── 3b. it carries ALL of them ─────────────────────────────────────────────
# The band used to print the first four and say "the crafts someone asked for".
# It is a rail now and shows every one, which is a promise the page can only keep
# while nothing caps the list again — so the cap is what this checks for. Compared
# against the crafts that COULD be in it: asked for, open, and with a date on file.
in_band = {slug for _, slug, _ in cards}
should = {s for s in hands if s in opened and (ROOT / f"website/atlas/{s}.html").exists()}
# Since 4 Nov 2026 the band carries the FOCUS world only, and says so in its title.
_idx = json.loads(re.search(r"window\.ET_ATLAS_INDEX = (\{.*\});", (ROOT / "website/js/atlas-index.js").read_text(), re.S)[1])
_world = {c["id"]: c.get("world") for c in _idx["crafts"]}
should = {s for s in should if _world.get(s) == atlas_hub.FOCUS}
if should - in_band:
    bad(f"{len(should - in_band)} craft(s) somebody asked for are missing from the band: "
        f"{', '.join(sorted(should - in_band))} — the section claims all of them")
if not re.search(r'<div class="norail"', band):
    bad("the band is not a rail any more — with every craft in it and no rail, the "
        "section is a wall of cards rather than something a reader can scan")
m = re.search(r"all (\d+) — scroll", band)
if not m:
    bad("the band no longer says how many crafts are in it, so a reader has no way "
        "to know whether the row they can see is all of them")
elif int(m[1]) != len(cards):
    bad(f"the band says 'all {m[1]}' but carries {len(cards)} cards")

# ── 4. the counts in the copy are the counts in the data ───────────────────
# The band lost its standfirst on 2026-08-31, and the hero facts that replaced it were
# cut on 2026-09-03 — so today NOTHING on the page prints these numbers. The check is
# conditional now, not dead: if a <ul class="herofacts"> is ever put back, a hero that
# says "34 open in full · 28 opened because someone asked" over data that says
# otherwise is exactly the silent wrong this file exists to stop.
idx = (ROOT / "website/js/atlas-index.js").read_text()
crafts = json.loads(idx[idx.index("{"):idx.rindex("}") + 1])["crafts"]
n_open = sum(1 for c in crafts if c["open"])
n_asked = sum(1 for c in crafts if c["open"] and c["id"] in hands)

facts = re.search(r'<ul class="herofacts">.*?</ul>', html, re.S)
if not facts:
    # Arnaud cut the hero facts on 2026-09-03: the top of the Atlas is now one
    # line and the rotating card, nothing else. Their absence is his decision and
    # is allowed. The check did not die — if they are ever put back they are
    # still measured against the data below, and the band still may not grow its
    # own copy of the numbers. What is no longer asserted is that the page prints
    # anywhere how much of itself is catalogued-but-unchecked.
    pass
else:
    for label, want in (("open in full", n_open),
                        ("opened because someone asked", n_asked)):
        m = re.search(r"<b>(\d+)</b><span>" + re.escape(label) + r"</span>", facts[0])
        if not m:
            bad(f'the hero no longer prints "{label}" — nothing to check, which is worse')
        elif int(m[1]) != want:
            bad(f'the hero says {m[1]} {label}; the data says {want}')

# The band must not quietly grow a standfirst back with counts typed into it: a typed
# number that nothing else on the page prints is one nobody notices going stale.
if re.search(r"open crafts</b>|I opened myself", band):
    bad("the band is claiming counts in its copy again — nothing else on the page "
        "prints these numbers now, and a count nothing corroborates is one that rots")

def _open_tag(hay, frag):
    """The <article …> tag the fragment starting at `frag` belongs to.

    This was a 120-character window before the fragment, which is a guess about how
    long an opening tag is. A card standing on a photographed place carries
    data-shot and a url() in its style attribute and blew straight past it, so the
    `walks` marker fell outside the window and the gate reported a card that was not
    marked to walk when it was. Read the tag, do not estimate it.
    """
    start = hay.rindex("<article", 0, hay.index(frag))
    return hay[start:hay.index(">", start) + 1]


# ── 8. the number on the card, and the place it is standing on ─────────────
# The cue counts the places a reader has NOT been shown — every place but the one the
# card is standing on — and opens the sheet where they are compared. It is built twice,
# here in the band (Python) and in cardInner (JS) from one rule, so this compares what
# the band actually PRINTS against the index the template reads.
#
# ⚠ It used to assert the full list of names under the cue, because until 15 Sept 2026
# the card printed every town. It no longer does (Arnaud: "le premier lieu seulement, et
# le compte") — five names in a 194px column under a blurb and a reason-to-go is more
# than a card carries, and the names are on the sheet the cue opens, beside the season,
# level, length and language that let a reader tell them apart. So this checks the
# arithmetic instead: the cue's number must be every place BUT the resting one, and the
# resting one must be the place the card names in .wherealive. Get that wrong and the
# card either hides a place or counts one twice.
_by_slug = {c["id"]: c for c in crafts}
_seen8 = 0
for _, _slug, _ in cards:
    m = re.search(r'href="/atlas/' + re.escape(_slug) + r'"(.*?)</article>', band, re.S)
    c8 = _by_slug.get(_slug, {})
    real = sum(1 for d in c8.get("dests", []) if d.get("place"))
    cue = re.search(r'<a class="placecue" href="/atlas/([a-z0-9-]+)#other-places">'
                    r'\+(\d+) other place', m[1]) if m else None
    if real > 1 and not cue:
        bad(f"{_slug} is taught in {real} places and its card never says so")
    elif cue:
        _seen8 += 1
        if cue[1] != _slug:
            bad(f"{_slug}: the places cue points at /atlas/{cue[1]}, not its own sheet")
        if int(cue[2]) != real - 1:
            bad(f"{_slug}: the card offers {cue[2]} other places and the index holds "
                f"{real} in total, so the cue is counting the place the card is already "
                "standing on, or missing one")
        if 'walks' not in _open_tag(band, m[0]):
            bad(f"{_slug} counts {real} places but its card is not marked as having them")
    # the place the card stands on is the one the index says it rests on — the cue's
    # arithmetic is only true if this is
    if m:
        _rest = atlas_hub.resting_dest(c8) or {}
        _where = re.search(r'<div class="wherealive"><span class="in">in</span> (.*?)</div>',
                           m[1], re.S)
        if _rest.get("place") and not _where:
            bad(f"{_slug}: the card names no place, and the cue counts from one")
        elif _where and _rest.get("place") and _rest["place"] not in html_mod.unescape(_where[1]):
            bad(f"{_slug}: the card stands on {html_mod.unescape(_where[1])!r} and the "
                f"index rests it on {_rest['place']!r}")
if not _seen8:
    bad("check 8 read no places cue on any band card — the cue moved and this check has "
        "gone blind. That has happened twice before on this file.")

# ── 9. the resting line is the written line for the place it sits under ────
learn_lines = json.loads((ROOT / "data/atlas-extra-sheets.json").read_text()).get("learnLines", {})
for _, _slug, _ in cards:
    c = _by_slug.get(_slug)
    if not c:
        continue
    # The place the card stands on, by the one rule all three readers share — the
    # featured place, or the photographed one where a school has sent pictures. Read
    # the line off data/atlas-extra-sheets.json, never off the index that built the
    # page, or this checks the build against itself.
    rest = atlas_hub.resting_dest(c) or {}
    want = ((learn_lines.get(rest.get("id") or c.get("destId", "")) or "").strip()
            or (rest.get("why") or c.get("why") or "").strip())
    m = re.search(r'href="/atlas/' + re.escape(_slug) + r'"(.*?)</article>', band, re.S)
    got = re.search(r'<p class="cardhook">(.*?)</p>', m[1], re.S) if m else None
    if want and not got:
        bad(f"{_slug}: the band card prints no line under its place")
    elif got and html_mod.unescape(got[1]) != want:
        bad(f"{_slug}: the band card's line is not the written line for its place\n"
            f"      card:    {html_mod.unescape(got[1])[:90]}\n"
            f"      written: {want[:90]}")

# ── 10. a resting card names its craft, in the same words the grid uses ────
# The band is static HTML from Python and the grid is JS from a template; both build
# the title line, and only one of them is on the page this check can read. If they
# drift, a reader scrolling from the band into the grid meets two card designs again
# — which is the thing the band was rebuilt as a .gcard to end.
for _, _slug, _ in cards:
    c = _by_slug.get(_slug)
    m = re.search(r'href="/atlas/' + re.escape(_slug) + r'"(.*?)</article>', band, re.S)
    if not c or not m:
        continue
    got = re.search(r'<p class="cardsay">(.*?)</p>', m[1], re.S)
    # ⚠ The verb was lifted out of the name on 15 Sept 2026 — set inline and uppercased
    # the two ran together (LEARNSURFING). Two spans now, and the order is part of the
    # contract: the verb reads first. The craft's name keeps .craftname so this check
    # keeps the hook it has always pinned.
    want = ('<span class="verb">Learn</span>'
            f'<span class="craftname">{html_mod.escape(c["name"], quote=False)}</span>')
    if not got:
        bad(f"{_slug}: the band card has no title line — it says nothing about what you "
            f"would learn")
        continue
    if got[1].strip() != want:
        bad(f"{_slug}: the band card's title is not the verb and the craft's name\n"
            f"      card: {got[1].strip()[:90]}\n      want: {want[:90]}")

# ── 5. the colours still mirror the page's own map ─────────────────────────
tpl = (ROOT / "scripts/atlas-hub-template.html").read_text()
live = dict(re.findall(r'(\w+):\{label:"[^"]*",short:"[^"]*",color:"(#[0-9a-f]{6})"\}',
                       tpl[tpl.index("var WORLDS={"):tpl.index("var ORDER=")]))
if not live:
    bad("could not read the WORLDS map out of the template — the colour mirror is unchecked")
elif live != atlas_hub.WORLD_COLOR:
    bad(f"atlas_hub.WORLD_COLOR has drifted from the template: {atlas_hub.WORLD_COLOR} vs {live}")

# ── 7. the immersive lines say nothing their own research does not ─────────
# The line sits directly above the `why` it summarises, so drift here is not a
# cosmetic bug: it is the Atlas making a claim it has not checked. See
# atlas_hub.learn_line_drift for what it can and cannot catch.
_rep = (ROOT / "data/repertoire.js").read_text()
_disc = json.loads(_rep[_rep.index("{", _rep.index("window.ET_ATLAS")):_rep.rindex("}") + 1])["disciplines"]
_extra = json.loads((ROOT / "data/atlas-extra-sheets.json").read_text())
for _field in ("learnLines", "sayLines"):
    for _did, _kind, _tok, _line in atlas_hub.learn_line_drift(_extra.get(_field, {}), _disc):
        bad(f"{_field}[{_did}] asserts {_kind} {_tok!r}, which is nowhere in that "
            f"destination's own research: {_line!r}")
# A say line is the card's TITLE and the place goes on the line under it, so a say
# line that writes the place in as well makes the card say it twice — "Learn to
# photograph big cats in Kenya / in Maasai Mara Conservancies, Kenya".
_places = {x["id"]: (x.get("place", ""), x.get("country", "")) for d in _disc for x in d["destinations"]}
for _did, _say in _extra.get("sayLines", {}).items():
    for _w in _places.get(_did, ()):
        if _w and re.search(r"\bin\b[^.]*" + re.escape(_w), _say):
            bad(f"sayLines[{_did}] writes its own place into the title: {_say!r} — the "
                f"card prints '{_w}' on the next line and would say it twice")

# ── 8b · a closed place is never somewhere a reader is sent ────────────────
# Until 15 Sept 2026 the browse card named every town a craft is taught in, and tagged
# any place ranking 2 or lower with its published rankLabel — a proxy for the real flag,
# because closedToLearners lives in data/repertoire.js and NEVER reaches the browse
# index. The card names one place now, so that proxy has no surface left and the risk
# moved with it. Two things are checked instead, and they are the two that matter:
#
#   1. No card RESTS on a closed place. It cannot today — best_dest_id() refuses a
#      closed destination and resting_dest() falls back to it — but that is two
#      functions agreeing by habit in different files, and a card standing on a shut
#      kitchen is the whole failure this check was written for.
#   2. Every closed destination still says so on the craft page, where the reader now
#      goes to see the places. dest_card() prints the plainest possible label there,
#      and if it ever stops, a museum reads as a school again.
_closed = {x["id"] for d in _disc for x in d.get("destinations", [])
           if x.get("closedToLearners")}
_CLOSED_MARK = "Where it started · nothing is taught here"
for c in crafts:
    if not c.get("open"):
        continue
    _rest = atlas_hub.resting_dest(c) or {}
    if _rest.get("id") in _closed:
        bad(f'{c["id"]}: the card rests on {_rest.get("place")}, which is closed to '
            "learners — a card may not stand on a place there is nothing to go to")
for _d in _disc:
    _shut = [x for x in _d.get("destinations", []) if x.get("closedToLearners")]
    if not _shut:
        continue
    _page = ROOT / f'website/atlas/{_d["id"]}.html'
    if not _page.exists():
        continue
    _h = _page.read_text()
    for _x in _shut:
        if f'/atlas/{_x["id"]}' in _h and _CLOSED_MARK not in _h:
            bad(f'{_d["id"]}: {_x["place"]} is closed to learners and its card on the '
                "craft page does not say so — it reads as a place you can still go to")

# ── 12. no sheet card folds its place into its sentence ───────────────────
# 43 of the 87 written lines already carry their own "in..." or "here", so a second one
# collides: "...every authorised Ashtanga teacher on earth traces home in Mysore
# (Gokulam), India." The place goes on its own line under the sentence, for all of
# them. This fails if anything ever folds it back in.
# ⚠ The h2's style attribute is NOT part of the contract and this check used to pin it
# exactly. A `line-height` was added to the heading and the pattern quietly matched zero
# rows — the gate reported OK on every page while inspecting nothing, and shipped that
# way. Hence `_seen`: a check that can fall silent is worse than no check, so this one
# fails when it finds nothing to look at.
_say_lines = _extra.get("sayLines", {})
_places_by_id = {x["id"]: x for d in _disc for x in d["destinations"]}
_seen = 0
for _page in sorted((ROOT / "website/atlas").glob("*.html")):
    _html = _page.read_text()
    # ⚠ The heading is a LINK since 2026-09-10 — the whole card opens the place, from
    # this anchor's stretched ::after — so the text is no longer the h2's first child.
    # The optional group is what keeps this check able to read the page; without it the
    # pattern matched nothing and the gate said so, which is the only reason you are
    # reading this instead of a silent pass.
    for _door, _h2, _did in re.findall(
            r'<h2 style="[^"]*">(?:<a href="/atlas/([a-z0-9-]+)">)?([^<]*)(?:</a>)?</h2>\s*'
            r'<div class="dwhere">.*?/atlas/([a-z0-9-]+)"', _html, re.S):
        _x = _places_by_id.get(_did)
        if not _x:
            continue
        _seen += 1
        # the door and the line under it must open the same place, or the card sends a
        # reader somewhere it never named
        if _door and _door != _did:
            bad(f"{_page.name}: the card headed for {_did} opens /atlas/{_door}")
        _tail = f'{_x["place"]}, {_x["country"]}'
        if html_mod.unescape(_h2).rstrip(". ").endswith(_tail):
            bad(f"{_page.name}: the heading for {_did} folds its own place in — "
                f"the place already prints on the line under it")
        # the short line when there is one: `learn` is `say` plus a clause and the `why`
        # four lines below already carries both, so the middle tier goes
        _line = (_say_lines.get(_did) or "").strip() or (learn_lines.get(_did) or "").strip()
        if _line and html_mod.unescape(_h2) != _line:
            bad(f"{_page.name}: the heading for {_did} is not that place's written line\n"
                f"      page:    {html_mod.unescape(_h2)[:90]}\n      written: {_line[:90]}")
# a say line heads a card on its own too (4 Oct 2026: four coffee places carry a say
# line and no learn line), so both count
_want_heads = sum(1 for _d in _disc for _x in _d["destinations"]
                  if (_say_lines.get(_x["id"]) or "").strip()
                  or (learn_lines.get(_x["id"]) or "").strip())
if _seen != _want_heads:
    bad(f"check 12 inspected {_seen} sheet heading(s) but {_want_heads} places carry a "
        f"written line — the pattern has stopped matching the page and this check is blind")

# ── 13 · the door back in ──────────────────────────────────────────────────
# A member who is signed out has exactly one way back into their account from the
# Atlas, and it is this link. It is static markup precisely so it survives a dead
# CDN; that also means nothing at runtime would ever complain if it were dropped
# from the template — the hub would still 200, still look finished, and quietly
# strand every returning member. Hence a build gate.
#
# Both halves matter: the link must be there AND member-nav.js must be loaded,
# because member-nav.js is the only thing that takes the line away once a session
# is found. Without it a signed-in member is invited to sign in.
#
# The attribute sits on the wrapper and the href on a nested <a> in one place, and on
# the same tag in another — so match the pair by proximity rather than by tag shape,
# which is what a first version of this check got wrong.
_signin = any('href="/you"' in html[m.start():m.start() + 400]
              for m in re.finditer(r'data-visitor-only', html))
if not _signin:
    bad('check 13: the hub has no [data-visitor-only] sign-in link to /you — a signed-out '
        'member has no way back into their account from the Atlas. It lives in '
        'scripts/atlas-hub-template.html (the .circle-alt block); editing '
        'website/atlas/index.html by hand is undone by the next build.')
if "member-nav.js" not in html:
    bad('check 13: the hub does not load /js/member-nav.js, so nothing hides the '
        '[data-visitor-only] sign-in line — a signed-in member is told to sign in.')

# ── 14. the ladder and the ticks actually reach the page ──────────────────
# The Measure block shipped once with a `.checked` class the generated template never
# defined: the build passed, both gates passed, and the check line rendered as one run
# of prose. A block that silently stops rendering is this codebase's most-repeated
# failure, so the ladder is counted on the page, not trusted to the builder.
#
# It also counts the RUNGS and the TICKS, because half a block is the version nobody
# notices: a ladder that renders its heading and drops its levels still looks fine.
_ladders = _extra.get("skillLadders", {})
_coverage = _extra.get("courseCoverage", {})
for _cid, _lad in _ladders.items():
    _p = ROOT / f"website/atlas/{_cid}.html"
    if not _p.is_file():
        bad(f"skillLadders names {_cid} but website/atlas/{_cid}.html does not exist")
        continue
    # The ladder is part of the overall, and since 4 Nov 2026 the overall sits on the
    # craft's in-depth page (the craft page opens on the places). Count it wherever
    # the craft prints it — the page, or the page behind its door.
    _pi = ROOT / f"website/atlas/{_cid}-in-depth.html"
    _h = _p.read_text() + (_pi.read_text() if _pi.is_file() else "")
    if "The ladder &mdash;" not in _h and "The ladder —" not in _h:
        bad(f"{_cid}.html (and its in-depth page) carries no ladder section, and "
            "skillLadders says it has one")
        continue
    for _r in _lad.get("rungs", []):
        if html_mod.escape(_r["name"]) not in _h:
            bad(f"{_cid}.html is missing the rung {_r['name']!r} its ladder declares")
    if _lad.get("body") and html_mod.escape(_lad["body"]) not in _h:
        bad(f"{_cid}.html prints a ladder without naming {_lad['body']} — a ladder with "
            "nobody's name on it reads as ours")
_seen_cov = 0
for _cid, _places in _coverage.items():
    for _place, _schools in _places.items():
        _x = next((x for d in _disc if d["id"] == _cid
                   for x in d["destinations"] if x["place"] == _place), None)
        if not _x:
            continue
        _p = ROOT / f"website/atlas/{_x['id']}.html"
        if not _p.is_file():
            bad(f"courseCoverage names {_cid}/{_place}, but {_x['id']}.html is not built")
            continue
        _h = _p.read_text()
        if "What these schools teach" not in _h:
            bad(f"{_x['id']}.html carries no coverage section, and courseCoverage has "
                f"{len(_schools)} school(s) read for it")
            continue
        for _school, _cov in _schools.items():
            _seen_cov += 1
            if html_mod.escape(_school) not in _h:
                bad(f"{_x['id']}.html has a coverage section that never names {_school}")
        # every tick and every empty circle on the page, against what the data declares
        _ticks, _empty = _h.count("&#9679;</span>"), _h.count("&#9675;</span>")
        _wt = sum(len(c.get("covers", [])) for c in _schools.values())
        _we = sum(len(c.get("missing", [])) for c in _schools.values())
        if (_ticks, _empty) != (_wt, _we):
            bad(f"{_x['id']}.html draws {_ticks} tick(s) and {_empty} empty circle(s) where "
                f"the data says {_wt} and {_we} — the legend and the page disagree")
_want_cov = sum(len(s) for p in _coverage.values() for s in p.values())
if _seen_cov != _want_cov:
    bad(f"check 14 inspected {_seen_cov} coverage block(s) but {_want_cov} course(s) carry "
        "coverage — the pattern has stopped matching the page and this check is blind")

# ── 15. the Measure: not on a craft page, and identical wherever it does appear ──
# Two jobs, and the first one is new on 11 September 2026. Arnaud: "dont put [the
# verdict] / HOW THIS WAS GRADED on the skill page, this relevant only for
# schools/instructor" — a grade is signed for a craft but worded across all its places
# at once, and the thing being chosen is one school in one town. So the block came off
# all 31 craft pages, and this check is what stops it growing back: twenty-five of them
# are regenerated and six are hand-written sheets no generator ever rewrites, which is
# exactly the population where a block returns quietly.
#
# The second job is the original one. Every page that DOES carry a Measure — which
# today is none, and tomorrow is a school's page — must ask the same five questions,
# count its own dots correctly, and print the legend the renderer currently prints.
# The legend is taken by rendering a block through atlas_hub itself; a check that
# hardcoded the sentence would pass forever while the page and the code parted company.
#
# ⚠ AND IT MAY NOT GO BLIND WHEN THERE ARE NO PAGES. It did exactly that once — the
# eyebrow came off the craft page on 10 September and this check found nothing to read.
# The answer is not to require a page: it is to check the PATTERNS against a reference
# block rendered here, so the day the renderer's markup moves, this says so with no
# page carrying one at all.
_ref_mm = {
    "dots": 1,
    "verdict": "reference",
    "state": "reference",
    "checker": "reference",
    "date": "reference",
    "check": "reference",
    "conditions": [{"n": q, "t": "reference", "on": i == 0}
                   for i, q in enumerate(atlas_hub.MEASURE_QUESTIONS)],
}
_ref = atlas_hub.measure_html(_ref_mm)
_METER_RE = (r'color:var\(--sea\)">((?:&#9679;)*)</span>'
             r'<span style="color:var\(--faint\)">((?:&#9675;)*)</span>')
_ref_legend = re.search(r'<p class="meta" style="margin:0 0 16px">(.*?)</p>', _ref, re.S)
_n_q = len(atlas_hub.MEASURE_QUESTIONS)
if not _ref_legend:
    bad("check 15 cannot find the legend in atlas_hub.measure_html output — the pattern "
        "has stopped matching and this check is blind")
else:
    _legend = _ref_legend.group(1)
    # The reference block is this check's eyesight: every pattern it will use on a page
    # is run against a block rendered here FIRST, so an empty site still proves the
    # renderer has not moved under us. Without this the check has nothing to read the
    # day no page carries a Measure, which is the day that starts today.
    for _what, _pat in (("meter", _METER_RE), ("heading", r"<h2[^>]*>([^<]*answers[^<]*)</h2>")):
        if not re.search(_pat, _ref):
            bad(f"check 15 cannot read the {_what} in atlas_hub.measure_html output — the "
                "renderer has changed shape and this check is blind")

    # atlas_hub.MEASURE_MARK, never the string: the eyebrow this used to hunt for came
    # off the craft page on 10 September 2026 and this check went blind in one commit.
    _measure_pages = sorted(f for f in (ROOT / "website/atlas").glob("*.html")
                            if atlas_hub.MEASURE_MARK in f.read_text())
    for _f in _measure_pages:
        _h = _f.read_text()
        # ⛔ A craft page is one with no "--" in its name. The Measure does not go on one.
        if "--" not in _f.name:
            bad(f"{_f.name} is a craft page and it carries a Measure. The grade is signed "
                "for a craft and worded across all of its places at once, and the thing a "
                "traveller picks is one school in one town — it goes on the school, or it "
                "does not go up. (build-atlas-pages.measure_gate has the reasoning.)")
        for _q in atlas_hub.MEASURE_QUESTIONS:
            if _h.count(_q) != 1:
                bad(f"{_f.name} carries a Measure that asks {_q!r} {_h.count(_q)} time(s). "
                    "The five are fixed, in one order, on every page — a legend is only "
                    "learnable if it never moves.")
        if _legend not in _h:
            bad(f"{_f.name} prints a Measure legend that is not the one atlas_hub renders. "
                "A hand-written block has drifted, or the renderer changed and this page "
                "was not rebuilt.")
        _m = re.search(_METER_RE, _h)
        if not _m:
            bad(f"{_f.name} carries a Measure with no meter this check can read")
            continue
        _lit, _dark = _m.group(1).count("&#9679;"), _m.group(2).count("&#9675;")
        if _lit + _dark != _n_q:
            bad(f"{_f.name} draws a meter of {_lit + _dark} dots where the Measure asks "
                f"{_n_q} questions")
        # Taken from _answers_line, never pattern-matched: it agrees with its own number
        # at every count ("One … is", "All five answers are"), and a check that spelled
        # the sentence itself would have to be edited every time the headline learns to
        # count. This one broke exactly that way once, on the singular.
        _want_hd = atlas_hub._answers_line(_lit)
        _hd = re.search(r"<h2[^>]*>([^<]*answers[^<]*)</h2>", _h)
        if not _hd:
            bad(f"{_f.name} carries a Measure whose heading this check cannot read")
        elif _hd.group(1).strip() != _want_hd:
            bad(f"{_f.name} lights {_lit} dot(s) and says {_hd.group(1).strip()!r} above "
                f"them, where the renderer would write {_want_hd!r} — the number and the "
                "legend have to be the same statement")

# ── 14 · a photographed craft actually wears its photograph ────────────────
# Four ways this fails silently, all of them seen or one edit away:
#   · the index carries a picture and the card does not wear it (the whole point of
#     2026-09-09 — a school sent photographs and the Atlas showed none of them);
#   · the card wears one and names nobody (photos.by empty: the credit line is the
#     school's only return, and .shotcredit:empty hides the omission perfectly);
#   · the file is not on disk, which is a background that never paints and no error;
#   · the frame on the card is not from the place the card is standing on.
# Only the band is static HTML, so only the band can be read here; the browse grid
# below it is drawn by JS from the same index, by the same rule (restingPlace).
for _, _slug, _ in cards:
    c = _by_slug.get(_slug)
    if not c:
        continue
    rest = atlas_hub.resting_dest(c) or {}
    m = re.search(r'href="/atlas/' + re.escape(_slug) + r'"(.*?)</article>', band, re.S)
    if not m:
        continue
    tag = _open_tag(band, m[0])
    worn = re.search(r'--shot:url\(([^)]+)\)', tag)
    if rest.get("shot"):
        if not worn:
            bad(f"{_slug}: {rest['place']} carries a photograph and the card wears none")
        elif html_mod.unescape(worn[1]) != rest["shot"]:
            bad(f"{_slug}: the card wears {html_mod.unescape(worn[1])}, and the place it "
                f"stands on published {rest['shot']}")
        # ⚠ THE CARD NO LONGER CREDITS ANYONE, by decision (Arnaud, 22 Sept 2026) — so
        # this check no longer asks it to. The school's credit did not disappear: 14b
        # below asserts it on the place card of the craft sheet, which is where a reader
        # who wants to know whose room it is now finds out. ⛔ Do not "restore" this arm
        # without moving the credit back onto the card first, or the build fails on a
        # decision rather than on a defect.
        # ⚠ The focal point is a per-destination field, and atlas-index-shim.js is a
        # WHITELIST: a field not named there is dropped in silence and the card keeps
        # rendering — just with the wrong third of the photograph, which is how a
        # kitesurfer loses his head to a centre crop. Nothing at runtime complains, so
        # the build does.
        if rest.get("focal") and f'--focal:{rest["focal"]}' not in tag:
            bad(f"{_slug}: {rest['place']} publishes a focal point ({rest['focal']}) and "
                "the card does not carry it — check the shim whitelist first")
    elif worn:
        bad(f"{_slug}: the card wears {html_mod.unescape(worn[1])} while standing on "
            f"{rest.get('place') or 'a place'}, which published no photograph")
    if worn:
        _f = ROOT / "website" / html_mod.unescape(worn[1]).lstrip("/")
        if not _f.exists():
            bad(f"{_slug}: the card's photograph is not on disk: {worn[1]}")

# The eighteen sheets the generator never regenerates. A convention that reaches only
# the generated pages reaches 98 of 116 crafts, which is how six of them ended up with
# the browser's default fold triangle in September — so every check below that asserts
# something about a craft sheet has to know which kind of page it is looking at.
_preserved = set(json.loads((ROOT / "data/atlas-extra-sheets.json").read_text())["preserve"])


# ── 14b · and the craft sheet's place card wears it too ────────────────────
# The sheet card is built by a different function in a different file from the band
# card (dest_card in build-atlas-pages.py), so the two can drift apart silently —
# which is the whole reason check 10 exists for the other pair. Read from the index:
# every destination that publishes a photograph must wear it on its CRAFT sheet, on
# the card that already names that place, credited, with the file on disk. The
# place's OWN page is deliberately not checked here: it prints the whole set at full
# size instead, and a background there would be the same frame twice in one screen.
def _sheet_card(html_text, dest_id):
    """The one <div class="card"> block on a craft sheet that links to this place."""
    for m in re.finditer(r'<div class="card"[^>]*>', html_text):
        nxt = html_text.find('<div class="card"', m.end())
        block = html_text[m.start():nxt if nxt > 0 else len(html_text)]
        if f'/atlas/{dest_id}"' in block:
            return html_text[m.start():m.end()], block
    return "", ""


for c in crafts:
    for x in c.get("dests", []):
        if not x.get("shot"):
            continue
        sheet = ROOT / f'website/atlas/{c["id"]}.html'
        if not sheet.exists():
            bad(f'{c["id"]}: {x["place"]} publishes a photograph and the craft sheet is '
                "not on disk")
            continue
        _h = sheet.read_text()
        # A HAND-WRITTEN sheet USED TO have no generated place card to wear it: the
        # generator never regenerates the eighteen preserved pages, so
        # inject-related-handwritten.py put the photograph on that sheet's own pick card
        # instead, behind an et:place-photo marker — and the assertion moved to the marker.
        # ⭐ A preserved sheet that now carries the real places block has a real place card,
        # so it gets the real assertion: the frame, the credit and the file, exactly as a
        # generated sheet. The marker branch is the fallback for the sheets that do not.
        if sheet.name in _preserved and not _sheet_card(_h, x["id"])[0]:
            if "<!-- et:place-photo -->" not in _h:
                bad(f'{c["id"]}: {x["place"]} publishes a photograph and the hand-written '
                    "sheet carries none — run scripts/inject-related-handwritten.py")
            elif x["shot"] not in _h:
                bad(f'{c["id"]}: the hand-written sheet wears a different frame from the '
                    f'one {x["place"]} publishes ({x["shot"]})')
            elif "pickshotcredit" not in _h:
                bad(f'{c["id"]}: the hand-written sheet wears a photograph and credits nobody')
            continue
        tag, block = _sheet_card(_h, x["id"])
        if not tag:
            bad(f'{c["id"]}: no place card for {x["id"]} on the craft sheet — this check '
                "can no longer read the sheet's cards")
            continue
        worn = re.search(r'--shot:url\(([^)]+)\)', tag)
        if not worn:
            bad(f'{c["id"]}: {x["place"]} publishes a photograph and its card on the '
                "craft sheet wears none")
            continue
        if html_mod.unescape(worn[1]) != x["shot"]:
            bad(f'{c["id"]}: the {x["place"]} card wears {html_mod.unescape(worn[1])}, '
                f'and that place published {x["shot"]}')
        if not (ROOT / "website" / html_mod.unescape(worn[1]).lstrip("/")).exists():
            bad(f'{c["id"]}: the {x["place"]} card\'s photograph is not on disk: {worn[1]}')
        if not re.search(r'<p class="shotcredit">\s*Photo: \S', block):
            bad(f'{c["id"]}: the {x["place"]} card wears a photograph and credits nobody')

# ── 14c · the licensed craft image, and the line between the two classes ───
# A card can wear a picture from a SCHOOL (--shot, check 14 above) or a licensed picture
# of the CRAFT (--illus). They mean opposite things — "this is the room you would walk
# into" against "this is what the craft looks like, somewhere" — so the failure this
# guards is not a missing picture but a BLURRED one: the day the two become
# interchangeable, every school photograph on the Atlas quietly becomes decoration.
#
# ⚠ Read in TWO passes, because the band is only the 28 crafts the Circle opened and a
# craft image may sit on any of the 116. The browse INDEX is generated, static and
# complete, so every declared image is checked there; the band is then checked for the
# ones that appear in it, which is the only place the rendered card can be read at all.
_craft_images = _extra.get("craftImages", {})

# pass 1 — every declared image, against the index both card builders actually read
_seen_idx = 0
for _cid, _im in sorted(_craft_images.items()):
    c = _by_slug.get(_cid)
    if not c:
        bad(f"craftImages names {_cid}, and the browse index has no such craft")
        continue
    _seen_idx += 1
    if any(x.get("shot") for x in c.get("dests", [])):
        bad(f"{_cid}: craftImages gives it a licensed picture and a school here has sent "
            "its own. The school's room always wins; delete the craftImages entry")
    # ⚠ atlas-index-shim.js is a WHITELIST and these three are craft-level, a shape it
    # had never carried before. A field not named there is dropped in silence and the
    # card renders on without it — which is how the focal point went missing once.
    if c.get("illus") != _im["src"]:
        bad(f"{_cid}: craftImages declares {_im['src']} and the browse index carries "
            f"{c.get('illus') or 'nothing'} — check the shim whitelist first")
    if c.get("illusBy") != _im["credit"]:
        bad(f"{_cid}: the index credits {c.get('illusBy') or 'nobody'} and craftImages "
            f"says {_im['credit']!r}")
    if (_im.get("focal") or "") != (c.get("illusFocal") or ""):
        bad(f"{_cid}: craftImages publishes a focal of {_im.get('focal') or 'none'} and "
            f"the index carries {c.get('illusFocal') or 'none'}")
    if not (ROOT / "website" / _im["src"].lstrip("/")).exists():
        bad(f"{_cid}: the licensed picture is not on disk: {_im['src']}")
    # ⛔ taken where the card stands (Arnaud, 27 Sept 2026). The index must carry the
    # place so the template can drop the picture when a filter moves the card's town.
    _rest = (atlas_hub.resting_dest(c) or {}).get("id")
    if not _im.get("takenAt") or _im.get("takenAt") != _rest:
        bad(f"{_cid}: the licensed picture was taken at {_im.get('takenAt') or 'nowhere'} "
            f"and the card stands on {_rest or 'no place'} — a picture under another "
            "town's name")
    if c.get("illusAt") != _im.get("takenAt"):
        bad(f"{_cid}: craftImages says the picture was taken at {_im.get('takenAt')} and "
            f"the index carries {c.get('illusAt') or 'nothing'} — check the shim whitelist")
    if _im["credit"].strip().lower().startswith("photo:"):
        bad(f'{_cid}: a licensed picture of the craft is credited with "Photo:", the '
            "prefix reserved for a photograph a school sent us. Name the maker and the "
            "licence and stop")
# and the other direction: an index entry nobody licensed
for c in crafts:
    if c.get("illus") and c["id"] not in _craft_images:
        bad(f'{c["id"]}: the browse index carries the picture {c["illus"]} and craftImages '
            "declares nothing for this craft — a picture nobody licensed is on the page")
if _craft_images and not _seen_idx:
    bad(f"check 14c read none of the {len(_craft_images)} declared craft image(s) in the "
        "browse index — the index shape moved and this check is blind")

# pass 2 — and the ones in the band actually wear it, on the rendered card
_seen_band = 0
for _, _slug, _ in cards:
    c = _by_slug.get(_slug)
    if not c:
        continue
    m = re.search(r'href="/atlas/' + re.escape(_slug) + r'"(.*?)</article>', band, re.S)
    if not m:
        continue
    tag = _open_tag(band, m[0])
    worn_shot = re.search(r'--shot:url\(([^)]+)\)', tag)
    worn_illus = re.search(r'--illus:url\(([^)]+)\)', tag)
    if worn_shot and worn_illus:
        bad(f"{_slug}: the card wears a school's photograph AND a licensed picture of the "
            "craft. One card makes one claim about one picture — the school's always wins")
    declared = _craft_images.get(_slug)
    if declared:
        _seen_band += 1
        if not worn_illus:
            bad(f"{_slug}: craftImages declares {declared['src']} and the band card wears "
                "no picture at all")
        elif html_mod.unescape(worn_illus[1]) != declared["src"]:
            bad(f"{_slug}: the band card wears {html_mod.unescape(worn_illus[1])}, and "
                f"craftImages declares {declared['src']}")
        if declared.get("focal") and f'--illusfocal:{declared["focal"]}' not in tag:
            bad(f"{_slug}: craftImages publishes a focal point ({declared['focal']}) and "
                "the band card does not carry it")
        # ⛔ THE ATTRIBUTION MOVED, IT DID NOT GO. The card carries no credit any more
        # (Arnaud, 22 Sept 2026), so CC BY and CC BY-SA are satisfied the way §3(a)(2)
        # allows — on the page the card links to. This is the check that keeps that true:
        # 20 of the 22 pictures are under a licence that REQUIRES attribution, and if
        # craft_picture_credit() ever stops printing, they are published with none at all.
        # Nothing at runtime complains about that. The build does.
        _sheet = ROOT / f"website/atlas/{_slug}.html"
        if not _sheet.is_file():
            bad(f"{_slug}: carries a licensed picture and has no craft page to credit it on")
        else:
            _h = _sheet.read_text()
            _pc = re.search(r'<p class="piccredit">(.*?)</p>', _h, re.S)
            if not _pc:
                bad(f"{_slug}: the card wears a licensed picture and the craft page credits "
                    "nobody — CC BY and CC BY-SA are not satisfied anywhere on this site")
            else:
                _maker = declared["credit"].split(" · ")[0].strip()
                if _maker not in html_mod.unescape(_pc[1]):
                    bad(f"{_slug}: the craft page's picture credit does not name {_maker!r}")
                if html_mod.escape(declared["licence"], quote=False) not in _pc[1]:
                    bad(f"{_slug}: the craft page's picture credit does not name the licence "
                        f"({declared['licence']})")
                if declared["sourceUrl"] not in _h:
                    bad(f"{_slug}: the craft page's picture credit does not link the source "
                        "file — a licence with no checkable source is not checkable")
    elif worn_illus:
        bad(f"{_slug}: the band card wears {html_mod.unescape(worn_illus[1])} and "
            "craftImages declares nothing — a picture nobody licensed is on the page")
# ⚠ An EMPTY craftImages is the normal state today and is NOT a failure: 28 open crafts
# have no truthful picture of themselves and keep the typographic card, which is a
# finished state and not a debt. The blindness guard therefore fires only when a craft
# that IS in the band has declared one and the loop still read nothing.
_in_band = {s_ for _, s_, _ in cards} & set(_craft_images)
if _in_band and not _seen_band:
    bad(f"check 14c read none of the {len(_in_band)} band craft image(s) off the rendered "
        "card — the attribute or the card markup moved and this check is blind")

# ── 16. no built page carries a control character ─────────────────────────
# A CSS escape and a Python escape look identical, and only one of them is in charge.
# `content:"\\2212"` inside build-atlas-pages' CSS f-string was read by PYTHON as the
# octal escape \\221 plus the digit 2, so 214 pages shipped content:"\\x912" and every open
# fold printed a stray "2" where the minus sign belonged, from 7 September 2026 until it
# turned up in a screenshot. Nothing was watching, because nothing renders a page and
# looks at it — but the fault leaves a fingerprint that is trivial to find: a byte no
# HTML page has any business containing. This check is cheap, catches the whole class,
# and would have caught that one the morning it shipped.
_CTRL = re.compile("[" + "".join(f"{chr(a)}-{chr(b)}" for a, b in
                                 ((0x01, 0x08), (0x0b, 0x0c), (0x0e, 0x1f), (0x7f, 0x9f))) + "]")
for _f in sorted((ROOT / "website").rglob("*.html")):
    _t = _f.read_text(errors="replace")
    _m = _CTRL.search(_t)
    if _m:
        _ctx = _t[max(0, _m.start() - 50):_m.start() + 8].replace("\n", " ")
        bad(f"{_f.relative_to(ROOT)} carries U+{ord(_m.group(0)):04X}, a control character, "
            f"after \u2026{_ctx[-48:]!r}. Almost always a Python escape that ate its own "
            "backslash on the way into the HTML \u2014 write the string raw.")

# ── 17. a craft page that folds carries the CSS that makes it a fold ───────
# The hand-written sheets are invisible to the generator BY DESIGN, and that keeps
# costing the same way: on 7 September the Measure and the catalogued places both learned
# to fold, this repo duly injected both blocks into all eighteen preserved sheets, and the
# CSS stayed behind in the generator's stylesheet. Eighteen craft pages showed the
# browser's default triangle beside the identical block that looks right on the other
# thirteen. Only the Atlas is checked here: website/barcelona.html folds too, with its own
# right-aligned design and its own correct escape, and it is not this convention.
# Since Nov 2026 a generated page carries it through /css/atlas.css, not inline.
_ATLAS_CSS = (ROOT / "website/css/atlas.css")
_shared_fold = _ATLAS_CSS.is_file() and "details.fold > summary" in _ATLAS_CSS.read_text()
for _f in sorted((ROOT / "website/atlas").glob("*.html")):
    _t = _f.read_text(errors="replace")
    _has = "details.fold > summary" in _t or (_shared_fold and 'href="/css/atlas.css"' in _t)
    if 'details class="fold"' in _t and not _has:
        bad(f"{_f.name} carries a folded block and none of the CSS for it \u2014 it will "
            "render the browser's own triangle. A preserved sheet gets its styling from "
            "inject-related-handwritten.py (et:fold-css), or it does not get it at all.")


# ── 18 · the places table compares, and only compares ──────────────────────
# Two ways this fails quietly. A column whose values are all the same is not a
# comparison — it is one fact printed N times, and the moment one is drawn the whole
# table stops being trustworthy at a glance. And a table is the easiest place on this
# site to end up printing something nobody published, because a cell is small and a
# short paraphrase always fits. So: every column must genuinely vary, and every cell
# must be a string this place actually publishes.
_CELL = {"tier": "communityLabel", "season": "bestSeason", "level": "level",
         "howlong": "tripLength"}
_open_ids = {c["id"]: c.get("open") for c in crafts}
_seen18 = 0
for _d in _disc:
    if not _open_ids.get(_d["id"]):
        continue
    _rows = [x for x in _d["destinations"] if x.get("place")]
    _f = ROOT / f'website/atlas/{_d["id"]}.html'
    if len(_rows) < 2 or not _f.exists():
        continue
    _h = _f.read_text()
    _t = re.search(r'<div class="cmp"[^>]*>(.*?)</table>', _h, re.S)
    if not _t:
        bad(f'{_d["id"]}: {len(_rows)} places and no table comparing them')
        continue
    _seen18 += 1
    if _h.index(_t.group(0)) < _h.index('id="other-places"'):
        bad(f'{_d["id"]}: the places table sits outside the places section')
    _cols = re.findall(r'<th scope="col" class="c-([a-z]+)">', _t.group(1))
    for _c in _cols:
        _key = _CELL.get(_c)
        _vals = ({(x.get(_key) or "").strip() for x in _rows if (x.get(_key) or "").strip()}
                 if _key else {("English" if x.get("englishTaught") is True
                                else (x.get("instructionLanguage") or "").strip())
                               for x in _rows} - {""})
        if len(_vals) < 2:
            bad(f'{_d["id"]}: the table draws a "{_c}" column where every place says '
                f'the same thing ({_vals or "nothing"}) — that is not a comparison')
    _cells = set(re.findall(r'<td class="c-[a-z]+">([^<]*)</td>', _t.group(1)))
    _published = {html_mod.escape(v) for x in _rows for v in
                  [(x.get(k) or "").strip() for k in _CELL.values()]
                  + ["English" if x.get("englishTaught") is True
                     else (x.get("instructionLanguage") or "").strip()] if v} | {""}
    _invented = _cells - _published
    if _invented:
        bad(f'{_d["id"]}: the table prints {sorted(_invented)[:3]}, which no place on '
            "this craft publishes — a cell may only ever carry a published string")
if not _seen18:
    bad("check 18 found no places table on any craft sheet — the table or its markup "
        "moved and this check has gone blind")

# ── 19. every review reaches the page it corrected ─────────────────────────
# A school correcting its own page is the strongest thing on this map and it is one
# line in one JSON key. If reviewed_block() ever stops rendering — a renamed key, a
# body template edited around it — the corrections stay on the page and the credit
# for them quietly disappears. That is the shape of failure this file exists to catch:
# the page still 200s and still looks finished.
_reviewed = _extra.get("reviewedBy", {})
for _pid, _r in sorted(_reviewed.items()):
    _p19 = ROOT / f"website/atlas/{_pid}.html"
    if not _p19.exists():
        bad(f"reviewedBy names {_pid}, and website/atlas/{_pid}.html does not exist")
        continue
    _h19 = _p19.read_text()
    if "Read and corrected by the school" not in _h19:
        bad(f"{_pid}: a school corrected this page and the page does not say so — "
            "reviewed_block() is not reaching it")
        continue
    for _field in ("school", "date"):
        if html_mod.escape(_r[_field]) not in _h19:
            bad(f'{_pid}: the review block is on the page without its {_field} '
                f'({_r[_field]!r}) — a review with no name or no day is a badge')
    if _r["what"][:60] not in html_mod.unescape(_h19):
        bad(f"{_pid}: the review block prints no account of what was corrected")


# ── 20. every place intro reaches the page it was written for ──────────────
# The intro is the only block on this map allowed to say something the craft record
# does not hold, which is exactly why it must not be able to go missing quietly. Two
# failures are possible and they look identical from outside: the block stops
# rendering (a renamed key, a body template edited around it) and the page still 200s
# looking finished; or the renderer drifts and this check goes looking for a string
# nobody emits any more and passes on an empty set. Check 15 did the second once, and
# said so out loud rather than passing — the anti-blindness line at the bottom is that
# lesson, and the marker is read from atlas_hub rather than spelled here.
_intros = _extra.get("placeIntros", {})
_seen20 = 0
for _did, _pi in sorted(_intros.items()):
    _p20 = ROOT / f"website/atlas/{_did}.html"
    if not _p20.exists():
        bad(f"placeIntros names {_did}, and website/atlas/{_did}.html does not exist")
        continue
    _h20 = _p20.read_text()
    if atlas_hub.PLACE_INTRO_MARK not in _h20:
        bad(f"{_did}: an intro was written for this town and the page does not carry it — "
            "place_intro() is not reaching it")
        continue
    _seen20 += 1
    _plain20 = html_mod.unescape(_h20)
    if _pi["text"][:60] not in _plain20:
        bad(f"{_did}: the intro block is on the page without its own first sentence")
    for _field in ("checker", "date"):
        if html_mod.escape(_pi[_field]) not in _h20:
            bad(f'{_did}: the intro is published without its {_field} ({_pi[_field]!r}) — '
                "an unsigned paragraph about a place is a house voice with no answerability")
    # ⚠ The sources came OFF the page on 14 Sept at Arnaud's instruction, so this check no
    # longer looks for them in the HTML. It asserts the opposite instead: that they are
    # still in the DATA behind it. The build already refuses an intro with no sources and
    # night-check.py still re-reads every one — but with nothing visible on the page, this
    # is the only place left that would notice the evidence quietly going missing.
    if not (_pi.get("sources") or []):
        bad(f"{_did}: an intro is published with no sources behind it")
    for _s20 in _pi.get("sources") or []:
        if not (_s20.get("url") or "").startswith(("http://", "https://")) or not (_s20.get("what") or "").strip():
            bad(f"{_did}: a source behind this intro has no url or no fact attached to it")
if _intros and not _seen20:
    bad(f"check 20 inspected none of the {len(_intros)} published place intro(s) — "
        f"it is blind, not passing. Look for {atlas_hub.PLACE_INTRO_MARK!r} in place_intro().")

# ── 21. a place page says each thing once ─────────────────────────────────
# Arnaud, 16 September 2026, on the Tokyo sheet: "dont make it repetitive like it is now
# quoting school twice etc." What had repeated, and what this reads off the BUILT page:
#   · a school was a fold, and the pick's fold printed four descriptions of it — a school
#     is now an open card (li.school) and never sits inside a <details>;
#   · the place's `why` printed as the hero's lead AND inside the place card below it;
#   · a teacher named on a school card was listed again under the town's names.
_seen21 = 0
for _p21 in sorted((ROOT / "website/atlas").glob("*--*.html")):
    _h21 = _p21.read_text()
    if "data-dest=" not in _h21:
        continue
    _seen21 += 1
    _body21 = re.sub(r"<script\b.*?</script>", "", _h21.split("<body", 1)[-1], flags=re.S)
    _lis = re.findall(r"<li\b[^>]*\bdata-school=\"([^\"]*)\"[^>]*>", _body21)
    for _tag in re.findall(r"<li\b[^>]*\bdata-school=[^>]*>", _body21):
        if 'class="school"' not in _tag:
            bad(f"{_p21.name}: a school is listed as something other than a card: {_tag[:90]}")
    if re.search(r"<details[^>]*>\s*<summary>\s*<strong[^>]*>", _body21) and _lis:
        bad(f"{_p21.name}: a school is folded again — the card is open by design (check 21)")
    for _n in set(_lis):
        _heads = _body21.count(f'<h3 class="sname">{_n}</h3>') + len(
            re.findall(r'<h3 class="sname"><img[^>]*>' + re.escape(_n) + "</h3>", _body21))
        if _heads != 1:
            bad(f"{_p21.name}: {html_mod.unescape(_n)!r} is headed {_heads} times, not once")
    _lead = re.search(r'<p class="lead">(.*?)</p>', _body21, re.S)
    if _lead and _body21.count(_lead.group(1)) != 1:
        bad(f"{_p21.name}: the place's reason to go prints {_body21.count(_lead.group(1))} times")
    _town = re.search(r"The people this craft is known by here</h2><ul class=\"clean\">(.*?)</ul>", _body21, re.S)
    if _town:
        _cards21 = "".join(re.findall(r'<li class="school".*?</li>(?=<li class="school"|</ul>)', _body21, re.S))
        for _m21 in re.findall(r"<li>(.*?)</li>", _town.group(1)):
            if _m21 in _cards21:
                bad(f"{_p21.name}: {html_mod.unescape(_m21)!r} is on a school card and listed again "
                    "under the town's names")
if not _seen21:
    bad("check 21 inspected no place page — it is blind, not passing. Look for data-dest= "
        "on the school cards in build-atlas-pages.school_card().")

# ── 22. the keep-list is honoured where a reader or a crawler meets it ─────
# Hand-written sheets (preserve) are never rebuilt, so the robots line is not asked of
# them. No `shown` key, or all five worlds in it: nothing is hidden, nothing to check.
_hid22 = atlas_hub.hidden_crafts(_extra, [d for d in _disc if d["id"] not in _extra.get("retired", {})])
for _u in re.findall(r"<loc>[^<]*?(/atlas/[^<]*)</loc>", (ROOT / "website/sitemap.xml").read_text()):
    if atlas_hub.craft_of(_u) in _hid22:
        bad(f"sitemap.xml lists {_u}: a page of a craft the Atlas does not show (check 22)")
for _p22 in sorted((ROOT / "website/atlas").glob("*.html")):
    if (atlas_hub.craft_of("/atlas/" + _p22.stem) in _hid22 and _p22.name not in _extra["preserve"]
            and '<meta name="robots" content="noindex' not in _p22.read_text()):
        bad(f"{_p22.name}: its craft is not shown on the Atlas and the page does not carry noindex")
_nav22 = re.search(r'<details class="craftnav">.*?</details>', html, re.S)
for _c in sorted(_hid22):
    if not _nav22 or f'href="/atlas/{_c}"' in _nav22[0]:
        bad(f"the A–Z list on /atlas is missing, or links {_c}, a craft the Atlas does not show")
        break
if bool(_hid22) != ("var SHOWN={" in html):
    bad("the browse home and the keep-list disagree about whether anything is hidden: "
        "`var SHOWN=` in website/atlas/index.html against `shown` in the manifest")

# ── verdict ────────────────────────────────────────────────────────────────
if fails:
    print("check-atlas-hub: FAIL")
    for f in fails:
        print("  · " + f)
    sys.exit(1)
print(f"check-atlas-hub: OK — {len(cards)} crafts in the band, newest {cards[0][2]}, "
      f"{n_asked} of {n_open} open crafts asked for.")
