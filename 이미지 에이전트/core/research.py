"""레퍼런스 조사용 웹 검색 (무료).

- duckduckgo: 키 없이 동작 (기본)
- gemini   : Gemini 구글 검색 연동. 무료 키는 할당량이 0 이라 결제 등록 후에만 동작.
"""
import html
import re
import urllib.parse
import urllib.request

from . import config

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"


def _get(url: str, limit: int = 1_500_000) -> tuple[str, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "ko,en;q=0.8"})
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read(limit)
        return raw.decode(r.headers.get_content_charset() or "utf-8", "replace"), r.geturl()


def search_duckduckgo(query: str, max_results: int = 8) -> list[dict]:
    page, _ = _get("https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": query, "kl": "kr-kr"}))
    out = []
    blocks = re.split(r'<div class="result results_links', page)[1:]
    for b in blocks:
        m = re.search(r'class="result__a" href="([^"]+)"[^>]*>(.*?)</a>', b, re.S)
        if not m:
            continue
        href = html.unescape(m.group(1))
        q = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
        url = q.get("uddg", [href])[0]
        if "duckduckgo.com/y.js" in url:      # 광고
            continue
        sn = re.search(r'class="result__snippet"[^>]*>(.*?)</a>', b, re.S)
        out.append({
            "title": re.sub("<.*?>", "", html.unescape(m.group(2))).strip(),
            "url": url,
            "snippet": re.sub("<.*?>", "", html.unescape(sn.group(1))).strip() if sn else "",
        })
        if len(out) >= max_results:
            break
    return out


def _bing_url(href: str) -> str:
    """bing.com/ck/a?...&u=a1<base64url> 형태의 이동 주소를 실제 주소로."""
    import base64
    q = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
    u = (q.get("u") or [""])[0]
    if u.startswith("a1"):
        b = u[2:] + "=" * (-len(u[2:]) % 4)
        try:
            return base64.urlsafe_b64decode(b).decode("utf-8", "replace")
        except Exception:
            pass
    return href


def search_bing(query: str, max_results: int = 8) -> list[dict]:
    page, _ = _get("https://www.bing.com/search?" + urllib.parse.urlencode({"q": query, "setlang": "ko"}))
    out = []
    for m in re.finditer(r'<li class="b_algo".*?<h2[^>]*><a[^>]+href="([^"]+)"[^>]*>(.*?)</a>(.*?)</li>', page, re.S):
        url = _bing_url(html.unescape(m.group(1)))
        if not url.startswith("http") or "bing.com" in url:
            continue
        sn = re.search(r"<p[^>]*>(.*?)</p>", m.group(3), re.S)
        out.append({"title": re.sub("<.*?>", "", html.unescape(m.group(2))).strip(), "url": url,
                    "snippet": re.sub("<.*?>", "", html.unescape(sn.group(1))).strip()[:200] if sn else ""})
        if len(out) >= max_results:
            break
    return out


def search_gemini(query: str, max_results: int = 8) -> list[dict]:
    from google import genai
    from google.genai import types
    client = genai.Client(api_key=config.GEMINI_API_KEY)
    r = client.models.generate_content(
        model=config.GEMINI_MODEL, contents=f"다음을 웹에서 찾아 관련 페이지를 알려줘: {query}",
        config=types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())]))
    gm = r.candidates[0].grounding_metadata if r.candidates else None
    out = []
    for ch in (gm.grounding_chunks or []) if gm else []:
        if ch.web:
            out.append({"title": ch.web.title or "", "url": ch.web.uri, "snippet": ""})
    return out[:max_results]


def web_search(query: str, max_results: int = 8) -> list[dict]:
    provider = config.get("SEARCH_PROVIDER", "duckduckgo").lower()
    if provider == "gemini" and config.GEMINI_API_KEY:
        try:
            res = search_gemini(query, max_results)
            if res:
                return res
        except Exception:
            pass  # 할당량 없음 등 → 무료 검색으로
    try:
        res = search_duckduckgo(query, max_results)
    except Exception:
        res = []
    if not res:  # DuckDuckGo 가 잠시 막으면(검색을 많이 한 날) Bing 으로
        try:
            res = search_bing(query, max_results)
        except Exception:
            res = []
    return res


def page_meta(url: str) -> dict:
    """페이지 제목·설명·대표 이미지(og:image)를 읽는다."""
    page, final = _get(url, 600_000)

    def meta(*names):
        for n in names:
            m = re.search(r'<meta[^>]+(?:property|name)=["\']' + re.escape(n) + r'["\'][^>]*content=["\']([^"\']+)', page, re.I) \
                or re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]*(?:property|name)=["\']' + re.escape(n) + r'["\']', page, re.I)
            if m:
                return html.unescape(m.group(1)).strip()
        return ""
    t = re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I)
    image = meta("og:image", "twitter:image")
    if image:
        image = urllib.parse.urljoin(final, image)
    return {
        "url": final,
        "title": meta("og:title") or (html.unescape(t.group(1)).strip() if t else ""),
        "description": meta("og:description", "description")[:300],
        "image": image,
        "site": urllib.parse.urlparse(final).netloc,
    }
