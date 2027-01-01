"""The Atlas browse home — website/atlas/index.html.

This is /browse. Not a rebuild of it, not something inspired by it: the file
itself, taken from the live page (scripts/atlas-hub-template.html) and moved to
the /atlas address, because that is where everything lives now. The rosette, the
rails, the card design, the filters, the note, the ✎ buttons — all untouched.

What the build changes, and nothing else:
  1. the head — canonical, og:url and title point at /atlas/, and the craft
     count in the description is computed rather than typed (the old one had
     already rotted from 99 to 112);
  2. the data source — repertoire.js and atlas-ratings.js are no longer served,
     so the page loads atlas-index.js + atlas-index-shim.js instead. The shim
     rebuilds window.ET_ATLAS / window.ET_RATINGS, so the page's own script runs
     exactly as it did;
  3. a short rule set for cards whose craft isn't open yet, and the ticker under
     the rosette drawn as a circle rather than a rounded box;
  4. the band above the browse — the crafts the Circle opened, newest first,
     each with the day its ask landed (opened_band() below).

The note is one thing everywhere: website/js/intent-capture.js draws it, on this
page and on every craft sheet. What lives here is only the frame around it —
NOTE_CSS and note_section() below. One note on the site.
"""
import html
import json
import re
from pathlib import Path

e = html.escape

TEMPLATE = Path(__file__).resolve().parent / "atlas-hub-template.html"

# The five worlds, by the colour the page already draws them in. Mirror of the WORLDS
# map in atlas-hub-template.html — a card in the band must be the same colour as the
# same card in the grid below it. Checked by scripts/check-atlas-hub.py.
# The world the Atlas puts forward for now. Mirror of FOCUS in the template.
FOCUS = "culinary"

WORLD_COLOR = {
    "adventure": "#4e7b78",
    "culinary": "#4e7b78",
    "creative": "#4e7b78",
    "movement": "#4e7b78",
    "wellness": "#4e7b78",
}

# ── which world a craft belongs to ──────────────────────────────────────────
# Moved here from build-atlas-pages.py on 27 Dec 2026, unchanged, so the build, the
# browse home and night-check.py resolve a craft's world with ONE function.
MOVEMENT_RE = re.compile(r"(dance|tango|flamenco|capoeira|salsa|bharatanatyam)", re.I)
# Named one by one, exactly as /browse did: the fighting arts read as Movement to a
# person choosing, whatever category the data files them under. Drop this and Karate
# and Brazilian Jiu-Jitsu turn up under "The Wild — mountains, sea, open".
MOVEMENT_IDS = {"muay-thai", "brazilian-jiu-jitsu", "karate", "kung-fu", "capoeira",
                "flamenco-and-dance", "argentine-tango", "salsa",
                "bharatanatyam-indian-classical-dance", "ecstatic-dance-and-movement"}
WORLD_OF = {"wellness": "wellness", "adventure": "adventure", "creative": "creative", "culinary": "culinary"}
# Same rule as MOVEMENT_IDS, pointing the other way. Wildlife Photography belongs in
# Creative in the data — it is photography, and it sits beside Photography — but nobody
# hunting it browses "Craft & Making". They open The Wild. The breadcrumb still reads
# Creative; only the world a person filters by changes.
ADVENTURE_IDS = {"wildlife-photography"}


def world_of(name, category, disc_id=""):
    if disc_id in MOVEMENT_IDS or MOVEMENT_RE.search(name or ""):
        return "movement"
    if disc_id in ADVENTURE_IDS:
        return "adventure"
    return WORLD_OF.get(category, "creative")


# ── what the Atlas shows ────────────────────────────────────────────────────
# Arnaud, 16 Dec 2026: "hide the non-culinary crafts on the atlas". Widened 21 Dec:
# what a working yacht chef can use belongs too. So it is a keep-list, and it lives in
# ONE place: data/atlas-extra-sheets.json -> shown = {"worlds": [...], "alsoCrafts": [...]}.
# A craft is shown when its world is listed or its own id is. Every other craft is
# HIDDEN, never deleted: off the browse home, off the sitemap, its pages still answer a
# link and carry noindex, and the night check stops reading it. The build, the browse
# home and night-check.py all ask this one function, so they cannot disagree.
# No `shown` key, or all five worlds in it, hides nothing: the Atlas is as it was.
def hidden_crafts(manifest, crafts):
    """The ids, out of `crafts` (records with id, discipline, category), that are not shown."""
    sh = manifest.get("shown")
    if sh is None:
        return set()
    worlds, also = list(sh.get("worlds") or []), list(sh.get("alsoCrafts") or [])
    ids = {c["id"] for c in crafts}
    stray = [w for w in worlds if w not in WORLD_COLOR] + [c for c in also if c not in ids]
    if stray or not worlds:
        raise SystemExit(
            "atlas_hub: `shown` in data/atlas-extra-sheets.json must list at least one world "
            f"out of {', '.join(sorted(WORLD_COLOR))}, and `alsoCrafts` only crafts that exist. "
            + (f"Not known: {', '.join(stray)}." if stray else "`worlds` is empty: that would hide the whole Atlas."))
    return {c["id"] for c in crafts
            if world_of(c["discipline"], c["category"], c["id"]) not in worlds and c["id"] not in also}


def craft_of(path):
    """The craft an /atlas/ address belongs to: <craft>, <craft>--<place> or <craft>-in-depth."""
    slug = path.strip("/").split("/")[-1] if path.startswith("/atlas/") else ""
    return slug.split("--")[0].removesuffix("-in-depth")


# ── the worldwide sweep: what was looked at, and what did not clear ─────────
# Arnaud, 2026-09-01: "make sure you check all the market worldwide when rendering a
# skill, so nothing is forgotten."
#
# The failure this exists to stop is not a wrong fact. It is a MISSING one, and a
# missing one leaves no trace: Modernist Spanish Cuisine shipped with a pick, a star
# and four destinations, and Le Cordon Bleu Madrid — the only room on the craft where
# a non-Spanish speaker can follow the lesson live — was simply not in the file.
# Nothing on the page was false. Nothing on the page could have told you.
#
# So a craft records where it LOOKED, not only what it found, and it records what it
# turned down. The rejections are the part that matters twice over: they stop the next
# session re-deriving the same four dead ends, and published, they are the one thing
# the Standard says no rival will print — a public count of what was checked and did
# not clear. A sweep with an empty rejected list is not a sweep that found everything
# worthy; it is a sweep that was not written down. The gate says so.
SWEEP_REGIONS = [
    "Western Europe", "Southern Europe & Mediterranean", "Nordic & Baltic",
    "Eastern Europe & Central Asia", "North America", "Latin America & Caribbean",
    "Sub-Saharan Africa", "Middle East & North Africa", "South & Southeast Asia",
    "East Asia", "Oceania",
]
# A craft may be genuinely concentrated — Argentine tango is not under-swept for having
# no Oceania entry. What is checked is that somebody LOOKED, in every region, on a day.
SWEEP_STALE_DAYS = 365


