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
