# Verification log

- Python unit tests: 7 passed (version and checksum parsing, HTTPS origin guard, protected disk exclusion, local image preparation, reject non-whole-disk image, reject incorrect confirmation and changed disk).
- Real official catalog: releases list and x86/64 stable/snapshot four-image variants resolved.
- Real image test: downloaded OpenWrt 25.12.6 x86/64 SquashFS EFI, compressed SHA-256 matched official manifest, decompressed and validated partition table.
- QEMU x86_64 BIOS: Live system started; terminal menu and Chinese graphical installer opened. Ethernet e1000 detected; DHCP obtained 10.0.2.15/24 and default gateway 10.0.2.2.
- QEMU test disk (512 MiB raw file): official OpenWrt 25.12.6 BIOS SquashFS image was read from a mounted read-only virtual CD, verified, decompressed, written to the exclusively opened virtual disk and read back with identical SHA-256.
- After booting from that virtual disk, OpenWrt 25.12.6 reached its root console; kernel logs indicated SquashFS/overlay startup. Physical devices and ESXi were not available; this is an initial release, not hardware certification.
- ISO: verified El Torito BIOS and UEFI boot entries, GRUB hybrid MBR/GPT system area, and SHA-256.
- First OpenWrt boot under emulated virtio storage logged a loop WRITE_ZEROES warning, but proceeded to the console. No destructive factory-reset procedure was performed.
- Final ISO in QEMU UEFI: booted through the EFI DVD boot entry, reached the Live menu and opened the updated Chinese GUI, verified boot-mode detection reported UEFI. Static IPv4 10.0.2.42/24, gateway 10.0.2.2 and DNS 10.0.2.3 were set successfully in the guest.
- The installed official OpenWrt image's GRUB menu contained both OpenWrt and OpenWrt (failsafe). The actual failsafe reset operation was not run.

## v0.3.0
- Actual GUI in QEMU: fullscreen 1280×800. CI Xvfb exercises 800×600 and 1280×800, four language selections, preserved network inputs, source navigation and unprepared disk safety.
- 15 CI tests passed, including real MBR/GPT + Ext4/SquashFS sparse image expansion with sfdisk and e2fsprogs, preservation of partition IDs and Ext4 filesystem size. Network parser handles bare IPv4 with /24, dotted mask, CIDR, and rejects invalid values.
- Actual OpenWrt 25.12.6 BIOS SquashFS combined image: expanded root partition to 1 GiB, booted independently from the resulting disk in QEMU; reported 1016.1 MiB F2FS writable overlay and read-only SquashFS /rom. No actual factory-reset operation was performed.
- Sample HTTPS image access tested on the four listed sources for official stable Ext4 UEFI firmware. Results reflect the build environment, not guaranteed speeds or snapshot availability.
- v0.3.1: actual official stable 25.12.6 and snapshot Ext4 UEFI combined images fetched and checked against official SHA-256, then expanded to 1 GiB. Real images required a post-resize e2fsck preen pass for resize-inode metadata. Clean read-only e2fsck and GPT layout/UUID checks passed for both. No physical disk was modified.

## v0.3.2
- Restores (SquashFS and local IMG) reject any custom root size in both UI and backend. Ext4 offers default, custom integer GiB and all available space.
- 128 GiB MBR and GPT sparse test-disk planning/application checked without writing or hashing the full disk. Real stable Ext4 UEFI image plans for 128 GiB, 512 GiB and 4 TiB generated valid GPT table metadata (34,304 bytes each); only the 128 GiB case has end-to-end disk/boot coverage.
- Actual 128 GiB QEMU virtio disk: downloaded official stable 25.12.6 Ext4 EFI image SHA matched official catalog, original image wrote and readback-verified, generated GPT metadata applied and readback-verified, partition 2 grew to 137,420,865,536 bytes, and in-place e2fsck/resize2fs/final read-only check passed. The source and test virtual drive were isolated from all host disks.
- Fixed lsblk inventory to explicitly request the partition tree; a real read-only mounted target child caused its entire parent disk to be protected from selection.
- The resulting 128 GiB disk successfully booted OpenWrt 25.12.6 directly under UEFI; df reported 126.3G Ext4 root capacity, mounted read/write. GRUB emitted a non-blocking `can't find command search` message during boot; kernel and OpenWrt reached the root console. Real ESXi remains untested for v0.3.2.

### v0.3.3 initial LAN configuration

Local validation used official x86 25.12.6 Ext4/UEFI and SquashFS/BIOS full-disk
images plus an official Ext4/UEFI snapshot. QEMU used a restricted user-mode
virtual NIC (no physical NIC or target disk). The 25.12.6 guests both applied
172.22.2.23/24, gateway 172.22.2.1, DNS 1.1.1.1 and 8.8.8.8 and disabled
DHCPv4, leaving IPv6 defaults intact. The address appeared on br-lan, the
first-boot script was consumed, and both guests kept the settings on restart.
The snapshot applied 10.1.2.3/29 with DHCPv4 enabled and a bounded DHCP pool.
Unit tests verify archive creation/readback for FAT and Ext4 boot partitions,
source-image invariance, unchanged bytes outside the boot partition, handling
of an existing archive, input validation, and the unchanged no-config path.
GUI widget tests are included in CI; physical hardware and ESXi have not
been independently certified.

### v0.3.4 Ext4 partition refresh

Eight regression tests exercise the shared GUI and CLI expansion path with
simulated kernel and udev responses. They cover an already current map,
a busy rescan followed by automatic discovery, a successful retry with
delayed discovery, persistent contention, persistent stale geometry, an
unsafe target, a non-busy I/O error and a udev timeout. The successful
retry test checks the order of the offline filesystem checks and resize
on a simulated 16 GiB disk. These tests do not write to host disks.

The BIOS and UEFI boot checks use QEMU without an attached target disk.
The fix has not been verified on an ESXi host.