def sweep_problems(craft_id, sweep, today):
    """[] when the record is usable, else one line per thing wrong with it.

    Hard problems only — a malformed sweep is worse than none, because it looks like
    diligence. Staleness is reported separately by sweep_stale(); an old sweep is
    still a real one.
    """
    out = []
    if not isinstance(sweep, dict):
        return [f"{craft_id}: sweep must be an object"]
    d = (sweep.get("date") or "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        out.append(f"{craft_id}: sweep.date must be YYYY-MM-DD, got {d!r}")
    elif d > today:
        out.append(f"{craft_id}: sweep.date {d} is in the future")
    regions = sweep.get("regions") or []
    if not regions:
        out.append(f"{craft_id}: sweep.regions is empty — name the regions you searched")
    unknown = [r for r in regions if r not in SWEEP_REGIONS]
    if unknown:
        out.append(f"{craft_id}: sweep.regions has names that are not regions: {unknown}")
    if len(set(regions)) != len(regions):
        out.append(f"{craft_id}: sweep.regions repeats a region")
    rejected = sweep.get("rejected") or []
    if not rejected:
        out.append(f"{craft_id}: sweep.rejected is empty. A worldwide look that turned "
                   "nothing down was not written down — record what you found and why "
                   "it is not on the map.")
    for r in rejected:
        if not (r.get("name") or "").strip():
            out.append(f"{craft_id}: a rejected entry has no name")
        if not (r.get("why") or "").strip():
            out.append(f"{craft_id}: rejected {r.get('name','?')!r} with no reason — "
                       "an unexplained rejection is a private opinion, not a record")
        u = (r.get("url") or "").strip()
        if u and not u.startswith(("http://", "https://")):
            out.append(f"{craft_id}: rejected {r.get('name','?')!r} has a malformed url")
    return out


def sweep_bounded(sweep):
    """A craft that is regional by its own name is not under-swept for being so.

    "Modernist SPANISH Cuisine" searched in one region is a complete sweep, and
    printing "1 of 11" against it would be a false alarm that teaches everyone to
    ignore the real ones. The escape hatch is a SENTENCE, not a flag: say why the
    search stops where it does, and the reader can disagree with the reasoning.
    """
    return ((sweep or {}).get("bounded") or "").strip()


def sweep_gaps(sweep):
    """Regions this craft has not been searched in yet.

    Reported and PUBLISHED, never fatal. A craft swept in five regions of eleven is a
    true statement about an unfinished job; a craft with all eleven typed in because
    the build demanded them is a false one, and the second is the failure mode a gate
    like this actually creates. So the gap is carried in the open, on the page, the
    way the Atlas already carries "nothing here has been stood in yet".
    """
    if sweep_bounded(sweep):
        return []
    have = set((sweep or {}).get("regions") or [])
    return [r for r in SWEEP_REGIONS if r not in have]


def sweep_stale(sweep, today, days=SWEEP_STALE_DAYS):
    """True when the sweep is older than `days`. Decay is the wedge; a sweep decays too."""
    import datetime as _dt
    d = (sweep or {}).get("date") or ""
    try:
        then = _dt.date.fromisoformat(d)
    except ValueError:
        return True
    return (_dt.date.fromisoformat(today) - then).days > days


# ── provenance: an immersive line may not out-claim its own research ────────
# learnLines (data/atlas-extra-sheets.json) are hand-written above the `why` they
# summarise, and the failure mode is not a typo — it is DRIFT. Arnaud's own worked
# example for this feature turned "the most photographed big-cat ground on earth"
# into "where the most big cats are", which is a different and unverified claim.
# So: every number and every proper noun in a line must already appear in that
# destination's own research. It cannot judge prose, but it catches the thing that
# actually goes wrong — a name or a figure that came from nowhere.
#
# Shared by the build (which WARNS, so an unattended nightly never dies on it) and
# by check-atlas-hub.py (which FAILS, because that one runs before anything ships).
import unicodedata

_PROV_STOP = set(
    "learn learning stand start sail watch the a an and or in on at of to for from with by "
    "is are was were be been it its their his her you your they them where when which who "
    "that this these those as into out up down over under one two three four five six seven "
    "eight nine ten first only every each all both no not never own same other more most less "
    "least like than then so if but while during after before between among around through "
    "across against without within".split())


def _prov_norm(s):
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return s.replace("\u2013", "-").replace("\u2014", "-").replace("\u2019", "'").replace(",", "")


def learn_line_drift(learn_lines, disciplines):
    """[(dest_id, kind, token, line)] for every token a line asserts and its own
    research does not. Empty list = every line stays inside what is already verified."""
    by_id = {x["id"]: (d, x) for d in disciplines for x in d["destinations"]}
    out = []
    for did, line in (learn_lines or {}).items():
        if did not in by_id or not (line or "").strip():
            continue
        d, x = by_id[did]
        hay = _prov_norm(" ".join([
            x.get("why", ""), d.get("blurb", ""), x.get("place", ""), x.get("country", ""),
            " ".join(x.get("masters") or []),
            " ".join((s.get("course") or "") + " " + (s.get("blurb") or "")
                     for s in (x.get("schoolsInfo") or [])),
            d.get("goldCredential", ""), d.get("certBody", ""),
            x.get("level", ""), x.get("bestSeason", "")]))
        for n in re.findall(r"\d[\d,\u2013-]*", line):
            tok = _prov_norm(n).strip("-")
            if tok and tok not in hay:
                out.append((did, "number", n, line))
        for w in re.findall(r"\b[A-Z][\w'\u2019\u00C0-\u024F-]{2,}", line):
            nw = _prov_norm(w)
            if nw in _PROV_STOP:
                continue
            if nw.endswith("'s"):
                nw = nw[:-2]
            if nw not in hay and nw.rstrip("s") not in hay:
                out.append((did, "name", w, line))
    return out


_THE = re.compile(r"\b(States|Kingdom|Islands|Netherlands|Republic|Emirates|Philippines"
                  r"|Bahamas|Maldives|Gambia)\b")


# ── the places, side by side, in the columns that actually differ ─────────
# A craft's places are not the same trip, and the cards below say so one at a time:
# five long cards is five scrolls and no comparison. This is the same published
# fields, aligned, so the choice a reader is actually making — when can I go, at what
# level, for how long, in which language — is one glance instead of five.
#
# THE RULE THAT KEEPS IT HONEST, and it is the whole design: a column is drawn only
# when its own values hold two or more distinct non-empty strings across this craft's
# places. A column where every place says the same thing is not a comparison, it is
# five copies of one fact taking a fifth of the width — so it is not drawn, and the
# reader can trust that every column they see is a real difference. On Modernist
# Spanish that leaves season, level, how long and language; on New Basque, four
# columns for two places; on a craft whose places genuinely match, only the names.
#
# Every cell is a PUBLISHED string, printed whole. Nothing is composed, nothing is
# abbreviated to fit, and a cell with nothing published is empty rather than guessed
# — including Roses, whose level reads "Nothing is taught here" because that is what
# the data says about a kitchen that shut in 2011.
# (label, key, reader) — the key is also the cell's class, so the two columns whose
# values are short and unbreakable ("Year-round", "months–years") can be told not to
# wrap without counting column positions, which change from craft to craft.
COMPARE_COLS = (
    # ("Community", "tier", ...) removed 10 Sep 2026 - communityRank is an input, not a
    # displayed rating. This column reprinted it in words ("Legendary / Thriving / Strong")
    # one block above the cards that had just stopped printing it in dots, which is a half
    # migration: two meanings behind one mark. The table still ORDERS by rank, and a place
    # closed to learners is still flagged Gone from `closedToLearners`, which is the real
    # field rather than rank standing in for it.
    ("Season", "season", lambda x: (x.get("bestSeason") or "").strip()),
    ("Level", "level", lambda x: (x.get("level") or "").strip()),
    ("How long", "howlong", lambda x: (x.get("tripLength") or "").strip()),
    ("Language", "lang", lambda x: "English"
        if x.get("englishTaught") is True else (x.get("instructionLanguage") or "").strip()),
)


def places_table(d):
    """Every place of this craft in one row each, in the columns that differ."""
    rows = sorted([x for x in d["destinations"] if x.get("place")],
                  key=lambda x: -x["communityRank"])
    if len(rows) < 2:
        return ""
    cols = [(label, key, fn) for label, key, fn in COMPARE_COLS
            if len({fn(x) for x in rows if fn(x)}) >= 2]
    if not cols:
        return ""
    head = "".join(f'<th scope="col" class="c-{key}">{e(label)}</th>' for label, key, _ in cols)
    body = ""
    for x in rows:
        cells = "".join(f'<td class="c-{key}">{e(fn(x))}</td>' for _, key, fn in cols)
        body += (f'<tr><th scope="row"><a href="/atlas/{e(x["id"])}">{e(x["place"])}</a>'
                 f'{" <b class=\"gone\">Gone</b>" if x.get("closedToLearners") else ""}</th>'
                 f"{cells}</tr>")
    return ('<div class="cmp" tabindex="0" role="region" aria-label="The places compared">'
            f'<table><thead><tr><th scope="col">Place</th>{head}</tr></thead>'
            f"<tbody>{body}</tbody></table></div>")



# The table's own styling, for the hand-written sheets that never see the generator's
# stylesheet. That gap cost six craft pages a fold triangle on 7 September; a new
# convention has to answer "and what does this do to the preserved sheets" in the same
# commit, so this ships with the block that carries it.
CMP_CSS = r"""
.cmp{overflow-x:auto;margin:0 0 26px;border-top:1px solid var(--line)}
.cmp table{border-collapse:collapse;width:100%;font-size:13.5px}
.cmp th,.cmp td{text-align:left;vertical-align:top;padding:10px 18px 10px 0;
  border-bottom:1px solid var(--line)}
.cmp thead th{font-family:'IBM Plex Mono',monospace;font-size:10px;letter-spacing:.13em;
  text-transform:uppercase;color:var(--muted);font-weight:400;padding-top:14px}
.cmp tbody th{font-weight:500;white-space:nowrap}
.cmp .c-season,.cmp .c-howlong,.cmp .c-tier{white-space:nowrap}
.cmp tbody th a{color:var(--sea);text-decoration:none}
.cmp tbody th a:hover{text-decoration:underline}
.cmp td{color:rgba(14,22,21,.72)}
.cmp .gone{font-family:'IBM Plex Mono',monospace;font-size:9.5px;letter-spacing:.1em;
  text-transform:uppercase;color:var(--muted);font-weight:400;margin-left:6px}
.cmp tbody tr:last-child th,.cmp tbody tr:last-child td{border-bottom:none}
"""


def resting_dest(card):
    """The destination a card STANDS on: the place a school has photographed if there
    is one, else the craft's featured place.

    One rule, three readers — the band builder, the browse template's restingPlace()
    and the gate that checks the band — because a picture is per-DESTINATION and can
    never travel: Tarifa's water under the word Maui is the same species of lie as
    composing a place sentence (see school_shot in build-atlas-pages.py). So the card
    moves to the picture. Photographed first was Arnaud's call, 2026-09-09; the ranked
    place is still the resting place for the other 114 crafts, and the card names every
    place either way — see place_names below.

    `card` is an index card: {destId, dests:[{id, rank, shot, ...}]}.
    """
    shots = [x for x in card.get("dests", []) if x.get("shot")]
    if shots:
        return max(shots, key=lambda x: x.get("rank") or 0)
    return next((x for x in card.get("dests", []) if x.get("id") == card.get("destId")), None)


def place_names(dests):
    """[(place, rank, rankLabel)] for every place a craft is taught in, strongest
    community first — every one of them, the place the card rests on included, so the
    number the cue prints and the names under it are the same number in both card
    builders.

    Deliberately blind to where the card rests: the band picks that with
    resting_dest() and the browse template with restingPlace(), and those two disagree
    on five crafts — a list that left the resting place out would print two different
    lists on the two cards of one page, and only one of them is readable by a check.

    Names only. The 87 researched sentences are on the sheet the cue opens, under this
    list's own heading, where there is room to read them; a 194px column is wide enough
    for a name and not for a reason. This replaced walk_places(), which fed a hover
    timer that no phone could fire.
    """
    return [(x["place"], x.get("rank") or 0, x.get("rankLabel") or "")
            for x in sorted((d for d in dests if d.get("place")),
                            key=lambda x: -(x.get("rank") or 0))]


_WORD = {0: "None", 1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "All five"}

# ── the five questions, in the words a reader already thinks in ───────────
# They shipped as five nouns — the room, the door, the bench, the ground, the
# stretch — which is how the instrument is built and how compagnons talk about it.
# On the page it failed: a reader met "The stretch." above a paragraph that never
# said what a stretch was, and had to reverse-engineer the question from the answer
# (Arnaud, 2026-09-03: "the stretch and the ground, it's really hard to understand.
# make it so people understand reading one sentence").
#
# So the page asks the question instead of naming it. The nouns stay in the
# instrument's own doc, where a grader uses them as shorthand; nothing a traveller
# reads uses a metaphor for a thing we can just say. Same five, same order, on every
# craft — a legend is only learnable if it never moves, so the build enforces both.
MEASURE_QUESTIONS = (
    "Is there a teacher, and can we name them?",
    "Can a stranger get in, on a date you can book?",
    "Will there be other people learning beside you?",
    "Is the craft alive in this place, or is the school the only thing here?",
    "Is there enough here to keep you learning for years?",
)


# How anything finds a Measure on a built page. It used to be the eyebrow, "Is this
# community worth the trip" — and when that came off the craft page on 10 September 2026,
# check 15 went looking for it, found nothing, and reported itself BLIND rather than
# passing. That is the check behaving well; the fix is that the marker belongs beside the
# renderer, so a check reads it rather than spelling it.
MEASURE_MARK = "How this was graded"

# The eyebrow over a place intro. It lives here, beside the other marker, for the
# reason that one does: check 15 once went hunting for a string it had been given a
# copy of, the renderer moved, and the check reported itself blind rather than failing.
PLACE_INTRO_MARK = "What it is like to be there"


def _answers_line(dots):
    """The Measure's headline, agreeing with its own number at every count.

    It shipped as one hardcoded string — "{word} of the five answers are yes here" —
    which is only correct between two and four. No signed grade had ever been outside
    that range, so two latent faults sat in it unseen until the 2026-09-04 batch put
    two crafts on one dot: "One of the five answers ARE yes here", and, at the top of
    the scale, "ALL FIVE of the five answers are yes here". A headline that cannot
    count reads as carelessness about the number underneath it, which is the one thing
    this block cannot afford. _WORD is shared with the vouch line and the walked
    places, so the fix belongs here rather than in the lookup.
    """
    if dots == 5:
        return "All five answers are yes here"
    verb = "is" if dots == 1 else "are"
    return f"{_WORD.get(dots, dots)} of the five answers {verb} yes here"


def also_here_html(d):
    rows = d.get("alsoHere") or []
    if not rows:
        return ""
    # data-also is what school-note.js hangs the "been here?" box on. It carries the
    # PLACE, not a school, because on this list there is no school yet — finding out
    # whether one belongs here is the entire reason the line is published.
    lis = "".join(
        f'<li data-also="1" data-craft="{e(d["id"])}" data-place="{e(r["place"])}" '
        f'data-country="{e(r["country"])}" '
        'style="padding:11px 0;border-bottom:1px solid var(--line)">'
        f'<strong style="font-weight:500">{e(r["place"])}</strong>'
        f'<span style="color:var(--muted)">, {e(r["country"])}</span>'
        f'<div style="font-size:14px;color:var(--muted);margin-top:3px">{e(r["note"])}</div></li>'
        for r in rows)
    n = num_word(len(rows))
    plural = "place" if len(rows) == 1 else "places"
    # Arnaud, 7 Sept 2026: make this "not take so much space and more complementary
    # than part of the page". It ran to 220 words for three places — eleven per cent of
    # a craft sheet — and the 85-word justification repeated identically on every craft,
    # above the graded destinations it was explaining itself to. One line now, and the
    # rest a click away. Nothing is unpublished; the list is the point and it is intact.
    return ('<section><div class="wrap">'
            '<details class="fold"><summary>'
            '<span class="mono" style="color:var(--sea)">Catalogued, not checked</span>'
            f'<h2 style="margin:6px 0 0;font-size:20px">{n.capitalize()} more {plural} we know '
            'of, and nobody has checked any of them</h2>'
            '</summary><div class="foldbody">'
            '<p class="meta" style="margin:0 0 16px;max-width:62ch">Listing five places would '
            'tell you this craft happens in five places, and it does not. These are the rest we '
            'know of. <b>Nobody has checked any of them.</b> No school here is vetted, no teacher '
            'named, nothing graded — this is the lowest state on the map, and we would rather '
            'print it than let a short list read as a complete one. A line each, and what the '
            'place is known for. <b>If you have been to one, or know a school or an instructor '
            'there, the line will take a note — it comes to me, and it is how a place stops being '
            'a line and starts being checked.</b></p>'
            f'<ul style="list-style:none;padding:0;margin:0">{lis}</ul>'
            '</div></details></div></section>')


# ── the fold, styled in one place ─────────────────────────────────────────
# ⚠⚠ RAW STRING, AND THAT IS THE WHOLE POINT. This lived inside build-atlas-pages'
# CSS f-string as "\2212" and Python read \221 as an OCTAL ESCAPE — so 214 built pages
# carried content:"\x912" and every open fold printed a stray "2" where the minus sign
# should be, from 7 September 2026. A CSS escape and a Python escape look identical and
# only one of them is in charge; a raw string takes Python out of the argument.
#
# ⚠ And it lives HERE because the eighteen preserved sheets carry two `details.fold`
# blocks each — the Measure and the catalogued places, both shipped 7 September — and
# NONE of the CSS for them: the generator's stylesheet never reaches a hand-written
# sheet. They had been rendering the browser's default triangle, unindented, beside the
# same block that looks like this on the generated pages. inject-related-handwritten.py
# now injects this, the way it already injects RAIL_CSS.
FOLD_CSS = r"""
/* Folded sections. The marker is ours, on the left, so a summary can carry a heading
   without the browser's triangle landing in the middle of it. */
details.fold > summary { cursor:pointer; list-style:none; position:relative; padding-left:26px; }
details.fold > summary::-webkit-details-marker { display:none; }
details.fold > summary::before { content:"+"; position:absolute; left:0; top:1px;
  font-family:'IBM Plex Mono',monospace; font-size:17px; line-height:1.2; color:var(--sea); opacity:.8; }
details.fold[open] > summary::before { content:"\2212"; }
details.fold > summary:hover::before { opacity:1; }
details.fold .foldbody { margin-top:16px; padding-left:26px; }
@media(max-width:560px){ details.fold .foldbody { padding-left:0; } }
"""


def measure_html(mm, dots=None, vouch=""):
    """The Measure block itself, from a grade — published or still drafted.

    Split out of build-atlas-pages so a draft can be READ in the form it would ship
    in. The caller does the judging — measure_gate() checks the evidence cap, and the
    preview renders a grade nobody has signed. A preview that drew its own lookalike
    would be worth nothing: the point of reading a draft is to read the thing that
    would go up.

    ⛔ AND IT HAS NO CALLER ON A CRAFT PAGE (Arnaud, 11 September 2026: "dont put [the
    verdict] / HOW THIS WAS GRADED on the skill page, this relevant only for
    schools/instructor"). The reasoning is in build-atlas-pages.measure_gate and in
    docs/THE-MEASURE.md; what matters here is that this function was NOT changed and
    NOT deleted. It stays the one renderer, so preview-measure.py still shows a grade
    exactly as it will ship and check 15 still reads its markup rather than a copy of
    it — and the day a school's page carries a Measure, it is this that draws it.
    """
    if not mm:
        return ""
    dots = int(mm["dots"]) if dots is None else dots
    meter = ('<span style="color:var(--sea)">' + "&#9679;" * dots + "</span>"
             + '<span style="color:var(--faint)">' + "&#9675;" * (5 - dots) + "</span>")
    rows = ""
    for c in mm["conditions"]:
        on = c.get("on")
        mark = "&#9679;" if on else "&#9675;"
        col = "var(--sea)" if on else "var(--faint)"
        body = "" if on else ";color:var(--muted)"
        # A dot filled from public evidence has to SHOW the evidence — the block promises
        # "a yes we can show you the working for", and a yes with nothing under it is the
        # brochure sentence wearing our colours. Rendered from the same rows the build
        # checked: it refuses this dot unless one of these hosts has nothing to sell.
        ev = ""
        for x in c.get("evidence") or []:
            link = (f'<a href="{e(x["url"])}" rel="nofollow noopener" target="_blank" '
                    f'style="color:var(--sea);text-decoration:none;'
                    f'border-bottom:1px solid rgba(78,123,120,.32)">{e(x["what"])} &nearr;</a>'
                    ) if x.get("url") else e(x["what"])
            ev += f'{"" if not ev else " &middot; "}{link}'
            if x.get("date"):
                ev += f' <span style="opacity:.7">read {e(x["date"])}</span>'
        ev = (f'<span class="meta" style="display:block;margin-top:5px">Evidence, from people '
              f'with nothing to sell you: {ev}</span>') if ev else ""
        # the question on its own line, the finding under it: inline, the 70-character
        # fourth question ran into its own answer and the two read as one sentence.
        rows += (f'<p style="margin:0 0 14px{body}">'
                 f'<b style="display:block;color:{col};font-weight:400;margin-bottom:2px">'
                 f'{mark} {c["n"]}</b>{c["t"]}{ev}</p>')
    note = mm.get("ceilingNote")
    note = (f'<p style="margin:0 0 14px;color:var(--muted)"><b style="color:var(--type)">'
            f'{note}</b></p>') if note else ""
    return (
      '<section><div class="wrap">'
      # ⛔ NO EYEBROW AND NO COUNT ABOVE THE FOLD (Arnaud, 10 September 2026: "i dont want
      # this on the skill page: IS THIS COMMUNITY WORTH THE TRIP / Four of the five answers
      # are yes here"). He is right, and the fault is not the wording. The question was
      # asked OF A CRAFT, and a craft spans five places — surfing's block announced a
      # community verdict over Waikiki, Ericeira, Peniche, Bali and Taghazout at once, and
      # two of its five questions (a cohort beside you, the craft alive in the town) are
      # questions about A PLACE. Whose community, then? The community reading now lives on
      # each place card, where a town can answer for itself, and this block goes back to
      # being what it always was: the method, with a name and a day on it.
      # ⭐ The count is not deleted, it is moved — it opens the fold, with the meter, beside
      # the working it summarises. check 15 still reads it there.
      # The old legend said an empty dot "is not a mark against the place". That was true of
      # seventeen of the twenty-one empty dots and false of the other four — the dark first
      # questions on kitesurfing, photography, french pastry and hatha yoga, which are exactly
      # marks against the listing ("ten schools between them and not one named teacher"). A
      # legend on an instrument about honesty may not be the one sentence on the page that is
      # not checked. It now names all three reasons, and the sentence under each dot says which.
      '<div style="padding:20px 22px;background:var(--surface);border:1px solid var(--line);'
      'border-left:2px solid var(--sea)">'

      # a sentence, not a badge: uppercase letterspaced mono is for short labels, and
      # a shouted two-line verdict is a guide awarding a distinction — not us talking.
      f'<p style="font-size:15.5px;line-height:1.55;color:var(--ember);margin:0 0 18px">'
      f'{mm["verdict"]}.</p>'
      # Arnaud, 7 Sept 2026: "don't describe all the points, just add the note." Five
      # answers ran to seven hundred words and outweighed the craft they were judging —
      # the meter and the verdict say the thing, and the working belongs one click away
      # rather than gone. Nothing is unpublished: the questions, the findings, the legend
      # and the evidence links are all still on the page, folded. check 15 reads them
      # inside the fold exactly as it did outside it.
      '<details class="fold"><summary>'
      '<span class="mono" style="color:var(--sea);font-size:12px;letter-spacing:.12em">'
      f'{MEASURE_MARK}</span></summary><div class="foldbody">'
      f'<p style="font-family:\'IBM Plex Mono\',monospace;font-size:13px;letter-spacing:.14em;margin:0 0 4px">{meter}</p>'
      f'<h2 style="font-size:19px;margin:0 0 12px">{_answers_line(dots)}</h2>'
      '<p class="meta" style="margin:0 0 16px">The same five questions, asked of every craft on '
      'this map, before we send anyone anywhere. A full dot is a yes we can show you the working '
      'for. An empty dot means one of three things, and the sentence under it says which: nobody '
      'publishes the answer, we read it and the answer is no, or nobody of ours has been.</p>'
      f'{rows}{vouch}{note}'
      # the basis belongs with the working it describes, not above the fold: the NAME and
      # the DAY are the accountability, and they stay in the open.
      f'<p class="meta" style="margin:14px 0 0">{mm["check"]}</p>'
      '</div></details>'
      # the generated template has no .checked rule — carry the look inline so the
      # line does not silently collapse into one run of prose here.
      f'<p style="font-family:\'IBM Plex Mono\',monospace;font-size:11px;line-height:1.65;'
      f'letter-spacing:.02em;color:var(--muted);margin:16px 0 0;padding-top:10px;'
      f'border-top:1px dashed rgba(78,123,120,.28)">'
      f'<b style="color:var(--sea);text-transform:uppercase;letter-spacing:.14em;font-size:10px;'
      f'font-weight:500;display:block">{mm["state"]} &middot; {mm["checker"]} '
      f'&middot; {mm["date"]}</b></p>'
      '</div></div></section>')


# ── the ladder, and what one course covers of it ──────────────────────────
# Arnaud, 2026-09-03: "I want for each craft to have a checklist of skills needed for
# each level… so people can easily see what they going to go through if joining a
# course. I know its tricky to realise it and to verify it."
#
# ⛔ THE LADDER IS NEVER OURS. It is somebody else's published standard — IKO's levels,
# AIDA's, the CAP Pâtissier référentiel, RYA's — adopted, named and dated. 112 of 113
# crafts already carry a certBody and a goldCredential, so the ladder almost always
# exists and is public. Where no body publishes one, the craft gets NO ladder: an
# invented rung is exactly the kind of authority this map refuses to award itself, and
# an honest blank outranks a good guess.
#
# ⛔ AND COVERAGE IS NEVER A SCORE. Arnaud asked for "the most skills they learn in
# their class the best course" and that is the one shape it must not take: it would
# rank whoever writes the longest syllabus page, and reward breadth over depth in a
# craft where a week doing one thing properly beats a week touching fourteen. So the
# ticks are printed and described, never totalled into a rating and never set against
# another school's. The count is spelled as a word for the same reason the Measure's is.
#
# What makes a tick honest is that it is not our sentence: each one carries the
# school's own wording and the URL it is on, and night-check.py re-reads it every
# night. A tick nobody is watching is refused by the build.
LADDER_WHY = {
    "not-named":        "not named on their course page",
    "not-taught-here":  "nobody on this map teaches it",
    "above-this-course": "above what this course goes to",
}

_NUM = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
        "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
        "seventeen", "eighteen", "nineteen", "twenty")


