import unittest
from unittest.mock import MagicMock, patch

from research.babc_hardware_modes_trial import (
    CYAN,
    CYAN_FRAME,
    MODES,
    REPORT_SIZE,
    color_reports,
    effect_reports,
    recovery_reports,
    report,
    run_mode_trial,
    run_recovery,
)


class BabcHardwareModesTrialTests(unittest.TestCase):
    def test_report_structure(self):
        pkt = report(0x94)
        self.assertEqual(len(pkt), REPORT_SIZE)
        self.assertEqual(pkt[0], 0xCC)
        self.assertEqual(pkt[1], 0x94)
        self.assertEqual(pkt[2:], bytes(REPORT_SIZE - 2))

    def test_report_bounds_check(self):
        with self.assertRaises(ValueError):
            report(256)
        with self.assertRaises(ValueError):
            report(-1)
        with self.assertRaises(ValueError):
            report(*(0 for _ in range(REPORT_SIZE)))

    def test_effect_reports_construction(self):
        pkts = effect_reports(mode=2, variant="std")
        self.assertEqual(len(pkts), 3)

        # Reset packet
        self.assertEqual(pkts[0][:2], bytes((0xCC, 0x94)))

        # Mode command packet: 0x80, 0x01, mode, 0x00, 0x00, 0x01, 0x01, 0x01
        self.assertEqual(pkts[1][:9], bytes((
            0xCC, 0x80, 0x01, 2, 0x00, 0x00, 0x01, 0x01, 0x01
        )))

        # Apply packet
        self.assertEqual(pkts[2][:4], bytes((0xCC, 0x8B, 0x01, 0xFF)))

        # with_colors variant
        pkts_colored = effect_reports(mode=2, variant="with_colors")
        self.assertEqual(len(pkts_colored), 12)

    def test_recovery_reports_construction(self):
        pkts = recovery_reports()
        # Reset, Custom Mode (0xFE), Apply, Reset, 6 color batches (84 keys / 15), Loop (0x8C, 0x13), Apply
        self.assertEqual(len(pkts), 12)
        self.assertEqual(pkts[0][:2], bytes((0xCC, 0x94)))
        self.assertEqual(pkts[1][:9], bytes((0xCC, 0x80, 0x01, 0xFE, 0x00, 0x00, 0x01, 0x01, 0x01)))
        self.assertEqual(pkts[2][:4], bytes((0xCC, 0x8B, 0x01, 0xFF)))
        self.assertEqual(pkts[3][:2], bytes((0xCC, 0x94)))
        self.assertEqual(pkts[-2][:3], bytes((0xCC, 0x8C, 0x13)))
        self.assertEqual(pkts[-1][:4], bytes((0xCC, 0x8B, 0x01, 0xFF)))

    def test_run_mode_trial_calls_port(self):
        mock_port = MagicMock()
        mock_port.send_reports.return_value = [64, 64, 64]
        with patch("time.sleep", return_value=None), patch("builtins.print"):
            run_mode_trial(mock_port, mode=2, hold_seconds=1, init_red=False)
        mock_port.send_reports.assert_called_once()
        sent_pkts = mock_port.send_reports.call_args[0][0]
        self.assertEqual(len(sent_pkts), 3)

    def test_run_recovery_calls_port(self):
        mock_port = MagicMock()
        mock_port.send_reports.return_value = [64] * 12
        with patch("builtins.print"):
            run_recovery(mock_port)
        mock_port.send_reports.assert_called_once()
        sent_pkts = mock_port.send_reports.call_args[0][0]
        self.assertEqual(len(sent_pkts), 12)


if __name__ == "__main__":
    unittest.main()
