import pytest

from core.states import Job, JobState
from protocols.agent_factory import fetch_csv, find_csv_url, format_result, pick_sample, still_working_text


def test_pick_sample_by_keywords():
    assert pick_sample("Why did revenue drop in March?") == "sales"
    assert pick_sample("which customers will churn") == "saas"
    assert pick_sample("what hurts CSAT") == "support"
    assert pick_sample("hello there") is None


def test_find_csv_url_only_https_csv():
    assert find_csv_url("see https://x.com/data/sales.csv, thanks") == "https://x.com/data/sales.csv"
    assert find_csv_url("https://docs.google.com/spreadsheets/d/abc/export?format=csv") is not None
    assert find_csv_url("http://x.com/a.csv") is None
    assert find_csv_url("https://x.com/page.html") is None


@pytest.mark.asyncio
async def test_fetch_csv_blocks_private_and_http():
    with pytest.raises(ValueError, match="https"):
        await fetch_csv("http://example.com/a.csv")
    with pytest.raises(ValueError, match="private"):
        await fetch_csv("https://localhost/a.csv")


def _done_job():
    job = Job.new(question="q", session_id="s", sender="agent1q", demo=False)
    for s in [JobState.QUOTED, JobState.AWAITING_PAYMENT, JobState.PAID, JobState.SANDBOX_STARTING,
              JobState.RUNNING, JobState.FIXING, JobState.RUNNING, JobState.REPORTING, JobState.DONE]:
        job.advance(s)
    job.attempts, job.runtime, job.report = 2, "luxor", "## Revenue fell 17.4%"
    job.charts = {"revenue.png": b"x"}
    return job


def test_format_result_has_name_report_charts_and_link():
    text = format_result(_done_job(), "https://datadesk.onrender.com/", 9.4)
    assert "DataDesk report" in text and "Revenue fell 17.4%" in text
    assert "https://datadesk.onrender.com/api/jobs/" in text and "revenue.png" in text
    assert "/job/" in text and "fixed it myself" in text
    assert "agent: DataDesk" in text and "9.4s" in text


def test_format_result_failure_explains_reason():
    job = Job.new(question="q", session_id="s", sender="a", demo=True)
    job.advance(JobState.FAILED, "Code still failing after 3 attempts.")
    text = format_result(job, None, 20.0)
    assert "couldn't finish" in text and "3 attempts" in text


def test_still_working_has_live_link():
    job = Job.new(question="q", session_id="s", sender="a")
    assert "/job/" + job.id in still_working_text(job, "https://d.app")
