# AI Research Assistant: Any Topic to a Sourced Report

**Problem:** getting a reliable first overview of a topic means hours of searching, comparing pages and keeping track of sources.

Enter a topic. Three AI agents search the web, check the findings and write a structured report with clickable sources, ready to download as Markdown.

**Live demo:** https://ai-research-assistant-byasad.streamlit.app/

![App screenshot](reports/demo.jpg)
![A finished report](reports/report.jpg)

## Business Value

Desk research is needed before many decisions (a new market, a supplier, a policy), and much of it is repetitive. This app produces a first draft with its sources attached, so a person can spend their time checking and deciding instead of collecting links. Time saved has not been measured.

## Architecture

```mermaid
flowchart TD
    U[User enters a topic] --> UI[Streamlit UI]
    UI --> S[Service: times and logs the request]
    S --> R[1. Researcher]
    R <--> W[Web search tool: DuckDuckGo, Yahoo, Wikipedia]
    R --> A[2. Analyst]
    A --> WR[3. Writer]
    WR --> B[Report builder: adds links from real search results]
    B --> UI
    S <--> DB[(SQLite request log)]
    DB --> H[History page: own requests only]
    G[Google Gemini] -.-> R & A & WR
```

1. The **Researcher** runs up to 3 searches and reads extracts from the top pages. If no source is found, the run stops, so the report is never written from the model's memory alone.
2. The **Analyst** removes duplicates and unsourced claims, groups the rest into themes, and marks weak or conflicting evidence.
3. The **Writer** produces a summary, key findings, details and caveats, citing sources by number.
4. Code, not the model, turns those numbers into links. Links the model writes itself are removed, and so are citations to sources that don't exist.
5. Every request is logged: topic, time, duration, status and report.

## Privacy and safety design

- **Private history:** each browser keeps a random ID in its local storage, and the History page shows only that ID's requests. The database stores a hash of the ID.
- **API key:** read from `.env` or Streamlit Secrets, and removed from error text before it is logged.
- **Web content is untrusted:** agents are told to ignore instructions found in pages, and raw HTML in reports is not rendered.
- **Clear errors** for a missing or rejected key, rate limits, an overloaded model and failed searches.
- CrewAI telemetry and tracing are switched off.

## Results

Seven real runs on 26 December 2026, the first six on a local machine and the last on the live app, with Gemini's `gemini-flash-lite-latest` and live search. Runs 4, 6 and 7 were made in the app itself; the Gemini model was not logged for runs 4 and 7.

| Run | Topic | Outcome | Time | Sources cited |
|---|---|---|---|---|
| 1 | Benefits and costs of urban green roofs | Report | 36 s | 6 |
| 2 | Four-day work weeks and productivity | Report | 44 s | 7 |
| 3 | Small retailers using AI for stock forecasting | Report | 37 s | 8 |
| 4 | Heat pumps in cold climates | Report | 21 s | 4 |
| 5 | Green roofs again, after the fixes below | Report ([sample](reports/sample_report.md)) | 20 s | 4 |
| 6 | Four-day work weeks again, after the fixes below | Report | 25 s | 5 |
| 7 | Green roofs, on Streamlit Cloud | Report | 16 s | not counted |

Runs 1, 2, 3 and 5 used 5 to 6 Gemini calls each.

**Do the sources support the claims?** The key findings of two reports were compared with the text the agents had read. The comparison was done by the AI coding assistant that helped build the app, not by an independent reviewer.

| Report | Key findings supported by the cited text |
|---|---|
| Run 2 | 6 of 8. The other 2 were worded more strongly than the source |
| Run 5 | 5 of 5 |

What the runs found: one report turned "without hurting productivity" into "maintaining or increasing productivity", and one website's "request blocked" message was passed to the agents as if it were page text. The prompts now ask for wording no stronger than the source, and very short pages are ignored. Two different topics are too few to say how much this helped.

**Search reliability:** all seven runs found sources, but run 2 needed retries. In separate search-only tests just before, several searches in a row found nothing.

The automated tests use a scripted LLM and a fake search. They check the app's logic (agent order, links, logging, private history, error messages), not the quality of the reports.

## Limitations

- Quality was checked on two reports only, so the results above are an early indication, not a benchmark.
- A link proves the page was in the search results, not that it supports the claim. The model can misread a source, so check important facts.
- The Analyst works from the Researcher's notes. It does not open the pages again.
- Only short extracts of the top two pages per search are read, and PDFs are skipped. The rest are judged from search snippets.
- Free search engines can block or limit requests, especially from cloud servers. The app tries DuckDuckGo, then Yahoo, then waits and tries both once more. In local testing DuckDuckGo refused every automated request and Yahoo refused some, so searches can fail. Wikipedia's official API is an optional backup.
- Each report needs several Gemini calls, so free-tier limits can be reached quickly. On a public app, all visitors share one key.
- History is tied to one browser, not a login. Clearing the site's data loses access to it, and anyone using the same browser can see it. The app owner can read the whole log.
- The log is a local file and is not persistent on free hosting.
- Leaving the page during a run stops it. It is logged as interrupted.

## Run locally

Needs Python 3.11 to 3.13 (built and tested on 3.12). CrewAI does not support 3.14 yet.

```bash
git clone https://github.com/asadehsan11/ai-research-assistant.git
cd ai-research-assistant
py -3.12 -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and add your [Gemini API key](https://aistudio.google.com/apikey). To switch on the Wikipedia backup, also set `WIKIPEDIA_CONTACT` to a URL or email address. Wikipedia requires contact details from programs, and the app sends this value with each Wikipedia search. Then:

```bash
streamlit run app.py
```

Run the tests (no API key needed):

```bash
pip install -r requirements-dev.txt
pytest
```

`requirements.txt` is a full lock file. To change a dependency, edit `requirements.in` and run the command at the top of that file.

## Deploy on Streamlit Community Cloud

1. Create an app from the repository with `app.py` as the main file.
2. Under **Advanced settings**, choose Python 3.12.
3. Add the key under **Secrets**: `GEMINI_API_KEY = "..."` (and `WIKIPEDIA_CONTACT = "..."` if you use it)

## Tech stack

Python, CrewAI, Google Gemini (`google-genai`), Streamlit, `ddgs` and the Wikipedia API for search (no key needed), SQLite.

---
Built by [Asad Ehsan](https://github.com/asadehsan11)