def num_word(n):
    """A count as a word, because a numeral reads as a score.

    Same law as the Measure's _WORD and the same reason: "9 of 14" invites a reader to
    rank two schools against each other on a number neither of them chose. Past twenty
    the word is worse than the digits, and no ladder on this map is that long.
    """
    return _NUM[n] if 0 <= n < len(_NUM) else str(n)


def ladder_rungs(lad):
    """The rungs, by id — the unit a course is actually ticked against.

    ⚠ NOT the individual skills, and the difference was found by reading what schools
    publish. IKO lists 46 separate skills across its four levels; a kite school's page
    says "we take you to Level 2". Ticking 46 boxes off a page that names four would
    print forty empty circles against a school that had done nothing wrong — the
    checklist would be measuring what a school writes on its website, which is the
    exact failure this feature was designed not to be. So the rung is the unit, and
    the body's own skills are printed underneath it as what that rung means.
    """
    return {r["id"]: r for r in lad.get("rungs", [])}


def rung_line(r):
    return " &middot; ".join(e(s) for s in r.get("skills", []))


def ladder_html(lad, compact=False):
    """The craft's ladder, on the craft page: what the whole climb is, before any school.

    Sits with `ceiling` and `room` in the in-depth section rather than beside the
    places, because it is the craft itself and not one town's version of it — the same
    reason craft_depth() sits below the destinations.

    `compact` is the place sheet's copy: same rungs, same source line, no heading. The
    rungs are defined ONCE above the schools rather than repeated under each of them —
    three schools against IKO's four levels printed the same 46 skills three times.
    """
    if not lad:
        return ""
    rungs = ""
    for r in lad.get("rungs", []):
        name = e(r["name"])
        if r.get("url"):
            name = (f'<a href="{e(r["url"])}" rel="nofollow noopener" target="_blank" '
                    f'style="color:var(--sea);text-decoration:none">{name} &nearr;</a>')
        rungs += ('<div style="margin:0 0 14px;padding-left:14px;'
                  'border-left:2px solid rgba(78,123,120,.34)">'
                  '<div style="font-family:\'IBM Plex Mono\',monospace;font-size:10.5px;'
                  'letter-spacing:.14em;text-transform:uppercase;color:var(--sea);'
                  f'margin-bottom:4px">{name}</div>'
                  f'<div style="font-size:14.5px;line-height:1.6">{rung_line(r)}</div></div>')
    src = e(lad["body"])
    if lad.get("url"):
        src = (f'<a href="{e(lad["url"])}" rel="nofollow noopener" target="_blank" '
               f'style="color:var(--sea);text-decoration:none;'
               f'border-bottom:1px solid rgba(78,123,120,.32)">{src} &nearr;</a>')
    head = "" if compact else (
        '<div style="font-family:\'IBM Plex Mono\',monospace;font-size:11px;'
        'letter-spacing:.14em;text-transform:uppercase;color:var(--sea);'
        'margin-bottom:8px">What you would actually learn</div>'
        f'<h2 style="margin-bottom:10px">The ladder &mdash; {e(lad["standard"])}</h2>')
    note = f' {e(lad["note"])}' if lad.get("note") else ""
    return (f'<div style="margin-top:{"0" if compact else "26px"}">{head}'
            f'<p class="meta" style="margin:0 0 16px">This ladder is {src}\'s, not ours. '
            f'We read it on {e(lad["read"])} and copied it down; we did not write it, and '
            f'we do not decide who has climbed it.{note}</p>{rungs}</div>')


