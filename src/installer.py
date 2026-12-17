#!/usr/bin/env python3
"""OpenWrt Live Installer - shared terminal and desktop installation backend."""
import gzip
import hashlib
import html.parser
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import time
import concurrent.futures
import urllib.parse
import urllib.request

TITLE = "OpenWrt Live Installer"
BASE = "https://downloads.openwrt.org"
HOSTS = {"downloads.openwrt.org", "downloads.cdn.openwrt.org"}
SOURCES = {
    "Official": BASE,
    "Official CDN": "https://downloads.cdn.openwrt.org",
    "USTC (China)": "https://mirrors.ustc.edu.cn/openwrt",
    "NJU (China)": "https://mirrors.nju.edu.cn/openwrt",
}
MIRROR_HOSTS = {urllib.parse.urlsplit(url).hostname for url in SOURCES.values()}
LABEL = "OWRT_INSTALL"
MAX_IMAGE = 1024 * 1024 * 1024
CHUNK = 4 * 1024 * 1024
WORK = Path("/run/openwrt-installer")
VERSION = re.compile(r"\d+\.\d+(?:\.\d+)?(?:-rc\d+)?")
FILENAME = re.compile(r"openwrt-[A-Za-z0-9.\-]+-generic-(?:ext4|squashfs)-combined(?:-efi)?\.img\.gz")
HEX = re.compile(r"[a-fA-F0-9]{64}")

def run(args, timeout=20):
    p = subprocess.run(args, text=True, capture_output=True, timeout=timeout)
    if p.returncode:
        raise RuntimeError(f"{args[0]}: {p.stderr.strip() or p.stdout.strip() or p.returncode}")
    return p.stdout.strip()

def valid_url(url, mirror=False):
    p = urllib.parse.urlsplit(url)
    return (p.scheme == "https" and p.hostname in (MIRROR_HOSTS if mirror else HOSTS)
            and p.port in (None,443) and p.username is None and p.password is None)

class OfficialRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, mirror=False):
        self.mirror=mirror
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not valid_url(newurl, self.mirror):
            raise ValueError("Refusing redirect outside HTTPS OpenWrt download servers")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def remote(url, mirror=False, timeout=30, sample=False):
    if not valid_url(url, mirror):
        raise ValueError("Only approved HTTPS download servers are allowed")
    headers={"User-Agent": "OpenWrt-Live-Installer/0.3"}
    if sample: headers["Range"]="bytes=0-131071"
    return urllib.request.build_opener(OfficialRedirect(mirror)).open(
        urllib.request.Request(url, headers=headers), timeout=timeout)

def download_url(item, source="Official"):
    if source not in SOURCES: raise ValueError("Unknown download source")
    original=urllib.parse.urlsplit(item["url"])
    if not valid_url(item["url"]) or original.query or original.fragment:
        raise ValueError("Invalid official image URL")
    version=item["version"]
    directory="/snapshots/targets/x86/64/" if version=="snapshot" else f"/releases/{version}/targets/x86/64/"
    if (version!="snapshot" and not VERSION.fullmatch(version)) or original.path!=directory+item["name"]:
        raise ValueError("Invalid official image path")
    if not FILENAME.fullmatch(item["name"]): raise ValueError("Invalid official image name")
    return SOURCES[source]+original.path

def probe_sources(item):
    """Small parallel HTTPS samples, not a guarantee of full-image speed."""
    def probe(source):
        started=time.monotonic()
        try:
            with remote(download_url(item,source),mirror=True,timeout=5,sample=True) as response:
                data=response.read(128*1024)
                if not data or not data.startswith(b"\x1f\x8b"): raise RuntimeError("Not an image")
            elapsed=max(time.monotonic()-started,0.001)
            return source,len(data)/1024/elapsed
        except Exception:
            return source,None
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(SOURCES)) as pool:
        return dict(pool.map(probe,SOURCES))

def test_connection():
    with remote(BASE+"/releases/",timeout=10) as response:
        response.read(128)
    return network_status()


