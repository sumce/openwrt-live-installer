"""Optional initial LAN configuration for official x86 OpenWrt images.

The verified source is never modified. Use OpenWrt's boot-partition config
restore handoff, without touching the root filesystem or partition geometry.
"""
import hashlib
import io
import ipaddress
from pathlib import Path
import re
import shutil
import stat
import tarfile

import capacity

ARCHIVE = "sysupgrade.tgz"
SCRIPT = "etc/uci-defaults/99-zz-live-installer"
DEFAULT_ADDRESS = "192.168.1.1"

def supported(prepared):
    return bool(prepared and prepared.get("official") and prepared.get("verified")
                and prepared.get("filesystem") in ("Ext4", "SquashFS"))

def validate(address, mask="", dhcp="on", gateway="", dns=""):
    from installer import parse_ipv4
    iface = parse_ipv4(address, mask)
    net, ip = iface.network, iface.ip
    if (net.prefixlen > 30 or ip in (net.network_address, net.broadcast_address)
            or ip.is_unspecified or ip.is_loopback or ip.is_multicast or ip.is_reserved):
        raise ValueError("LAN must be a usable IPv4 host address (/1 to /30)")
    if dhcp not in ("on", "off"):
        raise ValueError("Invalid DHCPv4 server mode")
    gw = ipaddress.IPv4Address(gateway.strip()) if gateway.strip() else None
    if gw and (gw not in net or gw in (ip, net.network_address, net.broadcast_address)):
        raise ValueError("LAN gateway must be another usable address in the LAN subnet")
    servers = tuple(dict.fromkeys(str(ipaddress.IPv4Address(x)) for x in re.split(r"[,\s]+",dns.strip()) if x))
    if len(servers)>8:
        raise ValueError("Enter at most 8 DNS servers")
    pool = None
    if dhcp == "on":
        # DHCP start is relative to the network address. Preserve the usual
        # 100--249 range where possible; never lease the router or gateway.
        n = int(net.network_address)
        blocked = sorted({0, net.num_addresses-1, int(ip)-n} | ({int(gw)-n} if gw else set()))
        gaps = [(a+1,b-1) for a,b in zip(blocked,blocked[1:]) if a+1<=b-1]
        if not gaps:
            raise ValueError("No available DHCP addresses; disable DHCPv4 or choose a larger subnet")
        preferred = next(((100,min(b,249)) for a,b in gaps if a<=100<=b and b>=249),None)
        a,b = preferred or max(gaps,key=lambda pair:pair[1]-pair[0])
        pool = (a,min(150,b-a+1))
    return dict(address=str(ip), mask=str(net.netmask), prefix=net.prefixlen,
                dhcp=dhcp, gateway=str(gw) if gw else "", dns=servers, pool=pool)

def script(config):
    # Revalidate even when called by a non-GUI client; never interpolate raw input.
    c=validate(config["address"],config["mask"],config["dhcp"],config["gateway"],",".join(config["dns"]))
    lines=["#!/bin/sh",
           "uci -q get network.lan >/dev/null || /bin/config_generate || exit 1",
           '[ "$(uci -q get network.lan)" = interface ] || exit 1',
           '[ "$(uci -q get dhcp.lan)" = dhcp ] || exit 1',
           # Restore staging changes if a command fails before committing.
           "trap 'uci -q revert network; uci -q revert dhcp' EXIT",
           "uci -q delete network.lan.ipaddr || true",
           "uci -q delete network.lan.netmask || true",
           "uci set network.lan.proto=static || exit 1",
           f"uci set network.lan.ipaddr={c['address']} || exit 1",
           f"uci set network.lan.netmask={c['mask']} || exit 1",
           "uci set dhcp.lan.ignore=0 || exit 1",
           f"uci set dhcp.lan.dhcpv4={'server' if c['dhcp']=='on' else 'disabled'} || exit 1"]
    if c["pool"]:
        start,limit=c["pool"]
        lines.extend([f"uci set dhcp.lan.start={start} || exit 1",f"uci set dhcp.lan.limit={limit} || exit 1"])
    if c["gateway"]:
        lines.append(f"uci set network.lan.gateway={c['gateway']} || exit 1")
    if c["dns"]:
        lines.append("uci -q delete network.lan.dns || true")
        lines.extend(f"uci add_list network.lan.dns={d} || exit 1" for d in c["dns"])
    lines.extend(["uci commit network || exit 1", "uci commit dhcp || exit 1", "trap - EXIT", "exit 0"])
    return ("\n".join(lines)+"\n").encode()

