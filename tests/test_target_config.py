"""Initial OpenWrt LAN settings: validate and mutate only a regular image."""
import hashlib
import io
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import target_config as c
import installer

class TestTargetConfig(unittest.TestCase):
    def test_validation(self):
        v=c.validate("172.22.2.23","255.255.255.0","off","172.22.2.1","1.1.1.1, 8.8.8.8")
        self.assertEqual(v["prefix"],24)
        self.assertEqual(v["dns"],("1.1.1.1","8.8.8.8"))
        self.assertIn(b"uci set dhcp.lan.dhcpv4=disabled",c.script(v))
        self.assertNotIn(b"network.wan",c.script(v))
        self.assertEqual(c.validate("192.168.1.1/24")["pool"],(100,150))
        v=c.validate("10.0.0.2/29",dhcp="on",gateway="10.0.0.1")
        self.assertEqual(v["pool"],(3,4))
        for args in [("192.168.1.0/24",),("192.168.1.255",),
                     ("10.0.0.0/31",),("192.168.1.2;reboot",),
                     ("192.168.1.2","24","off","192.168.2.1"),
                     ("192.168.1.2","24","off","","1.1.1.1;reboot")]:
            with self.assertRaises(ValueError): c.validate(*args)
    def test_default_and_local_restore(self):
        self.assertFalse(c.supported(dict(official=False,verified=True,filesystem="Ext4")))
        prepared={"path":Path("/tmp/unused.img")}
        with patch.object(installer,"install") as install,patch.object(c,"customized_image") as custom:
            installer.install_with_capacity(prepared,{"path":"/dev/test"},"ERASE /dev/test")
            install.assert_called_once()
            custom.assert_not_called()
            with self.assertRaises(ValueError):
                installer.install_with_capacity(prepared,{"path":"/dev/test"},"WRONG",config={})
            custom.assert_not_called()
    @unittest.skipUnless(all(shutil.which(x) for x in ("sfdisk","blkid","mformat","mdir","mcopy","debugfs","mkfs.ext4")),"disk tooling required")
    def test_only_boot_partition_changed(self):
        with tempfile.TemporaryDirectory() as td:
            directory=Path(td)
            for bootfs,rootfs in (("fat","Ext4"),("ext4","SquashFS")):
                with self.subTest(bootfs=bootfs):
                    work=directory/bootfs; work.mkdir()
                    region=work/"boot"
                    with region.open("wb") as f: f.truncate(8*1024**2)
                    cmd=["mformat","-i",str(region),"::"] if bootfs=="fat" else ["mkfs.ext4","-q","-F",str(region)]
                    subprocess.run(cmd,check=True,capture_output=True)
                    source=work/"source.img"
                    off=2048*512
                    size=region.stat().st_size
                    root=off+size
                    disk=bytearray(root+8*1024**2)
                    disk[510:512]=b"\x55\xaa"
                    struct.pack_into("<B3sB3sII",disk,446,0x80,b"\0"*3,0x83,b"\0"*3,off//512,size//512)
                    struct.pack_into("<B3sB3sII",disk,462,0,b"\0"*3,0x83,b"\0"*3,root//512,16384)
                    disk[off:root]=region.read_bytes()
                    if rootfs=="Ext4": disk[root+1080:root+1082]=b"\x53\xef"
                    else: disk[root:root+4]=b"hsqs"
                    source.write_bytes(disk)
                    out=work/"custom"; out.mkdir()
                    prepared=dict(path=source,official=True,verified=True,filesystem=rootfs,
                                  digest=hashlib.sha256(disk).hexdigest(),size=len(disk))
                    config=c.validate("10.0.0.1/24")
                    result=c.customized_image(prepared,config,out,lambda _:None)
                    changed=result["path"].read_bytes()
                    self.assertEqual(source.read_bytes(),disk)
                    self.assertEqual(changed[:off],disk[:off])
                    self.assertEqual(changed[root:],disk[root:])
                    self.assertEqual(len(changed),len(disk))
                    self.assertEqual(result["digest"],hashlib.sha256(changed).hexdigest())
                    with tarfile.open(out/c.ARCHIVE) as tar:
                        self.assertEqual(tar.getnames(),[c.SCRIPT])
                        self.assertEqual(tar.extractfile(c.SCRIPT).read(),c.script(config))
                    other=work/"second";other.mkdir()
                    with self.assertRaises(RuntimeError):
                        c.customized_image(result,config,other,lambda _:None)

if __name__=="__main__": unittest.main()
