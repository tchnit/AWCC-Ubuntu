import json
import unittest

from awcc_linux.led_control import LedControlClient, WRAPPERS
from awcc_linux.keyboard_led_helper import VERIFIED_IDS
from awcc_linux.i18n import t_message


class LedControlClientTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import Mock, patch
        kernel = patch("awcc_linux.led_control.os.uname", return_value=Mock(release="7.0.0-38-generic"))
        kernel.start()
        self.addCleanup(kernel.stop)

    def test_apply_all_reports_keyboard_success_if_chassis_fails(self):
        from unittest.mock import Mock, patch
        client = LedControlClient()
        keyboard = Mock(returncode=0)
        keyboard.communicate.return_value = (json.dumps({"operation": "babc-keyboard-apply-frame",
            "zones": list(VERIFIED_IDS), "ack_count": 12, "color_verified": False,
            "error": "", "transport": "api5-feature-report"}), "")
        chassis = Mock(returncode=1)
        chassis.communicate.return_value = ("{}", "failed")
        class ImmediateThread:
            def __init__(self, target, **kwargs):
                self.target = target
            def start(self):
                self.target()
        results = []
        with patch.object(client, "unavailable_reason", return_value=None), \
                patch("awcc_linux.led_control.subprocess.Popen", side_effect=[keyboard, chassis]), \
                patch("awcc_linux.led_control.threading.Thread", ImmediateThread), \
                patch("awcc_linux.led_control.GLib.idle_add", side_effect=lambda fn, *args: fn(*args)):
            self.assertTrue(client.request_all([], [], results.append))
        self.assertFalse(results[0].ok)
        self.assertEqual(results[0].applied_regions, ("keyboard",))

    def test_led_operations_are_independent_of_kernel_release(self):
        from unittest.mock import Mock, patch
        client = LedControlClient()
        client._chassis_static = {zone: [1, 2, 3] for zone in (0, 1, *range(10, 20))}
        for kernel in ("6.14.0-15-generic", "7.0.0-44-generic", "9.0.0-generic"):
            with patch("awcc_linux.led_control.os.uname", return_value=Mock(release=kernel)):
                for operation in ("keyboard", "effect", "stream", "all"):
                    self.assertIsNone(client.operation_reason(operation))

    def test_any_kernel_still_uses_helper_integrity_checks(self):
        from unittest.mock import Mock, patch
        client = LedControlClient()
        with patch("awcc_linux.led_control.os.uname", return_value=Mock(release="6.14.0-generic")), \
                patch("awcc_linux.led_control._protected", return_value=True), \
                patch("pathlib.Path.stat", return_value=Mock(st_mode=0o100755)), \
                patch("pathlib.Path.read_bytes", return_value=b"same"), \
                patch("pathlib.Path.read_text", return_value=WRAPPERS["keyboard"]):
            self.assertIsNone(client.unavailable_reason("keyboard"))

    def test_parse_result_requires_exact_transport_and_ack_count(self):
        keyboard = json.dumps({
            "operation": "babc-keyboard-apply-frame", "zones": list(VERIFIED_IDS),
            "ack_count": 12, "color_verified": False, "error": "",
            "transport": "api5-feature-report",
        })
        self.assertTrue(LedControlClient.parse_result("keyboard", 0, keyboard, "").ok)
        wrong = json.loads(keyboard)
        wrong["ack_count"] = 11
        self.assertFalse(LedControlClient.parse_result(
            "keyboard", 0, json.dumps(wrong), "").ok)

        chassis = json.dumps({
            "operation": "chassis-apply-frame", "zones": list(range(10, 20)),
            "ack_count": 13, "color_verified": False, "error": "",
            "transport": "api4-control-session",
        })
        self.assertTrue(LedControlClient.parse_result("chassis", 0, chassis, "").ok)
        chassis_batched = json.dumps({
            "operation": "chassis-apply-frame", "zones": list(range(10, 20)),
            "ack_count": 4, "color_verified": False, "error": "",
            "transport": "api4-control-session",
        })
        self.assertTrue(LedControlClient.parse_result("chassis", 0, chassis_batched, "").ok)

        power = json.dumps({
            "operation": "chassis-apply-frame", "zones": [0],
            "ack_count": 4, "color_verified": False, "error": "",
            "transport": "api4-control-session",
        })
        self.assertTrue(LedControlClient.parse_result("chassis", 0, power, "").ok)

        all_chassis = json.dumps({
            "operation": "chassis-apply-frame", "zones": [0, 1, *range(10, 20)],
            "ack_count": 15, "color_verified": False, "error": "",
            "transport": "api4-control-session",
        })
        self.assertTrue(LedControlClient.parse_result("chassis", 0, all_chassis, "").ok)
        all_chassis_batched = json.dumps({
            "operation": "chassis-apply-frame", "zones": [0, 1, *range(10, 20)],
            "ack_count": 6, "color_verified": False, "error": "",
            "transport": "api4-control-session",
        })
        self.assertTrue(LedControlClient.parse_result("chassis", 0, all_chassis_batched, "").ok)

        effect = json.dumps({
            "operation": "chassis-apply-effect", "zone": 0, "effect": "breathing",
            "ack_count": 5, "color_verified": False, "error": "",
            "transport": "api4-control-session",
        })
        self.assertTrue(LedControlClient.parse_result("chassis", 0, effect, "").ok)
        stadium_effect = json.loads(effect)
        stadium_effect.update(zone=list(range(10, 20)), ack_count=23)
        self.assertTrue(LedControlClient.parse_result(
            "chassis", 0, json.dumps(stadium_effect), "").ok)
        wrong_eff = json.loads(effect)
        wrong_eff["ack_count"] = 4
        self.assertFalse(LedControlClient.parse_result("chassis", 0, json.dumps(wrong_eff), "").ok)

    def test_keyboard_stream_session_lifecycle(self):
        from unittest.mock import Mock, patch
        from awcc_linux.led_control import KeyboardStreamSession

        session = KeyboardStreamSession(helper_path="/fake/helper")
        self.assertFalse(session.is_active())

        fake_proc = Mock()
        fake_proc.poll.return_value = None
        fake_proc.stdin = Mock()
        fake_proc.stdout.readline.return_value = '{"event":"ready","stream":"keyboard"}\n'

        with patch("subprocess.Popen", return_value=fake_proc) as mock_popen, patch("threading.Thread"):
            self.assertTrue(session.start())
            mock_popen.assert_called_once_with(
                ["pkexec", "/fake/helper", "stream-babc-frames"],
                stdin=-1, stdout=-1, stderr=-1, text=True, bufsize=1, start_new_session=True,
            )
            self.assertTrue(session.is_active())
            self.assertFalse(session.send_frame([[0, 255, 0, 0]]))
            session._wait_ready(fake_proc)
            self.assertTrue(session.is_ready())

            # Send valid frame
            self.assertTrue(session.send_frame([[0, 255, 0, 0]]))
            fake_proc.stdin.write.assert_not_called()
            self.assertIsNotNone(session._latest)

            # Stop session
            with patch("awcc_linux.led_control.threading.Thread") as reap_thread:
                session.stop()
                reap_thread.assert_not_called()
            fake_proc.communicate.assert_not_called()
            self.assertIsNone(session._latest)
            self.assertFalse(session.is_active())

    def test_chassis_stream_session_lifecycle(self):
        from unittest.mock import Mock, patch
        from awcc_linux.led_control import ChassisStreamSession

        session = ChassisStreamSession(helper_path="/fake/helper")
        self.assertFalse(session.is_active())

        fake_proc = Mock()
        fake_proc.poll.return_value = None
        fake_proc.stdin = Mock()
        fake_proc.stdout.readline.return_value = '{"event":"ready","stream":"chassis"}\n'

        with patch("subprocess.Popen", return_value=fake_proc) as mock_popen, patch("threading.Thread"):
            self.assertTrue(session.start())
            mock_popen.assert_called_once_with(
                ["pkexec", "/fake/helper", "stream-chassis-frames"],
                stdin=-1, stdout=-1, stderr=-1, text=True, bufsize=1, start_new_session=True,
            )
            self.assertTrue(session.is_active())
            session._wait_ready(fake_proc)
            self.assertTrue(session.is_ready())

            # Send valid frame
            self.assertTrue(session.send_frame([[1, 255, 0, 0]]))
            fake_proc.stdin.write.assert_not_called()
            self.assertIsNotNone(session._latest)

            # Stop session
            with patch("awcc_linux.led_control.threading.Thread") as reap_thread:
                session.stop()
                reap_thread.assert_not_called()
            fake_proc.communicate.assert_not_called()
            self.assertIsNone(session._latest)
            self.assertFalse(session.is_active())

    def test_slow_stream_reader_cannot_block_stop_or_queue_old_frames(self):
        import os
        import threading
        from unittest.mock import Mock
        from awcc_linux.led_control import KeyboardStreamSession
        session = KeyboardStreamSession()
        reader, writer = os.pipe()
        self.addCleanup(os.close, reader)
        os.set_blocking(writer, False)
        with self.assertRaises(BlockingIOError):
            while True:
                os.write(writer, bytes(4096))
        proc = Mock(stdin=os.fdopen(writer, "wb"), stdout=None, stderr=None)
        proc.poll.return_value = None
        session._proc, session._ready, session._closed = proc, True, False
        worker = threading.Thread(target=session._write_frames, args=(proc,), daemon=True)
        worker.start()
        for value in range(20):
            self.assertTrue(session.send_frame([[1, value, 0, 0]]))
        self.assertEqual(json.loads(session._latest)["colors"][0][1], 19)
        session.stop()
        worker.join(1)
        self.assertFalse(worker.is_alive())
        self.assertTrue(proc.stdin.closed)

    def test_stream_rejects_bad_handshake_and_detects_process_exit(self):
        from unittest.mock import Mock, patch
        from awcc_linux.led_control import KeyboardStreamSession
        session = KeyboardStreamSession(helper_path="/fake/helper")
        process = Mock()
        process.poll.return_value = None
        process.stdout.readline.return_value = '{"event":"ready","stream":"chassis"}\n'
        with patch("subprocess.Popen", return_value=process), patch("threading.Thread"):
            self.assertTrue(session.start())
            session._wait_ready(process)
            self.assertFalse(session.is_active())
            self.assertFalse(session.send_frame([]))
        process.stdout.readline.return_value = '{"event":"ready","stream":"keyboard"}\n'
        with patch("subprocess.Popen", return_value=process), patch("threading.Thread"):
            process.poll.return_value = 1
            self.assertTrue(session.start())
            self.assertFalse(session.is_active())

    def test_request_effect_rejects_keyboard_without_frame_dispatch(self):
        from unittest.mock import Mock, patch
        client = LedControlClient()
        client.request = Mock(return_value=True)
        callback = Mock()

        self.assertFalse(client.request_effect("keyboard", "breathing", (128, 0, 255), callback=callback))
        client.request.assert_not_called()
        self.assertFalse(callback.call_args.args[0].ok)

    def test_request_all_handles_timeout_reaps_child_and_allows_none_callback(self):
        import subprocess
        from unittest.mock import Mock, patch
        from awcc_linux.led_control import ClientResult

        client = LedControlClient()
        kb_out = json.dumps({
            "operation": "babc-keyboard-apply-frame", "zones": list(VERIFIED_IDS),
            "ack_count": 12, "color_verified": False, "error": "",
            "transport": "api5-feature-report",
        })
        ch_out = json.dumps({
            "operation": "chassis-apply-frame", "zones": [0, 1, *range(10, 20)],
            "ack_count": 6, "color_verified": False, "error": "",
            "transport": "api4-control-session",
        })
        kb_proc = Mock(returncode=0)
        kb_proc.communicate.side_effect = [subprocess.TimeoutExpired("pkexec", 15), (kb_out, "")]
        ch_proc = Mock(returncode=0)
        ch_proc.communicate.return_value = (ch_out, "")

        idle_calls = []

        class ImmediateThread:
            def __init__(self, target=None, **_kwargs):
                self._target = target

            def start(self):
                self._target()

        def run_idle(fn, *args):
            idle_calls.append((fn, args))
            return fn(*args)

        with patch.object(client, "unavailable_reason", return_value=None), \
                patch("awcc_linux.led_control.subprocess.Popen", side_effect=[kb_proc, ch_proc]), \
                patch("awcc_linux.led_control.threading.Thread", ImmediateThread), \
                patch("awcc_linux.led_control.GLib.idle_add", side_effect=run_idle):
            self.assertTrue(client.request_all([], [], callback=None))

        self.assertEqual(kb_proc.communicate.call_count, 2)
        self.assertFalse(client.busy)
        self.assertEqual(len(idle_calls), 1)
        self.assertIsInstance(idle_calls[-1][1][1], ClientResult)
        self.assertTrue(idle_calls[-1][1][1].ok)

    def test_sequential_flashes_and_single_region_static_preserve_other_chassis_effects(self):
        from unittest.mock import Mock, patch

        client = LedControlClient()
        client._chassis_static = {zone: [1, 2, 3] for zone in (0, 1, *range(10, 20))}
        sent_commands = []

        class ImmediateThread:
            def __init__(self, target=None, **_kwargs):
                self._target = target

            def start(self):
                self._target()

        def fake_popen(args, **_kwargs):
            cmd = args[2]
            proc = Mock(returncode=0)

            def communicate(payload="", timeout=None):
                data = json.loads(payload)
                sent_commands.append((cmd, data))
                if cmd == "apply-chassis-effect":
                    if "effects" in data:
                        zones = []
                        for item in data["effects"]:
                            z = item["zone"]
                            zones.extend(range(10, 20) if z == "stadium" else (z if isinstance(z, list) else [z]))
                        static_batches = len({tuple(item[1:]) for item in data.get("static_colors", [])})
                        ack = 3 + 2 * len(zones) + static_batches
                        out = {
                            "operation": "chassis-apply-effect",
                            "zone": zones,
                            "effect": data["effect"],
                            "ack_count": ack,
                            "color_verified": False,
                            "error": "",
                            "transport": "api4-control-session",
                        }
                    else:
                        z = list(range(10, 20)) if data["zone"] == "stadium" else data["zone"]
                        ack = 23 if z == list(range(10, 20)) else 5
                        out = {
                            "operation": "chassis-apply-effect",
                            "zone": z,
                            "effect": data["effect"],
                            "ack_count": ack,
                            "color_verified": False,
                            "error": "",
                            "transport": "api4-control-session",
                        }
                    return json.dumps(out), ""
                raise AssertionError(f"Unexpected command {cmd}")

            proc.communicate.side_effect = communicate
            return proc

        results = []
        with patch.object(client, "unavailable_reason", return_value=None), \
                patch("awcc_linux.led_control.subprocess.Popen", side_effect=fake_popen), \
                patch("awcc_linux.led_control.threading.Thread", ImmediateThread), \
                patch("awcc_linux.led_control.GLib.idle_add", side_effect=lambda fn, *a: fn(*a)):
            # 1. Flash Stadium -> Rainbow
            self.assertTrue(client.request_effect("stadium", "rainbow", [255, 0, 0], tempo=60, callback=results.append))
            self.assertTrue(results[-1].ok)
            self.assertEqual(sent_commands[-1][1]["effects"][0]["zone"], "stadium")

            # 2. Flash Logo (zone 1) -> Breathing: MUST keep Stadium Rainbow in composite session!
            self.assertTrue(client.request_effect(1, "breathing", [0, 255, 255], tempo=100, callback=results.append))
            self.assertTrue(results[-1].ok)
            self.assertIn("effects", sent_commands[-1][1])
            self.assertEqual([e["zone"] for e in sent_commands[-1][1]["effects"]], [1, "stadium"])

            # 3. Flash Power (zone 0) -> Morph: MUST keep Power + Logo + Stadium all active!
            self.assertTrue(client.request_effect(0, "morph", [255, 0, 0], [0, 0, 255], tempo=80, callback=results.append))
            self.assertTrue(results[-1].ok)
            self.assertEqual([e["zone"] for e in sent_commands[-1][1]["effects"]], [0, 1, "stadium"])

            # 4. Apply static color ONLY to Power ("power"): clears Power effect, keeps Logo + Stadium effects!
            client.clear_chassis_effects("power")
            all_ch = [[0, 255, 255, 255], [1, 10, 10, 10], *[[z, 20, 20, 20] for z in range(10, 20)]]
            self.assertTrue(client.request("chassis", all_ch, results.append))
            self.assertTrue(results[-1].ok)
            self.assertEqual(sent_commands[-1][0], "apply-chassis-effect")
            self.assertEqual([e["zone"] for e in sent_commands[-1][1]["effects"]], [1, "stadium"])
            self.assertEqual(sent_commands[-1][1]["static_colors"], [[0, 255, 255, 255]])

            # A partial power update must also carry known static Stadium colors.
            client._chassis_effects = {"lid": client._chassis_effects["lid"]}
            client._chassis_static = {0: [4, 5, 6], **{z: [20, 20, 20] for z in range(10, 20)}}
            self.assertTrue(client.request("chassis", [[0, 1, 2, 3]], results.append))
            self.assertTrue(results[-1].ok)
            self.assertEqual(sent_commands[-1][1]["static_colors"],
                             [[0, 1, 2, 3], *[[z, 20, 20, 20] for z in range(10, 20)]])

    def test_restore_saved_replays_keyboard_and_composite_chassis_synchronously(self):
        from unittest.mock import Mock, patch
        from awcc_linux.application import restore_saved_led
        from awcc_linux.led_draft import BABC_KEY_IDS

        client = LedControlClient()
        saved_state = {
            "restore_on_boot": True,
            "zones": {
                "power": ("#FF0000", 100),
                "lid": ("#00FF00", 50),
                **{f"stadium-{z}": ("#0000FF", 100) for z in range(10, 20)},
                **{
                    f"key-{r}-{c}": ("#112233", 100)
                    for r, ids in enumerate(BABC_KEY_IDS)
                    for c, _ in enumerate(ids)
                },
            },
            "chassis_effects": {
                "stadium": {
                    "zone": "stadium",
                    "effect": "rainbow",
                    "color": [0, 0, 255],
                    "color_b": [0, 229, 208],
                    "tempo": 60,
                }
            },
        }
        calls = []

        def fake_run(args, input=None, **_kwargs):
            cmd = args[-1]
            data = json.loads(input)
            calls.append((cmd, data))
            if cmd == "apply-babc-frame":
                out = {
                    "operation": "babc-keyboard-apply-frame",
                    "zones": list(VERIFIED_IDS),
                    "ack_count": 12,
                    "color_verified": False,
                    "error": "",
                    "transport": "api5-feature-report",
                }
            elif cmd == "apply-chassis-effect":
                out = {
                    "operation": "chassis-apply-effect",
                    "zone": list(range(10, 20)),
                    "effect": data["effect"],
                    "ack_count": 25,
                    "color_verified": False,
                    "error": "",
                    "transport": "api4-control-session",
                }
            else:
                raise AssertionError(f"Unexpected command {cmd}")
            return unittest.mock.Mock(returncode=0, stdout=json.dumps(out), stderr="")

        with patch.object(client, "unavailable_reason", return_value=None):
            ok, message = client.restore_saved(saved_state, run=fake_run)
        self.assertTrue(ok, message)
        self.assertEqual([c[0] for c in calls], ["apply-babc-frame", "apply-chassis-effect"])
        self.assertEqual(len(calls[0][1]["colors"]), 84)
        self.assertEqual(calls[1][1]["static_colors"], [[0, 255, 0, 0], [1, 0, 128, 0]])
        self.assertEqual([e["zone"] for e in calls[1][1]["effects"]], ["stadium"])
        self.assertIn("stadium", client._chassis_effects)

        # A partial state restores only its confirmed power zone.
        calls.clear()
        partial = {**saved_state, "applied_regions": ["power"], "chassis_effects": {}}
        def run_power(args, input=None, **_kwargs):
            data = json.loads(input)
            calls.append((args[-1], data))
            result = {"operation": "chassis-apply-frame", "zones": [0], "ack_count": 4,
                      "color_verified": False, "error": "", "transport": "api4-control-session"}
            return unittest.mock.Mock(returncode=0, stdout=json.dumps(result), stderr="")
        with patch.object(client, "unavailable_reason", return_value=None):
            ok, message = client.restore_saved(partial, run=run_power)
            self.assertFalse(ok, message)
        self.assertEqual(calls, [])

        # CLI helper exits 0 without touching hardware when disabled or missing
        empty_store = unittest.mock.Mock()
        empty_store.load.return_value = None
        no_client = unittest.mock.Mock()
        self.assertEqual(restore_saved_led(store=empty_store, client=no_client), 0)
        no_client.restore_saved.assert_not_called()

        disabled_store = unittest.mock.Mock()
        disabled_store.load.return_value = {**saved_state, "restore_on_boot": False}
        self.assertEqual(restore_saved_led(store=disabled_store, client=no_client), 0)
        no_client.restore_saved.assert_not_called()

        enabled_store = unittest.mock.Mock()
        enabled_store.load.return_value = saved_state
        ok_client = unittest.mock.Mock()
        ok_client.restore_saved.return_value = (True, "ok")
        self.assertEqual(restore_saved_led(store=enabled_store, client=ok_client), 0)
        ok_client.restore_saved.assert_called_once_with(saved_state)

    def test_encode_ram_hex_dump_formats_volatile_packets_offline(self):
        from awcc_linux.led_control import encode_ram_hex_dump
        from awcc_linux.led_draft import BABC_KEY_IDS

        zones = {
            "power": ("#FF0000", 100),
            "lid": ("#00FF00", 50),
            **{f"stadium-{z}": ("#0000FF", 100) for z in range(10, 20)},
            **{
                f"key-{r}-{c}": ("#112233", 100)
                for r, ids in enumerate(BABC_KEY_IDS)
                for c, _ in enumerate(ids)
            },
        }
        static_dump = encode_ram_hex_dump(zones, {}, lang="vi", applied=False)
        self.assertIn("00 03 21 00 04 ff ff", static_dump)
        self.assertIn("00 03 21 00 01 ff ff", static_dump)
        self.assertIn("00 03 27 ff 00 00", static_dump)
        self.assertIn("00 03 21 00 03 ff ff", static_dump)
        self.assertIn("cc 8c 02 00", static_dump)
        self.assertIn("chưa áp dụng", static_dump)

        partial = encode_ram_hex_dump(zones, {}, lang="en", applied=True, applied_regions=["keyboard"])
        self.assertIn("API-v5 RAM · applied", partial)
        self.assertIn("lid: unconfirmed", partial)
        self.assertNotIn("Last Applied State", partial)

        effects = {
            "stadium": {
                "zone": "stadium",
                "effect": "rainbow",
                "color": [0, 0, 255],
                "color_b": [0, 229, 208],
                "tempo": 100,
            }
        }
        effect_dump = encode_ram_hex_dump(zones, effects, lang="en", applied=True)
        self.assertIn("Last Applied State in Volatile RAM", effect_dump)
        self.assertIn("00 03 23 01 00 01 0a", effect_dump)
        self.assertIn("00 03 24 02 07 cf 00 64", effect_dump)

    def test_keyboard_integrity_checks_imported_led_helper_and_init(self):
        from unittest.mock import Mock, patch
        import awcc_linux.led_control as led_control_mod

        client = LedControlClient()
        for bad_file in ("__init__.py", "led_helper.py", "led_effects.py"):
            with self.subTest(bad_file=bad_file):
                def read_bytes(path, target=bad_file):
                    if str(path).startswith("/usr/lib/") and path.name == target:
                        return b"tampered"
                    return b"same"
                with patch.object(led_control_mod, "_protected", return_value=True), \
                        patch.object(led_control_mod.Path, "stat", return_value=Mock(st_mode=0o100755)), \
                        patch.object(led_control_mod.Path, "read_text", return_value=WRAPPERS["keyboard"]), \
                        patch.object(led_control_mod.Path, "read_bytes", read_bytes):
                    self.assertIsNotNone(client.unavailable_reason("keyboard"))

    def test_start_chassis_stream_refuses_while_busy(self):
        from unittest.mock import patch

        client = LedControlClient()
        client.busy = True
        with patch.object(client, "operation_reason", return_value=None), \
                patch.object(client, "unavailable_reason", return_value=None), \
                patch.object(client.chassis_stream_session, "start") as start:
            self.assertFalse(client.start_chassis_stream())
            start.assert_not_called()

    def test_start_keyboard_stream_refuses_while_busy(self):
        from unittest.mock import patch

        client = LedControlClient()
        client.busy = True
        with patch.object(client, "operation_reason", return_value=None), \
                patch.object(client, "unavailable_reason", return_value=None), \
                patch.object(client.stream_session, "start") as start:
            self.assertFalse(client.start_keyboard_stream())
            start.assert_not_called()


if __name__ == "__main__":
    unittest.main()
