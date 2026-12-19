# Atlas night check

_2026-12-19 — 573 published claims re-read against the pages they came from, across 55 open crafts._

This file is written by `scripts/night-check.py`. It is **not a check** in the sense rule 10 means: no name, no visit, no judgement. It is a machine noticing that a page moved. Nothing here has been changed on the site — that is Arnaud's call, every time.

## Failing 3 nights or more — decide on these

Three nights is past a bad evening. Re-verify by hand and either re-date the entry or take it down. The Standard does not allow a third option: an entry that cannot be confirmed is not softened, it comes off.

**Only the server's own answer reaches this list** — a 404, a 410, or a page that no longer carries what we published. A request that never became a response is two sections down and is not a takedown: on 7 September 2026 this section held two entries and both were wrong, one a timeout on our own runner and one a certificate that did not match a hostname.

- **nicoise-and-provencal-cuisine · La Fenière (Nadia Sammut)** — https://www.aubergelafeniere.com/
  - page no longer says: 165 € par personne; à La Fenière, avec Nadia Sammut
- **kitesurfing · the IKO Kiteboarder levels** — https://d8.ikointl.com/courses
  - page no longer says: Kiteboarder; Instructor
- **kitesurfing · the IKO Kiteboarder levels — Level 3 — Independent** — https://d8.ikointl.com/course/kiteboarder/independent
  - page no longer says: Ride upwind; Self-rescue and pack down in deep water
- **kitesurfing · the IKO Kiteboarder levels — Level 4 — Advanced** — https://d8.ikointl.com/course/kiteboarder/advanced
  - page no longer says: Jump with a grab; Board recovery
- **modern-new-technique-cuisine · as Victoria's oldest winegrowing region, the Yarra Valley has a long history of winemaking** — https://www.visityarravalley.com.au/see-and-do/wineries
  - page no longer says: as Victoria's oldest winegrowing region, the Yarra Valley has a long history of winemaking
- **modern-new-technique-cuisine · the birthplace of Victorian wine** — https://wineyarravalley.com.au/
  - page no longer says: the birthplace of Victorian wine
- **modern-new-technique-cuisine · 170-year legacy** — https://wineyarravalley.com.au/
  - page no longer says: 170-year legacy
- **modern-new-technique-cuisine · Over eighty wineries span the Yarra Valley** — https://wineyarravalley.com.au/
  - page no longer says: Over eighty wineries span the Yarra Valley
- **sake-and-sommellerie-of-sake · Shukunegi is characterised by the crowded rows of over 100 houses built with plate walls made from ship planks** — https://www.visitsado.com/en/spot/detail0121/
  - page no longer says: Shukunegi is characterised by the crowded rows of over 100 houses built with plate walls made from ship planks

## Gone tonight — the server says the page does not exist

A 404 or a 410 on the first evening, which is the one failure worth waking up for: the others are counted and wait for the third night.

_none._

## We could not reach these — as much about us as about them

Timed out, no DNS, or the connection was refused. Nothing came back, so there is nothing here about the school: the runner's own network fails this way, and has. Never escalated, never a reason to take an entry down. Open one in a browser — that is the only thing that settles it.

- hatha-and-vinyasa-yoga · Sivananda Ashram (Divine Life Society) — 1 night — URLError: <urlopen error timed out>
  - https://www.sivanandaonline.org/
- sound-healing · Pokhara Yoga School and Retreat Center — 2 nights, after 6 counted as failing by the older check — URLError: <urlopen error timed out>
  - https://www.pokharayogaschoolandretreatcenter.com/
- surfing · 3-Day Private Guided Surf Package — 1 night — URLError: <urlopen error timed out>
  - https://hhsurf.com/waikiki-multi-day-surf-lesson-packages/
- sushi-and-washoku · Kyoto Culinary Art College (Taiwa Gakuen) — 2 nights — URLError: <urlopen error timed out>
  - https://www.taiwa.ac.jp/global/en/kyocho.php
- sushi-and-washoku · La Carriere Cooking School (since 1931) — 2 nights — URLError: <urlopen error timed out>
  - https://www.taiwa.ac.jp/lacarriere/en/course/
- coffee-and-barista · African Coffee Campus — 17 nights — URLError: <urlopen error [Errno -2] Name or service not known>
  - https://africancoffeecampus.ambrellaluxurysafaris.com/
