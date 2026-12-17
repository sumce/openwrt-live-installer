# Third-party software and source information

This repository's original installer and build scripts are licensed under the
MIT License. The Alpine-based Live ISO contains third-party software, including
the Linux kernel, BusyBox, GRUB, Python, X.Org, fonts, and distribution packages.
Those components retain their own licenses and copyright notices. The ISO is
not covered exclusively by MIT.

Each build publishes:
- `package-manifest-GUI.txt` and `package-manifest-CLI.txt`: installed APK package names and versions.
- `package-sources-GUI.tsv` and `package-sources-CLI.tsv`: package origin, license identifiers, upstream website,
  and exact Alpine aports commit where available.
- The original installer source and build instructions in this repository.

The Alpine package source recipes are at
https://gitlab.alpinelinux.org/alpine/aports. For a specific installed package,
use the exact aports commit in the source inventory and locate the APKBUILD
recipe under the package's origin in the main/community directories. The recipe
identifies the upstream source and patches used to build that package.
The pinned Alpine minirootfs and repository are specified in build.sh. Package inventories identify the packages installed during assembly; selected unused firmware/font files are omitted from the runtime initramfs as documented in the README.

Upstream project: https://openwrt.org. The ISO does not redistribute an
OpenWrt firmware image; the installer retrieves the selected official firmware
at installation time or reads a locally supplied image. OpenWrt is a separate
project and this installer is unofficial.