def read_web(url, limit=4*1024*1024):
    def get(address):
        with remote(address) as response:
            data = response.read(limit+1)
            if len(data) > limit:
                raise RuntimeError("Server response too large")
            return data.decode("utf-8")
    try:
        return get(url)
    except (OSError, TimeoutError):
        if not url.startswith(BASE+"/"): raise
        return get(SOURCES["Official CDN"]+url[len(BASE):])

class Links(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs=[]
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.hrefs.extend(v for k,v in attrs if k == "href" and v)

def versions_from_html(page):
    parser=Links()
    parser.feed(page)
    versions={urllib.parse.unquote(v.rstrip("/").split("/")[-1]) for v in parser.hrefs}
    def key(v):
        a, _, rc=v.partition("-rc")
        nums=tuple(map(int,a.split(".")))
        return (nums+(0,)*(3-len(nums)), not rc, int(rc or 0))
    return sorted((v for v in versions if VERSION.fullmatch(v)), key=key, reverse=True)

def versions():
    return versions_from_html(read_web(BASE + "/releases/")) + ["snapshot"]

def checksum_entries(text):
    entries={}
    for line in text.splitlines():
        match=re.fullmatch(r"([a-fA-F0-9]{64})\s+\*?(\S+)", line.strip())
        if match:
            checksum, name = match.groups()
            if FILENAME.fullmatch(name):
                entries[name]=checksum.lower()
    return entries

def images(version):
    if version == "snapshot":
        url=BASE+"/snapshots/targets/x86/64/"
        prefix="openwrt-x86-64-"
    elif VERSION.fullmatch(version):
        url=BASE+f"/releases/{version}/targets/x86/64/"
        prefix=f"openwrt-{version}-x86-64-"
    else:
        raise ValueError("Invalid OpenWrt version")
    found=[]
    for name, checksum in checksum_entries(read_web(url+"sha256sums", 64*1024*1024)).items():
        if not name.startswith(prefix): continue
        found.append(dict(name=name, sha256=checksum, url=url+name,
                          filesystem="SquashFS" if "-squashfs-" in name else "Ext4",
                          boot="UEFI" if "-efi.img.gz" in name else "BIOS",
                          version=version))
    if not found:
        raise RuntimeError("No official combined x86/64 disk images found for this version")
    return sorted(found, key=lambda item:(item["boot"]!=boot_mode(),item["filesystem"]!="SquashFS"))

def boot_mode():
    return "UEFI" if Path("/sys/firmware/efi").exists() else "BIOS"

def edition():
    """Read the build-time edition marker; previous images default to GUI."""
    try:
        value=Path("/opt/openwrt-installer/profile").read_text().strip()
    except FileNotFoundError:
        return "gui"
    if value not in ("gui","cli"):
        raise RuntimeError("Invalid installer edition")
    return value

def fmt_image(item):
    return f"{item['filesystem']} / {item['boot']} / {item['name']}"

def interfaces():
    return [item["ifname"] for item in json.loads(run(["ip","-j","link","show"]))
            if item.get("ifname")!="lo" and item.get("link_type")=="ether"]

def network_status():
    return run(["ip","-br","addr","show"])+"\n"+run(["ip","route","show"])

def parse_ipv4(address, netmask=""):
    """Accept bare IPv4, CIDR or a separate prefix/dotted subnet mask."""
    address=address.strip()
    if not address: raise ValueError("Enter an IPv4 address")
    if "/" not in address:
        address += "/" + (str(netmask).strip().lstrip("/") or "24")
    return ipaddress.IPv4Interface(address)

def configure_network(interface, method, address="", gateway="", dns="", netmask=""):
    if interface not in interfaces():
        raise ValueError("Invalid network interface")
    if method not in ("dhcp","manual"):
        raise ValueError("Invalid network method")
    if method == "manual":
        addr=parse_ipv4(address,netmask)
        gw=ipaddress.IPv4Address(gateway.strip()) if gateway.strip() else None
        dns_list=[str(ipaddress.IPv4Address(t)) for t in re.split(r"[,\s]+",dns.strip()) if t]
        if gw and gw not in addr.network: raise ValueError("Gateway is outside the selected network")
    run(["ip","link","set","dev",interface,"up"])
    run(["ip","-4","addr","flush","dev",interface])
    # Remove only IPv4 routes on the selected interface.
    run(["ip","-4","route","flush","dev",interface])
    if method == "dhcp":
        run(["/bin/busybox","udhcpc","-i",interface,"-n","-q","-t","5","-T","3",
             "-s","/opt/openwrt-installer/udhcpc.sh"], timeout=35)
    else:
        run(["ip","addr","add",str(addr),"dev",interface])
        if gw: run(["ip","route","replace","default","via",str(gw),"dev",interface])
        Path("/etc/resolv.conf").write_text("".join(f"nameserver {d}\n" for d in dns_list))
    return network_status()

def tree(item):
    yield item
    for child in item.get("children",[]):
        yield from tree(child)

def disk_inventory():
    fields="PATH,KNAME,TYPE,SIZE,MODEL,SERIAL,TRAN,RM,RO,MOUNTPOINTS,FSTYPE,LABEL,MAJ:MIN,LOG-SEC"
    return json.loads(run(["lsblk","-J","-b","-p","--tree","-o",fields]))["blockdevices"]

def mounted(item):
    return any(x for x in item.get("mountpoints") or [] if x)

def blocked_reason(disk):
    if disk.get("type")!="disk": return "Not a whole physical/virtual disk"
    if disk.get("ro"): return "Read-only"
    if not disk.get("size"): return "Size unavailable"
    # Removable devices, and especially the boot image media, are never writable.
    if disk.get("rm") or disk.get("tran") == "usb" or re.search(r"/usb\d+/", str((Path("/sys/class/block") / Path(disk["kname"]).name).resolve())):
        return "USB/removable disk protected"
    for item in tree(disk):
        if item.get("label") == LABEL or item.get("fstype") == "iso9660":
            return "Live/ISO disk protected"
        if mounted(item):
            return "Mounted/in use"
        if item.get("type") not in ("disk","part"):
            return "Active device mapping"
        name=Path(item["kname"]).name
        holders=Path("/sys/class/block")/name/"holders"
        if holders.is_dir() and any(holders.iterdir()):
            return "Active holder"
    return ""

def disk_list():
    return [dict(d, reason=blocked_reason(d)) for d in disk_inventory() if d.get("type")=="disk"]

def eligible_disks():
    return [d for d in disk_list() if not d["reason"]]

def identity(d):
    return tuple(d.get(x) for x in ("path","maj:min","size","model","serial","tran","log-sec"))

def describe(d):
    return f"{d['path']}  {int(d['size'])/1024**3:.2f} GiB  {d.get('model') or ''} {d.get('serial') or ''}".strip()

def local_partitions():
    return [item for d in disk_inventory() for item in tree(d)
            if item.get("type")=="part" and item.get("fstype") in ("vfat","exfat","ntfs","ntfs3","ext2","ext3","ext4") and not mounted(item)]

def mount_local(part):
    item=next((p for p in local_partitions() if p["path"]==part),None)
    if not item: raise ValueError("Partition is not available")
    mountpoint=Path("/mnt/images") / Path(part).name
    mountpoint.mkdir(parents=True,exist_ok=True)
    options="ro,nodev,nosuid,noexec"
    if item.get("fstype") in ("ext3","ext4"): options+=",noload"
    if item.get("fstype") in ("ntfs","ntfs3"): 
        run(["mount","-t","ntfs3","-o",options,part,str(mountpoint)])
    else:
        run(["mount","-o",options,part,str(mountpoint)])
    return str(mountpoint)

def workdir():
    WORK.mkdir(parents=True,exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="image-",dir=WORK))

