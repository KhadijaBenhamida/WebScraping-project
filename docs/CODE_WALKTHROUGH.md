# Code walkthrough: how the project was built, step by step

> New to the project? Watch the 24-minute video first: [video/Hidden_API_Finder_explained.mp4](video/Hidden_API_Finder_explained.mp4) (subtitles in the .srt next to it), with its written version [EXPLAIN_FROM_ZERO.md](EXPLAIN_FROM_ZERO.md).

Read this page first. It tells the story of the project in order (the 18 "Parts" you can see in `git log`),
then sends you to the chapter that explains the code of each step line by line.

| Chapter | What it explains | Files |
|---|---|---|
| [A. Foundations](walkthrough/A_foundations.md) | settings, the robots.txt gate, polite downloading, the needle, bot-wall detection, hints, code snippets, report | `config.py` `legal.py` `fetch.py` `needle.py` `blocks.py` `hints.py` `snippet.py` `report.py` |
| [B. The layers](walkthrough/B_layers.md) | L1 HTML, L2 embedded JSON, L3 hidden API, L4 replay | `l1_html.py` `l2_embedded.py` `l3_network.py` `l4_replay.py` |
| [C. Triage, doors, CLI](walkthrough/C_triage_doors_cli.md) | the brain that runs the layers, official doors, terms reader, batch, command line | `triage.py` `doors.py` `terms.py` `batch.py` `cli.py` |
| [D. Demo, interface, tests, Docker](walkthrough/D_demo_ui_tests_docker.md) | the local shop, the web interface, the test suite, the live campaign, Docker, CI | `demo/` `tests/` `benchmark/` `Dockerfile` `.github/` |

## The idea in one paragraph

You want one value from a web page (a price, a headline). There are several ways to get it, from cheap to heavy.
A normal scraper picks one and hard-codes it. This project **tries them in order, cheapest first, and stops at the first
that works**, after first checking that robots.txt allows it. It also stops when the site says no (robots, captcha, login).
After a stop it looks for the door the site opened itself (an RSS feed). The output is the value, the evidence, and a script.

## The ladder (keep this picture in your head)

```
L0  robots.txt allows it?          legal.py          no  -> STOP (refused)
L1  value in the raw HTML?         l1_html.py        yes -> done (one request)
L2  value in embedded JSON?        l2_embedded.py    yes -> done
L3  a hidden API gives it?         l3_network.py     yes -> done (browser used once, then plain requests)
L4  only a browser can get it      l4_replay.py      last resort
after a stop: official door        doors.py          the publisher's own RSS feed
```

## The 18 steps (parts), in the order they were built

Each step added one capability and its tests, and was committed on its own. This is the story to tell.

| Part | What was added | Why it came at that moment | Chapter |
|---|---|---|---|
| 1 | Project skeleton | folders, package, pytest, so every later step has a place | D |
| 2 | Legal gate (robots.txt) and settings | the first rule: ask permission before anything, so it is built before any downloading | A |
| 3 | Needle matching, layer 1 (HTML), layer 2 (embedded JSON) | the two cheapest layers, needing no browser | A, B |
| 4 | Triage pipeline, report, CLI | glue: run the layers in order and print a verdict | C |
| 5 | Offline benchmark and GitHub Actions | proof that works on every push, without internet | D |
| 6 | Layer 3: hidden API from the browser network log | the hard, interesting layer: watch what the page loads | B |
| 7 | Layer 4: replay, browser layers wired into the triage | call the found API without a browser | B, C |
| 8 | Local demo shop, live demo | a safe place to test everything, nobody harmed | D |
| 9 | Visual demo page | something to show instead of a terminal | D |
| 10 | Audit fixes | robots wildcards, API robots check, no cookies in replay, interface hardening | A, B, D |
| 11-13 | Presentation guide, second audit, guide to test real sites | fixes confirmed on real pages | D |
| 14 | Live campaign on 75 real URLs | prove it on the real web, not only the local shop | D |
| 15 | Version 0.2: ready-to-run scripts, bot-wall detection, batch mode, `apifinder` command | usable by someone else | A, C |
| 16 | Version 0.3: safe clicks, login wall, key mode, cents, terms reader, Chrome and Edge in CI | the old limits solved the legal way | B, C |
| 17 | Version 0.4: official doors, presentation interface | the answer to the NYTimes captcha: stop, then use the feed | C, D |
| 18 | Calmer interface, Dockerfile and compose, CI docker job, the 7-minute deck | grading requirements: presentation and Docker | D |

## Six rules the code enforces (say these to the professor)

1. **Ask first**: robots.txt is read before any page (`legal.py`).
2. **Be honest**: a real User-Agent with the project address (`config.py`).
3. **No login, no cookies**: nothing is typed, no cookie is copied (`l3_network.py`, `l4_replay.py`).
4. **A captcha is a no**: detected in `blocks.py`, never solved, requested once.
5. **Read only**: GET requests, and at most 3 safe clicks (`l3_network.py`).
6. **Be gentle**: a pause between requests, a budget of requests (`fetch.py`, `config.py`).

## How to study this (suggested order, about 3 evenings)

1. Evening 1: this page, then chapter A. Run the small commands shown at the end of each file section.
2. Evening 2: chapter B and C. Trace one run: `python -m finder http://127.0.0.1:8800/p/hidden --needle 1499 --browser`
   (start the shop first with `python -m demo.shop`).
3. Evening 3: chapter D, then rehearse the 7-minute talk with [PRESENTATION_7MIN.md](PRESENTATION_7MIN.md).

Tip: every chapter ends each file with "Questions the professor may ask". Read those out loud.