def coverage_html(cov, lad, school):
    """What one course says it covers, ticked against the craft's ladder.

    The unticked half is the useful half — a course that stops at the second rung is
    not a worse course, it is a shorter one, and a reader deciding what to book needs
    the ceiling more than the total. So every empty circle carries its reason and none
    of them reads as a fault.
    """
    if not cov or not lad:
        return ""
    R = ladder_rungs(lad)
    rows = ""
    # Names only, and no skills under them: the rungs are spelled out once above the
    # schools. A checklist a reader has to re-read three times is not a checklist.
    for c in cov.get("covers", []):
        r = R.get(c["id"], {"name": c["id"]})
        rows += ('<li style="display:flex;gap:10px;align-items:baseline;padding:7px 0">'
                 '<span style="color:var(--sea);font-size:11px">&#9679;</span>'
                 f'<span style="font-weight:500">{e(r["name"])}</span></li>')
    for m in cov.get("missing", []):
        r = R.get(m["id"], {"name": m["id"]})
        rows += ('<li style="display:flex;gap:10px;align-items:baseline;padding:7px 0;'
                 'color:var(--muted)">'
                 '<span style="color:var(--faint);font-size:11px">&#9675;</span>'
                 f'<span>{e(r["name"])}<span class="meta" style="margin-left:8px">'
                 f'{e(LADDER_WHY.get(m["why"], m["why"]))}</span></span></li>')
    n_cov, n_all = len(cov.get("covers", [])), len(lad.get("rungs", []))
    # ⚠ Each rung is usually its own course. "Four of the four" must never be read as
    # "one booking gets you all of it" — that is the two-true-things-arranged-into-a-
    # false-one fault, and here it would cost somebody a plane ticket.
    if n_cov == 0:
        tally = ("None of them named. Worth one email before you book: ask which rung the "
                 "course takes you to, and what that certifies.")
    elif n_cov == n_all:
        tally = f"All {num_word(n_all)}, as separate courses &mdash; not as one week."
    else:
        tally = (f"{num_word(n_cov).capitalize()} of the {num_word(n_all)}, and each is its "
                 "own course.")
    src = (f'<a href="{e(cov["url"])}" rel="nofollow noopener" target="_blank" '
           f'style="color:var(--sea);text-decoration:none;'
           'border-bottom:1px solid rgba(78,123,120,.32)">their own course page &nearr;</a>'
           ) if cov.get("url") else "their own course page"
    return ('<div style="margin:0 0 20px;padding:18px 20px;background:var(--surface);'
            'border:1px solid var(--line);border-left:2px solid var(--sea)">'
            f'<p style="font-size:15px;margin:0 0 3px"><strong style="font-weight:500">'
            f'{e(school)}</strong></p>'
            f'<p class="meta" style="margin:0 0 14px">From {src}, read {e(cov["read"])}. '
            'Their words, not ours.</p>'
            f'<ul class="clean" style="font-size:14.5px;margin:0">{rows}</ul>'
            f'<p class="meta" style="margin:12px 0 0">{tally}</p></div>')


