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
