# Live test on real websites (2026-12-08)

75 URLs, 72 scored: **72 as expected**, 0 different (one row is a slow-server timeout where refusing is the designed safe behaviour). 155 HTTP requests in total (browser page loads count as 1).

| # | URL | needle | expected | got | ok | req | s | detail |
|---|---|---|---|---|---|---|---|---|
| 1 | http://books.toscrape.com/ | £51.77 | L1 | L1 | yes | 2 | 3 | 1 match(es) in the HTML. First: <p.price_color> ...£51.77... |
| 2 | http://books.toscrape.com/ | A Light in the Attic | L1 | L1 | yes | 2 | 3 | 2 match(es) in the HTML. First: <img[alt]> ...A Light in the Attic... |
| 3 | http://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.ht | 51.77 | L1 | L1 | yes | 2 | 2 | 3 match(es) in the HTML. First: <p.price_color> ...£51.77... |
| 4 | http://quotes.toscrape.com/ | process of our thinking | L1 | L1 | yes | 2 | 2 | 1 match(es) in the HTML. First: <span.text> ...“The world as we have created it is a process of our thinking.  |
| 5 | http://quotes.toscrape.com/ | It is our choices, Harry | L1 | L1 | yes | 2 | 2 | 1 match(es) in the HTML. First: <span.text> ...“It is our choices, Harry, that show what we truly are, far mor |
| 6 | http://quotes.toscrape.com/tableful/ | process of our thinking | L1 | L1 | yes | 2 | 2 | 1 match(es) in the HTML. First: <td> ...“The world as we have created it is a process of our thinking. It cann |
| 7 | http://quotes.toscrape.com/js/ | process of our thinking | L2 | L2 | yes | 2 | 2 | 1 match(es) in script text. First: ...01cThe world as we have created it is a process of our thinking. It cann |
| 8 | http://quotes.toscrape.com/js-delayed/ | process of our thinking | L2 | L2 | yes | 2 | 2 | 1 match(es) in script text. First: ...01cThe world as we have created it is a process of our thinking. It cann |
| 9 | http://quotes.toscrape.com/scroll | process of our thinking | L3 | L3 | yes | 5 | 16 | Headers needed besides the User-Agent: none |
| 10 | https://quotes.toscrape.com/api/quotes?page=1 | process of our thinking | api_direct | api_direct | yes | 2 | 3 | quotes[0].text = '“The world as we have created it is a process of our thinking. It cannot be changed without  |
| 11 | http://quotes.toscrape.com/ | zzzqqqxxx | L3_L4 | L3_L4 | yes | 2 | 2 | Searched the HTML (text and attributes), 0 embedded JSON document(s) and the script text: no match. |
| 12 | http://quotes.toscrape.com/ | zzzqqqxxx | not_found | not_found | yes | 3 | 25 | 0 API call(s) recorded in edge, none contains the value. |
| 13 | https://www.scrapethissite.com/pages/simple/ | Andorra la Vella | L1 | L1 | yes | 2 | 4 | 1 match(es) in the HTML. First: <span.country-capital> ...Andorra la Vella... |
| 14 | https://www.scrapethissite.com/pages/forms/ | Boston Bruins | L1 | L1 | yes | 2 | 3 | 2 match(es) in the HTML. First: <td.name> ...Boston Bruins... |
| 15 | https://www.scrapethissite.com/pages/ajax-javascript/ | Spotlight | ? | not_found | ? | 3 | 26 | 4 API call(s) recorded in edge, none contains the value. |
| 16 | https://webscraper.io/test-sites/e-commerce/static | Computers | L1 | L1 | yes | 2 | 3 | 1 match(es) in the HTML. First: <span> ...Computers... |
| 17 | https://webscraper.io/test-sites/scroll/x | Computers | refused | refused | yes | 1 | 1 | Stopped: disallowed by robots.txt. |
| 18 | https://webscraper.io/test-sites/pagination/?page=2 | Computers | refused | refused | yes | 1 | 1 | Stopped: disallowed by robots.txt. |
| 19 | https://hacker-news.firebaseio.com/v0/item/8863.json | My YC app: Dropbox | api_direct | api_direct | yes | 2 | 3 | title = 'My YC app: Dropbox - Throw away your USB drive' |
| 20 | https://hacker-news.firebaseio.com/v0/item/8863 | My YC app: Dropbox | refused | refused | yes | 1 | 1 | Stopped: disallowed by robots.txt. |
| 21 | https://jsonplaceholder.typicode.com/posts/1 | sunt aut facere | api_direct | api_direct | yes | 2 | 3 | title = 'sunt aut facere repellat provident occaecati excepturi optio reprehenderit' |
| 22 | https://pokeapi.co/api/v2/pokemon/ditto | limber | api_direct | api_direct | yes | 2 | 3 | abilities[0].ability.name = 'limber' |
| 23 | https://httpbin.org/json | Sample Slide Show | api_direct | api_direct | yes | 2 | 4 | slideshow.title = 'Sample Slide Show' |
| 24 | https://httpbin.org/deny | YOU SHOULDNT BE HERE | refused | refused | yes | 1 | 1 | Stopped: disallowed by robots.txt. |
| 25 | https://api.github.com/repos/psf/requests | psf/requests | api_direct|error | api_direct | yes | 2 | 3 | keys_url = 'https://api.github.com/repos/psf/requests/keys{/key_id}' |
| 26 | https://openlibrary.org/search.json?q=the+hobbit&limit=1 | Tolkien | refused | refused | yes | 1 | 8 | Stopped: disallowed by robots.txt. |
| 27 | https://openlibrary.org/works/OL45804W.json | Fantastic | api_direct\|refused | refused | yes | 1 | 20 | Stopped: robots.txt could not be read (ConnectTimeout): refusing to be safe. |
| 28 | https://restcountries.com/v3.1/name/france?fields=name | France | refused | refused | yes | 3 | 5 | Stopped: the page redirects to https://files-03.restcountries.com/countries.00/legacy.json?fields=name, which  |
| 29 | https://example.com/ | Example Domain | L1 | L1 | yes | 2 | 3 | 1 match(es) in the HTML. First: <title> ...Example Domain... |
| 30 | https://www.python.org/ | Python is a programming lang | L1 | L1 | yes | 2 | 3 | 1 match(es) in the HTML. First: <p> ...Python is a programming language that lets you work quickly... |
| 31 | http://www.python.org/ | Python is a programming lang | L1 | L1 | yes | 4 | 5 | 1 match(es) in the HTML. First: <p> ...Python is a programming language that lets you work quickly... |
| 32 | https://news.ycombinator.com/item?id=8863 | My YC app: Dropbox | ? | L1 | ? | 2 | 32 | 2 match(es) in the HTML. First: <title> ...My YC app: Dropbox - Throw away your USB drive \| Hacker Ne... |
| 33 | https://en.wikipedia.org/wiki/Python_(programming_language) | Guido van Rossum | ? | L1 | ? | 2 | 4 | 11 match(es) in the HTML. First: <a> ...Guido van Rossum... |
| 34 | https://en.wikipedia.org/wiki/Special:Search?search=einstein | Einstein | refused | refused | yes | 1 | 1 | Stopped: disallowed by robots.txt. |
| 35 | http://httpbin.org/redirect-to?url=https://example.com/ | Example Domain | L1 | L1 | yes | 4 | 5 | 1 match(es) in the HTML. First: <title> ...Example Domain... |
| 36 | http://httpbin.org/redirect-to?url=https://www.google.com/search?q=x | Google | error | error | yes | 2 | 2 | The page answered 403. A challenge or block is a signal to stop, not to bypass. |
| 37 | https://www.google.com/search?q=web+scraping | web scraping | refused | refused | yes | 1 | 1 | Stopped: disallowed by robots.txt. |
| 38 | https://www.facebook.com/ | Facebook | refused | refused | yes | 1 | 1 | Stopped: disallowed by robots.txt. |
| 39 | https://www.linkedin.com/jobs/search/?keywords=python | python | refused | refused | yes | 1 | 1 | Stopped: disallowed by robots.txt. |
| 40 | https://www.reddit.com/r/python/ | python | refused | refused | yes | 1 | 2 | Stopped: disallowed by robots.txt. |
| 41 | https://www.instagram.com/ | Instagram | refused | refused | yes | 1 | 1 | Stopped: disallowed by robots.txt. |
| 42 | https://github.com/search?q=requests | requests | refused | refused | yes | 1 | 1 | Stopped: disallowed by robots.txt. |
| 43 | https://www.imdb.com/find/?q=matrix | matrix | refused | refused | yes | 1 | 1 | Stopped: disallowed by robots.txt. |
| 44 | https://www.amazon.com/gp/cart/view.html | cart | refused | refused | yes | 1 | 2 | Stopped: disallowed by robots.txt. |
| 45 | https://www.thesouledstore.com/product/solids-inkstone-oversized-polos | 1499 | L3|L4|not_found | L3 | yes | 5 | 20 | Headers needed besides the User-Agent: none |
| 46 | https://www.ikea.com/fr/fr/search/?q=chaise | chaise | refused | refused | yes | 1 | 1 | Stopped: disallowed by robots.txt. |
| 47 | https://sik.search.blue.cdtapps.com/fr/fr/search-result-page?q=chaise& | Chaise | api_direct | api_direct | yes | 2 | 4 | searchResultPage.relatedSearches[8].text = 'chaise de bureau' |
| 48 | https://world.openfoodfacts.org/api/v2/product/3017624010701.json | Nutella | refused | refused | yes | 1 | 1 | Stopped: disallowed by robots.txt. |
| 49 | https://world.openfoodfacts.org/product/3017624010701 | Nutella | L1 | L1 | yes | 4 | 5 | 4 match(es) in the HTML. First: <title> ...Nutella – Ferrero – 400.0 g... |
| 50 | https://pypi.org/project/requests/ | Python HTTP for Humans | L1 | L1 | yes | 2 | 3 | 1 match(es) in the HTML. First: <p.project-header__summary> ...Python HTTP for Humans.... |
| 51 | https://docs.python.org/3/library/json.html | JSON encoder and decoder | L1 | L1 | yes | 2 | 3 | 6 match(es) in the HTML. First: <title> ...json — JSON encoder and decoder — Python 3.15.2 documentation... |
| 52 | https://developer.mozilla.org/en-US/docs/Web/HTTP/Status/404 | 404 Not Found | L1 | L1 | yes | 4 | 5 | 8 match(es) in the HTML. First: <title> ...404 Not Found - HTTP \| MDN... |
| 53 | https://react.dev/ | The library for web and nati | L1 | L1 | yes | 2 | 3 | 1 match(es) in the HTML. First: <p.text-4xl.font-display.max-w-lg.md:max-w-full.py-1.text-center.text-secondar |
| 54 | https://www.gutenberg.org/ebooks/1342 | Pride and Prejudice | L1 | L1 | yes | 2 | 4 | 4 match(es) in the HTML. First: <title> ...Pride and Prejudice by Jane Austen \| Project Gutenberg... |
| 55 | https://xkcd.com/1/ | Barrel - Part 1 | L1 | L1 | yes | 2 | 3 | 2 match(es) in the HTML. First: <title> ...xkcd: Barrel - Part 1... |
| 56 | https://xkcd.com/1/info.0.json | Barrel - Part 1 | api_direct | api_direct | yes | 2 | 3 | title = 'Barrel - Part 1' |
| 57 | https://api.open-meteo.com/v1/forecast?latitude=48.85&longitude=2.35&t | Europe/Paris | refused | refused | yes | 1 | 1 | Stopped: disallowed by robots.txt. |
| 58 | https://dog.ceo/api/breeds/image/random | success | api_direct|error | api_direct | yes | 2 | 3 | status = 'success' |
| 59 | https://www.wikidata.org/wiki/Special:EntityData/Q42.json | Douglas Adams | api_direct | api_direct | yes | 2 | 4 | entities.Q42.claims.P569[0].references[7].snaks.P1810[0].datavalue.value = 'Douglas Adams' |
| 60 | https://en.wikipedia.org/api/rest_v1/page/summary/Python_(programming_ | high-level | refused | refused | yes | 1 | 1 | Stopped: disallowed by robots.txt. |
| 61 | https://ja.wikipedia.org/wiki/日本 | 日本国 | L1 | L1 | yes | 2 | 4 | 20 match(es) in the HTML. First: <b> ...日本国... |
| 62 | https://fr.wikipedia.org/wiki/Café | Café | L1 | L1 | yes | 2 | 4 | 20 match(es) in the HTML. First: <title> ...Café — Wikipédia... |
| 63 | https://www.data.gouv.fr/ | data.gouv.fr | L1 | L1 | yes | 2 | 4 | 20 match(es) in the HTML. First: <title> ...data.gouv.fr : Plateforme ouverte des données publiq... |
| 64 | https://nextjs.org/ | The React Framework | L1 | L1 | yes | 2 | 3 | 2 match(es) in the HTML. First: <title> ...Next.js by Vercel - The React Framework... |
| 65 | https://vuejs.org/ | The Progressive JavaScript F | L1 | L1 | yes | 2 | 3 | 2 match(es) in the HTML. First: <title> ...Vue.js - The Progressive JavaScript Framework \| Vue.js... |
| 66 | https://angular.dev/ | web development framework | L1 | L1 | yes | 2 | 3 | 3 match(es) in the HTML. First: <meta[content]> ...The web development framework for building modern apps.... |
| 67 | https://www.npmjs.com/package/express | express | refused | refused | yes | 1 | 1 | Stopped: robots.txt answered 403: refusing to be safe. |
| 68 | https://httpbin.org/html | Herman Melville | L1 | L1 | yes | 2 | 3 | 1 match(es) in the HTML. First: <h1> ...Herman Melville - Moby-Dick... |
| 69 | https://httpbin.org/status/403 | blocked | error | error | yes | 2 | 3 | The page answered 403. A challenge or block is a signal to stop, not to bypass. |
| 70 | https://httpbin.org/status/429 | blocked | error | error | yes | 2 | 3 | The page answered 429. A challenge or block is a signal to stop, not to bypass. |
| 71 | https://httpbin.org/redirect/3 | httpbin.org | api_direct | api_direct | yes | 8 | 10 | url = 'https://httpbin.org/get' |
| 72 | https://httpbin.org/gzip | ApiFinder | api_direct | api_direct | yes | 2 | 3 | headers.User-Agent = 'Mozilla/5.0 (compatible; ApiFinder/0.1; educational use)' |
| 73 | https://httpbin.org/encoding/utf8 | Markus Kuhn | L1 | L1 | yes | 2 | 4 | 1 match(es) in the HTML. First: <pre> ...e ‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾‾ Markus Kuhn [ˈmaʳkʊs kuːn]... |
| 74 | http://httpbin.org/cookies/set?token=abc | abc | api_direct | api_direct | yes | 4 | 4 | cookies.token = 'abc' |
| 75 | https://example.com/ | This domain is for use | L1 | L1 | yes | 2 | 3 | 1 match(es) in the HTML. First: <p> ...This domain is for use in documentation examples without needi... |
