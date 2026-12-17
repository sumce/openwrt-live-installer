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
import urllib.parse
import urllib.request

TITLE = "OpenWrt Live Installer"
BASE = "https://downloads.openwrt.org"
HOSTS = {"downloads.openwrt.org", "downloads.cdn.openwrt.org"}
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

def valid_url(url):
    p = urllib.parse.urlsplit(url)
    return p.scheme == "https" and p.hostname in HOSTS and p.port in (None,443) and not p.username

class OfficialRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not valid_url(newurl):
            raise ValueError("Refusing redirect outside HTTPS OpenWrt download servers")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def remote(url):
    if not valid_url(url):
        raise ValueError("Only official HTTPS OpenWrt download servers are allowed")
    return urllib.request.build_opener(OfficialRedirect()).open(
        urllib.request.Request(url, headers={"User-Agent": "OpenWrt-Live-Installer/0.2"}), timeout=30)

def read_web(url, limit=4*1024*1024):
    with remote(url) as response:
        data = response.read(limit+1)
        if len(data) > limit:
            raise RuntimeError("Server response too large")
        return data.decode("utf-8")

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
    return sorted(found, key=lambda item:(item["filesystem"]!="SquashFS",item["boot"]!=boot_mode()))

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

def configure_network(interface, method, address="", gateway="", dns=""):
    if interface not in interfaces():
        raise ValueError("Invalid network interface")
    if method not in ("dhcp","manual"):
        raise ValueError("Invalid network method")
    if method == "manual":
        addr=ipaddress.IPv4Interface(address)
        gw=ipaddress.IPv4Address(gateway) if gateway.strip() else None
        dns_list=[str(ipaddress.IPv4Address(t)) for t in re.split(r"[,\s]+",dns.strip()) if t]
        if not dns_list: raise ValueError("Enter at least one DNS IPv4 address")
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
    fields="PATH,KNAME,TYPE,SIZE,MODEL,SERIAL,TRAN,RM,RO,MOUNTPOINTS,FSTYPE,LABEL,MAJ:MIN"
    return json.loads(run(["lsblk","-J","-b","-p","-o",fields]))["blockdevices"]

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
    return tuple(d.get(x) for x in ("path","maj:min","size","model","serial","tran"))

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

def stream_copy(inp,out,limit,progress,phase):
    h=hashlib.sha256()
    total=0
    while True:
        data=inp.read(CHUNK)
        if not data: break
        total+=len(data)
        if total>limit: raise RuntimeError("Image exceeds the installer size limit")
        out.write(data); h.update(data)
        progress(f"{phase}: {total/1024**2:.1f} MiB")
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

def prepare_image(item=None, local=None, expected=None, progress=print):
    """Download/copy and verify before the target disk is opened."""
    temp=workdir()
    try:
        compressed=temp/"source"
        if item:
            name, expected=item["name"],item["sha256"]
            if not FILENAME.fullmatch(name) or not HEX.fullmatch(expected):
                raise ValueError("Invalid official image metadata")
            inp=remote(item["url"])
        else:
            if not local: raise ValueError("No image selected")
            name=Path(local).name
            if not name.endswith((".img",".img.gz")): raise ValueError("Use a whole-disk .img/.img.gz")
            if expected and not HEX.fullmatch(expected.strip()): raise ValueError("Invalid SHA-256")
            inp=open(local,"rb")
        with inp,compressed.open("wb") as out:
            _, actual=stream_copy(inp,out,MAX_IMAGE,progress,"Downloading/copying")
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
        return dict(path=raw,size=size,digest=digest,name=name,verified=bool(expected))
    except BaseException:
        shutil.rmtree(temp,ignore_errors=True)
        raise

def cleanup(prepared):
    if prepared: shutil.rmtree(prepared["path"].parent,ignore_errors=True)

