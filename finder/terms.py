"""Read the terms of use for the human: find the page, find the sentences that talk about automated access.

robots.txt is the site's rule for robots. The terms of use are the site's rule for everyone, and they are what a
lawyer reads. The tool cannot give legal advice, but it can do the boring part: locate the terms page, read it (only if
robots.txt allows it) and quote the sentences about scraping, crawling, bots and automated access, marking the ones
that forbid it. A human then decides. Languages: English and French keywords (the course context), easy to extend.
"""
import re
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

_LINK_WORDS = ("terms of use", "terms of service", "terms and conditions", "terms & conditions", "conditions of use",
               "user agreement", "acceptable use", "legal notice", "terms", "tos", "conditions générales",
               "conditions generales", "cgu", "cgv", "mentions légales", "mentions legales",
               "conditions d'utilisation", "conditions d’utilisation")
_LINK_HREF = re.compile(r"(terms|tos|conditions|cgu|cgv|legal|mentions-legales|user-agreement|acceptable-use)", re.I)
_TOPIC = re.compile(
    r"(scrap(?:e|er|ers|ing)\b|crawl|spider|\brobots?\b|\bbots?\b|data[- ]mining|harvest|"
    r"automated\s+(?:means|access|tool|collection|data|process|system|software|quer|retriev|extract|scrap|device)|"
    r"automatic(?:ally)?\s+(?:access|collect|extract|retriev|download)|data extraction|"
    r"extract(?:ing|ion)?\s+(?:of\s+)?(?:data|content|information)|machine[- ]readable|"
    r"extraction automatique|collecte automatis|accès automatis|outil automatis|aspirat|moissonn|"
    r"robot d'indexation|exploration de donn)", re.I)
_FORBID = re.compile(r"(\bnot\b|prohibit|forbid|unauthori[sz]ed|without (?:our |the |prior |express |written )|"
                     r"\bno\b|interdit|interdiction|ne pas|sans (?:l'|autorisation|accord)|n'est pas autoris|"
                     r"est strictement|verboten|may not|must not|shall not|cannot|can't)", re.I)
_API = re.compile(r"\bapi\b|developer|développeur|open data|données ouvertes", re.I)
MAX_BYTES = 600_000


@dataclass
class TermsReport:
    url: str = ""
    verdict: str = "unread"          # prohibits | mentions | silent | unread
    sentences: list[str] = field(default_factory=list)
    note: str = ""


def find_terms_links(html: str, base_url: str) -> list[str]:
    """Up to 3 links to a terms-of-use page, best first. Reads only the HTML we already have (no request)."""
    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:
        return []
    scored: list[tuple[int, str]] = []
    for link in soup.find_all("a", href=True):
        text = " ".join(link.get_text(" ", strip=True).lower().split())
        href = link["href"].strip()
        if href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        score = 0
        for rank, word in enumerate(_LINK_WORDS):
            if text == word or (len(word) > 4 and word in text):
                score = 100 - rank
                break
        if not score and _LINK_HREF.search(urlsplit(href).path):
            score = 10
        if score and len(text) <= 80:
            url = urljoin(base_url, href).split("#")[0]
            if urlsplit(url).scheme in ("http", "https") and all(url != u for _, u in scored):
                scored.append((score, url))
    scored.sort(key=lambda pair: -pair[0])
    return [url for _, url in scored[:3]]


def analyze_terms(text: str, url: str = "") -> TermsReport:
    """Quote the sentences about automated access. 'prohibits' if one of them also contains a prohibition."""
    sentences = [" ".join(part.split()) for part in re.split(r"(?<=[.!?;])\s+|\n{2,}|\r?\n", text)]
    relevant = [s for s in sentences if 20 <= len(s) <= 600 and _TOPIC.search(s)]
    forbidding = [s for s in relevant if _FORBID.search(s)]
    api = [s for s in sentences if 20 <= len(s) <= 400 and _API.search(s) and _TOPIC.search(s)]
    chosen = (forbidding or relevant)[:4]
    if api and not forbidding:
        chosen = (chosen + api[:1])[:4]
    shown = [s if len(s) <= 260 else s[:257] + "..." for s in chosen]
    verdict = "prohibits" if forbidding else ("mentions" if relevant else "silent")
    return TermsReport(url, verdict, shown)


def visible_text(html: str) -> str:
    soup = BeautifulSoup(html[:MAX_BYTES], "lxml")
    for tag in soup(["script", "style", "noscript", "template", "nav", "header"]):
        tag.decompose()
    return soup.get_text("\n", strip=True)
