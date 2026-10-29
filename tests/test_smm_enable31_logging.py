"""Offline regression: compile just the actual wrapper with fake operations."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "research/sources/upstream-v7.0/dell-smm-hwmon.c"


class Enable31LoggingTests(unittest.TestCase):
    def patched_source(self, directory):
        shutil.copyfile(SOURCE, directory / SOURCE.name)
        for name in ("0002-EXPERIMENTAL-x17-r1-30a3.patch", "0003-enable31-diagnostic-logging.patch"):
            result = subprocess.run(["patch", "--batch", "--fuzz=0", "-d", str(directory), "-p1"],
                                    input=(ROOT / "research/patches" / name).read_text(),
                                    capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return (directory / SOURCE.name).read_text()

    def test_patch_adds_only_one_conditional_log_and_preserves_exact_other_source(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            modified = self.patched_source(directory)
            patch = (ROOT / "research/patches/0003-enable31-diagnostic-logging.patch").read_text()
            added = "\n".join(line[1:] for line in patch.splitlines() if line.startswith("+") and not line.startswith("+++")) + "\n"
            self.assertEqual(modified.count(added), 1)
            baseline = modified.replace(added, "", 1)
            # Reverse the DMI-only patch to compare against the retained source.
            (directory / SOURCE.name).write_text(baseline)
            subprocess.run(["patch", "--batch", "--fuzz=0", "-R", "-d", str(directory), "-p1"],
                           input=(ROOT / "research/patches/0002-EXPERIMENTAL-x17-r1-30a3.patch").read_text(),
                           capture_output=True, text=True, timeout=5, check=True)
            self.assertEqual((directory / SOURCE.name).read_text(), SOURCE.read_text())
            self.assertIn("if (eax == 0x31a3)", added)
            self.assertEqual(added.count("pr_info("), 1)

    def test_actual_wrapper_returns_and_logging_with_synthetic_registers(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            modified = self.patched_source(directory)
            start = modified.index("static int dell_smm_call(")
            end = modified.index("\n/*", start)
            wrapper = modified[start:end]
            # These stubs cannot invoke SMM, ACPI, WMI, sysfs or kernel APIs.
            header = r'''
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>
struct smm_regs { unsigned int eax, ebx, ecx, edx, esi, edi; };
struct dell_smm_ops { int (*smm_call)(void *, struct smm_regs *); void *smm_dev; };
typedef long long ktime_t;
static int logs, calls, fake_status;
static unsigned int fake_eax;
static char last_log[1024];
static ktime_t ktime_get(void) { return 0; }
static long long ktime_us_delta(ktime_t a, ktime_t b) { return a - b; }
#define DELL_SMM_MAX_DURATION 1000
#define pr_debug(...) ((void)0)
#define pr_warn_once(...) ((void)0)
#define pr_info(...) do { logs++; snprintf(last_log, sizeof(last_log), __VA_ARGS__); } while (0)
static int fake_call(void *dev, struct smm_regs *regs) {
    (void)dev; calls++; regs->eax = fake_eax; return fake_status;
}
'''
            main = r'''
int main(void) {
    struct dell_smm_ops ops = { .smm_call = fake_call, .smm_dev = (void *)1 };
    struct { unsigned int eax; int status, expected; } cases[] = {
        {0x31a3, 0, -EINVAL}, {0xffff, 0, -EINVAL},
        {0x1234ffff, 0, -EINVAL}, {0, 0, 0}, {1, 0, 0},
        {0, -EIO, -EIO}, {0x31a3, -ENODATA, -ENODATA},
        {0xffff, -ENOMSG, -ENOMSG}, {0, -EINVAL, -EINVAL}
    };
    for (unsigned int i = 0; i < sizeof(cases)/sizeof(cases[0]); i++) {
        struct smm_regs regs = { .eax = 0x31a3 };
        fake_eax = cases[i].eax; fake_status = cases[i].status;
        int before = logs, call_before = calls;
        assert(dell_smm_call(&ops, &regs) == cases[i].expected);
        assert(logs == before + 1 && calls == call_before + 1);
        assert(strstr(last_log, "AWCC_ENABLE31_DIAG transport=wmi "));
    }
    struct smm_regs regs = { .eax = 0x31a3 };
    ops.smm_dev = 0; fake_eax = 0; fake_status = -EINVAL;
    assert(dell_smm_call(&ops, &regs) == -EINVAL);
    assert(strstr(last_log, "transport=legacy "));
    int before = logs;
    regs.eax = 0x30a3;
    assert(dell_smm_call(&ops, &regs) == -EINVAL);
    assert(logs == before); /* Never emit this diagnostic for disable/other calls. */
    return 0;
}
'''
            result = subprocess.run(["cc", "-x", "c", "-std=c11", "-Wall", "-Wextra", "-Werror", "-o", str(directory / "wrapper"), "-"],
                                    input=header + wrapper + main, capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            subprocess.run([str(directory / "wrapper")], check=True, timeout=3)

    def test_builder_is_offline_and_does_not_replace_old_artifact(self):
        script = (ROOT / "tools/build-smm-enable31-logging.sh").read_text()
        subprocess.run(["bash", "-n"], input=script, text=True, check=True, timeout=5)
        for forbidden in ("insmod ", "rmmod ", "modprobe ", "depmod ", "/sys/", "/usr/lib/", "/lib/modules/"):
            self.assertNotIn(forbidden, script)
        self.assertIn("/research/module-enable31-log/", script)
        self.assertNotIn("/research/module-30a3/", script)