# ── the neighbours, as a rail you can move through ─────────────────────────
# "Close to this on the map" was a static grid of four small cards, and it read as a
# footer — the last thing on a page, four names, nothing to do (Arnaud, 2026-09-01:
# "make it more cool like cards, diaporama").
#
# Same .norail mechanics as the opened band and the catalogue shelves, deliberately:
# one horizontal card behaviour on this site, not a third one to keep in step. Drag,
# arrows, snap, hidden scrollbar. The cards are taller than the old grid's because a
# neighbour is worth a reason, not just a name.
#
# It degrades to a plain scrolling row with no JS: the arrows are the enhancement, the
# scroll is the feature.
RAIL_CSS = """
.crail-wrap{position:relative}
.crail-head h2{margin:0}
.crail{display:flex;gap:14px;overflow-x:auto;scroll-snap-type:x proximity;scroll-behavior:smooth;
  padding:6px 2px 16px;scrollbar-width:none;cursor:grab}
.crail::-webkit-scrollbar{display:none}
.crail.drag{cursor:grabbing;scroll-behavior:auto}
.crail>a{scroll-snap-align:start;flex:0 0 auto;width:clamp(226px,26vw,270px);
  display:flex;flex-direction:column;gap:7px;text-decoration:none;color:inherit;
  background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:16px 18px 15px;
  transition:transform .22s cubic-bezier(.2,.8,.3,1),border-color .22s,background .22s}
.crail>a:hover{transform:translateY(-3px);border-color:rgba(78,123,120,.42);background:rgba(78,123,120,.05)}
.crail .cr-w{font-family:'IBM Plex Mono',monospace;font-size:9.5px;letter-spacing:.18em;
  text-transform:uppercase;color:var(--faint)}
.crail .cr-n{font-family:'Fraunces',Georgia,serif;font-size:18px;line-height:1.2}
.crail .cr-p{font-size:13px;color:var(--muted);line-height:1.5}
.crail .cr-s{font-family:'IBM Plex Mono',monospace;font-size:9.5px;letter-spacing:.14em;
  text-transform:uppercase;color:var(--faint);margin-top:auto;padding-top:8px}
.crail .cr-s b{color:var(--sea);font-weight:400}
.crail-head{display:flex;justify-content:space-between;align-items:flex-end;gap:18px}
.crail-nav{display:flex;gap:7px;flex:0 0 auto;padding-bottom:3px}
.crail-nav button{width:30px;height:30px;border-radius:99px;border:1px solid var(--line);
  background:var(--surface);color:var(--type);cursor:pointer;font-size:13px;line-height:1;
  opacity:.72;transition:opacity .2s,border-color .2s}
.crail-nav button:hover{opacity:1;border-color:rgba(78,123,120,.42)}
.crail-nav button[disabled]{opacity:.22;cursor:default}
@media(max-width:560px){.crail-nav{display:none}}
"""

# One card-width per press, clamped, and the arrows disable at the ends so the row
# says how far it goes rather than pretending to be endless.
RAIL_JS = """
(function(){
  document.querySelectorAll('.crail-wrap').forEach(function(w){
    var r=w.querySelector('.crail'),p=w.querySelector('[data-cr="prev"]'),n=w.querySelector('[data-cr="next"]');
    if(!r) return;
    function step(){ var c=r.firstElementChild; return c?c.getBoundingClientRect().width+14:280; }
    function sync(){ if(!p||!n) return;
      p.disabled = r.scrollLeft<=2;
      n.disabled = r.scrollLeft >= r.scrollWidth-r.clientWidth-2; }
    if(p) p.addEventListener('click',function(){ r.scrollBy({left:-step(),behavior:'smooth'}); });
    if(n) n.addEventListener('click',function(){ r.scrollBy({left: step(),behavior:'smooth'}); });
    r.addEventListener('scroll',sync,{passive:true}); window.addEventListener('resize',sync); sync();
    // drag to pan, the same gesture as the band. A drag must never fire the link
    // under it, so a pointer that moved more than a few px swallows the click.
    var down=false,x0=0,l0=0,moved=0;
    r.addEventListener('pointerdown',function(e){ down=true;moved=0;x0=e.clientX;l0=r.scrollLeft;r.classList.add('drag'); });
    r.addEventListener('pointermove',function(e){ if(!down)return; var dx=e.clientX-x0;
      moved=Math.max(moved,Math.abs(dx)); r.scrollLeft=l0-dx; });
    ['pointerup','pointercancel','pointerleave'].forEach(function(ev){
      r.addEventListener(ev,function(){ down=false;r.classList.remove('drag');
        if(moved>6){ r.addEventListener('click',function k(e){ e.preventDefault();e.stopPropagation();
          r.removeEventListener('click',k,true); },true); } });
    });
  });
})();
"""


def rail_cards(items):
    """items: (href, world_label, name, place_line, state_html or "") -> the cards."""
    out = ""
    for href, world, name, place, state in items:
        out += (f'<a href="{href}">'
                f'<span class="cr-w">{world}</span>'
                f'<span class="cr-n">{name}</span>'
                + (f'<span class="cr-p">{place}</span>' if place else "")
                + (f'<span class="cr-s">{state}</span>' if state else "")
                + "</a>")
    return out


def rail_section(eyebrow, heading, sub, cards, n):
    nav = ('<div class="crail-nav"><button data-cr="prev" aria-label="Previous">&#8249;</button>'
           '<button data-cr="next" aria-label="Next">&#8250;</button></div>') if n > 2 else ""
    return ('<section><div class="wrap"><div class="crail-wrap">'
            f'<div class="crail-head"><div><div class="mono">{eyebrow}</div>'
            f'<h2>{heading}</h2></div>{nav}</div>'
            f'<p class="meta" style="margin:6px 0 14px">{sub}</p>'
            f'<div class="crail">{cards}</div>'
            "</div></div></section>")


