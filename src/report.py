"""Turn the Writer's draft into a report whose links all come from real search results."""
import re

CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\](?!\()")
SOURCES_HEADING = re.compile(
    r"^(?:#+\s*|\*\*)(?:sources|references|bibliography|citations)\b.*\Z",
    re.IGNORECASE | re.MULTILINE | re.DOTALL,
)


def _strip_links(text):
    """Drop every link the model wrote itself, keeping the link text."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[\[?([^\[\]]+)\]?\]\([^)]*\)", _keep_label, text)
    return re.sub(r"<?https?://[^\s>)\]]+>?", "", text)


def _keep_label(match):
    label = match.group(1)
    return f"[{label}]" if re.fullmatch(r"[\d\s,]+", label) else label


def _safe_url(url):
    return url.replace("(", "%28").replace(")", "%29").replace(" ", "%20")


def _safe_title(title):
    return re.sub(r"([\[\]<>*_`\\])", r"\\\1", " ".join(title.split()))


def build_report(draft, sources):
    """Link the [n] citations to real sources and append the source list."""
    text = re.sub(r"^```(?:markdown)?\s*\n|\n```\s*$", "", draft.strip())
    text = _strip_links(SOURCES_HEADING.sub("", text)).strip()
    cited = []

    def link(match):
        links = []
        for number in (int(n) for n in match.group(1).split(",")):
            if not 1 <= number <= len(sources):
                continue  # The model cited a source that does not exist.
            if number not in cited:
                cited.append(number)
            url = _safe_url(sources[number - 1]["url"])
            links.append(f"[[{cited.index(number) + 1}]]({url})")
        return " ".join(links)

    text = CITATION.sub(link, text)
    listed = [sources[n - 1] for n in cited]
    heading = "## Sources"
    if not listed:
        listed = sources
        heading += "\n\n*The report has no inline citations. These pages were found during research.*"
    lines = [
        f"{i}. [{_safe_title(s['title'])}]({_safe_url(s['url'])})"
        for i, s in enumerate(listed, start=1)
    ]
    return f"{text}\n\n{heading}\n\n" + "\n".join(lines) + "\n"
