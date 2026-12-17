"""Grow verified official x86 images in sparse temporary regular files, never on a live device."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

MIB=1024**2
GIB=1024**3
MAX_GIB=16
CHUNK=4*MIB

def command(args, input=None, ok=(0,), timeout=300):
    p=subprocess.run(args,input=input,text=True,capture_output=True,timeout=timeout)
    if p.returncode not in ok:
        raise RuntimeError(f"{args[0]} (exit {p.returncode}): {(p.stderr + chr(10) + p.stdout).strip()}")
    return p.stdout

def table(path):
    return json.loads(command(["sfdisk","--json",str(path)]))["partitiontable"]

def part_number(part, path):
    # sfdisk renders regular file partition nodes as image.img2 or image.imgp2.
    suffix=part["node"].removeprefix(str(path)).lstrip("p")
    if not suffix.isdigit(): raise ValueError("Unknown partition numbering")
    return int(suffix)

def inspect(path, filesystem):
    t=table(path)
    if t.get("label") not in ("dos","gpt") or t.get("sectorsize",512)!=512:
        raise ValueError("Only standard 512-byte MBR/GPT OpenWrt layouts can be expanded")
    parts=t["partitions"]
    bynum={part_number(p,path):p for p in parts}
    if 1 not in bynum or 2 not in bynum or len(bynum)!=len(parts):
        raise ValueError("Unknown OpenWrt partition layout")
    root=bynum[2]
    start=root["start"]*512
    end=(root["start"]+root["size"])*512
    if end>path.stat().st_size or any(p["start"]+p["size"]>root["start"] for n,p in bynum.items() if n!=2):
        raise ValueError("Root partition is not the last partition")
    with path.open("rb") as f:
        f.seek(start)
        if filesystem=="SquashFS":
            if f.read(4)!=b"hsqs": raise ValueError("Expected SquashFS root partition")
        else:
            f.seek(start+1024+56)
            if f.read(2)!=b"\x53\xef": raise ValueError("Expected Ext4 root partition")
    return t,bynum,root

def sparse_copy(src,dst,start=0,length=None,output_offset=0):
    """Copy only nonzero data chunks to a new/zeroed region of a sparse file."""
    src.seek(start)
    dst.seek(output_offset)
    remaining=length
    while remaining is None or remaining>0:
        data=src.read(CHUNK if remaining is None else min(CHUNK,remaining))
        if not data:
            if remaining: raise IOError("Short image read")
            break
        if data.count(0)==len(data): dst.seek(len(data),os.SEEK_CUR)
        else: dst.write(data)
        if remaining is not None: remaining-=len(data)
    # Seeking alone does not extend a file.
    end=dst.tell()
    if end>os.fstat(dst.fileno()).st_size: dst.truncate(end)

def requested_size(gib):
    try:
        value=int(str(gib))
    except (ValueError,TypeError): raise ValueError("Choose an integer root size in GiB")
    if not 1<=value<=MAX_GIB: raise ValueError(f"Choose a root size between 1 and {MAX_GIB} GiB")
    return value*GIB

def expanded_size(prepared,gib):
    if not prepared.get("official") or not prepared.get("verified") or prepared.get("filesystem") not in ("Ext4","SquashFS"):
        raise ValueError("Expansion is only available for verified official OpenWrt combined images")
    target=requested_size(gib)
    old,parts,root=inspect(prepared["path"],prepared["filesystem"])
    if target<=root["size"]*512:
        raise ValueError("Requested size must exceed the original root partition")
    # Leave one MiB for the GPT backup header and alignment.
    return root["start"]*512+target+MIB

def expand(prepared,gib,progress=print):
    """Return a transient expanded image. Original verified source remains unchanged."""
    from installer import Progress, validate_image
    final_size=expanded_size(prepared,gib)
    target=requested_size(gib)
    source=prepared["path"]
    filesystem=prepared["filesystem"]
    old,oldparts,root=inspect(source,filesystem)
    offset=root["start"]*512
    oldsize=root["size"]*512
    folder=Path(tempfile.mkdtemp(prefix="expanded-",dir=source.parent))
    out=folder/"disk.img"
    try:
        progress(Progress("Expanding root partition","Expanding"))
        with source.open("rb") as src,out.open("wb") as dst:
            sparse_copy(src,dst)
            dst.truncate(final_size)
        # sfdisk updates the existing partition, preserving IDs, boot partition and type.
        command(["sfdisk","--no-reread","--no-tell-kernel","-N","2",str(out)],
                input=f"size={target//512}\n")
        new,newparts,newroot=inspect(out,filesystem)
        if old["label"]!=new["label"] or old.get("id")!=new.get("id") or oldparts.keys()!=newparts.keys():
            raise RuntimeError("Partition layout identity changed")
        for n,part in oldparts.items():
            a={k:v for k,v in part.items() if k!="node"}
            b={k:v for k,v in newparts[n].items() if k!="node"}
            if n==2: a["size"]=target//512
            if a!=b: raise RuntimeError("Partition identity or geometry changed unexpectedly")
        command(["sfdisk","--verify",str(out)])
        # Remove the old image's trailing padding/backup GPT within the newly grown root.
        old_end=offset+oldsize
        stale=source.stat().st_size-old_end
        if stale:
            with out.open("r+b") as dst:
                dst.seek(old_end)
                remaining=min(stale,target-oldsize)
                while remaining:
                    chunk=min(remaining,CHUNK)
                    dst.write(bytes(chunk)); remaining-=chunk
        if filesystem=="Ext4":
            progress(Progress("Expanding Ext4 filesystem","Expanding"))
            rootfile=folder/"root.ext4"
            with source.open("rb") as src,rootfile.open("wb") as dst:
                sparse_copy(src,dst,offset,oldsize)
                dst.truncate(target)
            command(["e2fsck","-f","-p",str(rootfile)],ok=(0,1))
            command(["resize2fs",str(rootfile)])
            # Real OpenWrt images can require resize-inode metadata correction
            # after offline growth. Repair only the temporary regular file,
            # then require a completely clean read-only check.
            command(["e2fsck","-f","-p",str(rootfile)],ok=(0,1))
            command(["e2fsck","-f","-n",str(rootfile)])
            # Overwrite the old root region faithfully, including any changed-to-zero blocks;
            # only skip zeros in the newly-added (already zero) extent.
            with rootfile.open("rb") as src,out.open("r+b") as dst:
                dst.seek(offset)
                remaining=oldsize
                while remaining:
                    data=src.read(min(CHUNK,remaining))
                    if not data: raise IOError("Short filesystem read")
                    dst.write(data); remaining-=len(data)
                sparse_copy(src,dst,oldsize,target-oldsize,offset+oldsize)
            rootfile.unlink()
        # SquashFS stays untouched; OpenWrt initializes its writable overlay on first boot.
        validate_image(out)
        h=hashlib.sha256()
        done=0
        with out.open("rb") as f:
            while data:=f.read(CHUNK):
                h.update(data); done+=len(data)
                progress(Progress("Checking expanded image","Checking",done,final_size))
        return dict(prepared,path=out,size=final_size,digest=h.hexdigest(),root_gib=int(gib))
    except BaseException:
        shutil.rmtree(folder,ignore_errors=True)
        raise
