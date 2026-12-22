"""Plan and verify partition growth, then resize only the installed Ext4 target."""
import errno
import fcntl
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import stat
import time
import zlib

MIB=1024**2
GIB=1024**3
CHUNK=4*MIB
BLKRRPART=0x125f  # Linux x86-64, _IO(0x12, 95) in linux/fs.h
RESCAN_RETRIES=10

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
    try: value=int(str(gib))
    except (ValueError,TypeError): raise ValueError("Enter a positive integer root size in GiB or all")
    if value<1: raise ValueError("Root size must be positive")
    return value*GIB

def ext4_size(path,offset=0):
    with open(path,"rb") as f:
        f.seek(offset+1024); sb=f.read(1024)
    if len(sb)!=1024 or sb[56:58]!=b"\x53\xef": raise ValueError("Root filesystem is not Ext4")
    block_size=1024<<struct.unpack_from("<I",sb,24)[0]
    if block_size not in (1024,2048,4096,8192,16384,32768,65536):
        raise ValueError("Invalid Ext4 block size")
    feature=struct.unpack_from("<I",sb,96)[0]
    blocks=struct.unpack_from("<I",sb,4)[0]
    if feature&0x80: blocks|=struct.unpack_from("<I",sb,0x150)[0]<<32
    return blocks*block_size,block_size,feature,sb[104:120]