- mixology-and-bartending · Asociacion de Cantineros de Cuba (Cuban Bartenders Association) / Havana Club Rum Museum (Museo del Ron) — 74 nights — URLError: <urlopen error [Errno 111] Connection refused>
  - https://cantineroscuba.org.cu/
- mixology-and-bartending · Cocktail-making workshop — 74 nights — URLError: <urlopen error [SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol (_ssl.c:1011)>
  - https://www.havanaclubmuseum.com/en/experiences/
- thai-massage · UNESCO's Memory of the World entry for the Epigraphic Archives of Wat Pho — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://www.unesco.org/en/memory-world/epigraphic-archives-wat-pho

## Their certificate does not match — an editorial call, not a death

The server answered; its certificate is issued for another name, so a visitor meets a full-page browser warning before they meet the school. The door is open and the sign on it is broken. Whether an entry can stand behind a wall a reader has to click through is a judgement with a name on it, and it is not this script's.

- **peruvian-cuisine · Le Cordon Bleu Perú** — 23 nights — https://cursoslibrespec.ilcb.edu.pe/diploma-en-gastronomia-peruana/
  - URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate (_ssl.c:1011)>
- **wine-and-sommellerie · the Union des Grands Crus de Bordeaux on its members and En Primeur Week** — 41 nights — https://www.ugcb.net/en
  - URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: Hostname mismatch, certificate is not valid for 'www.ugcb.net'. (_ssl.c:1011)>
- **perfumery · Musée International de la Parfumerie** — 95 nights — https://www.museesdegrasse.com/mip/presentation
  - URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate (_ssl.c:1011)>
- **perfumery · Un conservatoire de plantes à parfum** — 95 nights — https://www.museesdegrasse.com/mip/presentation
  - URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate (_ssl.c:1011)>

## Back to normal

- kitesurfing · the IKO Kiteboarder levels — Level 2 — Intermediate

## Unreadable, not gone

These answered with a 401, 403, 429 or 451 — a firewall refusing a script, not a school that closed. Never escalated, because a check that cries wolf gets muted. If one matters, open it in a browser; that is the only way to know.

- hatha-and-vinyasa-yoga · The Yoga Barn — HTTP 403
- hatha-and-vinyasa-yoga · Ginseng Yoga — HTTP 403
- ashtanga-yoga · Stillpoint Yoga London — HTTP 403
- vipassana-and-meditation · Insight Meditation Society (IMS) — HTTP 403
- sound-healing · British Academy of Sound Therapy — HTTP 403
- sailing-and-yachtmaster · Hamble Point Sailing School — HTTP 403
- surfing · Baleal Surf Camp — HTTP 403
- kitesurfing · HST Windsurfing & Kitesurfing School — HTTP 403
- kitesurfing · Private Single Kitesurfing Lesson — HTTP 403
- kitesurfing · Action Sports Maui — HTTP 403
- kitesurfing · Laurel Eastman Kiteboarding — HTTP 403
- kitesurfing · GoKite Cabarete — HTTP 403
- windsurfing-and-wing-foil · HST Windsurfing & Kitesurfing School — HTTP 403
- windsurfing-and-wing-foil · Action Sports Maui — HTTP 403
- windsurfing-and-wing-foil · Naxos Surf Club — HTTP 403
- ski-touring-and-splitboard · American Avalanche Institute courses — HTTP 403
- photography · London College of Communication (UAL) — HTTP 403
- photography · Central Saint Martins (UAL) — HTTP 403
- jewelry-and-goldsmithing · Le Arti Orafe Jewellery School (LAO) — HTTP 403
- jewelry-and-goldsmithing · Complete Stone Setting Course — HTTP 403
- jewelry-and-goldsmithing · Introduction to Rhino3D for Goldsmithing (CAD.WE1) — HTTP 403
- jewelry-and-goldsmithing · Le Arti Orafe Jewellery School (LAO) — HTTP 403
- jewelry-and-goldsmithing · Alchimia Contemporary Jewellery School — HTTP 403
- thai-cuisine · Thaifoodmaster (Three Trees Doi Saket) — HTTP 403
- wine-and-sommellerie · L'Ecole du Vin de Bordeaux (CIVB) — HTTP 403
- wine-and-sommellerie · UC Davis Department of Viticulture & Enology — HTTP 403
- mixology-and-bartending · European Bartender School London — HTTP 403
- wildlife-photography · Paul Goldstein Photo Safaris / Kicheche Camps — HTTP 403
- wildlife-photography · Falmouth University — HTTP 403
- levantine-and-middle-eastern-cuisine · Beit Sitti — HTTP 403
- fish-and-seafood · Artisan Culinary School — HTTP 403
- surfing · Save The Waves on the Ericeira World Surfing Reserve — HTTP 403
- chef-at-sea · Dockwalk — yacht crew recruitment agencies in Palma — HTTP 202
- italian-cuisine-and-pasta · Emilia-Romagna, Piedmont, Lombardy, Veneto, Province of Trento, Tuscany, Marche and Lazio — HTTP 202
- sake-and-sommellerie-of-sake · 101-111 Kensington High Street — HTTP 403
- sake-and-sommellerie-of-sake · Japan House London is part of a global initiative led by the Japanese Ministry of Foreign Affairs — HTTP 403
- sake-and-sommellerie-of-sake · Japan House London is free and open to everyone — HTTP 403
- sake-and-sommellerie-of-sake · The Library hosts a permanent collection of hard-to-find Japanese books — HTTP 403



## Places we turned down, whose page did not answer

Informational, never escalated. A rejected place going offline is usually the reason it was rejected. What would matter here is the opposite — one coming back — and no status code can tell you that.

- chocolate-and-confectionery · Caracas, as a place on this page — URLError: <urlopen error timed out>
- coffee-and-barista · Yirgacheffe / Addis Ababa, as a place on this page — HTTP 403
- coffee-and-barista · Coffee Craft Academy — URLError: <urlopen error [Errno -2] Name or service not known>
- mixology-and-bartending · Havana, as a place on this page — URLError: <urlopen error [Errno 111] Connection refused>
- mixology-and-bartending · European Bartender School New York — HTTP 403
- modern-new-technique-cuisine · Espai Sucre — URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: Hostname mismatch, certificate is not valid for 'espaisucre.com'. (_ssl.c:1011)>
- modern-new-technique-cuisine · Modernist Cuisine Lab (Nathan Myhrvold) — HTTP 403

## Claims with nothing to verify against

These resolve, and that is all we know: no `verify` strings, so the page could have replaced the course, the price and the dates and this would still pass. Adding two or three literal fragments from what we published is what turns an entry into something a machine can keep honest.

- hatha-and-vinyasa-yoga · Rishikesh · Parmarth School of Yoga (Parmarth Niketan Ashram)
- hatha-and-vinyasa-yoga · Rishikesh · Yoga Therapy: Diabetes (residential short course)
- hatha-and-vinyasa-yoga · Rishikesh · Sivananda Ashram (Divine Life Society)
- hatha-and-vinyasa-yoga · Rishikesh · Rishikesh Yog Peeth
- hatha-and-vinyasa-yoga · Rishikesh · Yoga Niketan Ashram
- hatha-and-vinyasa-yoga · Mysore · Indea Yoga
- hatha-and-vinyasa-yoga · Mysore · Sthalam 8 Ashtanga Yoga Vedanta Centre
- hatha-and-vinyasa-yoga · Ubud, Bali · Radiantly Alive
- hatha-and-vinyasa-yoga · Ubud, Bali · Ubud Yoga Centre
- hatha-and-vinyasa-yoga · Encinitas, California · Soul of Yoga
- ashtanga-yoga · Mysore (Gokulam) · Sharath Yoga Centre (SYC)
- ashtanga-yoga · Mysore (Gokulam) · K. Pattabhi Jois Ashtanga Yoga Shala (Saraswathi Jois)
- ashtanga-yoga · Mysore (Gokulam) · Sthalam 8 Ashtanga Yoga Vedanta Centre
- ashtanga-yoga · London · Astanga Yoga London (AYL)
- ashtanga-yoga · London · Yoga Place
- ashtanga-yoga · New York City · Ashtanga Yoga New York (Eddie Stern)
- vipassana-and-meditation · Igatpuri (Dhamma Giri) · Dhamma Giri - Vipassana International Academy
- vipassana-and-meditation · Igatpuri (Dhamma Giri) · Vipassana Research Institute (VRI)
- vipassana-and-meditation · Igatpuri (Dhamma Giri) · Dhamma Tapovana (long-course centre, Igatpuri)
- vipassana-and-meditation · Yangon · Mahasi Sasana Yeiktha Meditation Centre
- vipassana-and-meditation · Yangon · Chanmyay Yeiktha Meditation Centre
- vipassana-and-meditation · Yangon · International Meditation Centre (U Ba Khin tradition)
- vipassana-and-meditation · Chiang Mai · Wat Ram Poeng (Tapotaram) Northern Insight Meditation Centre
- vipassana-and-meditation · Chiang Mai · Wat Suan Dok (Monk Chat / meditation retreats)
- vipassana-and-meditation · Barre, Massachusetts · Barre Center for Buddhist Studies
- sound-healing · Kathmandu (Budhanilkantha) · Pragya Yoga School
- sound-healing · Kathmandu (Budhanilkantha) · 4 Days / 20 Hours Basic Level Singing Bowl Sound Healing Training
- sound-healing · Kathmandu (Budhanilkantha) · 1 Day / 5 Hour Singing Bowl & Gong Workshop
- sound-healing · Kathmandu / Pokhara · Himalayan Yoga Academy / Himalayan Yoga Nepal
- sound-healing · Kathmandu / Pokhara · Pokhara Yoga School and Retreat Center
- sound-healing · San Francisco / Bay Area · Globe Institute - Sound Healing Center (Sausalito)
- sound-healing · San Francisco / Bay Area · California Institute of Integral Studies (sound-related programs)
- sound-healing · England · The College of Sound Healing
- thai-massage · Chiang Mai · Old Medicine Hospital Thai Massage School Shivagakomarpaj (OMH)
- thai-massage · Chiang Mai · Introduction to Thai Massage
- thai-massage · Chiang Mai · One Day Drop-In Pass
- thai-massage · Chiang Mai · ITM - International Training Massage School
- thai-massage · Chiang Mai · Sunshine Massage School
- thai-massage · Chiang Mai · Chetawan (Wat Pho) Thai Traditional Massage School, Chiang Mai branch
- thai-massage · Bangkok · Wat Pho Thai Traditional Medical and Massage School (Watpo TTM)
- thai-massage · Bangkok · Chetawan Thai Traditional Massage School
- cold-exposure-wim-hof-method · Przesieka, Karkonosze Mountains · Wim Hof Method Academy
- cold-exposure-wim-hof-method · Przesieka, Karkonosze Mountains · WHM Travel Experience (mountain expedition)
- cold-exposure-wim-hof-method · Przesieka, Karkonosze Mountains · Wim Hof Method Travel
- cold-exposure-wim-hof-method · Amsterdam · Wim Hof Method Academy (HQ)
- cold-exposure-wim-hof-method · Amsterdam · Innerfire BV
- cold-exposure-wim-hof-method · Reykjavik & surrounds · Certified WHM Instructors Iceland (activities.wimhofmethod.com)
- freediving · Apnea Academy (Italy-based; instructor course held in the Mediterranean/Red Sea) · Apnea Academy (Umberto Pelizzari)
- freediving · The Italian Mediterranean · Y-40 Deep Joy (Montegrotto Terme)
- freediving · Dahab (Red Sea) · Freedive Dahab
- freediving · Dahab (Red Sea) · Dahab Freedivers
- freediving · Dahab (Red Sea) · Touchdown Freediving
- freediving · Dean's Blue Hole, Long Island · Vertical Blue (William Trubridge)
- freediving · Kalamata & the Mani · Kalamata Freedivers
- spearfishing · Antibes, Côte d'Azur · CREPS PACA (Antibes)
- spearfishing · Côte d'Azur (Cassis to Antibes) · FFESSM-affiliated pêche sous-marine clubs (Côte d'Azur)
- spearfishing · Côte d'Azur (Cassis to Antibes) · Estérel Sea School
- spearfishing · Kona, Big Island · Kona Freedivers
- spearfishing · Kona, Big Island · Top Shot Spearfishing
- spearfishing · Cabo San Lucas / Sea of Cortez · Spearfishing Baja (Cabo San Lucas)

_313 in total._
