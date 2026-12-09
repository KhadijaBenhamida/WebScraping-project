# Live test, round 4: the former limits and production sites (2026-12-08, version 0.3)

Rows 125-179 of `live_sites.csv`: clicks, field names, login walls, terms of use, and about 50 real production sites.
Rows 1-124 are in [live_results.md](live_results.md). Production sites that refuse or block are the expected, honest outcome.

55 URLs, 7 scored: **7 as expected**, 0 different. 142 HTTP requests in total (browser page loads count as 1).

By kind: 4 practice sandboxes and test APIs, 51 real production sites or APIs (of which 11 ended as refused / blocked / login wall).

| # | URL | needle | expected | got | ok | code | req | s | detail |
|---|---|---|---|---|---|---|---|---|---|
| 125 | https://www.scrapethissite.com/pages/ajax-javascript/ | Spotlight | L3|L4 | L3 | yes | ok | 5 | 22 | Headers needed besides the User-Agent: none |
| 126 | https://www.scrapethissite.com/pages/ajax-javascript/ | Spotlight | not_found|L4 | not_found | yes | - | 3 | 29 | 4 API call(s) recorded in edge, none contains the value. |
| 127 | https://api.github.com/repos/psf/requests/releases/latest | tag_name | api_direct | api_direct | yes | ok | 2 | 6 | tag_name = 'v2.34.2' |
| 128 | https://pokeapi.co/api/v2/pokemon/ditto | abilities | api_direct | api_direct | yes | ok | 2 | 6 | past_abilities[0].abilities = '[...] (1 item(s))' |
| 129 | https://jsonplaceholder.typicode.com/posts/1 | userId | api_direct | api_direct | yes | ok | 2 | 6 | userId = 1 |
| 130 | https://github.com/settings/profile | Public profile | login_wall|refused | refused | yes | - | 1 | 1 | Stopped: disallowed by robots.txt. |
| 131 | https://github.com/login | Sign in | L1|refused | L1 | yes | ok | 2 | 6 | CSS selector: title |
| 132 | https://en.wikipedia.org/wiki/Python_(programming_language) | Guido van Rossum | ? | L1 | ? | ok | 3 | 12 | terms: unread \| CSS selector: table#mwDA > tbody > tr > td.infobox-data > a (it selects 18 elements: a list, or a repeated blo |
| 133 | https://github.com/psf/requests | A simple, yet elegant, HTTP  | ? | L1 | ? | ok | 6 | 20 | terms: silent \| CSS selector: title |
| 134 | https://www.python.org/ | Python is a programming lang | ? | L1 | ? | ok | 4 | 10 | terms: silent \| CSS selector: div.introduction > p |
| 135 | https://www.bbc.com/news | BBC News | ? | L1 | ? | ok | 4 | 11 | terms: mentions \| CSS selector: head > title |
| 136 | https://developer.mozilla.org/en-US/ | MDN | ? | L1 | ? | ok | 8 | 16 | terms: silent \| CSS selector: head > title |
| 137 | http://quotes.toscrape.com/ | process of our thinking | ? | L1 | ? | ok | 2 | 7 | terms: no_link \| CSS selector: div.container > div.row > div.col-md-8 > div.quote > span.text (it selects 10 elements: a list,  |
| 138 | https://www.lemonde.fr/ | Le Monde | ? | L1 | ? | ok | 4 | 22 | terms: unread \| CSS selector: title |
| 139 | https://www.service-public.fr/ | service-public | ? | L1 | ? | ok | 6 | 14 | terms: silent \| CSS selector: head > meta (it selects 22 elements: a list, or a repeated block) |
| 140 | https://www.europarl.europa.eu/portal/en | European Parliament | ? | L1 | ? | ok | 4 | 11 | terms: silent \| CSS selector: title |
| 141 | https://www.esilv.fr/ | ESILV | ? | L1 | ? | ok | 2 | 6 | CSS selector: title |
| 142 | https://www.sorbonne-universite.fr/ | Sorbonne | ? | L1 | ? | ok | 2 | 6 | CSS selector: title |
| 143 | https://www.mit.edu/ | Massachusetts Institute of T | ? | L1 | ? | ok | 2 | 6 | CSS selector: title |
| 144 | https://www.ox.ac.uk/ | Oxford | ? | refused | ? | - | 1 | 4 | Stopped: robots.txt answered 403: refusing to be safe. |
| 145 | https://home.cern/ | CERN | ? | L1 | ? | ok | 2 | 6 | CSS selector: title |
| 146 | https://www.nasa.gov/ | NASA | ? | L1 | ? | ok | 2 | 6 | CSS selector: title |
| 147 | https://www.archives.gov/ | National Archives | ? | L1 | ? | ok | 2 | 14 | CSS selector: title |
| 148 | https://www.louvre.fr/ | Louvre | ? | L1 | ? | ok | 2 | 8 | CSS selector: title |
| 149 | https://www.bnf.fr/fr | Bibliothèque nationale de Fr | ? | L1 | ? | ok | 2 | 7 | CSS selector: h1.titre |
| 150 | https://www.insee.fr/fr/accueil | Insee | ? | error | ? | - | 2 | 3 | The page answered 500. |
| 151 | https://www.legifrance.gouv.fr/ | Légifrance | ? | blocked | ? | - | 2 | 7 | The answer (403) looks like: Cloudflare challenge. |
| 152 | https://www.francetvinfo.fr/ | franceinfo | ? | L1 | ? | ok | 4 | 17 | CSS selector: title |
| 153 | https://www.lefigaro.fr/ | Le Figaro | ? | L1 | ? | ok | 2 | 8 | CSS selector: head > title |
| 154 | https://www.liberation.fr/ | Libération | ? | blocked | ? | - | 2 | 4 | The answer (403) looks like: captcha. |
| 155 | https://www.fnac.com/ | Fnac | ? | refused | ? | - | 1 | 1 | Stopped: robots.txt answered 403: refusing to be safe. |
| 156 | https://www.decathlon.fr/ | Decathlon | ? | L1 | ? | ok | 2 | 7 | CSS selector: head > title |
| 157 | https://www.leroymerlin.fr/ | Leroy Merlin | ? | blocked | ? | - | 2 | 3 | The answer (403) looks like: captcha. |
| 158 | https://www.boulanger.com/ | Boulanger | ? | refused | ? | - | 1 | 1 | Stopped: robots.txt answered 400: refusing to be safe. |
| 159 | https://www.ebay.com/ | eBay | ? | error | ? | - | 2 | 3 | The page answered 403. A challenge or block is a signal to stop, not to bypass. |
| 160 | https://www.etsy.com/ | Etsy | ? | blocked | ? | - | 2 | 3 | The answer (403) looks like: captcha. |
| 161 | https://www.zalando.fr/ | Zalando | ? | refused | ? | - | 1 | 12 | Stopped: robots.txt answered 403: refusing to be safe. |
| 162 | https://www.amazon.fr/ | Amazon | ? | error | ? | - | 2 | 3 | The page answered 202. |
| 163 | https://www.cdiscount.com/ | Cdiscount | ? | refused | ? | - | 1 | 1 | Stopped: robots.txt answered 403: refusing to be safe. |
| 164 | https://www.vinted.fr/ | Vinted | ? | L1 | ? | ok | 2 | 7 | CSS selector: title |
| 165 | https://www.carrefour.fr/ | Carrefour | ? | L1 | ? | ok | 2 | 6 | CSS selector: title |
| 166 | https://www.apple.com/fr/ | Apple | ? | L1 | ? | ok | 2 | 6 | CSS selector: title |
| 167 | https://store.steampowered.com/ | Steam | ? | L1 | ? | ok | 2 | 8 | CSS selector: title |
| 168 | https://www.openstreetmap.org/ | OpenStreetMap | ? | L1 | ? | ok | 2 | 6 | CSS selector: head > title |
| 169 | https://archive.org/ | Internet Archive | ? | L1 | ? | ok | 2 | 13 | CSS selector: title |
| 170 | https://www.gutenberg.org/ | Project Gutenberg | ? | L1 | ? | ok | 2 | 7 | CSS selector: title |
| 171 | https://arxiv.org/ | arXiv | ? | L1 | ? | ok | 2 | 19 | CSS selector: title |
| 172 | https://www.nature.com/ | Nature | ? | L1 | ? | ok | 10 | 20 | CSS selector: head > title |
| 173 | https://pubmed.ncbi.nlm.nih.gov/ | PubMed | ? | refused | ? | - | 1 | 1 | Stopped: robots.txt answered 403: refusing to be safe. |
| 174 | https://www.who.int/ | World Health Organization | ? | L1 | ? | ok | 2 | 6 | CSS selector: title |
| 175 | https://www.un.org/en/ | United Nations | ? | L1 | ? | ok | 2 | 15 | CSS selector: title |
| 176 | https://www.cnil.fr/ | CNIL | ? | L1 | ? | ok | 4 | 8 | CSS selector: title |
| 177 | https://www.economie.gouv.fr/ | Ministère | ? | L1 | ? | ok | 2 | 6 | CSS selector: div.fr-header__body-row > div.fr-header__brand.fr-enlarge-link > div.fr-header__service > a > p. |
| 178 | https://www.thesouledstore.com/ | Souled Store | ? | L1 | ? | ok | 2 | 7 | CSS selector: title |
| 179 | https://www.ikea.com/fr/fr/ | IKEA | ? | L1 | ? | ok | 2 | 8 | CSS selector: title |

## Round 5 (version 0.4): official doors after a stop

Run with `--doors`. A stop on the page stays a stop; the tool then looks for the feed or API the publisher offers.

| # | URL | needle | expected | got | ok | code | req | s | detail |
|---|---|---|---|---|---|---|---|---|---|
| 180 | https://www.nytimes.com/ | Trump | official_feed|blocked | official_feed | yes | ok | 4 | 8 | title: Trump Insists Putin Wants Peace. Europe Isn’t  -> https://www.nytimes.com/2026/12/09/world/europe/europ |
| 181 | https://www.google.com/search?q=web+scraping | web scraping | refused | refused | yes | - | 1 | 0 | Stopped: disallowed by robots.txt. |
| 182 | https://lobste.rs/ | Lobsters | refused|official_feed | refused | yes | - | 2 | 1 | Stopped: disallowed by robots.txt. |
| 183 | https://www.lemonde.fr/ | Monde | L1|official_feed|blocked | L1 | yes | ok | 2 | 6 | CSS selector: title |
| 184 | https://www.bbc.com/news | BBC | L1|official_feed | L1 | yes | ok | 2 | 5 | CSS selector: head > title |

