#!/usr/bin/env bash
# Build from a pinned, verified Alpine Linux minirootfs. Run on x86-64 Linux.
set -euo pipefail
cd "$(dirname "$0")"
V=3.25.1
BR=3.25
SUM=b1382140c8e6c1b83d2aa7a1e2f1ea96d049110e9e75f79ea64af63ec0fa5a53
DIR="${BUILD_DIR:-$PWD/build}"
R="$DIR/rootfs"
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
  inroot apk add --no-scripts linux-lts linux-firmware-none linux-firmware-realtek linux-firmware-intel python3 python3-tkinter xorg-server xf86-video-vesa xf86-video-fbdev xf86-input-libinput xinit eudev grub grub-bios grub-efi xorriso mtools font-dejavu font-noto-cjk iproute2 util-linux lsblk blkid kmod
fi
rm -rf "$R/tmp/isofiles" "$R/tmp/OpenWrt-Live-Installer-x86_64.iso"
mkdir -p "$R/opt/openwrt-installer" "$R/root" "$R/tmp/isofiles/boot/grub" "$R/dev" "$R/run" "$R/proc" "$R/sys"
cp src/init "$R/init"
cp src/{installer.py,menu.sh,udhcpc.sh} "$R/opt/openwrt-installer/"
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
cp "$R/opt/openwrt-installer/package-manifest.txt" "$R/opt/openwrt-installer/package-sources.tsv" "$DIR/"
# No build-tool images in the RAM filesystem itself.
cp "$R/boot/vmlinuz-lts" "$R/tmp/isofiles/boot/vmlinuz"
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
# Retain sources and build manifest on the ISO for transparency.
mkdir -p "$R/tmp/isofiles/installer-source"
cp src/*.* src/init "$R/tmp/isofiles/installer-source/"
cp "$R/opt/openwrt-installer/package-manifest.txt" "$R/tmp/isofiles/"
cp README.md LICENSE THIRD_PARTY.md "$R/tmp/isofiles/"
cp "$R/opt/openwrt-installer/package-sources.tsv" "$R/tmp/isofiles/"
cp build.sh mkinitramfs.py VERSION "$R/tmp/isofiles/installer-source/"
mkdir -p "$R/tmp/isofiles/installer-source/scripts"
cp scripts/package_sources.py "$R/tmp/isofiles/installer-source/scripts/"
python3 mkinitramfs.py "$R" "$R/tmp/isofiles/boot/live-initramfs.gz"
# GRUB utilities run in the same Alpine userspace. A regular /dev/null is sufficient
# for the build tool within an unprivileged chroot, and is excluded from the boot ramdisk.
touch "$R/dev/null"
inroot grub-mkrescue -o /tmp/OpenWrt-Live-Installer-x86_64.iso /tmp/isofiles -- -volid OWRT_INSTALL
cp "$R/tmp/OpenWrt-Live-Installer-x86_64.iso" "$DIR/"
inroot xorriso -indev /tmp/OpenWrt-Live-Installer-x86_64.iso -report_el_torito plain -report_system_area plain
(cd "$DIR"; sha256sum OpenWrt-Live-Installer-x86_64.iso > SHA256SUMS)
