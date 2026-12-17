"""Actual Tk widgets under Xvfb; never read or alter host network/disks."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parent.parent/"src"))

@unittest.skipUnless(os.environ.get("DISPLAY"),"requires a graphical display")
class DesktopTest(unittest.TestCase):
    def test_fullscreen_navigation_language(self):
        import tkinter as tk
        import desktop
        from gui_strings import LANGUAGES
        root=tk.Tk()
        try:
            ui=desktop.Desktop(root,scan=False)
            root.update()
            self.assertEqual(root.winfo_width(),root.winfo_screenwidth())
            self.assertEqual(root.winfo_height(),root.winfo_screenheight())
            ui.v("method").set("manual")
            ui.v("address").set("172.22.2.23")
            ui.v("prefix").set("24")
            # Preserve network fields while switching all languages and pages.
            for label in LANGUAGES.values():
                ui.set_language(label)
                root.update()
                self.assertEqual(ui.v("address").get(),"172.22.2.23")
                self.assertEqual(ui.v("prefix").get(),"24")
                self.assertEqual(root.winfo_width(),root.winfo_screenwidth())
                ui.set_page("source")
                root.update()
                self.assertEqual(ui.imgbox.current(),-1)
                ui.change_source_mode("offline")
                root.update()
                ui.change_source_mode("online")
                ui.set_page("network")
            # Target navigation is safe and installation never enables without an image.
            with patch.object(ui,"scan_disks"):
                ui.set_page("disk")
            root.update()
            self.assertTrue(any(state=="disabled" for _,state in ui.controls))
            # Optional target config is independent of the Live network.
            ui.prepared={"name":"test.img","size":123,"filesystem":"SquashFS","official":True,"verified":True}
            ui.set_page("settings")
            root.update()
            self.assertIsNone(ui.target_settings())
            ui.v("target_mode").set("custom")
            ui.v("target_lan").set("172.22.2.99")
            ui.sync_controls()
            self.assertEqual(ui.target_settings()["address"],"172.22.2.99")
            self.assertEqual(ui.v("address").get(),"172.22.2.23")
            for label in LANGUAGES.values():
                ui.set_language(label)
                root.update()
                self.assertEqual(ui.target_settings()["address"],"172.22.2.99")
            with patch.object(ui,"scan_disks"):
                ui.set_page("disk")
            # Recovery-capable and local images must never show resize controls.
            for filesystem,official in (("SquashFS",True),("Ext4",False),("Ext4",True)):
                ui.prepared={"name":"test.img","size":123,"filesystem":filesystem,"official":official,"verified":True}
                ui.render(); root.update()
                self.assertEqual(ui.capacity_entry is not None,filesystem=="Ext4" and official)
        finally:
            root.destroy()
