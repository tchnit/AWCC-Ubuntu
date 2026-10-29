"""Sweep orchestration uses only synthetic transcripts and mocked processes."""
from copy import deepcopy
import importlib.util
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

research = Path(__file__).resolve().parents[1] / "research"
with patch.object(sys, "path", [str(research), *sys.path]):
    spec = importlib.util.spec_from_file_location("fan_range_sweep", research / "fan_range_sweep.py")
    sweep = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sweep)


def evidence(channel=1, raw=0, failed=False):
    fans = [dict(channel=i, rpm=3000, boost=0) for i in range(1, 5)]
    baseline = dict(profile="performance", fans=fans, pwm_enable=[2] * 4)
    rows = [dict(event="preflight", digest="payload", channel=channel, hold_raw=raw,
                 route="validation", end="hold", snapshot=baseline),
            dict(event="send", command=dict(op="set", seq=1, channel=channel, raw=raw))]
    levels = {str(i): raw if i == channel else 100 for i in range(1, 5)}
    rows.append(dict(event="helper-event", payload=dict(event="applied", seq=1, channel=channel, raw=raw, levels=levels)))
    if not failed:
        rows.extend(dict(event="sample", phase="H", snapshot=dict(profile="custom", fans=[dict(channel=i, rpm=3000, boost=levels[str(i)]) for i in range(1, 5)])) for _ in range(35))
        rows.append(dict(event="evaluation", stable_tail=True))
    else:
        rows.append(dict(event="test-error", error="RPM/boost không hợp lệ hoặc quạt dừng sau settle."))
    rows.extend(dict(event="after-restore", ok=True, snapshot=deepcopy(baseline)) for _ in range(4))
    rows.append(dict(event="complete", passed=not failed, restored=True, helper_exit=1 if failed else 0,
                     error=None if not failed else rows[3]["error"], start_handshake_sent=True,
                     final=dict(restored=True, mutated=True, message="RPM/boost không hợp lệ hoặc quạt dừng sau settle." if failed else "Đã dừng và khôi phục profile chuẩn.")))
    return rows


