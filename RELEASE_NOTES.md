## OpenWrt Live Installer v0.2.0 (Preview)

Two independently constructed x86-64 hybrid ISO editions are now available.

- **GUI:** Chinese graphical installer and English terminal; retains X.Org and Tk.
- **CLI:** terminal installer only, with no graphical desktop stack, Tk, Mesa/LLVM or graphical fonts.
- Both exclude unused Intel Wi-Fi firmware (Wi-Fi setup is not implemented);
  the GUI also omits unused Noto Serif CJK font collections.
- Both retain the shared installation logic, boot modes, kernel module set,
  remaining hardware firmware, DHCP/static IPv4, release/snapshot retrieval,
  Ext4 and SquashFS options, local IMG/IMG.GZ recovery, protected disk selection,
  SHA-256 verification and readback verification.
- CI builds both editions separately, verifies BIOS and UEFI boot, the edition,
  graphical dependencies, and the terminal menu in the running guest. Both
  ISO checksums and their package inventories are published together.

**Important:** Back up the target disk. Installation overwrites the selected
whole disk. Secure Boot must be disabled. Physical machines and ESXi have not
been certified; this remains a preview. No Wi-Fi setup or automatic filesystem
expansion is provided.
