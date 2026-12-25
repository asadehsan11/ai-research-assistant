"""Links in a report may only come from real search results."""
from src.report import build_report

SOURCES = [
    {"title": "First", "url": "https://one.example/a"},
    {"title": "Second [x]", "url": "https://two.example/b_(c)"},
    {"title": "Unused", "url": "https://three.example"},
]


def test_citations_become_links_and_only_cited_sources_are_listed():
    report = build_report("# T\n\nFact [2]. Both [1, 2].", SOURCES)
    assert "Fact [[1]](https://two.example/b_%28c%29)." in report
    assert "[[2]](https://one.example/a) [[1]](" in report
    assert "1. [Second \\[x\\]](https://two.example/b_%28c%29)" in report
    assert "three.example" not in report


def test_invented_links_and_citations_are_removed():
    draft = (
        "Fact [9]. See [this](https://fake.example) and https://fake.example/x [1].\n"
        "![img](https://fake.example/p.png) Linked [3](https://fake.example).\n\n"
        "## Sources\n1. https://fake.example"
    )
    report = build_report(draft, SOURCES)
    assert "fake.example" not in report
    assert "[9]" not in report
    assert report.count("## Sources") == 1


def test_report_without_citations_says_so():
    assert "no inline citations" in build_report("Just text.", SOURCES)
