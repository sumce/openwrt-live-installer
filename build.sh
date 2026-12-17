#!/usr/bin/env bash
# Build from a pinned, verified Alpine Linux minirootfs. Run on x86-64 Linux.
set -euo pipefail
cd "$(dirname "$0")"
V=3.25.1
BR=3.25
SUM=b1382140c8e6c1b83d2aa7a1e2f1ea96d049110e9e75f79ea64af63ec0fa5a53
PROFILE="${1:-gui}"
case "$PROFILE" in
  gui|cli) ;;
  *) echo "Usage: $0 [gui|cli]" >&2; exit 2 ;;
esac
[ "$#" -le 1 ] || { echo "Usage: $0 [gui|cli]" >&2; exit 2; }
EDITION="${PROFILE^^}"
ISO="OpenWrt-Live-Installer-$EDITION-x86_64.iso"
DIR="${BUILD_DIR:-$PWD/build/$PROFILE}"
R="$DIR/rootfs"
# Both editions share the same hardware and installer backend.
COMMON=(linux-lts linux-firmware-none linux-firmware-realtek linux-firmware-intel python3 eudev grub grub-bios grub-efi xorriso mtools iproute2 util-linux lsblk blkid kmod e2fsprogs e2fsprogs-extra)
GUI=(python3-tkinter xorg-server xf86-video-vesa xf86-video-fbdev xf86-input-libinput xinit font-dejavu font-noto-cjk)
mkdir -p "$DIR"
if [ "$(id -u)" -eq 0 ]; then
  inroot() { chroot "$R" "$@"; }
  rootcmd() { "$@"; }
else
  inroot() { unshare -Ur chroot "$R" "$@"; }
  rootcmd() { unshare -Ur "$@"; }
fi
if [ "${REUSE_ROOTFS:-0}" != 1 ]; then
  [ ! -e "$R" ] || { echo "Existing rootfs; choose a clean BUILD_DIR or REUSE_ROOTFS=1"; exit 1; }
  mkdir -p "$R"
  curl --fail --location --retry 3 -o "$DIR/alpine.tar.gz" "https://dl-cdn.alpinelinux.org/alpine/v$BR/releases/x86_64/alpine-minirootfs-$V-x86_64.tar.gz"
  echo "$SUM  $DIR/alpine.tar.gz" | sha256sum -c -
  rootcmd tar --no-same-owner -xzf "$DIR/alpine.tar.gz" -C "$R"
  cp /etc/resolv.conf "$R/etc/resolv.conf"
  printf '%s\n' "https://dl-cdn.alpinelinux.org/alpine/v$BR/main" "https://dl-cdn.alpinelinux.org/alpine/v$BR/community" > "$R/etc/apk/repositories"
  # Keep TLS verification enabled in a normal environment. APK package signatures are always checked.
  inroot apk update
  if [ "$PROFILE" = gui ]; then
    inroot apk add --no-scripts "${COMMON[@]}" "${GUI[@]}"
  else
    inroot apk add --no-scripts "${COMMON[@]}"
  fi
  printf '%s\n' "$PROFILE" > "$DIR/.profile"
else
  [ -f "$DIR/.profile" ] && [ "$(cat "$DIR/.profile")" = "$PROFILE" ] || {
    echo "Cannot reuse a rootfs from an unknown or different edition" >&2; exit 1;
  }
fi
# Guard against accidental graphical dependencies in the CLI edition.
if [ "$PROFILE" = cli ]; then
  for package in python3-tkinter xorg-server xinit llvm23-libs font-noto-cjk; do
    if inroot apk info -e "$package" >/dev/null 2>&1; then
      echo "Unexpected graphical package in CLI edition: $package" >&2; exit 1
    fi
  done
fi
rm -rf "$R/tmp/isofiles" "$R/tmp/$ISO"
mkdir -p "$R/opt/openwrt-installer" "$R/root" "$R/tmp/isofiles/boot/grub" "$R/dev" "$R/run" "$R/proc" "$R/sys"
cp src/init "$R/init"
printf '%s\n' "$PROFILE" > "$R/opt/openwrt-installer/profile"
cp src/{installer.py,capacity.py,target_config.py,menu.sh,udhcpc.sh,selftest.py} "$R/opt/openwrt-installer/"
if [ "$PROFILE" = gui ]; then
  cp src/{desktop.py,gui_strings.py} "$R/opt/openwrt-installer/"
else
  rm -f "$R/opt/openwrt-installer/"{desktop.py,gui_strings.py}