# ── why you can trust this map, at the Measure's standard ──────────────────
# The old block listed five things "a place has to clear", written before any of the
# machinery that now does the clearing existed. It promised a bar and named no
# instrument. This one names all four instruments, and each is checkable on the page
# the reader is already on: the Measure's five dots, the sweep's rejections, the night
# check, and the disclosure. Folded, because a reader who already trusts the page
# should not have to scroll past the argument for trusting it (Arnaud, 2026-09-01).
#
# The one rule it must never break: everything claimed here is something the site
# actually does. An honest blank outranks a plausible name — including ours.
TRUST_ITEMS = [
    ("We grade it in public, and publish what is missing.",
     "The Measure is five plain questions, not a score: is there a teacher we can name, can a "
     "stranger get in, will you be learning beside other people, is the craft alive in the place, "
     "and is there enough there to keep you going for years. An empty dot tells you which one we "
     "could not answer and why. A craft nobody has graded shows no meter at all, because an "
     "absence is not a zero."),
    ("We print what we checked and did NOT list.",
     "Every swept craft carries the places we looked at and turned down, each with its reason. "
     "That list is the part no marketplace prints, because a rejection is where the money is."),
    ("Every night, claims are read back to their sources.",
     "For the crafts shown on the Atlas, a robot re-reads our links against the schools' own "
     "pages each night, with the prices and course names we have written a test for. "
     "When one stops matching three nights running, it is flagged for a human to read again."),
    ("Where we are not neutral, we say so on the page.",
     "We run collaborations with teachers, and chefs pay to come. Where one "
     "of those teachers is on this map, the page says so, and prints the way to reach them "
     "without us, with their own prices."),
    ("Most of this map is desk research.",
     "An open sheet means desk research, carefully done. We have been in one of these rooms: "
     "Martin Lippo's Vakuum in Barcelona, in October 2026. No other place has been visited and "
     "dated by us. When one is, the check will carry a name and a date. Until then, the grade "
     "says so in the dots it leaves empty."),
    ("Nobody pays to be here, and nobody can pay to be left off.",
     "No commission, no listing fee, no tourist board. The order is the strength of the "
     "community, never the size of the wallet."),
]

TRUST_ASK = [
    "Who actually teaches it? Can you find them by name, with a track record you can check yourself?",
    "Is the craft alive in that place, or is the school the only thing there? A real scene has more than one good option.",
    "What exactly do you walk away with — a recognised qualification, or a certificate they printed themselves? Ask which.",
    "Can you speak to someone who did the course? A real person, not a testimonial on their own page.",
    "What happens on a bad day — weather, an injury, a teacher who doesn't show? A serious place has an honest answer.",
]


# ── the note, shared with every short craft sheet ─────────────────────────
NOTE_CSS = """
/* The frame around the note — the heading, the sub, and the width it sits in.
   The sheet, the signature, the button and the dialog are drawn by
   /js/intent-capture.js, which is the one note on the site. */
.letter{margin:52px 0 18px;scroll-margin-top:74px}
.letter .lhead{text-align:center;max-width:60ch;margin:0 auto 24px}
.letter h2{font-family:'Fraunces',Georgia,serif;font-weight:300;font-size:clamp(25px,3.8vw,38px);line-height:1.1;margin:12px 0 14px;letter-spacing:-.01em}
.letter .lsub{color:var(--muted);font-size:15px;line-height:1.65}
.letter .lsub b{color:var(--type);font-weight:400}
.lbox{max-width:660px;margin:0 auto}
.cint{font-size:11.5px;color:var(--sea);margin-top:9px;padding-top:9px;border-top:1px solid var(--line);line-height:1.45}
.cint:empty{display:none}
.cint .cint-dot{font-size:7px;vertical-align:2px;margin-right:6px;opacity:.85}
"""

LETTER_FONTS = ("https://fonts.googleapis.com/css2?family=Caveat:wght@400;600"
                "&family=Fraunces:ital,opsz,wght@0,9..144,300..600;1,9..144,300..500"
                "&family=Inter:wght@300;400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap")


def note_section(heading, sub, discipline="", label=""):
    """The note on a craft sheet: a heading, a line, and the note itself.

    The form is an empty shell on purpose — /js/intent-capture.js replaces what is
    inside it with the sheet, the signature and the one button, and asks for the
    address afterwards in a dialog. What the page contributes is the craft, through
    the data-* attributes, so the note already knows what it is about and never has
    to ask. id="letter" is a DOM id and stays: every "write me about this one" jump
    link on the Atlas lands on it (scripts/check-vocabulary.py enforces it).
    """
    data = f' data-discipline="{e(discipline)}"' if discipline else ""
    data += f' data-label="{e(label)}"' if label else ""
    source = f"atlas:{e(discipline)}" if discipline else "atlas-note"
    return f"""<div class="wrap"><section class="letter reveal" id="letter" aria-labelledby="letter-h">
  <div class="lhead">
    <div class="eyebrow">Write to me</div>
    <h2 class="serif" id="letter-h">{heading}</h2>
    <p class="lsub">{sub}</p>
  </div>
  <div class="lbox">
    <form class="intent"{data} data-source="{source}">
      <p class="intent-q">Write me a note about this one &mdash; how you&#39;d love to learn it, and where.
      It comes to my own inbox and I read every one myself.</p>
      <p class="intent-fine">If this box never loads, the same note reaches me at
      <a href="mailto:arnaudcallier@pm.me" style="color:var(--sea)">arnaudcallier@pm.me</a>.</p>
    </form>
  </div>
</section></div>"""


# The only visual rules the move adds: a card whose craft isn't open yet reads
# quieter, and the line it carries instead names what actually opens it.
HUB_EXTRA_CSS = """
/* a craft nobody has asked for yet — same card, quieter */
.dcard.shut,.gcard.shut{background:rgba(255,255,255,.55)}
.dcard.shut::before,.gcard.shut::before{opacity:.24}
.dcard.shut .cardsay,.gcard.shut .cardsay{opacity:.9}
.dcard.shut .wherealive,.gcard.shut .wherealive{opacity:.8}
/* the one line a locked card carries. It names the person, because the thing that
   opens the craft is a note to him and nothing else — not a sign-up, not a fee. */
.askline{color:var(--ember)!important;letter-spacing:.04em}

/* the band above the browse — what the Circle opened, newest first */
.newopen{padding:36px 0 6px}
.newopen .nohead{max-width:62ch;margin-bottom:20px}
.newopen h2{font-family:'Fraunces',Georgia,serif;font-weight:300;font-size:clamp(23px,3.2vw,34px);line-height:1.1;letter-spacing:-.01em;margin:11px 0 12px}
/* A RAIL, NOT A ROW OF FOUR (2026-08-25, Arnaud's ask).
   The band used to be a four-card grid and the other twenty-four crafts the Circle
   opened were simply not on the page — the section claimed "the crafts someone asked
   for" and showed a seventh of them. It scrolls now, and every one of them is in it.
   Same .rail mechanics as the catalogue shelves below, so there is one horizontal
   card behaviour on this page and not a second one to keep in step. */
.norail{display:flex;gap:13px;overflow-x:auto;scroll-snap-type:x proximity;scroll-behavior:smooth;padding:4px 2px 14px;scrollbar-width:none;cursor:grab}
.norail::-webkit-scrollbar{display:none}
.norail.drag{cursor:grabbing;scroll-behavior:auto}
.norail>.gcard{scroll-snap-align:start;flex:0 0 auto;width:clamp(228px,25vw,262px)}
.nowrap-rail{position:relative}
.openedon{font-family:'IBM Plex Mono',monospace;font-size:9.5px;letter-spacing:.18em;text-transform:uppercase;color:var(--faint);margin-bottom:7px}
.openedon b{color:var(--sc);font-weight:400}
/* how far along the band you are — the answer to "is that all of them?", which a
   scrolling row has to give in words because it cannot give it by being full */
.nocount{display:flex;align-items:center;gap:12px;margin:2px 0 12px;font-family:'IBM Plex Mono',monospace;font-size:10.5px;letter-spacing:.14em;text-transform:uppercase;color:var(--faint)}
.nocount .track{flex:1;max-width:230px;height:2px;border-radius:2px;background:rgba(14,22,21,.12);overflow:hidden}
.nocount .track i{display:block;height:100%;width:20%;border-radius:2px;background:var(--sea);transition:width .25s,margin-left .25s}
.nomore{margin:16px 0 0;font-size:13.5px}
.nomore a{color:var(--sea);text-decoration:none;border-bottom:1px solid rgba(78,123,120,.3)}
.nomore a:hover{color:var(--type)}
"""

