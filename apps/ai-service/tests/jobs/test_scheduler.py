from types import SimpleNamespace

from app.jobs.scheduler import create_scheduler


def _settings(minutes):
    return SimpleNamespace(key_review_sweep_minutes=minutes, key_review_sweep_batch=10, research_cron="0 2 * * mon")


def test_scheduler_adds_sweep_without_research():
    scheduler = create_scheduler(None, _settings(30), research=None)
    job = scheduler.get_job("key-review-sweep")
    assert job is not None and job.max_instances == 1 and job.coalesce is True
    assert scheduler.get_job("company-research") is None


def test_scheduler_omits_sweep_when_disabled():
    assert create_scheduler(None, _settings(0), research=None).get_job("key-review-sweep") is None
