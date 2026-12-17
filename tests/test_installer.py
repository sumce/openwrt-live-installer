import gzip
import hashlib
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parent.parent/"src"))
import installer as i

def image():
    b=bytearray(2*1024*1024)
    b[510:512]=b"\x55\xaa"
    b[450]=0x83
    struct.pack_into("<II",b,454,2048,2048)
    return bytes(b)

def disk(**kw):
    d=dict(path="/dev/test",kname="/dev/test",type="disk",size=10**9,ro=False,rm=False,tran="sata",
      model="test",serial="test01",mountpoints=[None],label=None,fstype=None,children=[],**{"maj:min":"8:0"})
    d.update(kw); return d

class TestInstaller(unittest.TestCase):
    def test_versions(self):
        page='<a href="25.12.3/">25.12.3</a><a href="25.12.12/">25.12.12</a><a href="25.12.12-rc2/">RC</a><a href="foo/">foo</a>'
        self.assertEqual(i.versions_from_html(page),["25.12.12","25.12.12-rc2","25.12.3"])
    def test_checksums(self):
        h="a"*64
        name="openwrt-x86-64-generic-squashfs-combined-efi.img.gz"
        self.assertEqual(i.checksum_entries(h+" *"+name+"\n"+h+" *rootfs.img.gz"),{name:h})
    def test_urls(self):
        self.assertTrue(i.valid_url("https://downloads.openwrt.org/releases/"))
        self.assertFalse(i.valid_url("http://downloads.openwrt.org/"))
        self.assertFalse(i.valid_url("https://downloads.openwrt.org.evil.com/"))
    def test_disk_protection(self):
        self.assertFalse(i.blocked_reason(disk()))
        self.assertTrue(i.blocked_reason(disk(tran="usb")))
        self.assertTrue(i.blocked_reason(disk(rm=True)))
        self.assertTrue(i.blocked_reason(disk(ro=True)))
        self.assertTrue(i.blocked_reason(disk(label=i.LABEL)))
        self.assertTrue(i.blocked_reason(disk(children=[disk(type="part",mountpoints=["/tmp"])])))
        self.assertTrue(i.blocked_reason(disk(children=[disk(type="part",mountpoints=["[SWAP]"])])))
        self.assertTrue(i.blocked_reason(disk(children=[disk(type="crypt")])))
    def test_prepare_local(self):
        with tempfile.TemporaryDirectory() as temp,patch.object(i,"WORK",Path(temp)/"work"):
            src=Path(temp)/"test.img.gz"
            with gzip.open(src,"wb") as f: f.write(image())
            sha=hashlib.sha256(src.read_bytes()).hexdigest()
            prepared=i.prepare_image(local=str(src),expected=sha,progress=lambda _:None)
            self.assertEqual(prepared["digest"],hashlib.sha256(image()).hexdigest())
            self.assertEqual(prepared["size"],len(image()))
            self.assertTrue(prepared["verified"])
            i.cleanup(prepared)
            with self.assertRaisesRegex(RuntimeError,"SHA-256 mismatch"):
                i.prepare_image(local=str(src),expected="0"*64,progress=lambda _:None)
    def test_reject_raw_rootfs(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/"a.img"
            p.write_bytes(bytes(2*1024*1024))
            with self.assertRaises(RuntimeError): i.validate_image(p)
    def test_confirmation_and_disk_change(self):
        d=disk()
        prepared={"size":100}
        with patch.object(i,"eligible_disks",return_value=[d]),patch.object(i.os,"open") as op:
            with self.assertRaisesRegex(ValueError,"confirmation"): i.install(prepared,d,"YES")
            op.assert_not_called()
        with patch.object(i,"eligible_disks",return_value=[disk(serial="other")]),patch.object(i.os,"open") as op:
            with self.assertRaisesRegex(RuntimeError,"changed"): i.install(prepared,d,"ERASE /dev/test")
            op.assert_not_called()

if __name__=="__main__": unittest.main()
