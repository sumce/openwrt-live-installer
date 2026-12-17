## OpenWrt Live Installer v0.1.0 (Preview)

Initial unofficial x86-64 live installation ISO.

- BIOS and UEFI hybrid boot; Chinese graphical installer and English console.
- Wired DHCP and static IPv4 configuration.
- OpenWrt official release and snapshot selection; Ext4 and SquashFS images.
- Offline whole-disk IMG/IMG.GZ installation and overwrite recovery.
- SHA-256 source validation, explicit disk confirmation, protected disk exclusion,
  and post-write readback validation.

**Before using:** verify SHA256SUMS, back up the target disk, disable Secure Boot,
and allocate approximately 4 GiB RAM. Physical systems and ESXi have not been
certified yet, so treat this as a preview release. The installer does not preserve
existing files, install to USB disks, or automatically extend OpenWrt partitions.

Package inventories reflect this exact CI build. See THIRD_PARTY.md and TESTS.md
in the source tree for component information and the initial verification record.
