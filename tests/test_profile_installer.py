import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ProfileInstallerRollbackTests(unittest.TestCase):
    def run_installer(self, failure):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / "project"
            module_dir = project / "src/awcc_linux"
            data_dir = project / "data"
            install_dir = root / "lib/awcc/awcc_linux"
            exec_dir = root / "libexec"
            policy_dir = root / "policy"
            backup_dir = root / "backups"
            for directory in (module_dir, data_dir, install_dir, exec_dir, policy_dir, backup_dir):
                directory.mkdir(parents=True)
            from awcc_linux.helper_integrity import HELPER_MODULES
            for name in HELPER_MODULES:
                (module_dir / name).write_text("new module")
            unrelated = ("fan_helper.py", "led_helper.py", "keyboard_led_helper.py", "max_speed.py")
            for name in unrelated:
                (module_dir / name).write_text(f"new {name}")
                (install_dir / name).write_text(f"installed {name}")
            untouched = {name: hashlib.sha256((install_dir / name).read_bytes()).digest() for name in unrelated}
            (module_dir / "new_unrelated.py").write_text("must not install")
            (module_dir / "profile_policy.py").write_text("new file")
            (data_dir / "awcc-profile-helper").write_text("new wrapper")
            policy_name = "io.github.awcclinux.ControlCenter.policy"
            (data_dir / policy_name).write_text("new policy")
            (install_dir / "profile_helper.py").write_text("old module")
            (exec_dir / "awcc-profile-helper").write_text("old wrapper")
            (policy_dir / policy_name).write_text("old policy")
            (root / "lib/awcc/fan-control-verified.json").write_text("unchanged")

            script = (ROOT / "tools/install-helper.sh").read_text()
            script = script.replace('if [[ ${EUID} -ne 0 ]]; then', 'if false; then')
            script = script.replace('PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"',
                                    f'PROJECT_DIR="{project}"')
            script = script.replace('/usr/lib/alienware-control-center', str(root / "lib/awcc"))
            script = script.replace('/usr/libexec', str(exec_dir))
            script = script.replace('/usr/share/polkit-1/actions', str(policy_dir))
            script = script.replace('/var/backups/awcc-helper.XXXXXX', str(backup_dir / 'awcc-helper.XXXXXX'))
            script = script.replace('PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -B "$PROJECT_DIR/tools/check-helper.py"',
                                    'false' if failure == "check" else 'true')
            if failure == "install":
                script = script.replace('install -m 0755 "$PROJECT_DIR/data/awcc-profile-helper" "$WRAPPER"', 'false')
            result = subprocess.run(["bash"], input=script, text=True, capture_output=True, timeout=10)
            self.assertEqual({name: hashlib.sha256((install_dir / name).read_bytes()).digest()
                              for name in unrelated}, untouched)
            self.assertFalse((install_dir / "new_unrelated.py").exists())
            if failure is None:
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual((install_dir / "profile_helper.py").read_text(), "new module")
                self.assertEqual({f.name for f in install_dir.iterdir()}, set(HELPER_MODULES) | set(unrelated))
                for name in HELPER_MODULES:
                    self.assertEqual((install_dir / name).read_bytes(), (module_dir / name).read_bytes())
                return
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn("previous files restored", result.stderr)
            self.assertEqual((install_dir / "profile_helper.py").read_text(), "old module")
            self.assertFalse((install_dir / "profile_policy.py").exists())
            self.assertEqual((exec_dir / "awcc-profile-helper").read_text(), "old wrapper")
            self.assertEqual((policy_dir / policy_name).read_text(), "old policy")
            self.assertEqual((root / "lib/awcc/fan-control-verified.json").read_text(), "unchanged")

    def test_success_leaves_unrelated_modules_untouched(self):
        self.run_installer(None)

    def test_rolls_back_partial_install(self):
        self.run_installer("install")

    def test_rolls_back_failed_postcheck(self):
        self.run_installer("check")

    def test_all_privileged_python_wrappers_use_isolated_no_bytecode_mode(self):
        wrappers = sorted((ROOT / "data").glob("awcc-*-helper"))
        self.assertGreaterEqual(len(wrappers), 5)
        for wrapper in wrappers:
            text = wrapper.read_text(encoding="utf-8")
            with self.subTest(wrapper=wrapper.name):
                self.assertTrue(text.startswith("#!/usr/bin/python3 -I\n"))
                if wrapper.name in ("awcc-profile-helper", "awcc-led-helper", "awcc-keyboard-led-helper"):
                    self.assertIn("sys.dont_write_bytecode = True", text)


if __name__ == "__main__":
    unittest.main()