class Progress(str):
    def __new__(cls, message, phase=None, done=0, total=None, speed=None):
        obj=super().__new__(cls,message)
        obj.phase,obj.done,obj.total,obj.speed=phase,done,total,speed
        return obj

class Cancelled(Exception):
    pass

def stream_copy(inp,out,limit,progress,phase,total_size=None):
    h=hashlib.sha256()
    total=0
    started=time.monotonic()
    progress(Progress(phase,phase,0,total_size))
    while True:
        data=inp.read(256*1024 if phase=="Downloading/copying" else CHUNK)
        if not data: break
        total+=len(data)
        if total>limit: raise RuntimeError("Image exceeds the installer size limit")
        out.write(data); h.update(data)
        speed=total/max(time.monotonic()-started,0.001)
        progress(Progress(f"{phase}: {total/1024**2:.1f} MiB",phase,total,total_size,speed))
    return total,h.hexdigest()

def validate_image(path):
    size=path.stat().st_size
    if size<1024*1024 or size%512:
        raise RuntimeError("Not a plausible whole disk image")
    with path.open("rb") as f:
        sector=f.read(512)
        if sector[510:512]!=b"\x55\xaa":
            raise RuntimeError("Missing MBR disk signature; rootfs-only images are not supported")
        entries=[sector[446+i*16:462+i*16] for i in range(4)]
        valid=[]
        for e in entries:
            ptype=e[4]
            start,count=struct.unpack_from("<II",e,8)
            if ptype and count:
                if not start: raise RuntimeError("Invalid partition table")
                if ptype!=0xee and (start+count)*512>size:
                    raise RuntimeError("Image partition extends past end")
                valid.append(ptype)
        if not valid: raise RuntimeError("No partition table; choose a combined disk image")
        if 0xee in valid:
            if f.read(8)!=b"EFI PART": raise RuntimeError("Invalid GPT header")
    return size