# The band's arrows and drag. The catalogue rails below get theirs from the page's
# own script, which only ever walks #results — the band is outside it, so it needs
# its own. Kept to the same gestures (arrows, drag, wheel-free) so the two rails
# feel like one thing, and it degrades to a plain scrolling row without JS.
HUB_EXTRA_JS = """
(function(){
  var rail=document.getElementById("norail");if(!rail)return;
  var wrap=rail.parentNode,fill=document.getElementById("nofill"),seen=document.getElementById("noseen");
  var n=rail.children.length,l,r;
  ["l","r"].forEach(function(sd){
    var b=document.createElement("button");b.className="arrow "+sd;
    b.setAttribute("aria-label",sd==="l"?"Earlier crafts":"More crafts the Circle opened");
    b.innerHTML=sd==="l"?"\\u2039":"\\u203a";
    b.onclick=function(){rail.scrollBy({left:(sd==="l"?-1:1)*rail.clientWidth*0.85,behavior:"smooth"});};
    wrap.appendChild(b);if(sd==="l")l=b;else r=b;});
  function sync(){
    var max=rail.scrollWidth-rail.clientWidth-2;
    l.classList.toggle("show",rail.scrollLeft>4);
    r.classList.toggle("show",max>4&&rail.scrollLeft<max);
    if(!fill||!n)return;
    var frac=rail.clientWidth/rail.scrollWidth,pos=max>0?rail.scrollLeft/(rail.scrollWidth-rail.clientWidth):0;
    fill.style.width=Math.min(100,frac*100).toFixed(1)+"%";
    fill.style.marginLeft=(pos*(100-Math.min(100,frac*100))).toFixed(1)+"%";
    if(seen){
      var first=Math.round(pos*Math.max(0,n-Math.round(n*frac)))+1;
      var last=Math.min(n,first+Math.round(n*frac)-1);
      seen.textContent=first+"\\u2013"+last+" of "+n;
    }
  }
  rail.addEventListener("scroll",sync);
  window.addEventListener("resize",sync);
  var down=false,sx=0,sl=0,mv=0;
  rail.addEventListener("pointerdown",function(e){down=true;mv=0;sx=e.clientX;sl=rail.scrollLeft;rail.classList.add("drag");try{rail.setPointerCapture(e.pointerId);}catch(_){}});
  rail.addEventListener("pointermove",function(e){if(!down)return;var dx=e.clientX-sx;mv=Math.max(mv,Math.abs(dx));rail.scrollLeft=sl-dx;});
  function up(){down=false;rail.classList.remove("drag");}
  rail.addEventListener("pointerup",up);rail.addEventListener("pointercancel",up);rail.addEventListener("pointerleave",up);
  rail.addEventListener("click",function(e){if(mv>6)e.preventDefault();},true);
  sync();setTimeout(sync,400);
})();
"""


def opened_band(items):
    """The crafts the Circle opened, newest first — the band above the browse.

    Static HTML, not drawn by JavaScript: it is the first thing on the page after
    the hero, so it has to be there for a reader with JS off and for a crawler.
    Every card is the same .gcard the grid below uses, so there is one card design
    on this page and no second one to keep in step.

    No per-card count, deliberately. Two sources hold one: data/atlas-unlocked.json
    (distinct people across the waitlist, the concierge queue and profiles) and the
    public atlas_interest() RPC, which is drawn from fewer tables and does not carry
    every craft this band shows — Safari & Wildlife Guiding opened off a profile and
    the RPC has no row for it. Either would print a number beside some cards and
    nothing beside others, and "opened because someone asked" next to a blank reads
    as nobody asked. The heading says what the section is; the card says the day.

    Every craft the Circle opened is in here, not the first four (2026-08-25). It is
    a rail rather than a grid because "the crafts someone asked for" showing four of
    twenty-eight is a claim the section does not keep, and cutting the sentence is
    worse than making the row scroll.

    No standfirst under the heading (2026-08-31, Arnaud's ask). It explained the
    mechanism — how a craft goes from an entry to an open sheet, and how many got
    here that way — and the heading plus the dates on the cards already say it. The
    two counts it carried are still printed, in the hero facts, where the gate now
    reads them.

    items: [{id, name, place, country, color, opened, why, blurb}] in display order.
    """
    if not items:
        return ""
    cards = []
    for it in items:
        where = it["place"]
        if it["country"] and it["country"] not in where:
            where = f"{where}, {it['country']}"
        # The same body lines the browse cards below carry, in the same order and from
        # the same source: the craft and its place as one title, then what the craft
        # is, then why there. A band card is a .gcard, so if it were ordered
        # differently from the card beside it there would be two card designs on one
        # page again. This mirrors cardInner() in the template exactly — change one
        # and you change both, or the page lies. `walks` + the cue are the same deal:
        # placeWalk() picks a band card up off the class, exactly as it does a grid one.
        # Every line the card can ever say is in the card, one visible — see the stack()
        # note in the template. The band builds it here so the two card builders put the
        # same DOM on the same page; check 10 fails if they stop agreeing.
        blurb = (it.get("blurb") or "").strip()
        # Under the place: the hand-written immersive line for that place when there
        # is one, the researched reason-to-go when there is not. Same rule and same
        # order of preference as PLACES in the template, so the card does not change
        # what it says the instant the pointer touches it.
        hook = (it.get("learn") or "").strip() or (it.get("why") or "").strip()
        nplaces = int(it.get("nplaces") or 1)
        # No published reason to go: the shim puts the craft's own blurb in that slot,
        # so without this the same sentence prints twice in two different greys.
        if hook == blurb:
            hook = ""
        # A sheet that never carried a blurb: the reason-to-go takes the full-size
        # line instead, so every card still has exactly one.
        if not blurb:
            blurb, hook = hook, ""
        cards.append(
            f'<article class="gcard{" walks" if nplaces > 1 else ""}"'
            + (f' data-shot style="--sc:{e(it["color"])};--shot:url({e(it["shot"])})'
               + (f';--focal:{e(it["focal"])}' if it.get("focal") else "") + '"'
               if it.get("shot")
               # ⛔ A DIFFERENT ATTRIBUTE AND A DIFFERENT PROPERTY. --shot means "a
               # school photographed this place" to every gate that reads this band; a
               # licensed picture of the craft answering to that name would make all of
               # them lie. Mirrors cardShell() in the template — change one, change both.
               else (f' data-illus style="--sc:{e(it["color"])};--illus:url({e(it["illus"])})'
                     + (f';--illusfocal:{e(it["illusFocal"])}' if it.get("illusFocal") else "")
                     + '"'
                     if it.get("illus") else f' style="--sc:{e(it["color"])}"'))
            + f' data-craft="{e(it["name"])}">'
            f'<a class="cardlink" href="/atlas/{e(it["id"])}" aria-label="Open the '
            f'{e(it["name"])} skill sheet"></a>'
            # The band. Empty, because the picture is decorative HERE: the same frame
            # is published at full size, with alt text and a caption, on the place page.
            # ⛔ NO CREDIT ON THE CARD (Arnaud, 22 Sept 2026). The attribution CC BY and
            # CC BY-SA require is printed at the foot of the craft sheet this card opens,
            # by craft_picture_credit() — see the note in cardInner(). Mirrors it exactly.
            + ('<div class="cardshot"></div>' if it.get("shot")
               else ('<div class="craftshot"></div>' if it.get("illus") else ""))
            + f'<div class="openedon">Opened <b>{e(it["opened"])}</b></div>'
            # THE VERB IS LIFTED OUT OF THE NAME. Set inline and in capitals the two
            # run together — LEARNSURFING — so the verb is its own letterspaced line
            # above and the craft's name is the only thing set large. Mirrors
            # sayInner() in the template; change one and change both.
            + f'<p class="cardsay"><span class="verb">Learn</span>'
              f'<span class="craftname">{e(it["name"])}</span></p>'
            + (f'<div class="wherealive"><span class="in">in</span> {e(where)}</div>'
               if where else "")
            + (f'<p class="craftblurb">{e(blurb)}</p>' if blurb else "")
            + (f'<p class="cardhook">{e(hook)}</p>' if hook else "")
            # Whose photograph it is. Emitted empty when there is none, exactly as
            # cardInner() does, so the walk has a node to write into on both builders.
            # It counts the OTHERS, not the total: the card has already named the
            # place it stands on, so "5 places" asked a reader to subtract it.
            + (f'<a class="placecue" href="/atlas/{e(it["id"])}#other-places">'
               f'+{nplaces - 1} other place{"s" if nplaces > 2 else ""} →</a>'
               if nplaces > 1 else "")
            + "</article>")
    n = len(items)
    return (
        '<section class="newopen" id="opened" aria-labelledby="opened-h"><div class="wrap">'
        '<div class="nohead">'
        '<div class="eyebrow">Opened by the Circle</div>'
        '<h2 class="serif" id="opened-h">The kitchen crafts someone wrote me a note about, newest first.</h2>'
        '</div>'
        f'<div class="nocount"><span id="noseen">1 of {n}</span>'
        f'<span class="track"><i id="nofill"></i></span>'
        f'<span>all {n} — scroll</span></div>'
        f'<div class="nowrap-rail"><div class="norail" id="norail">{"".join(cards)}</div></div>'
        '<p class="nomore"><a href="#letter">Write me about a craft that isn’t open yet '
        '→</a></p>'
        '</div></section>')


