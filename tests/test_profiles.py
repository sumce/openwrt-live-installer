import gzip
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]

class TestProfiles(unittest.TestCase):
    def test_invalid_build_profile_fails_before_build(self):
        p=subprocess.run(["bash",str(ROOT/"build.sh"),"invalid"],capture_output=True,text=True)
        self.assertEqual(p.returncode,2)
        self.assertIn("gui|cli",p.stderr)

    def test_initramfs_prunes_only_selected_firmware_and_fonts(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/"root"
            files={
                "lib/firmware/intel/iwlwifi/sample":"wifi",
                "lib/firmware/intel/ice/sample":"wired",
                "usr/share/fonts/noto/NotoSansCJK-Regular.ttc":"sans",
                "usr/share/fonts/noto/NotoSerifCJK-Regular.ttc":"serif",
                "usr/lib/python3.14/tkinter/__init__.py":"tk wrapper"
            }
            for name,value in files.items():
                p=root/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(value)
            for name in ("dev","boot","tmp","run","proc","sys"): (root/name).mkdir()
            for profile in ("gui","cli"):
                out=Path(temp)/f"{profile}.gz"
                subprocess.run([sys.executable,str(ROOT/"mkinitramfs.py"),str(root),str(out),profile],check=True)
                data=gzip.decompress(out.read_bytes())
                self.assertNotIn(b"lib/firmware/intel/iwlwifi/sample",data)
                self.assertIn(b"lib/firmware/intel/ice/sample",data)
                if profile=="gui":
                    self.assertNotIn(b"NotoSerifCJK-Regular.ttc",data)
                    self.assertIn(b"NotoSansCJK-Regular.ttc",data)
                    self.assertIn(b"usr/lib/python3.14/tkinter/__init__.py",data)
                else:
                    self.assertNotIn(b"usr/lib/python3.14/tkinter/__init__.py",data)

if __name__=="__main__": unittest.main()