def prepare_image(item=None, local=None, expected=None, progress=print, source="Official"):
    """Download/copy and verify before the target disk is opened."""
    temp=workdir()
    try:
        compressed=temp/"source"
        if item:
            name, expected=item["name"],item["sha256"]
            if not FILENAME.fullmatch(name) or not HEX.fullmatch(expected):
                raise ValueError("Invalid official image metadata")
            inp=remote(download_url(item,source),mirror=True)
        else:
            if not local: raise ValueError("No image selected")
            name=Path(local).name
            if not name.endswith((".img",".img.gz")): raise ValueError("Use a whole-disk .img/.img.gz")
            if expected and not HEX.fullmatch(expected.strip()): raise ValueError("Invalid SHA-256")
            inp=open(local,"rb")
        if item:
            length=inp.headers.get("Content-Length")
            total_size=int(length) if length and length.isdigit() else None
        else:
            total_size=Path(local).stat().st_size
        with inp,compressed.open("wb") as out:
            _, actual=stream_copy(inp,out,MAX_IMAGE,progress,"Downloading/copying",total_size)
        if expected and actual.lower()!=expected.strip().lower():
            raise RuntimeError("SHA-256 mismatch! No disk was written. Refresh snapshot metadata and retry.")
        progress("Source SHA-256 "+actual+(" (verified)" if expected else " (local, not independently verified)"))
        raw=temp/"disk.img"
        if name.endswith(".gz"):
            with gzip.open(compressed,"rb") as inp,raw.open("wb") as out:
                size,digest=stream_copy(inp,out,MAX_IMAGE,progress,"Decompressing")
            compressed.unlink()
        else:
            compressed.rename(raw)
            h=hashlib.sha256()
            with raw.open("rb") as f:
                for data in iter(lambda:f.read(CHUNK),b""): h.update(data)
            size,digest=raw.stat().st_size,h.hexdigest()
        validate_image(raw)
        return dict(path=raw,size=size,digest=digest,name=name,verified=bool(expected),
                    filesystem=item["filesystem"] if item else None, official=bool(item))
    except BaseException:
        shutil.rmtree(temp,ignore_errors=True)
        raise

def cleanup(prepared):
    if prepared: shutil.rmtree(prepared["path"].parent,ignore_errors=True)