def retreat_row(items):
    """The learning retreats, as a row under the band (Arnaud, 26 Nov 2026: "i think
    that retreat learning would be great for chef after a busy season").

    Places, not crafts: each card opens the place's own sheet, where the school, the
    dates and the price are. Same .crail cards and gestures as the neighbours rail on a
    craft page, so this is not a third card behaviour to keep in step. The line on each
    card is the place's `retreat.line`, which the build only accepts beside a quote for
    stay, meals and rest from the school's own page.

    items: [{href, skill, place, line, length}] in display order. Each card leads with the
    ONE skill the week teaches (Arnaud, 18 Dec 2026: "retreat that are one niche skill
    related to cooking"); the craft is on the page it opens."""
    if not items:
        return ""
    cards = rail_cards([(it["href"], e(it["skill"]), e(it["place"]), e(it["line"]),
                         e(it["length"])) for it in items])
    nav = ('<div class="crail-nav"><button data-cr="prev" aria-label="Previous">&#8249;</button>'
           '<button data-cr="next" aria-label="Next">&#8250;</button></div>') if len(items) > 2 else ""
    return ('<section class="retreats" id="retreats" aria-labelledby="retreats-h"><div class="wrap">'
            '<div class="crail-wrap"><div class="crail-head"><div class="rhead">'
            '<div class="eyebrow">Learning retreats</div>'
            '<h2 class="serif" id="retreats-h">Learn one culinary skill for several days, while someone else cooks for you.</h2>'
            '<p class="rsub">Your bed and every meal are in the price, at a place made for rest as well as work. '
            'Each place says so on its own page.</p>'
            f'</div>{nav}</div><div class="crail">{cards}</div></div></div></section>')


RETREAT_CSS = (RAIL_CSS + """
.retreats{padding:30px 0 10px}
.retreats .rhead{max-width:62ch}
.retreats h2{font-family:'Fraunces',Georgia,serif;font-weight:300;font-size:clamp(23px,3.2vw,34px);line-height:1.1;letter-spacing:-.01em;margin:11px 0 10px}
.retreats .rsub{font-size:15px;color:var(--muted);margin:0 0 16px}
""")


def build(analytics, site, total, n_open, generated_at, craft_nav="", opened=(),
          n_asked=0, retreats=(), shown=None):
    """Turn the live /browse file into /atlas/index.html.

    Everything that makes the page what it is comes from the template. Only the
    address, the data source, the two rules above and the band are ours.
    """
    t = TEMPLATE.read_text()

    # 1. the address
    t = t.replace('href="https://educatedtraveler.app/browse"', 'href="https://educatedtraveler.app/atlas/"')
    t = t.replace('content="https://educatedtraveler.app/browse"', 'content="https://educatedtraveler.app/atlas/"')
    t = t.replace('<a href="/browse"', '<a href="/atlas/"')
    t = t.replace('href="/browse"', 'href="/atlas/"')
    t = t.replace("/browse?skill=", "/atlas/?skill=")

    # 2. the counts — computed, never typed. The old ones had rotted to 99.
    #    og:description used to promise "the one place on earth its community is MOST
    #    alive", card by card. Since 2026-09-09 a craft a school has photographed rests
    #    on the place the photographs came from instead — Mysore rather than Rishikesh
    #    on hatha yoga — so the superlative was true of 114 cards and not of two. One
    #    published place per skill is what the page actually keeps.
    # Lambda, not a template: re.sub reads backslashes in a replacement string, and
    # three octal digits there become one control character. No backslash in these two
    # today — but this repo has now been bitten by that in an f-string and in a re.sub
    # inside one week, and the cure costs nothing.
    t = re.sub(r'<meta property="og:description" content="[^"]*">',
               lambda _m: f'<meta property="og:description" content="{total} hands-on skills you can go and '
               f'learn, each with one place on earth where its community is alive. {n_open} are '
               f'open in full. A note to Arnaud opens the rest.">', t, count=1)
    t = re.sub(r'<meta name="description" content="[^"]*">',
               lambda _m: f'<meta name="description" content="The EducatedTraveler Atlas: {total} hands-on '
               f'skills you can go and learn worldwide — learn sushi in Tokyo, pasta in Bologna, '
               f'sailing on the Solent. {n_open} are open in full, with the '
               f'school we\'d send you to. A note to Arnaud opens the rest.">', t, count=1)

    # 2b. the hero. One sentence saying what this page IS, then the three numbers the
    #     whole claim rests on — shown, not buried in the fifth clause of a paragraph
    #     nobody finishes. Counted, never typed: the prose version had already rotted
    #     from 99 crafts to 112 before anybody noticed.
    #
    #     The middle number is the one no rival prints. A marketplace cannot say how
    #     much of its own catalogue it has not checked; this page says it in the first
    #     screen, beside the number it HAS checked, which is the only reason the first
    #     number is worth anything. Dropping it would leave a reader to take all
    #     {total} as vetted — true parts, false picture.
    # 2b. The standfirst and the hero facts USED to be injected here: the count
    #     open, the count catalogued-but-unchecked, and the count opened because
    #     someone asked. Arnaud cut them on 2026-09-03 — the top of the Atlas is
    #     now one line and the rotating card, and nothing else, on his explicit
    #     instruction after being shown what the middle number was doing.
    #
    #     Recorded so nobody restores it by accident, and so nobody deletes the
    #     reasoning either: the middle number is the one no rival prints. A
    #     marketplace cannot say how much of its own catalogue it has not checked.
    #     Without it a reader takes all {total} as vetted — true parts, false
    #     picture. check-atlas-hub check 4 still verifies these numbers against
    #     the data IF a <ul class="herofacts"> is ever put back, and still forbids
    #     the band from growing its own copy of them. Putting them back is a
    #     template edit plus restoring this block.

    # 3. the data source. repertoire.js (1.2 MB of research) and atlas-ratings.js
    #    are not served any more; the shim rebuilds what the page reads.
    t = t.replace('<script src="/js/repertoire.js"></script>\n<script src="/js/atlas-ratings.js"></script>',
                  '<script src="/js/atlas-index.js"></script>\n'
                  '<script src="/js/atlas-index-shim.js"></script>')

    # 3b. what the page shows: the keep-list, handed to the page's own script. Only when
    #     it hides something (see hidden_crafts above); otherwise the line stays null.
    #     Asserted like the band's anchor: a page that silently lost the switch would
    #     draw every craft again and look finished.
    _sw = "var SHOWN=null;/*ATLAS_SHOWN*/"
    if t.count(_sw) != 1:
        raise SystemExit("atlas_hub: expected exactly one `" + _sw + "` in "
                         "scripts/atlas-hub-template.html — the keep-list has nowhere to go.")
    if shown:
        t = t.replace(_sw, "var SHOWN=" + json.dumps(
            {"worlds": list(shown.get("worlds") or []), "alsoCrafts": list(shown.get("alsoCrafts") or [])},
            separators=(",", ":")) + ";", 1)

    # 4. the two rules the move adds
    t = t.replace("</style>\n</head>", HUB_EXTRA_CSS + "</style>\n</head>", 1)

    # 5. built-on stamp, so staleness is visible in view-source
    t = t.replace("<body>", f"<body>\n<!-- built {e(generated_at)} · {n_open} of {total} crafts open "
                            f"· states from data/atlas-unlocked.json -->", 1)
    # 6. the crawlable entrance. The results grid is filled by JS, so without this
    #    a crawler (or anyone with JS off) sees /atlas/ and no way to any sheet.
    #    Real <a href> to all 112 craft pages; each craft page already links its
    #    own places statically, so this completes the graph.
    t = t.replace("<!--ATLAS_CRAFT_NAV-->", craft_nav)

    # 7. the band. It sat between the hero and the browse until 2026-09-03; the
    #    top of the page is now one line and the card, and the reader goes
    #    straight to the catalogue, so the band follows it instead of preceding
    #    it. Asserted, not attempted: if the anchor ever moves in the template the
    #    build stops rather than shipping a page that quietly lost its band.
    anchor = '</main>'
    # The kitchen only, for now (Arnaud, 4 Nov 2026) — the band leads with what the
    # catalogue above it puts forward. Filtered on the world itself: since the three-colour
    # design (Nov 2026) every world wears the same sea, so the colour no longer tells them apart.
    band = opened_band([it for it in opened if it.get("world") == FOCUS])
    if band:
        if t.count(anchor) != 1:
            raise SystemExit("atlas_hub: expected exactly one </main> in "
                             "scripts/atlas-hub-template.html — the opened band has nowhere "
                             "to go. Fix the anchor; do not ship the page without it.")
        t = t.replace(anchor, anchor + "\n\n" + band, 1)
        # 8. the band's own arrows and drag. Asserted like the anchor above: a band
        #    that silently lost its controls scrolls on desktop only by trackpad, and
        #    looks like a row of four again to anyone who never tries.
        if "</body>" not in t:
            raise SystemExit("atlas_hub: no </body> in scripts/atlas-hub-template.html — "
                             "the band's rail script has nowhere to go.")
        t = t.replace("</body>", "<script>" + HUB_EXTRA_JS + "</script>\n</body>", 1)

    # 9. the learning retreats, under the band. Asserted on the same anchor: the band
    #    sits right after </main>, so the row goes after the band (or after </main>
    #    when there is no band).
    row = retreat_row(list(retreats))
    if row:
        if band:
            t = t.replace(band, band + "\n\n" + row, 1)
        else:
            if t.count(anchor) != 1:
                raise SystemExit("atlas_hub: expected exactly one </main> — the retreat row has nowhere to go.")
            t = t.replace(anchor, anchor + "\n\n" + row, 1)
        t = t.replace("</style>\n</head>", RETREAT_CSS + "</style>\n</head>", 1)
        t = t.replace("</body>", "<script>" + RAIL_JS + "</script>\n</body>", 1)

    return t