fi
chmod 755 "$R/init" "$R/opt/openwrt-installer/"*
cat > "$R/etc/inittab" <<'EOF'
tty1::respawn:/opt/openwrt-installer/menu.sh
tty2::askfirst:-/bin/sh
tty3::askfirst:-/bin/sh
ttyS0::askfirst:-/bin/sh
::ctrlaltdel:/sbin/reboot -f
::shutdown:/bin/sync
EOF
printf '127.0.0.1 localhost\n' > "$R/etc/hosts"
: > "$R/etc/resolv.conf"
# Restore the distribution CA bundle, not any host-specific certificates.
tar -xOzf "$DIR/alpine.tar.gz" ./etc/ssl/certs/ca-certificates.crt > "$R/etc/ssl/certs/ca-certificates.crt"
rm -f "$R/tmp/host-ca.crt"
inroot apk info -vv | sort > "$R/opt/openwrt-installer/package-manifest.txt"
python3 scripts/package_sources.py "$R/lib/apk/db/installed" "$R/opt/openwrt-installer/package-sources.tsv"
cp "$R/opt/openwrt-installer/package-manifest.txt" "$DIR/package-manifest-$EDITION.txt"
cp "$R/opt/openwrt-installer/package-sources.tsv" "$DIR/package-sources-$EDITION.tsv"
# No build-tool images in the RAM filesystem itself.
cp "$R/boot/vmlinuz-lts" "$R/tmp/isofiles/boot/vmlinuz"
if [ "$PROFILE" = gui ]; then
cat > "$R/tmp/isofiles/boot/grub/grub.cfg" <<'EOF'
set timeout=10
set default=0
set gfxmode=auto
set gfxpayload=keep
menuentry 'OpenWrt Live Installer - choose GUI or terminal' {
    linux /boot/vmlinuz quiet loglevel=3
    initrd /boot/live-initramfs.gz
}
menuentry 'OpenWrt Live Installer - GUI' {
    linux /boot/vmlinuz quiet loglevel=3 owrt.mode=gui
    initrd /boot/live-initramfs.gz
}
menuentry 'OpenWrt Live Installer - terminal' {
    linux /boot/vmlinuz quiet loglevel=3 owrt.mode=cli
    initrd /boot/live-initramfs.gz
}
menuentry 'OpenWrt Live Installer - basic graphics' {
    set gfxpayload=text
    linux /boot/vmlinuz nomodeset owrt.mode=cli
    initrd /boot/live-initramfs.gz
}
menuentry 'OpenWrt Live Installer - debug / serial console' {
    linux /boot/vmlinuz console=tty0 console=ttyS0,115200
    initrd /boot/live-initramfs.gz
}
EOF
else
cat > "$R/tmp/isofiles/boot/grub/grub.cfg" <<'EOF'
set timeout=10
set default=0
set gfxmode=auto
set gfxpayload=keep
menuentry 'OpenWrt Live Installer - CLI' {
    linux /boot/vmlinuz quiet loglevel=3 owrt.mode=cli
    initrd /boot/live-initramfs.gz
}
menuentry 'OpenWrt Live Installer - CLI (nomodeset)' {
    set gfxpayload=text
    linux /boot/vmlinuz nomodeset owrt.mode=cli
    initrd /boot/live-initramfs.gz
}
menuentry 'OpenWrt Live Installer - debug / serial console' {
    linux /boot/vmlinuz console=tty0 console=ttyS0,115200
    initrd /boot/live-initramfs.gz
}
EOF
fi
# Retain sources and build manifest on the ISO for transparency.
mkdir -p "$R/tmp/isofiles/installer-source"
cp src/*.* src/init "$R/tmp/isofiles/installer-source/"
cp "$R/opt/openwrt-installer/package-manifest.txt" "$R/tmp/isofiles/"
cp README.md LICENSE THIRD_PARTY.md "$R/tmp/isofiles/"
cp "$R/opt/openwrt-installer/package-sources.tsv" "$R/tmp/isofiles/"
cp build.sh mkinitramfs.py VERSION "$R/tmp/isofiles/installer-source/"
cp "$R/opt/openwrt-installer/profile" "$R/tmp/isofiles/edition.txt"
mkdir -p "$R/tmp/isofiles/installer-source/scripts"
cp scripts/package_sources.py "$R/tmp/isofiles/installer-source/scripts/"
python3 mkinitramfs.py "$R" "$R/tmp/isofiles/boot/live-initramfs.gz" "$PROFILE"
# GRUB utilities run in the same Alpine userspace. A regular /dev/null is sufficient
# for the build tool within an unprivileged chroot, and is excluded from the boot ramdisk.
touch "$R/dev/null"
inroot grub-mkrescue -o "/tmp/$ISO" /tmp/isofiles -- -volid OWRT_INSTALL
cp "$R/tmp/$ISO" "$DIR/"
inroot xorriso -indev "/tmp/$ISO" -report_el_torito plain -report_system_area plain
(cd "$DIR"; sha256sum "$ISO" > SHA256SUMS)
printf '%s: %s bytes\n' "$ISO" "$(stat -c%s "$DIR/$ISO")"