def root_geometry(prepared,disk_size,request):
    if not (prepared.get("official") and prepared.get("verified") and prepared.get("filesystem")=="Ext4"):
        raise ValueError("Only verified official Ext4 installation images can be expanded. Recovery images preserve their layout.")
    path=prepared["path"]
    if not stat.S_ISREG(path.stat().st_mode): raise ValueError("Expected temporary regular image")
    if disk_size%512 or disk_size<path.stat().st_size: raise ValueError("Target disk size is incompatible")
    old,parts,root=inspect(path,"Ext4")
    start=root["start"]
    disk_sectors=disk_size//512
    # One MiB of tail space protects GPT backup metadata and alignment.
    limit=disk_sectors-2048
    if old["label"]=="dos":
        if str(request).strip().lower()=="all" and disk_sectors>2**32:
            raise ValueError("MBR cannot use all of a disk larger than 2 TiB. Choose a UEFI/GPT image or explicit smaller capacity.")
        limit=min(limit,2**32)
    max_sectors=limit-start
    if str(request).strip().lower()=="all":
        new_sectors=(limit//2048)*2048-start
    else:
        new_sectors=requested_size(request)//512
    if new_sectors>max_sectors:
        raise ValueError("Requested root capacity exceeds available disk/partition-table space")
    if new_sectors<=root["size"]: raise ValueError("New root partition must be larger than the original; use default to keep it")
    _, block_size,feature,uuid=ext4_size(path,start*512)
    if not feature&0x80 and new_sectors*512//block_size>=2**32:
        raise ValueError("Requested size exceeds this Ext4 image's 32-bit block-count limit")
    return old,parts,root,new_sectors,uuid

def gpt_metadata(f, lba, sectors):
    f.seek(lba*512); header=f.read(512)
    if len(header)!=512 or header[:8]!=b"EFI PART": raise ValueError("Invalid generated GPT header")
    size,crc=struct.unpack_from("<II",header,12)
    current,other,first,last=struct.unpack_from("<QQQQ",header,24)
    entries_lba,count,entry_size,entries_crc=struct.unpack_from("<QIII",header,72)
    if not (92<=size<=512 and current==lba and other in (1,sectors-1)
            and 0<first<=last<sectors and 128<=entry_size<=4096 and 0<count*entry_size<=MIB):
        raise ValueError("Unexpected generated GPT geometry")
    cleared=bytearray(header[:size]); cleared[16:20]=bytes(4)
    if zlib.crc32(cleared)!=crc: raise ValueError("GPT header checksum mismatch")
    entry_bytes=count*entry_size
    entry_sectors=(entry_bytes+511)//512
    if entries_lba+entry_sectors>sectors: raise ValueError("GPT entries outside disk")
    f.seek(entries_lba*512); entries=f.read(entry_sectors*512)
    if len(entries)!=entry_sectors*512 or zlib.crc32(entries[:entry_bytes])!=entries_crc:
        raise ValueError("GPT entries checksum mismatch")
    return [(entries_lba*512,entries),(lba*512,header)]

def make_plan(prepared,disk_size,request,progress=print):
    """Only build partition-table metadata. Sparse planning file is never fully read or written."""
    from installer import Progress
    old,oldparts,root,new_sectors,uuid=root_geometry(prepared,disk_size,request)
    path=prepared["path"]
    progress(Progress("Planning partition geometry","Expanding"))
    with tempfile.TemporaryDirectory(prefix="geometry-",dir=path.parent) as temp:
        out=Path(temp)/"ptable.img"
        with path.open("rb") as src,out.open("wb") as dst:
            sparse_copy(src,dst); dst.truncate(disk_size)
        command(["sfdisk","--no-reread","--no-tell-kernel","-N","2",str(out)],
                input=f"size={new_sectors}\n")
        new,newparts,newroot=inspect(out,"Ext4")
        if old["label"]!=new["label"] or old.get("id")!=new.get("id") or oldparts.keys()!=newparts.keys():
            raise RuntimeError("Partition layout identity changed")
        for n,part in oldparts.items():
            a={k:v for k,v in part.items() if k!="node"}
            b={k:v for k,v in newparts[n].items() if k!="node"}
            if n==2: a["size"]=new_sectors
            if a!=b: raise RuntimeError("Partition identity or geometry changed unexpectedly")
        command(["sfdisk","--verify",str(out)])
        with out.open("rb") as f,path.open("rb") as original:
            mbr=f.read(512)
            if mbr[:440]!=original.read(440) or mbr[510:512]!=b"\x55\xaa":
                raise RuntimeError("Generated MBR changed bootstrap code")
            if new["label"]=="gpt":
                # Backup first, primary second, protective MBR last.
                metadata=gpt_metadata(f,disk_size//512-1,disk_size//512)+gpt_metadata(f,1,disk_size//512)+[(0,mbr)]
            else: metadata=[(0,mbr)]
        for offset,data in metadata:
            if offset<0 or offset+len(data)>disk_size:
                raise RuntimeError("Generated partition metadata outside target")
            if any(offset<(p["start"]+p["size"])*512 and offset+len(data)>p["start"]*512 for p in newparts.values()):
                raise RuntimeError("Generated partition metadata overlaps a partition")
    old_end=(root["start"]+root["size"])*512
    stale=min(max(path.stat().st_size-old_end,0),(new_sectors-root["size"])*512)
    return dict(metadata=metadata,disk_size=disk_size,start=root["start"],sectors=new_sectors,
                old_end=old_end,stale=stale,uuid=uuid,label=old["label"],table_id=old.get("id"),
                partition_id=newroot.get("uuid"),root_bytes=new_sectors*512)

def apply_plan(fd,plan,progress=print):
    """Apply verified table bytes using the installer's already-exclusive disk handle."""
    from installer import Progress
    progress(Progress("Growing target partition","Expanding"))
    def put(offset,data):
        view=memoryview(data)
        while view:
            n=os.pwrite(fd,view,offset)
            if not n: raise IOError("Short partition metadata write")
            view=view[n:]; offset+=n
    # Remove old GPT backup/padding that would lie inside the newly grown root.
    remaining=plan["stale"]; offset=plan["old_end"]
    while remaining:
        n=min(remaining,CHUNK); put(offset,bytes(n)); offset+=n; remaining-=n
    for offset,data in plan["metadata"]: put(offset,data)
    os.fsync(fd)
    for offset,data in plan["metadata"]:
        if os.pread(fd,len(data),offset)!=data:
            raise RuntimeError("Partition-table readback mismatch")

class PartitionNotReady(RuntimeError):
    """The kernel still has the old partition map, or partition 2 is absent."""

def confirmed_partition(disk,plan):
    """Find partition 2 on the exact confirmed disk and verify kernel geometry and device identity."""
    import installer as i
    current=next((d for d in i.eligible_disks() if i.identity(d)==i.identity(disk)),None)
    if not current: raise RuntimeError("Target disk changed, disappeared, or became unsafe")
    parent=Path(current["kname"]).name
    for child in current.get("children",[]):
        name=Path(child["kname"]).name
        sys=Path("/sys/class/block")/name
        if child.get("type")!="part" or not (sys/"partition").is_file(): continue
        if (sys/"partition").read_text().strip()!="2": continue
        if sys.resolve().parent.name!=parent: raise RuntimeError("Root partition parent identity differs")
        if int((sys/"start").read_text())!=plan["start"] or int((sys/"size").read_text())!=plan["sectors"]:
            raise PartitionNotReady("Kernel root partition geometry differs from verified plan")
        path=child["path"]
        meta=os.stat(path,follow_symlinks=False)
        if not stat.S_ISBLK(meta.st_mode) or f"{os.major(meta.st_rdev)}:{os.minor(meta.st_rdev)}"!=child["maj:min"]:
            raise RuntimeError("Root partition device identity changed")
        if i.mounted(child): raise RuntimeError("Root partition is mounted")
        _,_,_,uuid=ext4_size(path)
        if uuid!=plan["uuid"]: raise RuntimeError("Root filesystem UUID changed")
        return path
    raise PartitionNotReady("Expanded root partition is not visible to the kernel")

def refresh_partitions(fd,disk,plan,progress):
    """Wait for probes before rescanning. Never retry identity or safety failures."""
    from installer import Progress, run
    def settle_and_check():
        run(["udevadm","settle","--timeout=20"],timeout=25)
        confirmed_partition(disk,plan)

    for attempt in range(RESCAN_RETRIES+1):
        try:
            # Closing the writer can already have triggered a kernel rescan.
            settle_and_check()
            return
        except PartitionNotReady:
            pass
        try:
            # Use the checked descriptor and errno, independent of blockdev's locale.
            fcntl.ioctl(fd,BLKRRPART)
            break
        except OSError as exc:
            if exc.errno!=errno.EBUSY: raise
            if attempt==RESCAN_RETRIES:
                raise RuntimeError(f"{disk['path']}: partition table still busy after {attempt} retries (BLKRRPART)") from exc
            progress(Progress(f"Waiting for partition scan ({attempt+1}/{RESCAN_RETRIES})","Expanding"))
            time.sleep(1)

    # Device discovery can lag a successful ioctl. Do not start another scan.
    for attempt in range(RESCAN_RETRIES+1):
        try:
            settle_and_check()
            return
        except PartitionNotReady:
            if attempt==RESCAN_RETRIES: raise
            time.sleep(1)

def finish_on_disk(disk,plan,progress=print):
    """The original image was verified before geometry changed. Grow the unmounted Ext4 filesystem."""
    import installer as i
    from installer import Progress
    if not any(i.identity(d)==i.identity(disk) for d in i.eligible_disks()):
        raise RuntimeError("Target disk became unsafe after writing")
    # Advisory whole-disk lock coordinates concurrent tools; parent is not held
    # O_EXCL here because fsck/resize2fs require their own partition handles.
    fd=os.open(disk["path"],os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
    try:
        meta=os.fstat(fd)
        if not stat.S_ISBLK(meta.st_mode) or f"{os.major(meta.st_rdev)}:{os.minor(meta.st_rdev)}"!=disk["maj:min"]:
            raise RuntimeError("Target disk identity changed before filesystem expansion")
        # Do not hold flock while waiting for udev to finish probing the disk.
        refresh_partitions(fd,disk,plan,progress)
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        progress(Progress("Checking target Ext4 filesystem","Checking"))
        command(["e2fsck","-f","-p",confirmed_partition(disk,plan)],ok=(0,1),timeout=1800)
        progress(Progress("Growing target Ext4 filesystem","Expanding"))
        command(["resize2fs",confirmed_partition(disk,plan)],timeout=1800)
        progress(Progress("Verifying expanded Ext4 filesystem","Checking"))
        command(["e2fsck","-f","-p",confirmed_partition(disk,plan)],ok=(0,1),timeout=1800)
        path=confirmed_partition(disk,plan)
        command(["e2fsck","-f","-n",path],timeout=1800)
        size,block_size,_,uuid=ext4_size(path)
        if uuid!=plan["uuid"] or not 0<=plan["root_bytes"]-size<block_size:
            raise RuntimeError("Expanded filesystem capacity or identity does not match partition")
    finally: os.close(fd)
