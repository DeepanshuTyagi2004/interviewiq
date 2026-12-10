from app.interviewer.trace import render

RUN = {"session_id": "s1", "started_at": "t0"}


def cand(addressed):
    return {"seq": 1, "at": 1.0, "speaker": "candidate", "text": "hmm so the array", "addressed": addressed}


def test_render_shows_addressed():
    out = render(RUN, [cand({"result": "thinking_aloud", "source": "model", "confidence": 0.8, "ms": 420, "mode": "on"})], [])
    assert any("addressed: thinking_aloud (model 0.80, 420 ms)" in line for line in out)


def test_render_addressed_without_ms():
    out = render(RUN, [cand({"result": "to_interviewer", "source": "rules", "confidence": 0.0, "ms": None, "mode": "on"})], [])
    assert any("addressed: to_interviewer (rules 0.00)" in line for line in out)


def test_render_shows_direct_only():
    out = render(RUN, [cand({"result": "unclear", "source": "model", "confidence": 0.5, "ms": 100, "mode": "on", "direct_only": True})], [])
    assert any("addressed: unclear (model 0.50, 100 ms), direct-only" in line for line in out)
    out = render(RUN, [cand({"result": "unclear", "source": "model", "confidence": 0.5, "ms": 100, "mode": "on"})], [])
    assert not any("direct-only" in line for line in out)


# ---------------------------------------------------------------- the FINDINGS section and --file (2026-12-10)
import json
from pathlib import Path

from app.interviewer import trace

LIVE = Path(__file__).parent / "fixtures" / "live_03bc5a6f.json"


def test_the_findings_section_lists_check_seq_severity_and_detail_and_counts_the_fails():
    lines, fails = trace.findings_section(json.loads(LIVE.read_text()))
    assert lines[1].startswith("FINDINGS: ") and fails >= 10
    assert any("tool_call_spoken" in line and "seq   38" in line and "FAIL" in line for line in lines)
    assert any("end_announced_without_end" in line and "WARN" in line for line in lines)


def test_main_with_a_file_prints_the_round_and_exits_nonzero_on_a_fail_and_zero_on_a_clean_record(tmp_path, capsys):
    assert trace.main(["--file", str(LIVE)]) == 1
    out = capsys.readouterr().out
    assert "#38 INTERVIEWER" in out and "FINDINGS:" in out
    clean = tmp_path / "clean.json"
    clean.write_text(json.dumps({"session_id": "s", "turns": [{"seq": 1, "speaker": "interviewer", "text": "Hi, how are you?", "at": 1.0, "item_id": "greeting", "tool_calls": [], "orders": []}]}))
    assert trace.main(["--file", str(clean), "--findings-only"]) == 0
    assert "FINDINGS: 0 fail" in capsys.readouterr().out


def test_session_record_wraps_a_run_the_way_the_checks_read_it():
    run = {"session_id": "s", "end_reason": "completed", "checkpoint": {"items": [{"item_id": "core-1"}], "signals": {"core-1": "strong"}, "extensions": {"core-1": 60.0},
                                                                          "gave_up_items": ["core-1"], "promises": {"projects:A": "open"}}}
    rec = trace.session_record(run, [{"seq": 1}], [{"at": 1.0}])
    assert rec["items"] == [{"item_id": "core-1"}] and rec["signals"] == {"core-1": "strong"} and rec["extensions"] == {"core-1": 60.0}
    assert rec["gave_up_items"] == ["core-1"] and rec["promises"] == {"projects:A": "open"} and rec["turns"] == [{"seq": 1}] and rec["end_reason"] == "completed"
    assert trace.session_record(None, [], [])["items"] == []


def test_main_with_a_file_that_is_not_a_run_record_fails_with_a_clear_message_not_a_traceback(tmp_path, capsys):
    other = tmp_path / "orders.json"
    other.write_text(json.dumps({"orders": [{"kind": "end"}]}))
    assert trace.main(["--file", str(other)]) == 2
    assert "not a run record" in capsys.readouterr().err
    bad = tmp_path / "bad.json"
    bad.write_text("{nope")
    assert trace.main(["--file", str(bad)]) == 2
    assert "cannot read" in capsys.readouterr().err


def test_session_record_carries_the_runs_cut_ins():
    rec = trace.session_record({"session_id": "s", "cut_ins": [{"seq": 4, "at": 1.0, "ms_after_candidate": 6}]}, [], [])
    assert rec["cut_ins"] == [{"seq": 4, "at": 1.0, "ms_after_candidate": 6}]