def install_with_capacity(prepared,disk,confirmation,progress=print,root_gib=None,config=None):
    if confirmation != f"ERASE {disk['path']}":
        raise ValueError("Exact confirmation text required")
    if config is not None:
        import target_config
        with tempfile.TemporaryDirectory(prefix="initial-lan-",dir=prepared["path"].parent) as directory:
            customized=target_config.customized_image(prepared,config,directory,progress)
            return install_with_capacity(customized,disk,confirmation,progress,root_gib)
    if not root_gib:
        return install(prepared,disk,confirmation,progress)
    import capacity
    if not (prepared.get("official") and prepared.get("verified") and prepared.get("filesystem")=="Ext4"):
        raise ValueError("Recovery and local restore must preserve the original partition layout")
    if not any(identity(d)==identity(disk) for d in eligible_disks()):
        raise RuntimeError("Disk disappeared, changed, or became unsafe")
    if int(run(["blockdev","--getss",disk["path"]]))!=512:
        raise ValueError("Expansion requires the official 512-byte logical sector layout")
    plan=capacity.make_plan(prepared,int(disk["size"]),root_gib,progress)
    # The prepared image bytes (original, or locally customized) are read back. Partition table
    # metadata is then applied and verified under the same exclusive disk handle.
    install(prepared,disk,confirmation,progress,plan=plan)
    try:
        capacity.finish_on_disk(disk,plan,progress)
    except Exception as e:
        raise RuntimeError("Prepared image was written and verified; filesystem expansion did not complete. "
                           "Do not assume the requested capacity is usable. "+str(e)) from e
    progress("Installation complete. Remove installer media and reboot.")

def install(prepared,disk,confirmation,progress=print,plan=None):
    if confirmation != f"ERASE {disk['path']}":
        raise ValueError("Exact confirmation text required")
    current=next((d for d in eligible_disks() if identity(d)==identity(disk)),None)
    if not current: raise RuntimeError("Disk disappeared, changed, or became unsafe")
    if int(current["size"])<prepared["size"]: raise RuntimeError("Target disk too small")
    path=current["path"]
    flags=os.O_RDWR|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW
    fd=os.open(path,flags)
    try:
        meta=os.fstat(fd)
        if not stat.S_ISBLK(meta.st_mode) or f"{os.major(meta.st_rdev)}:{os.minor(meta.st_rdev)}"!=current["maj:min"]:
            raise RuntimeError("Target identity changed")
        # Exclusive block-device handle prevents writing to a mounted target.
        if not any(identity(d)==identity(current) for d in eligible_disks()):
            raise RuntimeError("Target changed during validation")
        # Remove stale backup GPT metadata at the end of a larger target.
        # This happens only after exact confirmation and exclusive open.
        if int(current["size"]) >= prepared["size"] + 1024*1024:
            os.lseek(fd, -1024*1024, os.SEEK_END)
            zeros=memoryview(bytes(1024*1024))
            while zeros:
                written=os.write(fd,zeros)
                if not written: raise IOError("Short signature cleanup write")
                zeros=zeros[written:]
        os.lseek(fd,0,os.SEEK_SET)
        total=0
        with prepared["path"].open("rb") as src:
            for chunk in iter(lambda:src.read(CHUNK),b""):
                view=memoryview(chunk)
                while view:
                    n=os.write(fd,view)
                    if not n: raise IOError("Short disk write")
                    view=view[n:]
                total+=len(chunk)
                progress(Progress(f"Writing: {total/prepared['size']*100:.0f}%","Writing",total,prepared["size"]))
        os.fsync(fd)
        # Verify written bytes before declaring success.
        os.lseek(fd,0,os.SEEK_SET)
        remaining=total
        digest=hashlib.sha256()
        while remaining:
            buf=os.read(fd,min(CHUNK,remaining))
            if not buf: raise IOError("Short disk readback")
            digest.update(buf); remaining-=len(buf)
            progress(Progress(f"Verifying: {(total-remaining)/total*100:.0f}%","Verifying",total-remaining,total))
        if digest.hexdigest()!=prepared["digest"]:
            raise RuntimeError("Disk readback SHA-256 mismatch!")
        os.fsync(fd)
        if plan:
            if plan["disk_size"]!=int(current["size"]): raise RuntimeError("Capacity plan disk size changed")
            import capacity
            capacity.apply_plan(fd,plan,progress)
        else: progress("Installation complete. Remove installer media and reboot.")
    finally:
        os.close(fd)

def choose(items,prompt,formatter=str):
    if not items: raise RuntimeError("No available options")
    for i,item in enumerate(items,1): print(f" {i:2}. {formatter(item)}")
    while True:
        selected=input(prompt+" [number, blank to cancel]: ").strip()
        if not selected: raise RuntimeError("Cancelled")
        if selected.isdigit() and 1<=int(selected)<=len(items): return items[int(selected)-1]
        print("Enter a valid number.")

