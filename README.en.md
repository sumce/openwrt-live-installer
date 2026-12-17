# OpenWrt Live Installer

[简体中文](README.md) · [Downloads](https://github.com/sumce/openwrt-live-installer/releases)

An independent, unofficial x86-64 OpenWrt installer based on an Alpine Linux
RAM live environment. Both editions boot on legacy BIOS and 64-bit UEFI.

| Edition | ISO asset | Interface |
| --- | --- | --- |
| GUI | `OpenWrt-Live-Installer-GUI-x86_64.iso` | Multilingual fullscreen GUI and English terminal |
| CLI | `OpenWrt-Live-Installer-CLI-x86_64.iso` | English terminal only; no X.Org, Tk or graphical font stack |

Both use the shared installer backend and retain the full Linux kernel module
set and remaining firmware. Unused Intel Wi-Fi firmware is excluded from both
initramfs images (Wi-Fi setup is not implemented). The GUI includes Noto Sans CJK
but omits the unused Noto Serif CJK collections.

![Installer GUI on UEFI](docs/screenshots/installer-gui.png)

## Features
- Download and enumerate official OpenWrt stable releases and snapshots.
- Select Ext4 or SquashFS combined BIOS/EFI images; SquashFS supports the
  firmware's own failsafe and factory-reset mechanisms, where present.
- Configure Live wired networking through DHCP or manual IPv4.
- Optionally preconfigure the installed firmware's LAN IPv4, subnet, DHCPv4 server, upstream gateway and DNS on a verified official image. Defaults are preserved unless enabled; WAN device mapping and IPv6 defaults are unchanged. Local restores are never customized.
- Offline installation or overwrite recovery from full disk IMG/IMG.GZ files.
- Verify official SHA-256 before writing, check image structure, request explicit
  whole-disk confirmation, and verify the written bytes by readback.
- Protect USB, live installation media, read-only, mounted and active disks.

## Usage
Download the ISO and SHA256SUMS from Releases, verify the hash, write it to a
spare USB drive in raw/DD image mode, or attach it as a virtual CD-ROM in ESXi.
Boot with Secure Boot disabled; 4 GiB RAM recommended. Choose terminal or GUI as available in your edition,
configure Ethernet, prepare an image, explicitly select the target disk, and
confirm the destructive operation. Remove installation media and reboot when
verification finishes. Start OpenWrt in an isolated network to avoid unintended
DHCP conflicts. Optional LAN setup uses the OpenWrt x86 boot configuration restore handoff, adding a small archive to a temporary verified firmware copy, without changing the root filesystem or partition geometry; the customized image is separately hashed and read back.

**Installation overwrites the entire selected target disk.** Back up essential
data and configuration first. USB disks are not eligible targets. Live recovery
does not include automatic migration, filesystem expansion, Wi-Fi configuration
or nondestructive user-data recovery.

## Build and testing
On x86-64 Linux, with Python 3, curl, tar and chroot:
```sh
sudo bash build.sh gui
sudo bash build.sh cli
python3 -m unittest discover -s tests -v
```
The CI builds both editions in parallel and verifies BIOS/UEFI boot, edition identity, graphical dependency presence or absence and the terminal installer menu before publishing them together. VERSION determines the release type: plain
version numbers are full releases; -alpha.N, -beta.N and -rc.N suffixes are
prereleases. Existing release assets are not overwritten. Package versions may change within the pinned Alpine branch;
the actual build inventories are published with the image.

See [TESTS.md](TESTS.md) for the initial implementation's test logs and limitations.
Physical devices and ESXi remain to be certified.

## License
Original installer code: [MIT](LICENSE). Distribution software in the Live
image retains its upstream license; see [THIRD_PARTY.md](THIRD_PARTY.md).

## v0.3.2 installer experience

- Fullscreen, scrollable wizard; Simplified Chinese, English, Japanese, Korean. Original system diagnostics may remain in English.
- Bare IPv4 defaults to /24; CIDR, separate prefix or dotted netmask and HTTPS connectivity check.
- Official, CDN, USTC and NJU firmware download sources; sample speed check, progress, cancellation. Official HTTPS SHA-256 remains the verification authority. Mirrors can lag or omit snapshots.
- Verified official **Ext4** combined release/snapshot images support original size, custom integer GiB or all available disk space. Limits follow target geometry, MBR/GPT and Ext4 features, not an arbitrary 16 GiB cap. The raw official image is written and readback-verified first; generated partition-table metadata is applied and verified under the exclusive target handle, then the unmounted Ext4 filesystem is grown and checked in place. Boot partition, start sectors and IDs remain unchanged. SquashFS recovery-capable images and all local restoration retain the original partition layout and expose no expansion option.
