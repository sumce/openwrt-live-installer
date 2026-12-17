#!/usr/bin/env python3
"""Create a Linux newc cpio archive; ownership is deterministic (root:root).
Rootless build, without mknod, mount or fakeroot.
"""
import gzip
from pathlib import Path
import os
import stat
import sys

root, output=Path(sys.argv[1]), Path(sys.argv[2])
profile=sys.argv[3] if len(sys.argv)>3 else "gui"
if profile not in ("gui","cli"):
    raise SystemExit("Unknown installer edition")
exclude={"boot","tmp","run","dev","proc","sys","var/cache/apk","usr/lib/grub","usr/share/man","usr/share/doc"}
# No Wi-Fi configuration is implemented by either edition. Preserve all kernel
# modules and remaining firmware, including wired Intel/Realtek firmware.
exclude.add("lib/firmware/intel/iwlwifi")
# The GUI uses Noto Sans CJK, not the two large Noto Serif CJK collections.
if profile=="gui":
    exclude.update({"usr/share/fonts/noto/NotoSerifCJK-Regular.ttc",
                    "usr/share/fonts/noto/NotoSerifCJK-Bold.ttc"})
else:
    # Alpine's basic Python package can ship the pure Python Tkinter wrapper
    # even when the native extension is absent. Remove this unusable wrapper.
    for python_dir in (root/"usr/lib").glob("python3.*"):
        exclude.add(str((python_dir/"tkinter").relative_to(root)))
# Directory scaffolding is preserved; temporary content is not.
empty_dirs={"boot","tmp","run","dev","proc","sys","var/cache/apk"}
inode=1
with gzip.open(output,"wb",compresslevel=4) as out:
    offset=0
    def write(data):
        global offset
        out.write(data); offset+=len(data)
    def pad():
        if offset%4: write(b"\0"*(4-offset%4))
    def header(name, mode, size, major=0, minor=0):
        global inode
        name=os.fsencode(name)+b"\0"
        fields=(inode,mode,0,0,1,0,size,0,0,major,minor,len(name),0)
        inode+=1
        write(b"070701"+b"".join(f"{f:08x}".encode() for f in fields)); write(name); pad()
    def special(name, mode, major, minor):
        header(name,mode,0,major,minor)
    def walk(path,rel):
        if rel in exclude and rel not in empty_dirs: return
        st=path.lstat()
        mode=st.st_mode & ~0o6000  # Live root uses no setuid binaries.
        if stat.S_ISDIR(mode):
            header(rel,mode,0)
            if rel not in empty_dirs:
                for p in sorted(path.iterdir(),key=lambda p:p.name):
                    walk(p, p.name if rel=="." else rel+"/"+p.name)
        elif stat.S_ISLNK(mode):
            link=os.fsencode(os.readlink(path))
            header(rel,mode,len(link)); write(link); pad()
        elif stat.S_ISREG(mode):
            header(rel,mode,st.st_size)
            with path.open("rb") as f:
                for buf in iter(lambda:f.read(1024*1024),b""): write(buf)
            pad()
    walk(root,".")
    special("dev/console",stat.S_IFCHR|0o600,5,1)
    special("dev/null",stat.S_IFCHR|0o666,1,3)
    header("TRAILER!!!",0,0)
    if offset%512: write(b"\0"*(512-offset%512))
