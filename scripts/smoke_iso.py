#!/usr/bin/env python3
"""Boot the actual ISO under QEMU (no host disks or network are attached)."""
import argparse
import os
from pathlib import Path
import select
import shutil
import subprocess
import tempfile
import time

def ovmf(root):
    for suffix in ("_4M",""):
        code=root/f"OVMF_CODE{suffix}.fd"
        variables=root/f"OVMF_VARS{suffix}.fd"
        if code.is_file() and variables.is_file():
            return code,variables
    raise RuntimeError(f"Unsuitable OVMF firmware directory: {root}")

def boot(iso, mode, profile, qemu, firmware_dir, timeout, log):
    with tempfile.TemporaryDirectory() as temp:
        args=[qemu, "-machine","q35,accel=tcg","-smp","2","-m","3072",
              "-boot","d","-cdrom",str(iso.resolve()),"-nic","none","-display","none",
              "-serial","stdio","-monitor","none","-no-reboot"]
        if mode=="UEFI":
            code,vars_template=ovmf(firmware_dir)
            variables=Path(temp)/"vars.fd"
            shutil.copyfile(vars_template,variables)
            args += ["-drive",f"if=pflash,format=raw,readonly=on,file={code}",
                     "-drive",f"if=pflash,format=raw,file={variables}"]
        process=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        out=b""
        activated=False
        command_sent=False
        marker=f"OWRT_LIVE_SMOKE_OK_{mode}_{profile.upper()}".encode()
        deadline=time.monotonic()+timeout
        try:
            while time.monotonic()<deadline:
                if process.poll() is not None:
                    raise RuntimeError(f"{mode}: QEMU exited with {process.returncode}")
                ready,_,_=select.select([process.stdout],[],[],0.5)
                if not ready: continue
                data=os.read(process.stdout.fileno(),65536)
                if not data: continue
                out+=data
                if not activated and b"Please press Enter to activate this console." in out:
                    process.stdin.write(b"\n"); process.stdin.flush(); activated=True
                if activated and not command_sent and b"openwrt-live-installer:/#" in out:
                    # The self-test checks the edition, graphical dependencies, and terminal menu.
                    process.stdin.write(b"python3 /opt/openwrt-installer/selftest.py\n")
                    process.stdin.flush(); command_sent=True
                errors=[line for line in out.splitlines() if line.strip().startswith(b"OWRT_LIVE_SMOKE_ERROR:")]
                if errors:
                    raise RuntimeError(errors[-1].decode(errors="replace"))
                if any(line.strip()==marker for line in out.splitlines()):
                    print(f"{profile.upper()} {mode}: installer backend booted, matched edition and dependencies",flush=True)
                    return
            raise TimeoutError(f"{mode}: installer did not reach a verified guest shell")
        finally:
            log.write_bytes(out)
            process.terminate()
            try: process.wait(timeout=10)
            except subprocess.TimeoutExpired: process.kill(); process.wait()

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("iso",type=Path)
    cli.add_argument("--qemu",default="qemu-system-x86_64")
    cli.add_argument("--firmware-dir",type=Path,default=Path("/usr/share/OVMF"))
    cli.add_argument("--timeout",type=int,default=360)
    cli.add_argument("--mode",choices=["BIOS","UEFI","both"],default="both")
    cli.add_argument("--profile",choices=["gui","cli"],required=True)
    cli.add_argument("--log-dir",type=Path,default=Path("build/smoke"))
    args=cli.parse_args()
    args.log_dir.mkdir(parents=True,exist_ok=True)
    for mode in (("BIOS","UEFI") if args.mode=="both" else (args.mode,)):
        boot(args.iso,mode,args.profile,args.qemu,args.firmware_dir,args.timeout,args.log_dir/f"{mode.lower()}.log")
