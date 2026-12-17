#!/usr/bin/env python3
"""Non-destructive checks inside the built live guest."""
import importlib.util
from pathlib import Path
import shutil
import subprocess
import sys
import installer

def main():
    profile = installer.edition()
    tk = importlib.util.find_spec("_tkinter") is not None
    tkinter_wrapper = importlib.util.find_spec("tkinter") is not None
    xorg = shutil.which("Xorg") is not None
    xinit = shutil.which("xinit") is not None
    if profile=="gui":
        if not all((tk,tkinter_wrapper,xorg,xinit)):
            raise RuntimeError("GUI edition is missing Tk or X.Org")
        import tkinter
        tkinter.Tcl()
        if not Path("/usr/share/fonts/noto/NotoSansCJK-Regular.ttc").is_file():
            raise RuntimeError("GUI edition is missing the Chinese sans-serif font")
    else:
        if any((tk,tkinter_wrapper,xorg,xinit)):
            raise RuntimeError("CLI edition unexpectedly includes graphical dependencies")
    p=subprocess.run([sys.executable,str(Path(__file__).with_name("installer.py"))],
                     input="6\n",capture_output=True,text=True,timeout=15,check=True)
    if "Configure network" not in p.stdout or "Install official OpenWrt" not in p.stdout:
        raise RuntimeError("Terminal installer did not display its menu")
    print("OWRT_LIVE_SMOKE_OK_"+installer.boot_mode()+"_"+profile.upper())

if __name__=="__main__":
    try: main()
    except Exception as exc:
        print("OWRT_LIVE_SMOKE_ERROR: "+str(exc))
        raise SystemExit(1)
