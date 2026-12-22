"""Simulate kernel and udev timing without opening a host block device."""
import errno
import os
from pathlib import Path
import stat
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import call, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import capacity as c
import installer as i


class PartitionRefreshTest(unittest.TestCase):
    def setUp(self):
        self.disk={"path":"/dev/test","maj:min":"8:0","kname":"test","size":16*c.GIB}
        self.plan={"root_bytes":16759552*1024,"uuid":b"x"*16}
        self.settle=self.enterContext(patch.object(i,"run"))
        self.check=self.enterContext(patch.object(c,"confirmed_partition"))
        self.ioctl=self.enterContext(patch.object(c.fcntl,"ioctl"))
        self.sleep=self.enterContext(patch.object(c.time,"sleep"))
        self.progress=[]

    def refresh(self):
        c.refresh_partitions(42,self.disk,self.plan,self.progress.append)

    def test_verified_map_needs_no_ioctl(self):
        self.refresh()
        self.settle.assert_called_once_with(["udevadm","settle","--timeout=20"],timeout=25)
        self.check.assert_called_once_with(self.disk,self.plan)
        self.ioctl.assert_not_called()

    def test_busy_then_already_ready(self):
        self.check.side_effect=[c.PartitionNotReady(),"/dev/test2"]
        self.ioctl.side_effect=OSError(errno.EBUSY,"busy")
        self.refresh()
        self.ioctl.assert_called_once_with(42,c.BLKRRPART)
        self.sleep.assert_called_once_with(1)

    def test_transient_busy_then_delayed_discovery_finishes_resize(self):
        part="/dev/test2"
        self.check.side_effect=[c.PartitionNotReady() for _ in range(3)]+[part]*5
        self.ioctl.side_effect=[OSError(errno.EBUSY,"busy"),0]
        meta=SimpleNamespace(st_mode=stat.S_IFBLK,st_rdev=os.makedev(8,0))
        with (patch.object(i,"eligible_disks",return_value=[self.disk]),
              patch.object(c.os,"open",return_value=42), patch.object(c.os,"close") as close,
              patch.object(c.os,"fstat",return_value=meta), patch.object(c.fcntl,"flock"),
              patch.object(c,"command") as command,
              patch.object(c,"ext4_size",return_value=(self.plan["root_bytes"],4096,0,self.plan["uuid"]))):
            c.finish_on_disk(self.disk,self.plan,self.progress.append)
        self.assertEqual(self.ioctl.call_args_list,[call(42,c.BLKRRPART)]*2)
        self.assertEqual(self.settle.call_count,4)
        self.assertEqual(self.sleep.call_args_list,[call(1)]*2)
        self.assertEqual([x.args[0] for x in command.call_args_list],[
            ["e2fsck","-f","-p",part],["resize2fs",part],
            ["e2fsck","-f","-p",part],["e2fsck","-f","-n",part]])
        close.assert_called_once_with(42)

    def test_persistent_busy_is_bounded(self):
        self.check.side_effect=c.PartitionNotReady()
        self.ioctl.side_effect=OSError(errno.EBUSY,"busy")
        with self.assertRaisesRegex(RuntimeError,"still busy"):
            self.refresh()
        self.assertEqual(self.ioctl.call_count,1+c.RESCAN_RETRIES)
        self.assertEqual(self.sleep.call_count,c.RESCAN_RETRIES)

    def test_stale_map_after_success_is_fatal(self):
        self.check.side_effect=c.PartitionNotReady("wrong size")
        with self.assertRaisesRegex(c.PartitionNotReady,"wrong size"):
            self.refresh()
        self.ioctl.assert_called_once()
        self.assertEqual(self.sleep.call_count,c.RESCAN_RETRIES)

    def test_unsafe_or_replaced_device_aborts_retries(self):
        self.check.side_effect=[c.PartitionNotReady(),RuntimeError("unsafe")]
        self.ioctl.side_effect=OSError(errno.EBUSY,"busy")
        with self.assertRaisesRegex(RuntimeError,"unsafe"):
            self.refresh()
        self.ioctl.assert_called_once()

    def test_other_ioctl_errors_are_fatal(self):
        self.check.side_effect=c.PartitionNotReady()
        self.ioctl.side_effect=OSError(errno.EIO,"I/O error")
        with self.assertRaises(OSError) as failure:
            self.refresh()
        self.assertEqual(failure.exception.errno,errno.EIO)
        self.sleep.assert_not_called()

    def test_udev_failure_stops_before_scan(self):
        self.settle.side_effect=RuntimeError("udev timeout")
        with self.assertRaisesRegex(RuntimeError,"udev timeout"):
            self.refresh()
        self.check.assert_not_called()
        self.ioctl.assert_not_called()
