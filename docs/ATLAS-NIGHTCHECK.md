# Atlas night check

_2027-01-01 — 358 published claims re-read against the pages they came from, across 36 open crafts._

_21 open crafts and 231 claims skipped: not shown on the Atlas since 2026-12-27; set `shown` back in data/atlas-extra-sheets.json to read them again._

This file is written by `scripts/night-check.py`. It is **not a check** in the sense rule 10 means: no name, no visit, no judgement. It is a machine noticing that a page moved. Nothing here has been changed on the site — that is Arnaud's call, every time.

## Failing 3 nights or more — decide on these

Three nights is past a bad evening. Re-verify by hand and either re-date the entry or take it down. The Standard does not allow a third option: an entry that cannot be confirmed is not softened, it comes off.

**Only the server's own answer reaches this list** — a 404, a 410, or a page that no longer carries what we published. A request that never became a response is two sections down and is not a takedown: on 7 September 2026 this section held two entries and both were wrong, one a timeout on our own runner and one a certificate that did not match a hostname.

- **thai-cuisine · Bangkok Thai Cooking Academy** — https://bangkokthaicookingacademy.com/chef-courses/
  - page no longer says: Learn 1-6 weeks of professional authentic Thai cooking
- **nicoise-and-provencal-cuisine · La Fenière (Nadia Sammut)** — https://www.aubergelafeniere.com/
  - page no longer says: 165 € par personne; à La Fenière, avec Nadia Sammut
- **spanish-cuisine-tapas-and-rice · Valencia Club Cocina, at El Casal de La Fallera** — https://www.valenciaclubcocina.com/cursos-de-cocina/arroces-vieja-escuela/
  - page no longer says: Domingo 27 de diciembre
- **modern-new-technique-cuisine · as Victoria's oldest winegrowing region, the Yarra Valley has a long history of winemaking** — https://www.visityarravalley.com.au/see-and-do/wineries
  - page no longer says: as Victoria's oldest winegrowing region, the Yarra Valley has a long history of winemaking
- **sake-and-sommellerie-of-sake · Shukunegi is characterised by the crowded rows of over 100 houses built with plate walls made from ship planks** — https://www.visitsado.com/en/spot/detail0121/
  - page no longer says: Shukunegi is characterised by the crowded rows of over 100 houses built with plate walls made from ship planks

## Gone tonight — the server says the page does not exist

A 404 or a 410 on the first evening, which is the one failure worth waking up for: the others are counted and wait for the third night.

_none._

## We could not reach these — as much about us as about them

Timed out, no DNS, or the connection was refused. Nothing came back, so there is nothing here about the school: the runner's own network fails this way, and has. Never escalated, never a reason to take an entry down. Open one in a browser — that is the only thing that settles it.

- french-pastry-and-patisserie · Escola de Pastisseria del Gremi de Barcelona (EPGB) — 1 night — URLError: <urlopen error timed out>
  - https://www.escoladepastisseria.cat/xef-de-pastisseria/
- bread-and-boulangerie · Kruste&Krume (Vienna workshops) — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://krusteundkrume.at/backworkshops/
- coffee-and-barista · African Coffee Campus — 30 nights — URLError: <urlopen error [Errno -2] Name or service not known>
  - https://africancoffeecampus.ambrellaluxurysafaris.com/
- coffee-and-barista · Genovese Coffee (SCA Barista Skills) — 1 night — URLError: <urlopen error timed out>
  - https://www.genovese.com.au/learn/
- mixology-and-bartending · Asociacion de Cantineros de Cuba (Cuban Bartenders Association) / Havana Club Rum Museum (Museo del Ron) — 87 nights — URLError: <urlopen error [Errno -2] Name or service not known>
  - https://cantineroscuba.org.cu/