def install(prepared,disk,confirmation,progress=print):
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
                progress(f"Writing: {total/prepared['size']*100:.0f}%")
        os.fsync(fd)
        # Verify written bytes before declaring success.
        os.lseek(fd,0,os.SEEK_SET)
        remaining=total
        digest=hashlib.sha256()
        while remaining:
            buf=os.read(fd,min(CHUNK,remaining))
            if not buf: raise IOError("Short disk readback")
            digest.update(buf); remaining-=len(buf)
            progress(f"Verifying: {(total-remaining)/total*100:.0f}%")
        if digest.hexdigest()!=prepared["digest"]:
            raise RuntimeError("Disk readback SHA-256 mismatch!")
        os.fsync(fd)
        progress("Installation complete. Remove installer media and reboot.")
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
                args=[input("IPv4/CIDR (e.g. 192.168.1.50/24): "),input("Gateway (optional): "),input("DNS servers: ")] if method=="manual" else []
                print(configure_network(iface,method,*args))
            elif action in ("2","3"):
                item=local=expected=None
                if action=="2":
                    v=choose(versions(),"OpenWrt version",lambda x:"snapshot (development)" if x=="snapshot" else x)
                    item=choose(images(v),"Combined image",fmt_image)
                    if item["boot"]!=boot_mode():
                        if input(f"Image boot mode differs ({boot_mode()}); type CONTINUE: ")!="CONTINUE": continue
                else:
                    local=input("Mounted local .img or .img.gz path: ").strip()
                    expected=input("Trusted SHA-256 (blank for unverified local image): ").strip()
                    if not expected and input("Local image not verified. Type TRUST to continue: ")!="TRUST": continue
                prepared=prepare_image(item,local,expected)
                try:
                    print(f"Prepared: {prepared['name']} ({prepared['size']/1024**2:.1f} MiB)")
                    disk=choose(eligible_disks(),"Target disk (ALL DATA WILL BE LOST)",describe)
                    print("WARNING: The entire target disk will be overwritten. Back up data first.")
                    install(prepared,disk,input(f"Type ERASE {disk['path']} exactly: "))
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
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog, simpledialog
    import queue
    import threading

    root=tk.Tk()
    root.title(TITLE)
    root.configure(bg="#f6f7f8")
    root.geometry(f"{min(root.winfo_screenwidth(), 1100)}x{min(root.winfo_screenheight(), 760)}+0+0")
    style=ttk.Style(root)
    style.theme_use("clam")
    style.configure(".",font=("Noto Sans CJK SC",11))
    style.configure("TFrame",background="#f6f7f8")
    style.configure("TLabel",background="#f6f7f8",foreground="#202932")
    style.configure("Title.TLabel",font=("Noto Sans CJK SC",19,"bold"),foreground="#17252b")
    style.configure("TButton",padding=(12,8),background="#ffffff",foreground="#202932",bordercolor="#c7cdd1",lightcolor="#ffffff",darkcolor="#ffffff")
    style.map("TButton",background=[("active","#e8edef"),("disabled","#eef0f1")])
    style.configure("TEntry",fieldbackground="#ffffff",padding=5)
    style.configure("TCombobox",padding=5)
    style.map("TCombobox",fieldbackground=[("readonly","#ffffff")])
    style.configure("Primary.TButton",background="#196c58",foreground="white")
    style.map("Primary.TButton",background=[("active","#237d66"),("disabled","#a5aaa8")])
    style.configure("Danger.TButton",background="#a33828",foreground="white")
    style.map("Danger.TButton",background=[("active","#c34836"),("disabled","#a5aaa8")])
    style.configure("TLabelframe",background="#f6f7f8",padding=10)
    style.configure("TLabelframe.Label",background="#f6f7f8",foreground="#18272c")
    style.configure("TNotebook",background="#f6f7f8",bordercolor="#c7cdd1")
    style.configure("TNotebook.Tab",padding=(14,9),background="#e7ebed",foreground="#202932")
    style.map("TNotebook.Tab",background=[("selected","#f6f7f8"),("active","#dce4e4")])
    events=queue.Queue()
    active=False
    prepared=None
    disk_choices=[]
    image_choices=[]
    buttons=[]
    def task(label,fn,done=None):
        nonlocal active
        if active: return
        active=True
        for b in buttons: b.configure(state="disabled")
        status.set(label)
        bar.start(15)
        def worker():
            try: events.put(("done",fn(),done))
            except Exception as e: events.put(("error",str(e),None))
        threading.Thread(target=worker,daemon=True).start()
    def poll():
        nonlocal active
        try:
            while True:
                kind,value,callback=events.get_nowait()
                if kind=="progress":
                    status.set(value)
                else:
                    active=False
                    bar.stop()
                    for b in buttons: b.configure(state="normal")
                    if kind=="error":
                        status.set("操作失败："+value)
                        messagebox.showerror("操作失败",value)
                    else:
                        status.set("操作完成")
                        if callback: callback(value)
        except queue.Empty: pass
        root.after(100,poll)
    def progress(msg): events.put(("progress",msg,None))
    def btn(parent,text,command,style_name="TButton"):
        b=ttk.Button(parent,text=text,command=command,style=style_name)
        buttons.append(b); return b
    def combo(parent,var,values=()):
        return ttk.Combobox(parent,textvariable=var,values=values,state="readonly",width=45)
    def row(parent,label,widget,r):
        ttk.Label(parent,text=label).grid(row=r,column=0,sticky="w",padx=(0,12),pady=5)
        widget.grid(row=r,column=1,sticky="ew",pady=5)
        parent.columnconfigure(1,weight=1)
    header=ttk.Frame(root,padding=(18,12,18,6)); header.pack(fill="x")
    ttk.Label(header,text=TITLE,style="Title.TLabel").pack(side="left")
    ttk.Label(header,text=f"x86-64 · {boot_mode()}").pack(side="right")
    tabs=ttk.Notebook(root); tabs.pack(fill="both",expand=True,padx=18,pady=(0,8))
    net=ttk.Frame(tabs,padding=14); online=ttk.Frame(tabs,padding=14); localtab=ttk.Frame(tabs,padding=14); target=ttk.Frame(tabs,padding=14)
    for panel, label in [(net,"1  网络"),(online,"2  官方镜像"),(localtab,"离线安装 / 恢复"),(target,"3  写入磁盘")]: tabs.add(panel,text=label)
    iface=tk.StringVar(); method=tk.StringVar(value="DHCP")
    address=tk.StringVar(); gateway=tk.StringVar(); dns=tk.StringVar(value="1.1.1.1, 8.8.8.8")
    ifc=combo(net,iface)
    row(net,"有线网卡",ifc,0)
    def scan_if():
        try:
            values=interfaces(); ifc["values"]=values
            if values: iface.set(values[0])
        except Exception as e: messagebox.showerror("网卡检测失败",str(e))
    mb=combo(net,method,["DHCP","手动 IPv4"]); row(net,"连接方式",mb,1)
    manual_fields=[ttk.Entry(net,textvariable=v) for v in (address,gateway,dns)]
    for r,(label,field) in enumerate(zip(("IPv4 / CIDR","默认网关","DNS"),manual_fields),2): row(net,label,field,r)
    def toggle_manual(*_):
        for field in manual_fields: field.configure(state="normal" if method.get()=="手动 IPv4" else "disabled")
    mb.bind("<<ComboboxSelected>>",toggle_manual); toggle_manual()
    netout=tk.StringVar(value="选择网卡并建立网络连接。DHCP 不需要填写 IPv4、网关或 DNS。")
    def connect():
        vals=(iface.get(),"dhcp" if method.get()=="DHCP" else "manual",address.get(),gateway.get(),dns.get())
        task("配置网络…",lambda: configure_network(*vals),lambda v: netout.set(v))
    actions=ttk.Frame(net); actions.grid(row=5,column=1,sticky="w",pady=8)
    btn(actions,"重新扫描",scan_if).pack(side="left",padx=(0,6))
    btn(actions,"应用网络配置",connect,"Primary.TButton").pack(side="left")
    btn(actions,"查看状态",lambda:task("读取网络状态…",network_status,lambda v:netout.set(v))).pack(side="left",padx=6)
    ttk.Label(net,textvariable=netout,wraplength=730,justify="left").grid(row=6,column=0,columnspan=2,sticky="w",pady=12)
    scan_if()

    ver=tk.StringVar(); img=tk.StringVar()
    verbox=combo(online,ver); imgbox=combo(online,img)
    row(online,"发行版 / 快照版",verbox,0)
    row(online,"系统镜像",imgbox,1)
    ttk.Label(online,text="SquashFS：支持官方的只读系统层和恢复出厂机制；Ext4：可读写系统。\n选择与本机引导方式一致的 combined 镜像。",wraplength=780).grid(row=2,column=0,columnspan=2,sticky="w",pady=10)
    def show_images(items):
        nonlocal image_choices
        image_choices=items
        imgbox["values"]=[fmt_image(i) for i in items]
        if items: imgbox.current(0)
    def fetch_images():
        value=ver.get()
        if not value: return
        task("查询 x86/64 镜像…",lambda:images(value),show_images)
    def show_versions(items):
        items=[i for i in items if i!="snapshot"]+["snapshot"]
        verbox["values"]=items
        if items:
            verbox.current(0); fetch_images()
    verbox.bind("<<ComboboxSelected>>",lambda _:fetch_images())
    def fetch_versions(): task("查询 OpenWrt 官方发行版…",versions,show_versions)
    actions=ttk.Frame(online); actions.grid(row=3,column=1,sticky="w",pady=8)
    btn(actions,"获取版本",fetch_versions).pack(side="left",padx=(0,6))
    btn(actions,"刷新镜像",fetch_images).pack(side="left")
    def prepared_done(v):
        nonlocal prepared
        cleanup(prepared); prepared=v
        source_label.set(f"{v['name']}\n{v['size']/1024**2:.1f} MiB · "+("SHA-256 已校验" if v["verified"] else "本地镜像未独立校验"))
        refresh_disks()
        tabs.select(target)
        status.set("镜像已准备，尚未写入任何磁盘")
    def prepare_online():
        i=imgbox.current()
        if i<0 or i>=len(image_choices):
            messagebox.showwarning("未选择镜像","请先读取版本并选择镜像。"); return
        item=image_choices[i]
        if item["version"]!=ver.get():
            messagebox.showwarning("版本已变更","请刷新镜像列表。"); return
        if item["boot"]!=boot_mode() and not messagebox.askyesno("引导方式不同",f"当前 {boot_mode()}，镜像 {item['boot']}。确认继续？"): return
        if item["version"]=="snapshot" and not messagebox.askyesno("快照版","快照版为开发版本，可能没有预装 LuCI 或存在兼容问题。继续？"): return
        task("下载并校验官方镜像…",lambda:prepare_image(item=item,progress=progress),prepared_done)
    btn(online,"下载并校验镜像",prepare_online,"Primary.TButton").grid(row=4,column=1,sticky="w",pady=8)
    ttk.Label(online,text="在线安装使用 downloads.openwrt.org，通过 HTTPS 获取官方 SHA-256 清单，完整下载后才允许写盘。",wraplength=760).grid(row=5,column=0,columnspan=2,sticky="w",pady=8)

    localpath=tk.StringVar(); sha=tk.StringVar(); part=tk.StringVar(); pcl=[]
    pc=combo(localtab,part); row(localtab,"本地镜像分区",pc,0)
    def find_parts():
        nonlocal pcl
        pcl=local_partitions()
        pc["values"]=[p["path"]+" ("+str(p.get("fstype"))+")" for p in pcl]
        if pcl: pc.current(0)
    def mount_part():
        idx=pc.current()
        if idx<0: return
        p=pcl[idx]["path"]
        task("只读挂载…",lambda:mount_local(p),lambda v:localpath.set(v+"/"))
    la=ttk.Frame(localtab); la.grid(row=1,column=1,sticky="w")
    btn(la,"扫描分区",find_parts).pack(side="left",padx=(0,6))
    btn(la,"只读挂载",mount_part).pack(side="left")
    entry=ttk.Frame(localtab); row(localtab,"IMG 文件",entry,2)
    ttk.Entry(entry,textvariable=localpath).pack(side="left",fill="x",expand=True)
    def browse():
        current=Path(localpath.get() or "/mnt")
        if not current.is_dir(): current=current.parent
        p=filedialog.askopenfilename(initialdir=str(current),filetypes=[("OpenWrt disk image","*.img *.img.gz"),("All files","*")])
        if p: localpath.set(p)
    btn(entry,"浏览…",browse).pack(side="left")
    row(localtab,"SHA-256（可选）",ttk.Entry(localtab,textvariable=sha),3)
    ttk.Label(localtab,text="恢复：可使用自己保存的完整磁盘 IMG 镜像进行重装或还原。\n这会覆盖整个目标磁盘，不是保留用户配置的无损恢复。仅支持 1 GiB 以内的原始镜像。",wraplength=760).grid(row=4,column=0,columnspan=2,sticky="w",pady=12)
    def prepare_local():
        p=localpath.get().strip(); expected=sha.get().strip()
        if not expected and not messagebox.askyesno("未提供校验值","本地镜像来源无法独立验证。确认信任该文件？"): return
        task("复制并检查镜像…",lambda:prepare_image(local=p,expected=expected,progress=progress),prepared_done)
    btn(localtab,"准备离线镜像",prepare_local,"Primary.TButton").grid(row=5,column=1,sticky="w")

    source_label=tk.StringVar(value="尚未准备镜像。请先选择官方或本地镜像。")
    ttk.Label(target,textvariable=source_label,wraplength=760).grid(row=0,column=0,columnspan=2,sticky="w",pady=(0,10))
    diskvar=tk.StringVar(); dc=combo(target,diskvar)
    row(target,"目标整盘",dc,1)
    disks_info=tk.StringVar()
    def refresh_disks():
        nonlocal disk_choices
        try:
            all_disks=disk_list()
            disk_choices=[d for d in all_disks if not d["reason"]]
            dc["values"]=[describe(d) for d in disk_choices]
            diskvar.set("")
            disks_info.set("\n".join(describe(d)+" · "+(d["reason"] or "可安装") for d in all_disks) or "未检测到磁盘")
        except Exception as e:
            disk_choices=[]; dc["values"]=[]; diskvar.set(""); disks_info.set(str(e))
    btn(target,"重新扫描磁盘",refresh_disks).grid(row=2,column=1,sticky="w",pady=5)
    ttk.Label(target,textvariable=disks_info,wraplength=760).grid(row=3,column=0,columnspan=2,sticky="w",pady=8)
    ttk.Label(target,text="警告：安装将覆盖目标磁盘上的所有数据。USB、可移动、已挂载或使用中的磁盘不会出现在目标列表。",foreground="#a33828",wraplength=760).grid(row=4,column=0,columnspan=2,sticky="w",pady=10)
    def flash():
        if not prepared:
            messagebox.showwarning("未准备镜像","请先准备镜像。"); return
        idx=dc.current()
        if idx<0 or idx>=len(disk_choices):
            messagebox.showwarning("未选择磁盘","请明确选择要覆盖的目标磁盘。"); return
        d=disk_choices[idx]
        if int(d["size"])<prepared["size"]:
            messagebox.showerror("磁盘容量不足","请选择容量足够的磁盘。"); return
        token=f"ERASE {d['path']}"
        typed=simpledialog.askstring("确认覆盖整盘",f"{describe(d)}\n\n所有数据将丢失！\n输入 {token} 确认：",parent=root)
        if typed!=token: return
        def done(_):
            status.set("安装完成，读回校验通过")
            messagebox.showinfo("安装成功","安装和读回校验已完成。重启前拔掉 Live 安装介质。")
        task("正在写入目标磁盘，请勿断电…",lambda:install(prepared,d,typed,progress),done)
    btn(target,"写入并验证",flash,"Danger.TButton").grid(row=5,column=1,sticky="w",pady=10)
    refresh_disks()

    footer=ttk.Frame(root,padding=(18,0,18,12)); footer.pack(fill="x")
    status=tk.StringVar(value="就绪")
    bar=ttk.Progressbar(footer,mode="indeterminate",length=120)
    bar.pack(side="left",padx=(0,10))
    ttk.Label(footer,textvariable=status,wraplength=650).pack(side="left",fill="x",expand=True)
    def quit_gui():
        if active:
            messagebox.showwarning("操作进行中","请等待当前操作完成。"); return
        cleanup(prepared); root.destroy()
    btn(footer,"返回终端",quit_gui).pack(side="right")
    def reboot():
        if not active and messagebox.askyesno("重新启动","请先移除安装介质，确定重启？"): run(["reboot","-f"])
    btn(footer,"重启",reboot).pack(side="right",padx=5)
    root.protocol("WM_DELETE_WINDOW",quit_gui)
    root.after(100,poll)
    root.mainloop()

if __name__=="__main__":
    if sys.argv[1:]==["gui"]:
        if edition()!="gui":
            raise SystemExit("Graphical installer is not included in the CLI edition")
        gui()
    elif sys.argv[1:]==["versions"]: print("\n".join(versions()))
    else: cli()
