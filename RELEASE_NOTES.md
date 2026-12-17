## OpenWrt Live Installer v0.3.3

- Optional installed OpenWrt LAN configuration in both GUI and CLI: IPv4, subnet prefix/netmask, DHCPv4, optional upstream gateway and DNS.
- A new GUI wizard step separates installer networking from installed firmware networking. Defaults are preserved unless customization is explicitly selected; the finish page shows the chosen LAN address.
- Verified official Ext4 and SquashFS images use OpenWrt's first-boot configuration archive mechanism; the original image remains untouched and the customized image is independently hashed and readback verified. Root filesystem and partition geometry are unchanged by LAN customization. Local restores remain unmodified.
- Fixed misleading capacity guidance before an image has been prepared. Ext4 capacity options remain unchanged; recovery-capable SquashFS and local restores do not expose partition resizing.
- WAN and IPv6 remain at firmware defaults; avoid duplicate DHCP servers on existing networks. Snapshot images may lack LuCI. Secure Boot must remain disabled. Installation erases the selected target disk; back up important data.

