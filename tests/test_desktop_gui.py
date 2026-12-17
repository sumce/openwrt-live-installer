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
        finally:
            root.destroy()
