# Live test on real websites (2026-12-08)

124 URLs, 115 scored: **115 as expected**, 0 different. 259 HTTP requests in total (browser page loads count as 1).

Round 4 (version 0.3: clicks, field names, login walls, terms, 40 production sites) is in [live_results_v0.3.md](live_results_v0.3.md).

| # | URL | needle | expected | got | ok | code | req | s | detail |
|---|---|---|---|---|---|---|---|---|---|
| 1 | http://books.toscrape.com/ | £51.77 | L1 | L1 | yes | ok | 2 | 6 | CSS selector: ol.row > li.col-xs-6.col-sm-4.col-md-3 > article.product_pod > div.product_price > p.price_color |
| 2 | http://books.toscrape.com/ | A Light in the Attic | L1 | L1 | yes | ok | 2 | 5 | CSS selector: li.col-xs-6.col-sm-4.col-md-3 > article.product_pod > div.image_container > a > img.thumbnail (i |
| 3 | http://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.ht | 51.77 | L1 | L1 | yes | ok | 2 | 4 | CSS selector: p.price_color |
| 4 | http://quotes.toscrape.com/ | process of our thinking | L1 | L1 | yes | ok | 2 | 5 | CSS selector: div.container > div.row > div.col-md-8 > div.quote > span.text (it selects 10 elements: a list,  |
| 5 | http://quotes.toscrape.com/ | It is our choices, Harry | L1 | L1 | yes | ok | 2 | 4 | CSS selector: div.container > div.row > div.col-md-8 > div.quote > span.text (it selects 10 elements: a list,  |
| 6 | http://quotes.toscrape.com/tableful/ | process of our thinking | L1 | L1 | yes | ok | 2 | 4 | CSS selector: body > div.container > table > tr > td (it selects 24 elements: a list, or a repeated block) |
| 7 | http://quotes.toscrape.com/js/ | process of our thinking | L2 | L2 | yes | - | 2 | 2 | 1 match(es) in script text. First: ...01cThe world as we have created it is a process of our thinking. It cann |
| 8 | http://quotes.toscrape.com/js-delayed/ | process of our thinking | L2 | L2 | yes | - | 2 | 2 | 1 match(es) in script text. First: ...01cThe world as we have created it is a process of our thinking. It cann |
| 9 | http://quotes.toscrape.com/scroll | process of our thinking | L3 | L3 | yes | ok | 5 | 17 | Headers needed besides the User-Agent: none |
| 10 | https://quotes.toscrape.com/api/quotes?page=1 | process of our thinking | api_direct | api_direct | yes | ok | 2 | 5 | quotes[0].text = '“The world as we have created it is a process of our thinking. It cannot be changed without  |
| 11 | http://quotes.toscrape.com/ | zzzqqqxxx | L3_L4 | L3_L4 | yes | - | 2 | 2 | Searched the HTML (text and attributes), 0 embedded JSON document(s) and the script text: no match. |
| 12 | http://quotes.toscrape.com/ | zzzqqqxxx | not_found | not_found | yes | - | 3 | 28 | 0 API call(s) recorded in edge, none contains the value. |
| 13 | https://www.scrapethissite.com/pages/simple/ | Andorra la Vella | L1 | L1 | yes | ok | 2 | 7 | CSS selector: div.container > div.row > div.col-md-4.country > div.country-info > span.country-capital (it sel |
| 14 | https://www.scrapethissite.com/pages/forms/ | Boston Bruins | L1 | L1 | yes | ok | 2 | 5 | CSS selector: section#hockey > div.container > table.table > tr.team > td.name (it selects 25 elements: a list |
| 15 | https://www.scrapethissite.com/pages/ajax-javascript/ | Spotlight | ? | not_found | ? | - | 3 | 28 | 4 API call(s) recorded in edge, none contains the value. |
| 16 | https://webscraper.io/test-sites/e-commerce/static | Computers | L1 | L1 | yes | ok | 2 | 6 | CSS selector: ul#side-menu > li.nav-item > a.category-link.nav-link > span (it selects 2 elements: a list, or  |
| 17 | https://webscraper.io/test-sites/scroll/x | Computers | refused | refused | yes | - | 1 | 0 | Stopped: disallowed by robots.txt. |
| 18 | https://webscraper.io/test-sites/pagination/?page=2 | Computers | refused | refused | yes | - | 1 | 0 | Stopped: disallowed by robots.txt. |
| 19 | https://hacker-news.firebaseio.com/v0/item/8863.json | My YC app: Dropbox | api_direct | api_direct | yes | ok | 2 | 6 | title = 'My YC app: Dropbox - Throw away your USB drive' |
| 20 | https://hacker-news.firebaseio.com/v0/item/8863 | My YC app: Dropbox | refused | refused | yes | - | 1 | 0 | Stopped: disallowed by robots.txt. |
| 21 | https://jsonplaceholder.typicode.com/posts/1 | sunt aut facere | api_direct | api_direct | yes | ok | 2 | 5 | title = 'sunt aut facere repellat provident occaecati excepturi optio reprehenderit' |
| 22 | https://pokeapi.co/api/v2/pokemon/ditto | limber | api_direct | api_direct | yes | ok | 2 | 9 | abilities[0].ability.name = 'limber' |
| 23 | https://httpbin.org/json | Sample Slide Show | api_direct | api_direct | yes | ok | 2 | 7 | slideshow.title = 'Sample Slide Show' |
| 24 | https://httpbin.org/deny | YOU SHOULDNT BE HERE | refused | refused | yes | - | 1 | 0 | Stopped: disallowed by robots.txt. |
| 25 | https://api.github.com/repos/psf/requests | psf/requests | api_direct|error | api_direct | yes | ok | 2 | 7 | keys_url = 'https://api.github.com/repos/psf/requests/keys{/key_id}' |
| 26 | https://openlibrary.org/search.json?q=the+hobbit&limit=1 | Tolkien | refused | refused | yes | - | 1 | 41 | Stopped: disallowed by robots.txt. |
| 27 | https://openlibrary.org/works/OL45804W.json | Fantastic | api_direct|refused | api_direct | yes | ok | 2 | 11 | description = "The main character of Fantastic Mr. Fox is an extremely clever anthropomorphized fox named Mr.  |
| 28 | https://restcountries.com/v3.1/name/france?fields=name | France | refused | refused | yes | - | 3 | 6 | Stopped: the page redirects to https://files-03.restcountries.com/countries.00/legacy.json?fields=name, which  |
| 29 | https://example.com/ | Example Domain | L1 | L1 | yes | ok | 2 | 6 | CSS selector: title |
| 30 | https://www.python.org/ | Python is a programming lang | L1 | L1 | yes | ok | 2 | 6 | CSS selector: div.introduction > p |
| 31 | http://www.python.org/ | Python is a programming lang | L1 | L1 | yes | ok | 4 | 8 | CSS selector: div.introduction > p |
| 32 | https://news.ycombinator.com/item?id=8863 | My YC app: Dropbox | ? | L1 | ? | ok | 2 | 35 | CSS selector: title |
| 33 | https://en.wikipedia.org/wiki/Python_(programming_language) | Guido van Rossum | ? | L1 | ? | ok | 2 | 8 | CSS selector: table#mwDA > tbody > tr > td.infobox-data > a (it selects 18 elements: a list, or a repeated blo |
| 34 | https://en.wikipedia.org/wiki/Special:Search?search=einstein | Einstein | refused | refused | yes | - | 1 | 0 | Stopped: disallowed by robots.txt. |
| 35 | http://httpbin.org/redirect-to?url=https://example.com/ | Example Domain | L1 | L1 | yes | ok | 4 | 8 | CSS selector: title |
| 36 | http://httpbin.org/redirect-to?url=https://www.google.com/search?q=x | Google | error | error | yes | - | 2 | 2 | The page answered 403. A challenge or block is a signal to stop, not to bypass. |
| 37 | https://www.google.com/search?q=web+scraping | web scraping | refused | refused | yes | - | 1 | 1 | Stopped: disallowed by robots.txt. |
| 38 | https://www.facebook.com/ | Facebook | refused | refused | yes | - | 1 | 1 | Stopped: disallowed by robots.txt. |
| 39 | https://www.linkedin.com/jobs/search/?keywords=python | python | refused | refused | yes | - | 1 | 10 | Stopped: disallowed by robots.txt. |
| 40 | https://www.reddit.com/r/python/ | python | refused | refused | yes | - | 1 | 1 | Stopped: disallowed by robots.txt. |
| 41 | https://www.instagram.com/ | Instagram | refused | refused | yes | - | 1 | 1 | Stopped: disallowed by robots.txt. |
| 42 | https://github.com/search?q=requests | requests | refused | refused | yes | - | 1 | 1 | Stopped: disallowed by robots.txt. |
| 43 | https://www.imdb.com/find/?q=matrix | matrix | refused | refused | yes | - | 1 | 1 | Stopped: disallowed by robots.txt. |
| 44 | https://www.amazon.com/gp/cart/view.html | cart | refused | refused | yes | - | 1 | 1 | Stopped: disallowed by robots.txt. |
| 45 | https://www.thesouledstore.com/product/solids-inkstone-oversized-polos | 1499 | L3|L4|not_found | L3 | yes | ok | 5 | 24 | Headers needed besides the User-Agent: none |
| 46 | https://www.ikea.com/fr/fr/search/?q=chaise | chaise | refused | refused | yes | - | 1 | 1 | Stopped: disallowed by robots.txt. |
| 47 | https://sik.search.blue.cdtapps.com/fr/fr/search-result-page?q=chaise& | Chaise | api_direct | api_direct | yes | ok | 2 | 12 | searchResultPage.relatedSearches[8].text = 'chaise de bureau' |
| 48 | https://world.openfoodfacts.org/api/v2/product/3017624010701.json | Nutella | refused | refused | yes | - | 1 | 1 | Stopped: disallowed by robots.txt. |
| 49 | https://world.openfoodfacts.org/product/3017624010701 | Nutella | L1 | L1 | yes | ok | 5 | 12 | CSS selector: title |
| 50 | https://pypi.org/project/requests/ | Python HTTP for Humans | L1 | L1 | yes | ok | 2 | 7 | CSS selector: p.project-header__summary |
| 51 | https://docs.python.org/3/library/json.html | JSON encoder and decoder | L1 | L1 | yes | ok | 2 | 6 | CSS selector: title |
| 52 | https://developer.mozilla.org/en-US/docs/Web/HTTP/Status/404 | 404 Not Found | L1 | L1 | yes | ok | 4 | 9 | CSS selector: head > title |
| 53 | https://react.dev/ | The library for web and nati | L1 | L1 | yes | ok | 2 | 6 | CSS selector: p.text-4xl.font-display.max-w-lg |
| 54 | https://www.gutenberg.org/ebooks/1342 | Pride and Prejudice | L1 | L1 | yes | ok | 2 | 12 | CSS selector: title |
| 55 | https://xkcd.com/1/ | Barrel - Part 1 | L1 | L1 | yes | ok | 2 | 6 | CSS selector: title |
| 56 | https://xkcd.com/1/info.0.json | Barrel - Part 1 | api_direct | api_direct | yes | ok | 2 | 5 | title = 'Barrel - Part 1' |
| 57 | https://api.open-meteo.com/v1/forecast?latitude=48.85&longitude=2.35&t | Europe/Paris | refused | refused | yes | - | 1 | 1 | Stopped: disallowed by robots.txt. |
| 58 | https://dog.ceo/api/breeds/image/random | success | api_direct|error | api_direct | yes | ok | 2 | 6 | status = 'success' |
| 59 | https://www.wikidata.org/wiki/Special:EntityData/Q42.json | Douglas Adams | api_direct | api_direct | yes | ok | 2 | 7 | entities.Q42.claims.P569[0].references[7].snaks.P1810[0].datavalue.value = 'Douglas Adams' |
| 60 | https://en.wikipedia.org/api/rest_v1/page/summary/Python_(programming_ | high-level | refused | refused | yes | - | 1 | 0 | Stopped: disallowed by robots.txt. |
| 61 | https://ja.wikipedia.org/wiki/日本 | 日本国 | L1 | L1 | yes | ok | 2 | 11 | CSS selector: table > tbody > tr > td > b (it selects 3 elements: a list, or a repeated block) |
| 62 | https://fr.wikipedia.org/wiki/Café | Café | L1 | L1 | yes | ok | 2 | 9 | CSS selector: title |
| 63 | https://www.data.gouv.fr/ | data.gouv.fr | L1 | L1 | yes | ok | 2 | 6 | CSS selector: title |
| 64 | https://nextjs.org/ | The React Framework | L1 | L1 | yes | ok | 2 | 6 | CSS selector: title |
| 65 | https://vuejs.org/ | The Progressive JavaScript F | L1 | L1 | yes | ok | 2 | 6 | CSS selector: head > title |
| 66 | https://angular.dev/ | web development framework | L1 | L1 | yes | ok | 2 | 6 | CSS selector: head > meta (it selects 20 elements: a list, or a repeated block) |
| 67 | https://www.npmjs.com/package/express | express | refused | refused | yes | - | 1 | 1 | Stopped: robots.txt answered 403: refusing to be safe. |
| 68 | https://httpbin.org/html | Herman Melville | L1 | L1 | yes | ok | 2 | 6 | CSS selector: h1 |
| 69 | https://httpbin.org/status/403 | blocked | error | error | yes | - | 2 | 2 | The page answered 403. A challenge or block is a signal to stop, not to bypass. |
| 70 | https://httpbin.org/status/429 | blocked | error | error | yes | - | 2 | 2 | The page answered 429. A challenge or block is a signal to stop, not to bypass. |
| 71 | https://httpbin.org/redirect/3 | httpbin.org | api_direct | api_direct | yes | ok | 8 | 12 | url = 'https://httpbin.org/get' |
| 72 | https://httpbin.org/gzip | ApiFinder | api_direct | api_direct | yes | ok | 2 | 5 | headers.User-Agent = 'Mozilla/5.0 (compatible; ApiFinder/0.2.0; +https://github.com/KhadijaBenhamida/WebScrapi |
| 73 | https://httpbin.org/encoding/utf8 | Markus Kuhn | L1 | L1 | yes | ok | 2 | 6 | CSS selector: pre |
| 74 | http://httpbin.org/cookies/set?token=abc | abc | api_direct | api_direct | yes | ok | 4 | 7 | cookies.token = 'abc' |
| 75 | https://example.com/ | This domain is for use | L1 | L1 | yes | ok | 2 | 6 | CSS selector: p |
| 76 | https://www.gnu.org/licenses/gpl-3.0.html | GNU GENERAL PUBLIC LICENSE | L1 | L1 | yes | ok | 2 | 9 | CSS selector: title |
| 77 | https://www.rfc-editor.org/rfc/rfc9309 | Robots Exclusion Protocol | L1 | L1 | yes | ok | 4 | 9 | CSS selector: head > title |
| 78 | https://go.dev/ | Build simple | ? | L1 | ? | ok | 2 | 6 | CSS selector: h1 |
| 79 | https://www.rust-lang.org/ | A language empowering everyo | L1 | L1 | yes | ok | 4 | 9 | CSS selector: h2.mt4.mb0.f2 |
| 80 | https://docs.djangoproject.com/en/5.0/intro/tutorial01/ | Writing your first Django ap | L1 | L1 | yes | ok | 2 | 10 | CSS selector: title |
| 81 | https://flask.palletsprojects.com/en/stable/ | Welcome to Flask | L1 | L1 | yes | ok | 2 | 6 | CSS selector: title |
| 82 | https://lobste.rs/ | Lobsters | refused | refused | yes | - | 1 | 1 | Stopped: disallowed by robots.txt. |
| 83 | https://www.bbc.com/news | BBC News | ? | L1 | ? | ok | 2 | 7 | CSS selector: head > title |
| 84 | https://www.theguardian.com/international | The Guardian | refused | refused | yes | - | 1 | 1 | Stopped: robots.txt answered 403: refusing to be safe. |
| 85 | https://www.lemonde.fr/ | Le Monde | ? | L1 | ? | ok | 2 | 9 | CSS selector: title |
| 86 | https://www.nytimes.com/ | New York Times | blocked | blocked | yes | - | 2 | 4 | The answer (403) looks like: captcha. |
| 87 | https://european-union.europa.eu/index_en | European Union | ? | L1 | ? | ok | 2 | 6 | CSS selector: title |
| 88 | https://www.service-public.fr/ | service-public | ? | L1 | ? | ok | 4 | 15 | CSS selector: head > meta (it selects 22 elements: a list, or a repeated block) |
| 89 | https://github.com/psf/requests | A simple, yet elegant, HTTP  | L1 | L1 | yes | ok | 2 | 8 | CSS selector: title |
| 90 | http://github.com/psf/requests | A simple, yet elegant, HTTP  | L1 | L1 | yes | ok | 4 | 8 | CSS selector: title |
| 91 | https://stackoverflow.com/questions/231767/what-does-the-yield-keyword | What does the yield keyword  | refused | refused | yes | - | 1 | 1 | Stopped: robots.txt answered 418: refusing to be safe. |
| 92 | https://ar.wikipedia.org/wiki/مصر | مصر | L1 | L1 | yes | ok | 2 | 13 | CSS selector: title |
| 93 | https://ru.wikipedia.org/wiki/Москва | Москва | L1 | L1 | yes | ok | 2 | 11 | CSS selector: title |
| 94 | https://docs.python.org/3/library/json.html#json.dumps | json.dumps | L1 | L1 | yes | ok | 2 | 10 | CSS selector: dd > p > a.reference.internal > code.xref.py.py-func > span.pre (it selects 3 elements: a list,  |
| 95 | https://www.scrapingcourse.com/ecommerce/ | Ecommerce Test Site | refused | refused | yes | - | 1 | 1 | Stopped: disallowed by robots.txt. |
| 96 | https://www.scrapingcourse.com/infinite-scrolling | Chaz Kangeroo Hoodie | L1 | L1 | yes | ok | 2 | 6 | CSS selector: div#product-grid > div.product-item.flex.flex-col > a > div.product-info.self-start.text-left >  |
| 97 | https://www.scrapingcourse.com/javascript-rendering | Chaz Kangeroo Hoodie | L3 | L3 | yes | ok | 5 | 18 | Headers needed besides the User-Agent: none |
| 98 | https://www.scrapingcourse.com/cloudflare-challenge | Cloudflare | blocked | blocked | yes | - | 2 | 2 | The answer (403) looks like: Cloudflare challenge. |
| 99 | https://sandbox.oxylabs.io/products | Nintendo | refused|L1 | L1 | yes | ok | 2 | 7 | CSS selector: li.css-k2iy1w.eyah4m90 > a |
| 100 | https://the-internet.herokuapp.com/tables | Conway | L1 | L1 | yes | ok | 2 | 6 | CSS selector: table#table1 > tbody > tr > td (it selects 24 elements: a list, or a repeated block) |
| 101 | https://the-internet.herokuapp.com/dynamic_loading/2 | Hello World! | L2 | L2 | yes | - | 2 | 2 | 1 match(es) in script text. First: ...iv id='finish' style='display:none'><h4>Hello World!</h4></div>") $('#fi |
| 102 | https://the-internet.herokuapp.com/status_codes/404 | Not Found | error | error | yes | - | 2 | 2 | The page answered 404. |
| 103 | https://fakestoreapi.com/products/1 | Fjallraven | api_direct|refused|error | api_direct | yes | ok | 2 | 6 | title = 'Fjallraven - Foldsack No. 1 Backpack, Fits 15 Laptops' |
| 104 | https://dummyjson.com/products/1 | Mascara | api_direct|refused|error | api_direct | yes | ok | 2 | 12 | thumbnail = 'https://cdn.dummyjson.com/product-images/beauty/essence-mascara-lash-princess/thumbnail.webp' |
| 105 | https://api.agify.io/?name=michael | michael | api_direct|refused|error | refused | yes | - | 1 | 1 | Stopped: disallowed by robots.txt. |
| 106 | https://api.zippopotam.us/us/90210 | Beverly Hills | api_direct|refused|error | api_direct | yes | ok | 2 | 20 | places[0].place name = 'Beverly Hills' |
| 107 | https://worldtimeapi.org/api/timezone/Europe/Paris | Europe/Paris | refused|api_direct | refused | yes | - | 1 | 4 | Stopped: robots.txt could not be read (SSLError): refusing to be safe. |
| 108 | https://date.nager.at/api/v3/PublicHolidays/2025/FR | Jour de l'An | api_direct|refused|error | refused | yes | - | 1 | 2 | Stopped: disallowed by robots.txt. |
| 109 | https://swapi.dev/api/people/1/ | Luke Skywalker | refused | refused | yes | - | 1 | 1 | Stopped: robots.txt answered 403: refusing to be safe. |
| 110 | https://rickandmortyapi.com/api/character/1 | Rick Sanchez | api_direct|refused|error | api_direct | yes | ok | 2 | 6 | name = 'Rick Sanchez' |
| 111 | https://api.artic.edu/api/v1/artworks/27992 | Grande Jatte | api_direct|refused|error | api_direct | yes | ok | 2 | 6 | data.exhibition_history = 'Paris, Maison Dorée, 1, rue Laffitte, VIIIème Exposition de peinture, May 15–June 1 |
| 112 | https://collectionapi.metmuseum.org/public/collection/v1/objects/43653 | Wheat Field with Cypresses | api_direct|refused|error | api_direct | yes | ok | 2 | 7 | title = 'Wheat Field with Cypresses' |
| 113 | https://api.crossref.org/works/10.1037/0003-066x.59.1.29 | hurts and heals | api_direct|refused|error | api_direct | yes | ok | 2 | 6 | message.title[0] = 'How the Mind Hurts and Heals the Body.' |
| 114 | https://geo.api.gouv.fr/communes?nom=Paris&limit=1 | Paris | api_direct|refused|error | api_direct | yes | ok | 2 | 10 | [0].nom = 'Parisot' |
| 115 | https://api-adresse.data.gouv.fr/search/?q=8+bd+du+port+Paris&limit=1 | Boulevard du Port | api_direct|refused|error | refused | yes | - | 1 | 1 | Stopped: disallowed by robots.txt. |
| 116 | https://www.data.gouv.fr/api/1/datasets/?q=velib&page_size=1 | velib | api_direct|refused|error | api_direct | yes | ok | 3 | 20 | data[0].page = 'https://www.data.gouv.fr/datasets/stations-velib' |
| 117 | https://api.github.com/repos/psf/requests/releases/latest | tag_name | not_found|api_direct|error | not_found | yes | - | 2 | 3 | The URL answers with JSON, but the needle is not in it. (The tool searches VALUES, not key names.) |
| 118 | http://example.org/ | Example Domain | L1 | L1 | yes | ok | 2 | 5 | CSS selector: title |
| 119 | https://www.iana.org/domains/reserved | Example domains | L1 | L1 | yes | ok | 2 | 20 | CSS selector: div#body > article.hemmed.sidenav > main > h2 (it selects 4 elements: a list, or a repeated bloc |
| 120 | https://www.w3.org/Protocols/rfc2616/rfc2616.html | Hypertext Transfer Protocol | L1 | L1 | yes | ok | 2 | 6 | CSS selector: title |
| 121 | https://httpbin.org/anything?page=2&limit=5 | anything | api_direct | api_direct | yes | ok | 2 | 6 | url = 'https://httpbin.org/anything?page=2&limit=5' |
| 122 | https://httpbin.org/delay/3 | httpbin.org | api_direct | api_direct | yes | ok | 2 | 11 | url = 'https://httpbin.org/delay/3' |
| 123 | https://httpbin.org/status/503 | busy | error | error | yes | - | 3 | 6 | The page answered 503. |
| 124 | https://nowsecure.nl/ | nowsecure | ? | L1 | ? | ok | 2 | 6 | CSS selector: title |
