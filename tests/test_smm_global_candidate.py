from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]


class GlobalCandidateTests(unittest.TestCase):
    def test_exact_dmi_patch_applies_without_fuzz_to_retained_source(self):
        with tempfile.TemporaryDirectory() as directory:
            source=ROOT/"research/sources/upstream-v7.0/dell-smm-hwmon.c"
            shutil.copyfile(source,Path(directory)/source.name)
            result=subprocess.run(["patch","--batch","--fuzz=0","--dry-run","-d",directory,"-p1"],
                                  input=(ROOT/"research/patches/0002-EXPERIMENTAL-x17-r1-30a3.patch").read_text(),
                                  capture_output=True,text=True,timeout=5)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        patch=(ROOT/"research/patches/0002-EXPERIMENTAL-x17-r1-30a3.patch").read_text()
        self.assertIn('DMI_EXACT_MATCH(DMI_SYS_VENDOR, "Alienware")',patch)
        self.assertIn('DMI_EXACT_MATCH(DMI_PRODUCT_NAME, "Alienware x17 R1")',patch)
        self.assertIn("I8K_FAN_30A3_31A3",patch)

    def test_builder_has_no_driver_load_or_system_install_commands(self):
        script=(ROOT/"tools/build-experimental-30a3.sh").read_text()
        subprocess.run(["bash","-n"],input=script,text=True,check=True,timeout=5)
        for forbidden in ("insmod ","rmmod ","modprobe ","depmod ","/sys/","/usr/lib/","/lib/modules/"):
            self.assertNotIn(forbidden,script)
        self.assertIn("/research/module-30a3/",script)
