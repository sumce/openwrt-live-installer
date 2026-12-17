# OpenWrt Live Installer

[简体中文](README.md) · [Downloads](https://github.com/sumce/openwrt-live-installer/releases)

An independent, unofficial x86-64 OpenWrt installer based on an Alpine Linux
RAM live environment. It boots on legacy BIOS or 64-bit UEFI and provides both a
Chinese GUI and an English console interface.

![Installer GUI on UEFI](docs/screenshots/installer-gui.png)

## Features
- Download and enumerate official OpenWrt stable releases and snapshots.
- Select Ext4 or SquashFS combined BIOS/EFI images; SquashFS supports the
  firmware's own failsafe and factory-reset mechanisms, where present.
- Configure wired networking through DHCP or manual IPv4.
- Offline installation or overwrite recovery from full disk IMG/IMG.GZ files.
- Verify official SHA-256 before writing, check image structure, request explicit
  whole-disk confirmation, and verify the written bytes by readback.
- Protect USB, live installation media, read-only, mounted and active disks.

## Usage
Download the ISO and SHA256SUMS from Releases, verify the hash, write it to a
spare USB drive in raw/DD image mode, or attach it as a virtual CD-ROM in ESXi.
Boot with Secure Boot disabled; 4 GiB RAM recommended. Select GUI or terminal,
configure Ethernet, prepare an image, explicitly select the target disk, and
confirm the destructive operation. Remove installation media and reboot when
verification finishes. Start OpenWrt in an isolated network to avoid unintended
DHCP conflicts.

**Installation overwrites the entire selected target disk.** Back up essential
data and configuration first. USB disks are not eligible targets. Live recovery
does not include automatic migration, filesystem expansion, Wi-Fi configuration
or nondestructive user-data recovery.

## Build and testing
On x86-64 Linux, with Python 3, curl, tar and chroot:
```sh
sudo bash build.sh
python3 -m unittest discover -s tests -v
```
The CI validates tests, builds the hybrid ISO and checks that it reaches the
Live guest shell in both QEMU BIOS and UEFI modes before releasing a new version
as a prerelease. The version number comes from VERSION; existing releases are
not overwritten. Package versions may change within the pinned Alpine branch;
the actual build inventories are published with the image.

See [TESTS.md](TESTS.md) for the initial implementation's test logs and limitations.
Physical devices and ESXi remain to be certified.

## License
Original installer code: [MIT](LICENSE). Distribution software in the Live
image retains its upstream license; see [THIRD_PARTY.md](THIRD_PARTY.md).
