"""Run one research request and log it, whatever happens."""
import time

from src.crew import run_crew
from src.db import finish_request, start_request
from src.errors import AppError
from src.llm import redact

UNEXPECTED = "Something went wrong while writing the report. Please try again."


def _find_app_error(error):
    """CrewAI may wrap our errors, so look through the chain of causes."""
    seen = set()
    while error is not None and id(error) not in seen:
        if isinstance(error, AppError):
            return error
        seen.add(id(error))
        error = error.__cause__ or error.__context__
    return None


def research_and_log(topic, visitor_id, on_stage=lambda name: None):
    """Return the result as a dict. Known problems come back as a clear error message."""
    start = time.time()
    request_id = start_request(visitor_id, topic)
    status, report, message, detail = "interrupted", None, None, "Stopped before it finished."
    try:
        report = run_crew(topic, on_stage)
        status, detail = "success", None
    except Exception as e:
        status = "failed"
        known = _find_app_error(e)
        message = str(known) if known else UNEXPECTED
        detail = message if known else redact(f"{type(e).__name__}: {e}")[:500]
        print(f"Request {request_id} failed: {detail}")
    finally:
        # Also reached when Streamlit stops the script, for example on a page change.
        duration = round(time.time() - start, 1)
        finish_request(request_id, status, duration, report, detail)
    return {
        "topic": topic,
        "status": status,
        "duration_sec": duration,
        "report": report,
        "error": message,
    }
