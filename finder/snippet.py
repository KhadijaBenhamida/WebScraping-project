"""Turn a verdict into code you can paste: the tool does not only say WHICH layer, it hands over the working recipe.

python_code() returns a short, complete Python script (requests + BeautifulSoup) for the layer that was found.
curl_command() returns the same call for a terminal (API layers only).
The scripts contain NO cookie and NO token: only the User-Agent and the headers the API was proven to need.
Every script is tested by running it against a local server (tests/test_snippet.py), never only by reading it.
"""
import re

from . import config

_DIG = '''
def dig(data, path):
    """Follow a path like 'props.pageProps.product.variants[1].price' inside parsed JSON."""
    for key in re.findall(r"[^.\\[\\]]+", path):
        data = data[int(key)] if isinstance(data, list) else data[key]
    return data
'''


def _header_block(extra: dict | None) -> str:
    headers = {"User-Agent": config.USER_AGENT, **(extra or {})}
    inner = ",\n".join(f"    {name!r}: {value!r}" for name, value in headers.items())
    return f"HEADERS = {{\n{inner},\n}}"


def _l1(url, selector, matches, attribute) -> str:
    read = f'element.get({attribute!r})' if attribute else "element.get_text(strip=True)"
    many = (f"# the selector matches {matches} elements: this loops over all of them\n"
            f"for element in soup.select({selector!r}):\n    print({read})") if matches > 1 else (
        f"element = soup.select_one({selector!r})\nprint({read})")
    return (f"import requests\nfrom bs4 import BeautifulSoup\n\nURL = {url!r}\n{_header_block(None)}\n\n"
            f"html = requests.get(URL, headers=HEADERS, timeout={config.TIMEOUT}).content\n"
            f'soup = BeautifulSoup(html, "lxml")\n{many}\n')


def _l2(url, source, path) -> str | None:
    head = (f"import json\nimport re\n\nimport requests\nfrom bs4 import BeautifulSoup\n{_DIG}\nURL = {url!r}\n"
            f"{_header_block(None)}\n\nhtml = requests.get(URL, headers=HEADERS, timeout={config.TIMEOUT}).content\n"
            f'soup = BeautifulSoup(html, "lxml")\n')
    if source.startswith("window."):
        name = source[len("window."):]
        return head + (f"text = soup.decode()\nstart = text.index({name!r}) + len({name!r})\n"
                       f'start = text.index("=", start) + 1\n'
                       f"data, _ = json.JSONDecoder().raw_decode(text[start:].lstrip())\n"
                       f"print(dig(data, {path!r}))\n")
    if source.startswith("var "):                     # var / let / const NAME = [...] or {...}
        pattern = r"\b(?:var|let|const)\s+" + re.escape(source[len("var "):]) + r"\s*=\s*"
        return head + (f"text = soup.decode()\n"
                       f'found = re.search(r"{pattern}", text)    # where the variable starts\n'
                       f"data, _ = json.JSONDecoder().raw_decode(text, found.end())    # read only its value\n"
                       f"print(dig(data, {path!r}))\n")
    if source.startswith("script#"):
        return head + (f"script = soup.find('script', id={source[len('script#'):]!r})\n"
                       f"print(dig(json.loads(script.string), {path!r}))\n")
    if source.startswith("script[") and source.endswith("]"):
        kind = source[len("script["):-1]
        return head + (f"for script in soup.find_all('script', type={kind!r}):    # a page can hold several blocks\n"
                       f"    try:\n        print(dig(json.loads(script.string), {path!r}))\n        break\n"
                       f"    except (KeyError, IndexError, TypeError, ValueError):\n        continue\n")
    return None


def _api(url, headers, method, post_data, path) -> str:
    call = (f"requests.get(URL, headers=HEADERS, timeout={config.TIMEOUT})" if method == "GET" else
            f"requests.post(URL, headers=HEADERS, data={post_data or ''!r}, timeout={config.TIMEOUT})")
    if not path:                                       # not JSON (an HTML fragment, plain text): read the text
        return (f"import requests\nfrom bs4 import BeautifulSoup\n\nURL = {url!r}\n{_header_block(headers)}\n\n"
                f"response = {call}\nresponse.raise_for_status()\n"
                f"# this API answers with text / an HTML fragment, not JSON: parse it like a page\n"
                f'soup = BeautifulSoup(response.text, "lxml")\nprint(soup.get_text(" ", strip=True))\n')
    tail = f"print(dig(response.json(), {path!r}))\n"
    return (f"import re\n\nimport requests\n{_DIG}\nURL = {url!r}\n{_header_block(headers)}\n\n"
            f"response = {call}\nresponse.raise_for_status()\n{tail}")


def python_code(layer: str, url: str, *, selector: str = "", matches: int = 0, attribute: str = "",
                source: str = "", path: str = "", endpoint: str | None = None, headers: dict | None = None,
                method: str = "GET", post_data: str | None = None) -> str | None:
    if layer == "L1" and selector:
        return _l1(url, selector, matches, attribute)
    if layer == "L2" and source and path:
        return _l2(url, source, path)
    if layer == "api_direct":
        return _api(url, {}, "GET", None, path)
    if layer in ("L3", "L3_post") and endpoint:
        return _api(endpoint, headers or {}, method, post_data, path)
    return None


def _quote(text: str) -> str:
    return "'" + str(text).replace("'", "'\\''") + "'"


def curl_command(url: str, headers: dict | None = None, method: str = "GET", post_data: str | None = None) -> str:
    parts = ["curl -s"]
    if method != "GET":
        parts.append(f"-X {method}")
    for name, value in {"User-Agent": config.USER_AGENT, **(headers or {})}.items():
        parts.append(f"-H {_quote(f'{name}: {value}')}")
    if method != "GET" and post_data:
        parts.append(f"--data-raw {_quote(post_data)}")
    parts.append(_quote(url))
    return " ".join(parts)
