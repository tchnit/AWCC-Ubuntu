"""Packaging checks that do not install or launch the desktop application."""
from __future__ import annotations

import configparser
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[1]


class DesktopPackagingTests(unittest.TestCase):
    def test_project_exposes_the_desktop_entry_point(self) -> None:
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertEqual(project["project"]["name"], "alienware-control-center-linux")
        self.assertEqual(
            project["project"]["scripts"]["alienware-control-center"],
            "awcc_linux.application:main",
        )
        self.assertIn(
            "icons/hicolor/scalable/apps/*.svg",
            project["tool"]["setuptools"]["package-data"]["awcc_linux"],
        )

    def test_desktop_file_runs_the_packaged_entry_point(self) -> None:
        parser = configparser.ConfigParser(interpolation=None)
        parser.read(ROOT / "data/io.github.awcclinux.ControlCenter.desktop", encoding="utf-8")
        entry = parser["Desktop Entry"]
        self.assertEqual(entry["Type"], "Application")
        self.assertEqual(entry["Exec"], "alienware-control-center")
        self.assertEqual(entry["Icon"], "io.github.awcclinux.ControlCenter")
        self.assertEqual(entry["Terminal"], "false")

    def test_user_scope_installer_never_escalates_or_touches_helper(self) -> None:
        installer = ROOT / "tools/install-desktop.sh"
        source = installer.read_text(encoding="utf-8")
        self.assertTrue(installer.stat().st_mode & stat.S_IXUSR)
        checked = subprocess.run(["bash", "-n", str(installer)], check=False)
        self.assertEqual(checked.returncode, 0)
        self.assertIn("-m venv --system-site-packages", source)
        self.assertIn("--no-deps --no-build-isolation --wheel-dir", source)
        self.assertIn("--no-index --no-deps --force-reinstall", source)
        self.assertIn("XDG_DATA_HOME", source)
        self.assertIn('if [[ "${line}" == Exec=* ]]', source)
        self.assertNotIn("pkexec", source)
        self.assertNotIn("sudo", source)
        self.assertNotIn("--break-system-packages", source)
        self.assertNotIn("awcc-profile-helper", source)

    def test_installed_desktop_entry_accepts_launcher_path_with_spaces(self) -> None:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "My Apps"
            config = root / "My Config"
            fake_python = root / "fake-python"
            fake_python.write_text('''#!/usr/bin/env python3
from pathlib import Path
import sys
args = sys.argv[1:]
if args[:2] == ["-m", "pip"] and "--wheel-dir" in args:
    (Path(args[args.index("--wheel-dir") + 1]) / "fake.whl").touch()
elif args[:2] == ["-m", "venv"]:
    bin_dir = Path(args[-1]) / "bin"
    bin_dir.mkdir(parents=True)
    for name in ("pip", "alienware-control-center"):
        launcher = bin_dir / name
        launcher.write_text("#!/bin/sh\\nexit 0\\n")
        launcher.chmod(0o755)
''')
            fake_python.chmod(0o755)
            env = {
                **os.environ,
                "PYTHON_BIN": str(fake_python),
                "XDG_DATA_HOME": str(data),
                "XDG_CONFIG_HOME": str(config),
                "TMPDIR": directory,
            }
            completed = subprocess.run(["bash", str(ROOT / "tools/install-desktop.sh")], env=env,
                                       capture_output=True, text=True, timeout=20)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            entry = data / "applications/io.github.awcclinux.ControlCenter.desktop"
            app = Gio.DesktopAppInfo.new_from_filename(str(entry))
            self.assertIsNotNone(app, entry.read_text())
            autostart = config / "autostart/io.github.awcclinux.ControlCenter-restore-led.desktop"
            autostart_app = Gio.DesktopAppInfo.new_from_filename(str(autostart))
            self.assertIsNotNone(autostart_app, autostart.read_text())
            self.assertIn("--restore-led", autostart_app.get_commandline())
            self.assertTrue((data / "icons/hicolor/scalable/apps/io.github.awcclinux.ControlCenter.svg").is_file())
            self.assertTrue((data / "icons/hicolor/scalable/apps/alienware-emblem-symbolic.svg").is_file())

    def test_installer_builds_clean_wheel_ignoring_stale_workspace_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "project"
            tmp_dir = root / "tmp"
            data = root / "data"
            config = root / "config"
            tmp_dir.mkdir()

            (project / "tools").mkdir(parents=True)
            (project / "data").mkdir(parents=True)
            icons_src = ROOT / "src/awcc_linux/icons/hicolor/scalable/apps"
            icons_dst = project / "src/awcc_linux/icons/hicolor/scalable/apps"
            icons_dst.mkdir(parents=True)

            shutil.copy2(ROOT / "tools/install-desktop.sh", project / "tools/install-desktop.sh")
            shutil.copy2(ROOT / "pyproject.toml", project / "pyproject.toml")
            shutil.copy2(ROOT / "README.md", project / "README.md")
            shutil.copy2(ROOT / "LICENSE", project / "LICENSE")
            shutil.copy2(
                ROOT / "data/io.github.awcclinux.ControlCenter.desktop",
                project / "data/io.github.awcclinux.ControlCenter.desktop",
            )
            shutil.copy2(
                icons_src / "io.github.awcclinux.ControlCenter.svg",
                icons_dst / "io.github.awcclinux.ControlCenter.svg",
            )
            shutil.copy2(
                icons_src / "alienware-emblem-symbolic.svg",
                icons_dst / "alienware-emblem-symbolic.svg",
            )
            (project / "src/awcc_linux/__init__.py").write_text('__version__ = "0.1.2+fanraw255.2"\n', encoding="utf-8")
            (project / "src/awcc_linux/application.py").write_text("def main():\n    return 0\n", encoding="utf-8")

            # Plant stale build/lib modules, stale egg-info, and stale bytecode in the workspace.
            stale_build = project / "build/lib/awcc_linux"
            stale_build.mkdir(parents=True)
            (stale_build / "curve_runtime.py").write_text("# stale deleted module\n", encoding="utf-8")
            (stale_build / "fan_curves.py").write_text("# stale deleted module\n", encoding="utf-8")
            stale_pycache = project / "src/awcc_linux/__pycache__"
            stale_pycache.mkdir(parents=True)
            (stale_pycache / "stale.cpython-312.pyc").write_bytes(b"stale-pyc")
            stale_egg = project / "src/alienware_control_center_linux.egg-info"
            stale_egg.mkdir(parents=True)
            (stale_egg / "SOURCES.txt").write_text("stale-egg-info\n", encoding="utf-8")

            captured_whl = root / "captured.whl"
            wheel_args_log = root / "wheel_args.json"
            wrapper_python = root / "wrapper-python"
            wrapper_python.write_text(
                f"""#!/usr/bin/env python3
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

args = sys.argv[1:]
if args[:1] == ["-c"]:
    raise SystemExit(0)
if args[:3] == ["-m", "pip", "wheel"] and "--wheel-dir" in args:
    Path({str(wheel_args_log)!r}).write_text(json.dumps(args), encoding="utf-8")
    env = {{**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}}
    result = subprocess.run([{sys.executable!r}, "-B", *args], env=env)
    if result.returncode != 0:
        raise SystemExit(result.returncode)
    wheel_dir = Path(args[args.index("--wheel-dir") + 1])
    wheels = list(wheel_dir.glob("*.whl"))
    assert len(wheels) == 1, wheels
    shutil.copy2(wheels[0], {str(captured_whl)!r})
    raise SystemExit(0)
if args[:2] == ["-m", "venv"]:
    bin_dir = Path(args[-1]) / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    for name in ("pip", "alienware-control-center"):
        launcher = bin_dir / name
        launcher.write_text("#!/bin/sh\\nexit 0\\n", encoding="utf-8")
        launcher.chmod(0o755)
    raise SystemExit(0)
raise SystemExit(f"unexpected python args: {{args!r}}")
""",
                encoding="utf-8",
            )
            wrapper_python.chmod(0o755)

            env = {
                **os.environ,
                "PYTHON_BIN": str(wrapper_python),
                "XDG_DATA_HOME": str(data),
                "XDG_CONFIG_HOME": str(config),
                "TMPDIR": str(tmp_dir),
            }
            completed = subprocess.run(
                ["bash", str(project / "tools/install-desktop.sh")],
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)

            wheel_args = json.loads(wheel_args_log.read_text(encoding="utf-8"))
            build_source = Path(wheel_args[-1]).resolve()
            self.assertNotEqual(build_source, project.resolve())
            self.assertTrue(build_source.is_relative_to(tmp_dir.resolve()))

            self.assertTrue(captured_whl.is_file())
            with zipfile.ZipFile(captured_whl) as archive:
                names = set(archive.namelist())
            expected_files = {
                path.relative_to(project / "src").as_posix()
                for path in (project / "src/awcc_linux").rglob("*")
                if path.is_file() and "__pycache__" not in path.parts
            }
            self.assertEqual({name for name in names if name.startswith("awcc_linux/")}, expected_files)
            self.assertTrue(any(name.endswith(".dist-info/LICENSE") for name in names))
            self.assertNotIn("awcc_linux/curve_runtime.py", names)
            self.assertNotIn("awcc_linux/fan_curves.py", names)
            self.assertFalse(
                any("__pycache__" in name or name.endswith((".pyc", ".pyo")) for name in names),
                sorted(names),
            )

            # Workspace build/ and egg-info must remain untouched, and temp staging dir cleaned up.
            self.assertEqual((stale_egg / "SOURCES.txt").read_text(encoding="utf-8"), "stale-egg-info\n")
            self.assertEqual(
                sorted(p.relative_to(project / "build").as_posix() for p in (project / "build").rglob("*") if p.is_file()),
                ["lib/awcc_linux/curve_runtime.py", "lib/awcc_linux/fan_curves.py"],
            )
            self.assertEqual(list(tmp_dir.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