- mixology-and-bartending · Cocktail-making workshop — 87 nights — URLError: <urlopen error [SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol (_ssl.c:1011)>
  - https://www.havanaclubmuseum.com/en/experiences/
- ayurvedic-cooking · Ayuskama Rishikesh — 1 night — URLError: <urlopen error [Errno 101] Network is unreachable>
  - https://ayuskamarishikesh.com/product/ayurveda-nutrition-cooking-course-1-week-rishikesh-india/
- nicoise-and-provencal-cuisine · Plate Full of Dreams (Suzanne Kay) — 1 night — URLError: <urlopen error [Errno 101] Network is unreachable>
  - https://platefullofdreams.com/caveau-kitchen-class/
- south-indian-cuisine · The Pimenta (Haritha Farms) — 1 night — URLError: <urlopen error timed out>
  - https://www.thepimenta.com/cooking
- spanish-cuisine-tapas-and-rice · Annie B's Spanish Kitchen — 1 night — URLError: <urlopen error timed out>
  - https://anniebspain.com/courses/spanish-cooking/
- modern-new-technique-cuisine · the birthplace of Victorian wine — 1 night, after 18 counted as failing by the older check — URLError: <urlopen error timed out>
  - https://wineyarravalley.com.au/
- modern-new-technique-cuisine · 170-year legacy — 1 night, after 18 counted as failing by the older check — URLError: <urlopen error timed out>
  - https://wineyarravalley.com.au/
- modern-new-technique-cuisine · Over eighty wineries span the Yarra Valley — 1 night, after 18 counted as failing by the older check — URLError: <urlopen error timed out>
  - https://wineyarravalley.com.au/
- modern-new-technique-cuisine · Category: Literature Member since: 2008 — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://www.unesco.org/en/creative-cities/melbourne
- modern-new-technique-cuisine · As a Creative City of Literature, Melbourne — 2 nights — RemoteDisconnected: Remote end closed connection without response
  - https://www.unesco.org/en/creative-cities/melbourne
- modern-new-technique-cuisine · Artisanal talavera of Puebla and Tlaxcala — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://ich.unesco.org/en/RL/artisanal-talavera-of-puebla-and-tlaxcala-mexico-and-ceramics-of-talavera-de-la-reina-and-el-puente-del-arzobispo-spain-01462
- modern-new-technique-cuisine · Inscribed in 2019 — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://ich.unesco.org/en/RL/artisanal-talavera-of-puebla-and-tlaxcala-mexico-and-ceramics-of-talavera-de-la-reina-and-el-puente-del-arzobispo-spain-01462
- modern-new-technique-cuisine · on the Representative List of the Intangible Cultural Heritage of Humanity — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://ich.unesco.org/en/RL/artisanal-talavera-of-puebla-and-tlaxcala-mexico-and-ceramics-of-talavera-de-la-reina-and-el-puente-del-arzobispo-spain-01462
- thai-cuisine · Inscribed in 2024 — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://ich.unesco.org/en/RL/tomyum-kung-01879
- thai-cuisine · on the Representative List of the Intangible Cultural Heritage of Humanity — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://ich.unesco.org/en/RL/tomyum-kung-01879
- thai-cuisine · Tomyum Kung is a traditional prawn soup from Thailand. The prawns are boiled with herbs, including lemongrass, kaffir lime leaves, galangal root and shallots — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://ich.unesco.org/en/RL/tomyum-kung-01879
- thai-cuisine · The dish originated among the Buddhist riverside communities in the Central Plains of Thailand — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://ich.unesco.org/en/RL/tomyum-kung-01879
- thai-cuisine · Ratchaprasong shopping district — 1 night — URLError: <urlopen error [Errno 101] Network is unreachable>
  - https://www.tatnews.org/2017/06/visitors-bangkok-invited-take-shrine-culture-walk-ratchaprasong/
- thai-cuisine · discover eight revered Hindu shrines — 1 night — URLError: <urlopen error [Errno 101] Network is unreachable>
  - https://www.tatnews.org/2017/06/visitors-bangkok-invited-take-shrine-culture-walk-ratchaprasong/
- thai-cuisine · The Erawan Shrine, built in 1958 — 1 night — URLError: <urlopen error [Errno 101] Network is unreachable>
  - https://www.tatnews.org/2017/06/visitors-bangkok-invited-take-shrine-culture-walk-ratchaprasong/
- thai-cuisine · people circle the shrine for luck and leave offerings of incense and candles — 1 night — URLError: <urlopen error [Errno 101] Network is unreachable>
  - https://www.tatnews.org/2017/06/visitors-bangkok-invited-take-shrine-culture-walk-ratchaprasong/
- thai-cuisine · Enjoying pride of place in front of the CentralWorld shopping complex, the much-loved elephant-headed god Ganesh is visited in the early hours of the morning by revellers and devotees who bring huge amounts of fruit, garlands, sesame cakes and milk — 1 night — URLError: <urlopen error [Errno 101] Network is unreachable>
  - https://www.tatnews.org/2014/11/eat-shop-love-pray-at-bangkoks-ratchaprasong/
- thai-cuisine · take the MRT Blue Line — 1 night — URLError: <urlopen error [Errno 101] Network is unreachable>
  - https://www.tatnews.org/2024/06/exploring-bangkoks-old-city-and-yaowarat-is-super-easy-with-mrt-blue-line/
- thai-cuisine · the Wat Mangkon MRT Station on Charoen Krung Road is in the heart of Chinatown — 1 night — URLError: <urlopen error [Errno 101] Network is unreachable>
  - https://www.tatnews.org/2024/06/exploring-bangkoks-old-city-and-yaowarat-is-super-easy-with-mrt-blue-line/
- thai-cuisine · street-side food including dim sum, noodles, omelettes and much more — 1 night — URLError: <urlopen error [Errno 101] Network is unreachable>
  - https://www.tatnews.org/2024/06/exploring-bangkoks-old-city-and-yaowarat-is-super-easy-with-mrt-blue-line/
- thai-cuisine · on offer during the evening. Yaowarat Road — 1 night — URLError: <urlopen error [Errno 101] Network is unreachable>
  - https://www.tatnews.org/2024/06/exploring-bangkoks-old-city-and-yaowarat-is-super-easy-with-mrt-blue-line/
- peruvian-cuisine · Inscribed in 2023 — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://ich.unesco.org/en/RL/practices-and-meanings-associated-with-the-preparation-and-consumption-of-ceviche-an-expression-of-peruvian-traditional-cuisine-01952
- peruvian-cuisine · on the Representative List of the Intangible Cultural Heritage of Humanity — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://ich.unesco.org/en/RL/practices-and-meanings-associated-with-the-preparation-and-consumption-of-ceviche-an-expression-of-peruvian-traditional-cuisine-01952
- peruvian-cuisine · prepared with raw fish marinated in lemon, seasoned with chili pepper and salt — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://ich.unesco.org/en/RL/practices-and-meanings-associated-with-the-preparation-and-consumption-of-ceviche-an-expression-of-peruvian-traditional-cuisine-01952
- peruvian-cuisine · The dish is consumed both on a daily basis and during festivities — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://ich.unesco.org/en/RL/practices-and-meanings-associated-with-the-preparation-and-consumption-of-ceviche-an-expression-of-peruvian-traditional-cuisine-01952
- peruvian-cuisine · the festivity of Saint Peter, patron saint of artisanal fishers — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://ich.unesco.org/en/RL/practices-and-meanings-associated-with-the-preparation-and-consumption-of-ceviche-an-expression-of-peruvian-traditional-cuisine-01952
- peruvian-cuisine · sold in traditional spaces such as cevicherías, where the work of traditional female cooks stands out — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://ich.unesco.org/en/RL/practices-and-meanings-associated-with-the-preparation-and-consumption-of-ceviche-an-expression-of-peruvian-traditional-cuisine-01952
- sake-and-sommellerie-of-sake · Inscribed in 2024 — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://ich.unesco.org/en/RL/traditional-knowledge-and-skills-of-sake-making-with-koji-mold-in-japan-01977
- sake-and-sommellerie-of-sake · on the Representative List of the Intangible Cultural Heritage of Humanity — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://ich.unesco.org/en/RL/traditional-knowledge-and-skills-of-sake-making-with-koji-mold-in-japan-01977
- sake-and-sommellerie-of-sake · Chief sake makers, called — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://ich.unesco.org/en/RL/traditional-knowledge-and-skills-of-sake-making-with-koji-mold-in-japan-01977
- sake-and-sommellerie-of-sake · Sake-making is transmitted through apprenticeships — 1 night — RemoteDisconnected: Remote end closed connection without response
  - https://ich.unesco.org/en/RL/traditional-knowledge-and-skills-of-sake-making-with-koji-mold-in-japan-01977

## Their certificate does not match — an editorial call, not a death

The server answered; its certificate is issued for another name, so a visitor meets a full-page browser warning before they meet the school. The door is open and the sign on it is broken. Whether an entry can stand behind a wall a reader has to click through is a judgement with a name on it, and it is not this script's.

- **peruvian-cuisine · Le Cordon Bleu Perú** — 36 nights — https://cursoslibrespec.ilcb.edu.pe/diploma-en-gastronomia-peruana/
  - URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate (_ssl.c:1011)>
- **wine-and-sommellerie · the Union des Grands Crus de Bordeaux on its members and En Primeur Week** — 54 nights — https://www.ugcb.net/en
  - URLError: <urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: Hostname mismatch, certificate is not valid for 'www.ugcb.net'. (_ssl.c:1011)>

## Back to normal

- new-basque-cuisine · Aiala — Karlos Arguiñano Eskola (Zarautz)

## Unreadable, not gone

These answered with a 401, 403, 429 or 451 — a firewall refusing a script, not a school that closed. Never escalated, because a check that cries wolf gets muted. If one matters, open it in a browser; that is the only way to know.

- sailing-and-yachtmaster · Hamble Point Sailing School — HTTP 403
- thai-cuisine · Thaifoodmaster (Three Trees Doi Saket) — HTTP 403
- wine-and-sommellerie · Université de Bordeaux DUAD (oenology) — HTTP 403
- wine-and-sommellerie · UC Davis Department of Viticulture & Enology — HTTP 403
- mixology-and-bartending · European Bartender School London — HTTP 403
- levantine-and-middle-eastern-cuisine · Beit Sitti — HTTP 403
- fish-and-seafood · Artisan Culinary School — HTTP 403
- gelato-and-ice-cream · CAST Alimenti — HTTP 403
- italian-cuisine-and-pasta · Emilia-Romagna, Piedmont, Lombardy, Veneto, Province of Trento, Tuscany, Marche and Lazio — HTTP 202
- sake-and-sommellerie-of-sake · 101-111 Kensington High Street — HTTP 403
- sake-and-sommellerie-of-sake · Japan House London is part of a global initiative led by the Japanese Ministry of Foreign Affairs — HTTP 403
- sake-and-sommellerie-of-sake · Japan House London is free and open to everyone — HTTP 403
- sake-and-sommellerie-of-sake · The Library hosts a permanent collection of hard-to-find Japanese books — HTTP 403



## Places we turned down, whose page did not answer

Informational, never escalated. A rejected place going offline is usually the reason it was rejected. What would matter here is the opposite — one coming back — and no status code can tell you that.

- italian-cuisine-and-pasta · Forlimpopoli (Emilia-Romagna), as a place on this page — HTTP 403
- coffee-and-barista · Yirgacheffe / Addis Ababa, as a place on this page — HTTP 403
- coffee-and-barista · Coffee Craft Academy — URLError: <urlopen error [Errno -2] Name or service not known>
- mixology-and-bartending · Havana, as a place on this page — URLError: <urlopen error [Errno -2] Name or service not known>
- mixology-and-bartending · European Bartender School New York — HTTP 403
- modern-new-technique-cuisine · Espai Sucre — URLError: <urlopen error timed out>
- modern-new-technique-cuisine · Disfrutar — URLError: <urlopen error timed out>
- modern-new-technique-cuisine · Modernist Cuisine Lab (Nathan Myhrvold) — HTTP 403

## Claims with nothing to verify against

These resolve, and that is all we know: no `verify` strings, so the page could have replaced the course, the price and the dates and this would still pass. Adding two or three literal fragments from what we published is what turns an entry into something a machine can keep honest.

- sailing-and-yachtmaster · Cowes, Isle of Wight (The Solent) · UKSA (United Kingdom Sailing Academy), Cowes
- sailing-and-yachtmaster · Cowes, Isle of Wight (The Solent) · RYA Day Skipper Practical
- sailing-and-yachtmaster · Cowes, Isle of Wight (The Solent) · RYA Day Skipper Shorebased Theory
- sailing-and-yachtmaster · The Solent (Cowes & Hamble) · Solent Boat Training
- sailing-and-yachtmaster · The Solent (Cowes & Hamble) · Commodore Yachting, Gosport
- sailing-and-yachtmaster · Auckland · Auckland Sailing School
- sailing-and-yachtmaster · Tortola (Nanny Cay) · Horizon Sailing School
- sailing-and-yachtmaster · Tortola (Nanny Cay) · Rob Swain Sailing School
- french-pastry-and-patisserie · Paris · FERRANDI Paris
- french-pastry-and-patisserie · Paris · Introduction to the Fundamentals of French Pastry
- french-pastry-and-patisserie · Paris · Le Cordon Bleu Paris
- french-pastry-and-patisserie · Paris · École Bellouet Conseil
- french-pastry-and-patisserie · Paris · École Lenôtre
- french-pastry-and-patisserie · Tain-l'Hermitage / Lyon · L'École Valrhona
- french-pastry-and-patisserie · Tain-l'Hermitage / Lyon · École Nationale Supérieure de la Pâtisserie (ENSP, Yssingeaux)
- french-pastry-and-patisserie · Tain-l'Hermitage / Lyon · Institut Paul Bocuse
- french-pastry-and-patisserie · Tokyo / Osaka · Tsuji Culinary Institute (Osaka)
- french-pastry-and-patisserie · New York City · Institute of Culinary Education (ICE)
- bread-and-boulangerie · Paris · École de Boulangerie et de Pâtisserie de Paris (EBP)
- bread-and-boulangerie · Paris · Fondamentaux Short Course (Boulangerie)
- bread-and-boulangerie · Paris · Traditional Breadbaking and Freshly Baked Pastries
- bread-and-boulangerie · Paris · Le Cordon Bleu Paris
- bread-and-boulangerie · San Francisco / Bay Area · San Francisco Baking Institute (SFBI)
- bread-and-boulangerie · San Francisco / Bay Area · Tartine Manufactory
- bread-and-boulangerie · San Francisco / Bay Area · Acme Bread Company
- bread-and-boulangerie · Copenhagen · Meyers Madhus
- bread-and-boulangerie · Vienna · Joseph Brot (apprenticeship scene)
- chocolate-and-confectionery · Tain-l'Hermitage · L'École Valrhona (via École Chocolat residential program)
- chocolate-and-confectionery · Tain-l'Hermitage · Professional Chocolatier Program (online)
- chocolate-and-confectionery · Tain-l'Hermitage · Cité du Chocolat Valrhona Workshop
- chocolate-and-confectionery · Brussels / Wieze · Callebaut Chocolate Academy (Wieze)
- chocolate-and-confectionery · Tain-l'Hermitage · L'École Valrhona
- chocolate-and-confectionery · Tain-l'Hermitage · Cité du Chocolat Valrhona (workshops)
- chocolate-and-confectionery · Paris · Callebaut Chocolate Academy Paris
- chocolate-and-confectionery · Paris · École Bellouet Conseil
- chocolate-and-confectionery · Las Vegas · Melissa Coppel Chocolate & Pastry School
- classical-french-cuisine · Paris · Le Cordon Bleu Paris
- classical-french-cuisine · Paris · FERRANDI Paris
- classical-french-cuisine · Paris · École Ducasse
- classical-french-cuisine · Hyde Park, New York · The Culinary Institute of America (CIA)
- italian-cuisine-and-pasta · Bologna · La Vecchia Scuola Bolognese (VSB)
- italian-cuisine-and-pasta · Bologna · One-Day Fresh Pasta Class
- italian-cuisine-and-pasta · Bologna · La Vecchia Scuola Bolognese (Alessandra Spisni)
- italian-cuisine-and-pasta · Colorno (Parma) · ALMA — La Scuola Internazionale di Cucina Italiana
- new-basque-cuisine · San Sebastián (Donostia) · Basque Culinary Center
- new-basque-cuisine · San Sebastián (Donostia) · Pintxos & Gilda Workshop (enthusiasts)
- new-basque-cuisine · San Sebastián (Donostia) · Online Gastronomy Courses
- new-basque-cuisine · San Sebastián (Donostia) · Escuela de Cocina Luis Irizar
- new-basque-cuisine · San Sebastián (Donostia) · Aiala — Karlos Arguiñano Eskola (Zarautz)
- sushi-and-washoku · Tokyo · Tokyo Sushi Academy
- sushi-and-washoku · Tokyo (Tsukiji / Toyosu) · Tsuji Culinary Institute (Tokyo)
- sushi-and-washoku · Osaka · Tsuji Culinary Institute (Abeno, Tsujicho Group)
- sushi-and-washoku · Osaka · Osaka Cooking College
- sushi-and-washoku · Kyoto · Kyoto Culinary Art College (Taiwa Gakuen)
- sushi-and-washoku · Kyoto · Haru Cooking Class
- sushi-and-washoku · Los Angeles (Torrance) · Sushi Chef Institute
- thai-cuisine · Bangkok · Le Cordon Bleu Dusit Culinary School
- oaxacan-and-mexican-cuisine · Oaxaca · Seasons of My Heart (Susana Trilling)
- oaxacan-and-mexican-cuisine · Oaxaca · One-day masterclass / Wednesday class
- oaxacan-and-mexican-cuisine · Oaxaca · Casa Crespo Cooking Classes

_142 in total._
