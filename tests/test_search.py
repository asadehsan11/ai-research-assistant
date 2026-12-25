"""Search falls through the engines and numbers its sources."""
import httpx

from src import search


def offline(*args, **kwargs):
    raise httpx.ConnectError("offline")


def fake_ddgs(monkeypatch, by_engine, wikipedia=None):
    class FakeDDGS:
        def __init__(self, timeout=None):
            pass

        def text(self, query, max_results, backend):
            result = by_engine.get(backend, RuntimeError("blocked"))
            if isinstance(result, Exception):
                raise result
            return result

    monkeypatch.setattr(search, "DDGS", FakeDDGS)
    monkeypatch.setattr(search, "read_page", lambda url: "")
    monkeypatch.setattr(search, "RETRY_WAIT_SEC", 0)
    monkeypatch.setattr(search.httpx, "get", wikipedia or offline)


PAGE = {"title": "A", "href": "https://a.example", "body": "text"}


def test_next_engine_is_used_when_one_fails(monkeypatch):
    fake_ddgs(monkeypatch, {"yahoo": [PAGE, {"title": "bad", "href": "javascript:x"}]})
    assert search.search_web("q") == [PAGE]


def test_wikipedia_is_the_backup(monkeypatch):
    found = {"title": "Green roof", "snippet": "A <b>roof</b> &amp; plants"}

    def answer(url, **kwargs):
        body = {"query": {"search": [found]}}
        return httpx.Response(200, json=body, request=httpx.Request("GET", url))

    fake_ddgs(monkeypatch, {}, wikipedia=answer)
    assert search.search_web("q") == []  # Skipped until contact details are set.
    monkeypatch.setenv("WIKIPEDIA_CONTACT", "https://contact.example")
    assert search.search_web("q") == [
        {
            "title": "Green roof - Wikipedia",
            "href": "https://en.wikipedia.org/wiki/Green_roof",
            "body": "A roof & plants",
        }
    ]


def test_all_engines_failing_gives_no_sources(monkeypatch):
    fake_ddgs(monkeypatch, {})
    tool = search.WebSearchTool()
    assert "returned nothing" in tool._run("q")
    assert tool.sources == []


def test_titles_are_cleaned():
    assert search.clean_title({"title": "Heat pumpsTop StoriesOther page", "href": "u"}) == "Heat pumps"
    assert search.clean_title({"title": "", "href": "u"}) == "u"


def test_blocked_or_short_pages_are_not_used_as_evidence(monkeypatch):
    class Page:
        text = "Request unsuccessful. " * 5

        def __init__(self, timeout=None):
            pass

        def extract(self, url, fmt):
            return {"content": self.text}

    monkeypatch.setattr(search, "DDGS", Page)
    assert search.read_page("https://a.example") == ""
    Page.text = "Menu\n" + "A long sentence from the article. " * 20
    assert search.read_page("https://a.example").startswith("A long sentence")


def test_same_page_keeps_its_number_and_searches_are_capped(monkeypatch):
    fake_ddgs(monkeypatch, {"yahoo": [PAGE]})
    tool = search.WebSearchTool()
    outputs = [tool._run("q") for _ in range(search.MAX_SEARCHES + 1)]
    assert outputs[1].startswith("[1]")
    assert len(tool.sources) == 1
    assert "limit reached" in outputs[-1]
