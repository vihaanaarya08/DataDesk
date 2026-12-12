import pytest

from core.job_runner import JobRunner, Limits
from core.sandbox import RunResult
from core.states import Job, JobState


class FakePlanner:
    def __init__(self, codes, report="Revenue fell in March."):
        self.codes = list(codes)
        self.fix_calls = []
        self.report_text = report

    async def write_code(self, question, data_preview):
        return self.codes.pop(0)

    async def fix_code(self, question, data_preview, code, error):
        self.fix_calls.append(error)
        return self.codes.pop(0)

    async def write_report(self, question, stdout):
        return self.report_text


class FakeSandbox:
    def __init__(self, results):
        self.results = list(results)
        self.uploaded = {}
        self.ran = []
        self.closed = False

    def upload(self, name, data):
        self.uploaded[name] = data

    def run_python(self, code, timeout):
        self.ran.append(code)
        return self.results.pop(0)

    def close(self):
        self.closed = True


def demo_job():
    return Job.new(question="Why did revenue drop?", session_id="s", sender="web", demo=True)


@pytest.mark.asyncio
async def test_success_first_try_returns_report_and_charts():
    sbx = FakeSandbox([RunResult(ok=True, stdout="march=-20%", stderr="", charts={"c.png": b"PNG"})])
    runner = JobRunner(FakePlanner(["print('x')"]), lambda: sbx, Limits())
    job = demo_job()
    await runner.run(job, data_name="sales.csv", data=b"a,b\n1,2\n")

    assert job.state is JobState.DONE
    assert job.report == "Revenue fell in March."
    assert job.charts == {"c.png": b"PNG"}
    assert sbx.uploaded == {"sales.csv": b"a,b\n1,2\n"}
    assert sbx.closed


@pytest.mark.asyncio
async def test_error_is_sent_back_to_llm_and_fixed():
    sbx = FakeSandbox([
        RunResult(ok=False, stdout="", stderr="KeyError: 'date'", charts={}),
        RunResult(ok=True, stdout="ok", stderr="", charts={}),
    ])
    planner = FakePlanner(["bad()", "good()"])
    job = demo_job()
    await JobRunner(planner, lambda: sbx, Limits()).run(job, "d.csv", b"x")

    assert job.state is JobState.DONE
    assert planner.fix_calls == ["KeyError: 'date'"]
    assert sbx.ran == ["bad()", "good()"]
    assert job.attempts == 2
    assert JobState.FIXING in [h.state for h in job.history]


@pytest.mark.asyncio
async def test_gives_up_after_max_attempts_and_closes_sandbox():
    sbx = FakeSandbox([RunResult(ok=False, stdout="", stderr="err", charts={})] * 3)
    job = demo_job()
    await JobRunner(FakePlanner(["a", "b", "c"]), lambda: sbx, Limits(max_attempts=3)).run(job, "d.csv", b"x")

    assert job.state is JobState.FAILED
    assert job.attempts == 3
    assert sbx.closed


@pytest.mark.asyncio
async def test_sandbox_crash_fails_job_and_still_closes():
    class Boom(FakeSandbox):
        def run_python(self, code, timeout):
            raise RuntimeError("vm lost")

    sbx = Boom([])
    job = demo_job()
    await JobRunner(FakePlanner(["a"]), lambda: sbx, Limits()).run(job, "d.csv", b"x")
    assert job.state is JobState.FAILED
    assert "went wrong" in job.history[-1].note  # internal error text never leaks
    assert sbx.closed


@pytest.mark.asyncio
async def test_rejects_oversized_file_without_starting_sandbox():
    started = []
    job = demo_job()
    await JobRunner(FakePlanner([]), lambda: started.append(1), Limits(max_file_bytes=4)).run(job, "d.csv", b"12345")
    assert job.state is JobState.FAILED
    assert started == []


@pytest.mark.asyncio
async def test_updates_are_published_for_each_state():
    seen = []
    sbx = FakeSandbox([RunResult(ok=True, stdout="avg=2", stderr="", charts={})])
    runner = JobRunner(FakePlanner(["x"]), lambda: sbx, Limits(), on_update=lambda j: seen.append(j.state))
    await runner.run(demo_job(), "d.csv", b"x")
    assert seen == [JobState.SANDBOX_STARTING, JobState.RUNNING, JobState.REPORTING, JobState.DONE]


@pytest.mark.asyncio
async def test_empty_output_is_treated_as_failure_and_retried():
    sbx = FakeSandbox([
        RunResult(ok=True, stdout="   ", stderr="", charts={}),
        RunResult(ok=True, stdout="avg=2", stderr="", charts={}),
    ])
    planner = FakePlanner(["print()", "print('avg=2')"])
    job = demo_job()
    await JobRunner(planner, lambda: sbx, Limits()).run(job, "d.csv", b"x")
    assert job.state is JobState.DONE and job.attempts == 2
    assert "printed nothing" in planner.fix_calls[0]


@pytest.mark.asyncio
async def test_deadline_fails_job_and_closes_sandbox():
    import asyncio as _asyncio

    class SlowPlanner(FakePlanner):
        async def write_code(self, question, data_preview):
            await _asyncio.sleep(1)
            return "x"

    sbx = FakeSandbox([])
    job = demo_job()
    await JobRunner(SlowPlanner([]), lambda: sbx, Limits(job_deadline_s=0.1)).run(job, "d.csv", b"x")
    assert job.state is JobState.FAILED and "longer than" in job.history[-1].note
    assert sbx.closed
