## OpenWrt Live Installer v0.3.2 (Preview)

- Ext4 official release/snapshot installation now supports original capacity, custom integer GiB, or all available disk space. No arbitrary 16 GiB limit.
- Writes and readback-verifies the original official firmware, applies a separately generated and verified partition table under the exclusive target disk handle, then grows the unmounted Ext4 filesystem using e2fsck/resize2fs and a final clean verification.
- Boot partition, starting sectors, partition IDs and filesystem UUID are preserved. Actual limits follow the disk's logical sector size, partition-table format and Ext4 features. Legacy MBR cannot address all of a disk larger than 2 TiB; choose UEFI/GPT.
- Recovery-capable SquashFS and all local image restores deliberately preserve the source partition layout and do not expose a resize option.
- Retains fullscreen multilingual GUI, IPv4/netmask setup, official/CDN/USTC/NJU mirrors, download speed/progress and cancellation, CLI edition, and BIOS/UEFI boot support.

**Important:** Secure Boot must be disabled. Installation erases the selected disk's existing layout/data; it is not a secure data erasure utility. Back up important data. If filesystem expansion fails after the base image has been written, the installer stops and reports the error rather than declaring success. Physical ESXi/hardware still require validation.
