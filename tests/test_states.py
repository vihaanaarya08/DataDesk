import pytest

from core.states import InvalidTransition, Job, JobState


def test_new_job_starts_received():
    job = Job.new(question="avg?", session_id="s1", sender="agent1q")
    assert job.state is JobState.RECEIVED
    assert [h.state for h in job.history] == [JobState.RECEIVED]


def test_happy_path_transitions_are_recorded():
    job = Job.new(question="q", session_id="s", sender="a")
    for s in [
        JobState.QUOTED,
        JobState.AWAITING_PAYMENT,
        JobState.PAID,
        JobState.SANDBOX_STARTING,
        JobState.RUNNING,
        JobState.FIXING,
        JobState.RUNNING,
        JobState.REPORTING,
        JobState.DONE,
    ]:
        job.advance(s)
    assert job.state is JobState.DONE
    assert len(job.history) == 10
    assert job.is_terminal


def test_free_demo_job_can_skip_payment():
    job = Job.new(question="q", session_id="s", sender="a", demo=True)
    job.advance(JobState.SANDBOX_STARTING)
    assert job.state is JobState.SANDBOX_STARTING


def test_paid_job_cannot_skip_payment():
    job = Job.new(question="q", session_id="s", sender="a")
    with pytest.raises(InvalidTransition):
        job.advance(JobState.SANDBOX_STARTING)


def test_terminal_states_are_final():
    job = Job.new(question="q", session_id="s", sender="a", demo=True)
    job.advance(JobState.FAILED, note="boom")
    with pytest.raises(InvalidTransition):
        job.advance(JobState.RUNNING)


def test_failed_after_payment_can_be_refunded():
    job = Job.new(question="q", session_id="s", sender="a")
    for s in [JobState.QUOTED, JobState.AWAITING_PAYMENT, JobState.PAID, JobState.SANDBOX_STARTING]:
        job.advance(s)
    job.advance(JobState.FAILED, note="sandbox died")
    job.advance(JobState.REFUNDED)
    assert job.state is JobState.REFUNDED


def test_public_view_hides_sender_and_data_for_non_demo_jobs():
    job = Job.new(question="secret question", session_id="s", sender="agent1qxyz")
    view = job.public_view()
    assert "agent1qxyz" not in str(view)
    assert "secret question" not in str(view)
    assert view["state"] == "received"


def test_public_view_shows_details_for_demo_jobs():
    job = Job.new(question="demo q", session_id="s", sender="web", demo=True)
    job.code = "print(1)"
    view = job.public_view()
    assert view["question"] == "demo q"
    assert view["code"] == "print(1)"
