## OpenWrt Live Installer v0.3.1 (Preview)

- Fullscreen, scrollable GUI wizard with Simplified Chinese, English, Japanese and Korean.
- IPv4 address without CIDR now defaults to /24; configurable subnet prefix/dotted mask. Network connectivity test.
- Official, official CDN, USTC and NJU image download sources, sample speed test and selection. Download progress and cancellation. Official HTTPS SHA-256 verification remains mandatory for official firmware.
- Optional 1–16 GiB root partition size for verified official x86-64 Ext4/SquashFS release and snapshot combined images. Ext4 filesystem is grown offline; SquashFS remains read-only and OpenWrt initializes overlay on first boot. No target disk changes until the expanded temporary image has been prepared and verified.
- Ext4 expansion performs a post-resize repair and clean read-only filesystem check (fix for real OpenWrt resize-inode metadata). Supersedes v0.3.0.
- Both editions retain offline restoration, explicit whole-disk erasure confirmation, protected disk checks and complete written-byte verification. Local restoration preserves its layout.

**Important:** Secure Boot must be disabled. Backup target data. Mirrors may lag or lack snapshots; use an official source if a checksum differs. Expansion increases write/readback time. ESXi and physical hardware still require real-world validation. This is a preview, not hardware certification.