class FanSweepTests(unittest.TestCase):
    def classify(self, rows, code=0):
        return sweep.classify(rows, code, 1, 0, "payload")[0]

    def test_plan_contains_each_of_1024_cases_once(self):
        self.assertEqual(len(sweep.PLAN), 1024)
        self.assertEqual(len(set(sweep.PLAN)), 1024)
        self.assertEqual(sweep.PLAN[0], (1, 0))
        self.assertEqual(sweep.PLAN[-1], (4, 255))

    def test_sampled_plans_keep_endpoints_without_duplicates_or_percent_conversion(self):
        for step, count in ((1, 1024), (10, 108), (20, 56)):
            plan = sweep.make_plan(step)
            self.assertEqual(len(plan), count)
            self.assertEqual(len(set(plan)), count)
            for channel in (1, 2, 3, 4):
                levels = [raw for c, raw in plan if c == channel]
                self.assertEqual(levels[0], 0)
                self.assertEqual(levels[-1], 255)
                self.assertTrue(all(raw % step == 0 for raw in levels[:-1]))
        for step in (0, 2, 11, 256, True, "10"):
            with self.assertRaises(RuntimeError): sweep.make_plan(step)

    def test_coarse_resume_preserves_dense_results_and_starts_at_50(self):
        with tempfile.TemporaryDirectory() as directory:
            path, trial = Path(directory) / "state.json", Path(directory) / "trial.jsonl"
            prior = {f"1:{raw}":dict(outcome="passed") for raw in range(41)}
            path.write_text(json.dumps(dict(version=1, payload_sha256="payload", started_at=1,
                                            results=prior, in_flight=None, status="paused")))
            trial.write_text("\n".join(json.dumps(row) for row in evidence(raw=50)))
            with patch.object(sweep, "preflight", side_effect=[None, RuntimeError("stop test")]), \
                 patch.object(sweep.time, "sleep"), \
                 patch.object(sweep, "next_transcript", return_value=(trial, 1)) as next_trial, \
                 patch.object(sweep, "run_trial", return_value=0) as run:
                self.assertEqual(sweep.sweep(path, "payload", raw_step=10), 1)
                run.assert_called_once_with(1, 50, trial, 1)
                next_trial.assert_called_once_with(1, 50)
            state = json.loads(path.read_text())
            self.assertTrue(all(state["results"][key] == value for key, value in prior.items()))
            self.assertNotIn("1:41", state["results"])
            self.assertEqual(state["raw_step"], 10)
            self.assertEqual(state["plan_completed"], 6)
            self.assertEqual(state["started_at"], 1)

    def test_sampled_completion_is_not_full_coverage_and_keeps_step_on_resume(self):
        with tempfile.TemporaryDirectory() as directory:
            path, trial = Path(directory) / "state.json", Path(directory) / "trial.jsonl"
            results = {f"{c}:{raw}":dict(outcome="passed") for c, raw in sweep.make_plan(10) if (c, raw) != (1, 50)}
            results["1:1"] = dict(outcome="passed")
            path.write_text(json.dumps(dict(version=1, payload_sha256="payload", started_at=1,
                                            results=results, in_flight=None, raw_step=10)))
            trial.write_text("\n".join(json.dumps(row) for row in evidence(raw=50)))
            with patch.object(sweep, "preflight"), patch.object(sweep.time, "sleep"), \
                 patch.object(sweep, "next_transcript", return_value=(trial, 1)), \
                 patch.object(sweep, "run_trial", return_value=0) as run:
                self.assertEqual(sweep.sweep(path, "payload"), 0)
                self.assertEqual(sweep.sweep(path, "payload"), 0)
                self.assertEqual(run.call_count, 1)
            state = json.loads(path.read_text())
            self.assertEqual(state["status"], "sampled-complete")
            self.assertEqual(state["planned_cases"], 108)
            self.assertEqual(state["plan_completed"], 108)
            self.assertEqual(len(state["results"]), 109)
            self.assertNotIn("1:2", state["results"])

    def test_success_needs_full_hold_ack_and_recovery(self):
        rows = evidence()
        self.assertEqual(self.classify(rows), "passed")
        for mutate in (lambda r: r.pop(3),
                       lambda r: r[2]["payload"].update(raw=255),
                       lambda r: r[3]["snapshot"].update(profile="balanced"),
                       lambda r: r[-2]["snapshot"]["fans"][0].update(rpm=0),
                       lambda r: r[-1]["final"].update(restored=False),
                       lambda r: r[0].update(digest="different")):
            broken = deepcopy(rows); mutate(broken)
            self.assertEqual(self.classify(broken), "paused")

    def test_restored_rpm_failure_may_advance_but_is_never_a_pass(self):
        self.assertEqual(self.classify(evidence(failed=True), 1), "failed")
        for change in (dict(restored=False), dict(helper_exit=None)):
            rows = evidence(failed=True); rows[-1].update(change)
            self.assertEqual(self.classify(rows, 1), "paused")

    def test_thermal_ac_deadline_and_unknown_errors_pause(self):
        for message in ("Sensor lỗi hoặc nhiệt độ chạm 70 °C.", "Mất AC", "Deadline", "unknown error"):
            rows = evidence(failed=True)
            rows[3]["error"] = rows[-1]["final"]["message"] = message
            self.assertEqual(self.classify(rows, 1), "paused")

    def test_malformed_auth_missing_restore_and_not_requested_pause(self):
        for rows in ([], [{}], [dict(event="complete", helper_exit=126)], evidence()[:-1],
                     [r for r in evidence() if r["event"] != "send"],
                     [r for r in evidence() if r["event"] != "after-restore"]):
            self.assertEqual(self.classify(rows), "paused")

    def test_wrong_channel_and_raw_cannot_be_certified(self):
        for rows in (evidence(channel=2), evidence(raw=255)):
            self.assertEqual(self.classify(rows), "paused")

    def test_failure_advances_after_recovery_and_resume_skips_completed(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state.json"
            first, second = Path(directory) / "first.jsonl", Path(directory) / "second.jsonl"
            first.write_text("\n".join(json.dumps(r) for r in evidence(failed=True)))
            second.write_text("\n".join(json.dumps(r) for r in evidence(raw=1)))
            with patch.object(sweep, "PLAN", ((1, 0), (1, 1))), \
                 patch.object(sweep, "preflight") as ready, patch.object(sweep.time, "sleep"), \
                 patch.object(sweep, "next_transcript", side_effect=[(first, 1), (second, 1)]), \
                 patch.object(sweep, "run_trial", side_effect=[1, 0]) as run:
                self.assertEqual(sweep.sweep(state, "payload"), 0)
                self.assertEqual(run.call_count, 2)
                self.assertEqual(ready.call_count, 2)
                checkpoint = json.loads(state.read_text())
                self.assertEqual(checkpoint["results"]["1:0"]["outcome"], "failed")
                self.assertEqual(checkpoint["results"]["1:1"]["outcome"], "passed")
                self.assertEqual(sweep.sweep(state, "payload"), 0)
                self.assertEqual(run.call_count, 2)
                self.assertFalse(checkpoint["in_flight"])

    def test_safety_failure_does_not_advance_or_erase_unresolved_trial(self):
        with tempfile.TemporaryDirectory() as directory:
            state, trial = Path(directory) / "state.json", Path(directory) / "trial.jsonl"
            rows = evidence(failed=True); rows[-1]["restored"] = False
            trial.write_text("\n".join(json.dumps(r) for r in rows))
            with patch.object(sweep, "PLAN", ((1, 0), (1, 1))), \
                 patch.object(sweep, "preflight"), patch.object(sweep.time, "sleep"), \
                 patch.object(sweep, "next_transcript", return_value=(trial, 1)), \
                 patch.object(sweep, "run_trial", return_value=1) as run:
                self.assertEqual(sweep.sweep(state, "payload"), 1)
                self.assertEqual(run.call_count, 1)
                checkpoint = json.loads(state.read_text())
                self.assertEqual(checkpoint["results"], {})
                self.assertIsNotNone(checkpoint["in_flight"])
                with self.assertRaises(RuntimeError): sweep.sweep(state, "payload")

    def test_preflight_or_payload_failure_prevents_spawn(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / "state.json"
            with patch.object(sweep, "preflight", side_effect=RuntimeError("AC offline")), \
                 patch.object(sweep, "run_trial") as run:
                self.assertEqual(sweep.sweep(state, "payload"), 1)
                run.assert_not_called()
                with self.assertRaises(RuntimeError): sweep.sweep(state, "changed")

    def test_no_authorization_or_root_never_starts_work(self):
        with patch.object(sweep, "sweep") as run:
            self.assertEqual(sweep.main([]), 64)
            with patch.object(sweep.os, "geteuid", return_value=0):
                self.assertEqual(sweep.main([sweep.CONFIRM, "--state", "x"]), 64)
            run.assert_not_called()

    def test_controller_never_kills_child_on_interruption(self):
        with tempfile.TemporaryDirectory() as directory:
            child = Mock(); child.wait.side_effect = KeyboardInterrupt
            with patch.object(sweep.subprocess, "Popen", return_value=child) as start:
                with self.assertRaises(KeyboardInterrupt):
                    sweep.run_trial(1, 0, Path(directory) / "trial.jsonl", 1)
                child.kill.assert_not_called(); child.terminate.assert_not_called()
                self.assertTrue(start.call_args.kwargs["start_new_session"])


class KernelReviewTests(unittest.TestCase):
    def setUp(self):
        self.warning = dict(cursor="cursor1", boot_id="boot1", message="BUG: soft lockup CPU2")

    def test_same_message_with_new_cursor_boot_or_content_still_blocks(self):
        with patch.object(sweep, "kernel_warnings", return_value=[self.warning]):
            with self.assertRaises(RuntimeError): sweep.check_kernel_warnings(1)
            sweep.check_kernel_warnings(1, [self.warning])
        for change in (dict(cursor="cursor2"), dict(boot_id="boot2"), dict(message="BUG: hard lockup CPU2")):
            new = {**self.warning, **change}
            with patch.object(sweep, "kernel_warnings", return_value=[self.warning, new]):
                with self.assertRaises(RuntimeError): sweep.check_kernel_warnings(1, [self.warning])

    def test_journal_identities_are_required_and_query_errors_fail_closed(self):
        row = {"__CURSOR":"cursor1", "_BOOT_ID":"boot1", "MESSAGE":"BUG: soft lockup CPU2"}
        with patch.object(sweep.subprocess, "check_output", return_value=json.dumps(row)) as command:
            self.assertEqual(sweep.kernel_warnings(123), [self.warning])
            self.assertIn("json", command.call_args.args[0])
        for output in ("not json", json.dumps({"MESSAGE":row["MESSAGE"]}), json.dumps({"MESSAGE":[]}),
                       json.dumps(row) + "\n" + json.dumps(row)):
            with patch.object(sweep.subprocess, "check_output", return_value=output):
                with self.assertRaises((RuntimeError, ValueError)): sweep.kernel_warnings(123)
        with patch.object(sweep.subprocess, "check_output", side_effect=RuntimeError("journal unavailable")):
            with self.assertRaises(RuntimeError): sweep.check_kernel_warnings(123, [self.warning])
        for records in (None, [{}], [self.warning, self.warning], [{**self.warning, "cursor":""}]):
            with self.assertRaises(RuntimeError): sweep.warning_records(records)

    def fixture(self, directory):
        state = dict(version=1, payload_sha256="payload", started_at=1, in_flight=None,
                     status="paused", reason="New kernel warning; review before continuing",
                     results={"1:0":dict(outcome="passed")})
        evidence = Path(directory) / "cycle.jsonl"
        rows = [dict(event="preflight", payload_sha256="payload"),
                dict(event="complete", passed=True, restored=True, kernel_exit=0,
                     new_kernel_warnings=[], time=sweep.time.time())]
        evidence.write_text("\n".join(json.dumps(row) for row in rows))
        review = dict(payload_sha256="payload", checkpoint_started_at=1, warnings=[self.warning],
                      note="Operator reviewed this exact warning and approved controlled resumption",
                      evidence=str(evidence), evidence_sha256=hashlib.sha256(evidence.read_bytes()).hexdigest())
        path = Path(directory) / "review.json"
        path.write_text(json.dumps(review))
        return state, review, path

    def test_accept_preserves_original_epoch_results_and_evidence_history(self):
        with tempfile.TemporaryDirectory() as directory:
            state, review, path = self.fixture(directory)
            original = deepcopy(state)
            with patch.object(sweep, "kernel_warnings", return_value=[self.warning]), \
                 patch.object(sweep, "preflight") as ready:
                sweep.accept_kernel_review(path, state, "payload")
            ready.assert_called_once_with("payload", 1, [self.warning])
            self.assertEqual(state["started_at"], original["started_at"])
            self.assertEqual(state["results"], original["results"])
            self.assertEqual(state["reviewed_kernel_warnings"], [self.warning])
            self.assertEqual(state["kernel_warning_reviews"][0]["evidence_sha256"], review["evidence_sha256"])

    def test_unknown_pending_warning_and_partial_review_cannot_be_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            state, _, path = self.fixture(directory)
            new = {**self.warning, "cursor":"later"}
            for warnings in ([], [self.warning, new], [new]):
                with patch.object(sweep, "kernel_warnings", return_value=warnings), \
                     patch.object(sweep, "preflight") as ready:
                    with self.assertRaises(RuntimeError): sweep.accept_kernel_review(path, state, "payload")
                    ready.assert_not_called()
                self.assertNotIn("reviewed_kernel_warnings", state)

    def test_bad_evidence_payload_epoch_and_non_kernel_pause_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            state, review, path = self.fixture(directory)
            for change in (dict(payload_sha256="other"), dict(checkpoint_started_at=2),
                           dict(evidence_sha256="wrong"), dict(note="")):
                path.write_text(json.dumps({**review, **change}))
                with patch.object(sweep, "kernel_warnings", return_value=[self.warning]), patch.object(sweep, "preflight"):
                    with self.assertRaises(RuntimeError): sweep.accept_kernel_review(path, state, "payload")
            path.write_text(json.dumps(review))
            for change in (dict(status="running"), dict(reason="AC offline")):
                with self.assertRaises(RuntimeError): sweep.accept_kernel_review(path, {**state, **change}, "payload")

    def test_failed_unrestored_stale_or_mismatched_cycle_is_not_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            state, review, path = self.fixture(directory)
            evidence = Path(review["evidence"])
            original = [json.loads(line) for line in evidence.read_text().splitlines()]
            for change in (dict(passed=False), dict(restored=False), dict(kernel_exit=1),
                           dict(new_kernel_warnings=["BUG"]), dict(time=sweep.time.time()-301),
                           dict(time=sweep.time.time()+60)):
                rows = deepcopy(original); rows[-1].update(change)
                evidence.write_text("\n".join(json.dumps(row) for row in rows))
                path.write_text(json.dumps({**review, "evidence_sha256":hashlib.sha256(evidence.read_bytes()).hexdigest()}))
                with patch.object(sweep, "kernel_warnings", return_value=[self.warning]), patch.object(sweep, "preflight"):
                    with self.assertRaises(RuntimeError): sweep.accept_kernel_review(path, state, "payload")
            original[0]["payload_sha256"] = "other"
            evidence.write_text("\n".join(json.dumps(row) for row in original))
            path.write_text(json.dumps({**review, "evidence_sha256":hashlib.sha256(evidence.read_bytes()).hexdigest()}))
            with patch.object(sweep, "kernel_warnings", return_value=[self.warning]), patch.object(sweep, "preflight"):
                with self.assertRaises(RuntimeError): sweep.accept_kernel_review(path, state, "payload")

    def test_ac_or_new_warning_race_prevents_acceptance(self):
        with tempfile.TemporaryDirectory() as directory:
            for message in ("AC offline", "New kernel warning; review before continuing"):
                state, _, path = self.fixture(directory)
                with patch.object(sweep, "kernel_warnings", return_value=[self.warning]), \
                     patch.object(sweep, "preflight", side_effect=RuntimeError(message)):
                    with self.assertRaises(RuntimeError): sweep.accept_kernel_review(path, state, "payload")
                self.assertNotIn("reviewed_kernel_warnings", state)

    def test_reviewed_resume_still_blocks_new_warning_before_spawning(self):
        with tempfile.TemporaryDirectory() as directory:
            state, _, _ = self.fixture(directory)
            state["reviewed_kernel_warnings"] = [self.warning]
            path = Path(directory) / "state.json"; path.write_text(json.dumps(state))
            with patch.object(sweep, "PLAN", ((1, 0), (1, 1))), \
                 patch.object(sweep, "preflight", side_effect=RuntimeError("New kernel warning; review before continuing")) as ready, \
                 patch.object(sweep, "run_trial") as run:
                self.assertEqual(sweep.sweep(path, "payload"), 1)
                ready.assert_called_once_with("payload", 1, [self.warning])
                run.assert_not_called()
            self.assertEqual(json.loads(path.read_text())["results"], state["results"])

    def test_review_is_saved_before_trial_and_resume_retains_it(self):
        with tempfile.TemporaryDirectory() as directory:
            state, _, review_path = self.fixture(directory)
            path = Path(directory) / "state.json"; path.write_text(json.dumps(state))
            trial = Path(directory) / "trial.jsonl"
            trial.write_text("\n".join(json.dumps(row) for row in evidence(raw=1)))
            def run(*args):
                saved = json.loads(path.read_text())
                self.assertEqual(saved["reviewed_kernel_warnings"], [self.warning])
                self.assertEqual(saved["started_at"], 1)
                self.assertEqual(saved["results"], state["results"])
                return 0
            with patch.object(sweep, "PLAN", ((1, 0), (1, 1))), \
                 patch.object(sweep, "kernel_warnings", return_value=[self.warning]), \
                 patch.object(sweep, "preflight"), patch.object(sweep.time, "sleep"), \
                 patch.object(sweep, "next_transcript", return_value=(trial, 1)), \
                 patch.object(sweep, "run_trial", side_effect=run) as runner:
                self.assertEqual(sweep.sweep(path, "payload", review_path), 0)
                self.assertEqual(sweep.sweep(path, "payload"), 0)
                self.assertEqual(runner.call_count, 1)
            saved = json.loads(path.read_text())
            self.assertEqual(len(saved["kernel_warning_reviews"]), 1)
            self.assertEqual(len(saved["results"]), 2)
