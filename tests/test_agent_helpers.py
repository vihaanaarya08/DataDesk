import pytest

from core.states import Job, JobState
from protocols.agent_factory import (
    SeenIds,
    SenderLimiter,
    _clean_markdown,
    fetch_csv,
    find_csv_url,
    format_result,
    pick_sample,
    quote_text,
    still_working_text,
)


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
    job = _done_job()
    assert f"?t={job.share_token}" not in text  # token differs per job
    assert "?t=" in text and "fixed it myself" in text
    assert "/job/" not in text  # private ASI:One jobs get no public run page
    assert "agent: DataDesk" in text and "9.4s" in text


def test_format_result_links_run_page_for_demo_jobs():
    job = _done_job()
    job.demo = True
    assert f"/job/{job.id}" in format_result(job, "https://d.app", 1.0)


def test_format_result_strips_links_from_llm_report():
    job = _done_job()
    job.report = "See [here](https://evil.example) ![x](https://evil.example/p.png)"
    text = format_result(job, None, 1.0)
    assert "evil.example" not in text and "here" in text


def test_clean_markdown_keeps_link_text():
    assert _clean_markdown("a [b](http://c) d") == "a b d"


def test_format_result_failure_explains_reason():
    job = Job.new(question="q", session_id="s", sender="a", demo=True)
    job.advance(JobState.FAILED, "Code still failing after 3 attempts.")
    text = format_result(job, None, 20.0)
    assert "couldn't finish" in text and "3 attempts" in text


def test_still_working_has_no_public_link():
    job = Job.new(question="q", session_id="s", sender="a")
    text = still_working_text(job, "https://d.app")
    assert "still crunching" in text and job.id not in text


def test_quote_text_names_price_and_refund_promise():
    text = quote_text("0.5")
    assert "0.5 FET" in text and "send the FET back" in text


def test_sender_limiter_caps_per_sender():
    lim = SenderLimiter(limit=2, window_s=60)
    assert lim.allow("a") and lim.allow("a") and not lim.allow("a")
    assert lim.allow("b")


def test_seen_ids_dedups_and_is_bounded():
    seen = SeenIds(size=2)
    assert seen.first_time("1") and not seen.first_time("1")
    seen.first_time("2"); seen.first_time("3")
    assert seen.first_time("1")  # evicted oldest


def _failed_paid_job(paid_note):
    job = Job.new(question="q", session_id="s", sender="a")
    for st, note in [(JobState.QUOTED, ""), (JobState.AWAITING_PAYMENT, ""), (JobState.PAID, paid_note),
                     (JobState.SANDBOX_STARTING, ""), (JobState.FAILED, "Took longer than 240s")]:
        job.advance(st, note)
    return job


def test_failed_free_job_does_not_mention_refund():
    text = format_result(_failed_paid_job("free first job"), None, 1.0)
    assert "240s" in text and "refund" not in text.lower()


def test_failed_paid_job_without_refund_says_manual_return():
    text = format_result(_failed_paid_job("tx ABC"), None, 1.0)
    assert "returned manually" in text


def test_refunded_job_keeps_failure_reason_and_refund_tx():
    job = _failed_paid_job("tx ABC")
    job.advance(JobState.REFUNDED, "refund tx 1234")
    text = format_result(job, None, 1.0)
    assert "Took longer than 240s" in text and "refund tx 1234" in text