def customized_image(prepared, config, directory, progress=print):
    if not supported(prepared):
        raise ValueError("Initial LAN settings require a verified official Ext4 or SquashFS image")
    source=Path(prepared["path"])
    if not stat.S_ISREG(source.stat().st_mode):
        raise ValueError("Expected a regular temporary firmware image")
    directory=Path(directory)
    _,parts,_=capacity.inspect(source,prepared["filesystem"])
    p=parts[1]
    offset,length=p["start"]*512,p["size"]*512
    if not (0<offset<source.stat().st_size and 0<length<=64*capacity.MIB
            and offset+length<=source.stat().st_size):
        raise ValueError("Unsupported boot partition geometry")
    boot=directory/"boot.img"
    archive=directory/ARCHIVE
    result=directory/"disk.img"
    check=directory/"readback.tgz"
    with source.open("rb") as src,boot.open("wb") as dst:
        capacity.sparse_copy(src,dst,offset,length)
    data=script(config)
    with tarfile.open(archive,"w:gz",format=tarfile.USTAR_FORMAT) as tar:
        entry=tarfile.TarInfo(SCRIPT)
        entry.mode=0o644
        entry.size=len(data)
        tar.addfile(entry,io.BytesIO(data))
    fs=capacity.command(["blkid","-p","-s","TYPE","-o","value",str(boot)]).strip()
    progress("Preparing initial OpenWrt LAN configuration")
    if fs=="vfat":
        # mcopy invokes no mounting, and an existing backup must not be replaced.
        from subprocess import run
        existing=run(["mdir","-i",str(boot),"::/"+ARCHIVE],capture_output=True)
        if existing.returncode==0:
            raise RuntimeError("Boot partition already contains a configuration backup")
        capacity.command(["mcopy","-i",str(boot),str(archive),"::/"+ARCHIVE])
        capacity.command(["mcopy","-i",str(boot),"::/"+ARCHIVE,str(check)])
    elif fs=="ext4":
        # Paths are installer-created, not entered by the user.
        existing=capacity.command(["debugfs","-R","ls -p /",str(boot)])
        if any(f"/{ARCHIVE}/" in line for line in existing.splitlines()):
            raise RuntimeError("Boot partition already contains a configuration backup")
        capacity.command(["debugfs","-w","-R",f'write "{archive}" /{ARCHIVE}',str(boot)])
        capacity.command(["debugfs","-R",f'dump /{ARCHIVE} "{check}"',str(boot)])
    else:
        raise ValueError("Unsupported boot filesystem for initial LAN settings")
    if not check.exists() or archive.read_bytes()!=check.read_bytes():
        raise RuntimeError("Initial configuration archive readback failed")
    if boot.stat().st_size!=length:
        raise RuntimeError("Boot partition size changed")
    with source.open("rb") as src,result.open("wb") as dst:
        capacity.sparse_copy(src,dst)
    with boot.open("rb") as src,result.open("r+b") as dst:
        # Write every byte including zeroes to overwrite the original boot region.
        dst.seek(offset)
        shutil.copyfileobj(src,dst,capacity.CHUNK)
    if result.stat().st_size!=source.stat().st_size:
        raise RuntimeError("Customized image size changed")
    digest=hashlib.sha256()
    with result.open("rb") as f:
        for block in iter(lambda:f.read(capacity.CHUNK),b""):
            digest.update(block)
    progress("Official firmware verified; locally customized LAN image SHA-256: "+digest.hexdigest())
    return dict(prepared,path=result,digest=digest.hexdigest())
