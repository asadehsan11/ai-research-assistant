"""Free web search for the Researcher. Records every source it returns."""
import html
import re
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import httpx
from crewai.tools import BaseTool
from ddgs import DDGS
from pydantic import BaseModel, Field, PrivateAttr

from src.llm import get_setting

# Tried in order. These free engines sometimes refuse automated requests, so Wikipedia's
# official search API is the backup. None of them needs an API key, but Wikipedia only
# accepts programs that give contact details, so it is skipped until WIKIPEDIA_CONTACT is set.
ENGINES = ["duckduckgo", "yahoo"]
WIKIPEDIA_API = "https://en.wikipedia.org/w/api.php"
RESULTS_PER_SEARCH = 5
PAGES_TO_READ = 2
PAGE_CHARS = 1800
MIN_PAGE_CHARS = 300  # Shorter text is usually an error or "request blocked" page.
MAX_SEARCHES = 3
RETRY_WAIT_SEC = 5


def search_wikipedia(query, contact):
    """Full-text search through Wikipedia's official API."""
    response = httpx.get(
        WIKIPEDIA_API,
        params={
            "action": "query",
            "list": "search",
            "srsearch": query,
            "srlimit": RESULTS_PER_SEARCH,
            "format": "json",
        },
        headers={"User-Agent": f"ai-research-assistant/1.0 ({contact})"},
        timeout=10,
    )
    response.raise_for_status()
    return [
        {
            "title": f"{page['title']} - Wikipedia",
            "href": "https://en.wikipedia.org/wiki/" + quote(page["title"].replace(" ", "_")),
            "body": html.unescape(re.sub(r"<[^>]+>", "", page["snippet"])),
        }
        for page in response.json()["query"]["search"]
    ]


def clean_title(result):
    """Yahoo sometimes glues a "Top Stories" block onto a title. Cut it off."""
    title = " ".join(result.get("title", "").split("Top Stories")[0].split())
    return title[:150] or result["href"]


def search_web(query):
    """Return results from the first engine that has any, or an empty list."""
    for attempt, engine in enumerate([*ENGINES, *ENGINES]):
        if attempt == len(ENGINES):
            time.sleep(RETRY_WAIT_SEC)  # Every engine refused: wait, then try each once more.
        try:
            results = DDGS(timeout=10).text(
                query, max_results=RESULTS_PER_SEARCH, backend=engine
            )
        except Exception as e:
            print(f"Search engine {engine} failed ({type(e).__name__}), trying the next...")
            continue
        results = [r for r in results if r.get("href", "").startswith(("http://", "https://"))]
        if results:
            return results
    contact = get_setting("WIKIPEDIA_CONTACT")
    if not contact:
        return []
    try:
        return search_wikipedia(query, contact)
    except (httpx.HTTPError, KeyError, ValueError) as e:
        print(f"Wikipedia search failed ({type(e).__name__}).")
        return []


def read_page(url):
    """Return the main text of a page, or an empty string if it can't be read."""
    if url.lower().split("?")[0].endswith(".pdf"):
        return ""
    try:
        text = DDGS(timeout=8).extract(url, "text_plain")["content"]
    except Exception:
        return ""
    # Long lines are article text; short ones are mostly menus and buttons.
    lines = [line.strip() for line in str(text).splitlines()]
    text = "\n".join(line for line in lines if len(line) >= 80)
    return text[:PAGE_CHARS] if len(text) >= MIN_PAGE_CHARS else ""


class SearchInput(BaseModel):
    query: str = Field(description="A short, specific web search query")


class WebSearchTool(BaseTool):
    name: str = "web_search"
    description: str = (
        "Search the web. Returns numbered sources with a snippet and, for the top results, "
        "an extract of the page. Cite sources by their number, for example [2]."
    )
    args_schema: type[BaseModel] = SearchInput
    _sources: list = PrivateAttr(default_factory=list)
    _searches: int = PrivateAttr(default=0)

    @property
    def sources(self):
        """Every source found so far. Source [n] is sources[n - 1]."""
        return self._sources

    def _number(self, result):
        for i, source in enumerate(self._sources, start=1):
            if source["url"] == result["href"]:
                return i
        self._sources.append(
            {"title": clean_title(result), "url": result["href"]}
        )
        return len(self._sources)

    def _run(self, query: str) -> str:
        if self._searches >= MAX_SEARCHES:
            return "Search limit reached. Write your findings from the sources you already have."
        self._searches += 1
        results = search_web(query)
        if not results:
            return "This search returned nothing. Try different, simpler words."
        with ThreadPoolExecutor(max_workers=PAGES_TO_READ) as pool:
            pages = list(pool.map(read_page, [r["href"] for r in results[:PAGES_TO_READ]]))
        pages += [""] * (len(results) - len(pages))
        blocks = []
        for result, page in zip(results, pages):
            block = (
                f"[{self._number(result)}] {clean_title(result)}\n"
                f"URL: {result['href']}\nSnippet: {result.get('body', '')}"
            )
            blocks.append(block + (f"\nPage extract: {page}" if page else ""))
        return "\n\n".join(blocks)