def cli():
    while True:
        print(f"\n{TITLE} / {edition().upper()} / {boot_mode()}\n1. Configure network\n2. Install official OpenWrt\n3. Install/restore local disk image\n4. List disks and protection status\n5. Shell\n6. Return to menu\n7. Reboot\n8. Mount local image partition read-only")
        try:
            action=input("Choose: ").strip()
            if action=="1":
                iface=choose(interfaces(),"Ethernet interface")
                method=choose(["dhcp","manual"],"Network method")
                if method=="manual":
                    address=input("IPv4 (e.g. 192.168.1.50 or 192.168.1.50/24): ")
                    mask=input("Subnet prefix or mask [24]: ") if "/" not in address else ""
                    print(configure_network(iface,method,address,input("Gateway (optional): "),
                                            input("DNS servers (optional): "),mask))
                else: print(configure_network(iface,method))
            elif action in ("2","3"):
                item=local=expected=None
                source="Official"
                if action=="2":
                    v=choose(versions(),"OpenWrt version",lambda x:"snapshot (development)" if x=="snapshot" else x)
                    item=choose(images(v),"Combined image",fmt_image)
                    source=choose(list(SOURCES),"Download source",lambda x:x+" - "+SOURCES[x])
                    if item["boot"]!=boot_mode():
                        if input(f"Image boot mode differs ({boot_mode()}); type CONTINUE: ")!="CONTINUE": continue
                else:
                    local=input("Mounted local .img or .img.gz path: ").strip()
                    expected=input("Trusted SHA-256 (blank for unverified local image): ").strip()
                    if not expected and input("Local image not verified. Type TRUST to continue: ")!="TRUST": continue
                prepared=prepare_image(item,local,expected,source=source)
                try:
                    print(f"Prepared: {prepared['name']} ({prepared['size']/1024**2:.1f} MiB)")
                    config=None
                    import target_config
                    if target_config.supported(prepared) and input("Configure installed OpenWrt LAN (optional)? [y/N]: ").strip().lower()=="y":
                        lan=input("LAN IPv4 [192.168.1.1]: ").strip() or "192.168.1.1"
                        mask=input("LAN subnet prefix or mask [24]: ").strip() if "/" not in lan else ""
                        dhcp=choose(["on","off"],"LAN DHCPv4 server")
                        config=target_config.validate(lan,mask,dhcp,input("LAN upstream gateway (optional, e.g. bypass router): "),input("LAN DNS servers (optional): "))
                        print(f"First-boot LAN: {config['address']}/{config['prefix']} · DHCPv4 {config['dhcp']}")
                        print("Use the new LAN IP to access OpenWrt after boot; LuCI depends on the selected firmware.")
                    disk=choose(eligible_disks(),"Target disk (ALL DATA WILL BE LOST)",describe)
                    root_gib=None
                    if prepared.get("official") and prepared.get("filesystem")=="Ext4":
                        root_gib=input("Root partition size in GiB, all for all available space, or blank for original: ").strip() or None
                    elif prepared.get("filesystem")=="SquashFS":
                        print("Recovery-capable SquashFS preserves the original partition layout.")
                    print("WARNING: The entire target disk will be overwritten. Back up data first.")
                    install_with_capacity(prepared,disk,input(f"Type ERASE {disk['path']} exactly: "),root_gib=root_gib,config=config)
                finally: cleanup(prepared)
            elif action=="4":
                for d in disk_list(): print(describe(d), "-",d["reason"] or "eligible")
            elif action=="5": subprocess.call(["/bin/sh"])
            elif action=="6": return
            elif action=="7":
                if input("Reboot now? [y/N]: ").lower()=="y": run(["reboot","-f"])
            elif action=="8": print("Mounted:",mount_local(choose(local_partitions(),"Partition",lambda p:p["path"]+" "+str(p.get("fstype")))))
        except (Exception,KeyboardInterrupt) as e:
            print("\nError:",e)

def gui():
    from desktop import launch
    launch()

if __name__=="__main__":
    if sys.argv[1:]==["gui"]:
        if edition()!="gui":
            raise SystemExit("Graphical installer is not included in the CLI edition")
        gui()
    elif sys.argv[1:]==["versions"]: print("\n".join(versions()))
    else: cli()
