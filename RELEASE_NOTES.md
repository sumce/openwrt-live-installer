## OpenWrt Live Installer v0.3.4

Both GUI and CLI editions address a failure reported on ESXi. After the image was written and verified, a temporary `BLKRRPART: Resource busy` error could leave the Ext4 root filesystem at its original size.

- The installer waits for udev and checks whether the kernel already sees the correct root partition. If a rescan is necessary and the disk is busy, it retries up to 10 times at one-second intervals.
- Before resizing, it verifies the target disk, partition start and size, mount state and filesystem UUID. Persistent errors stop expansion and are reported to the user.
- This fix applies to new installations with a custom Ext4 root size or all available space selected. SquashFS and local restores keep their original layouts.

**Installation erases the selected disk.** Back up important data first. Booting the ISO alone does not resize an existing installation. Verify the download with `SHA256SUMS` and keep Secure Boot disabled.
