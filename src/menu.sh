#!/bin/sh
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
export HOME=/root
export LANG=C.UTF-8
export TERM=linux
cd /root
INSTALLER=/opt/openwrt-installer/installer.py
PROFILE="$(cat /opt/openwrt-installer/profile 2>/dev/null || echo gui)"
clear
echo "OpenWrt Live Installer - $PROFILE edition"
echo 'USB & active disks are protected. No automatic disk writes.'
if [ "$PROFILE" = cli ]; then
  # Dedicated CLI boot enters the terminal installer immediately.
  case " $(cat /proc/cmdline) " in
    *" owrt.mode=cli "*) python3 "$INSTALLER";;
  esac
  while true; do
    printf '\n1. Terminal installer\n2. Live root shell\n3. Reboot\nSelect [1-3]: '
    read -r mode || mode=2
    case "$mode" in
      1) python3 "$INSTALLER";;
      2) /bin/sh;;
      3) reboot -f;;
      *) echo 'Invalid choice';;
    esac
  done
fi
echo '  1. Graphical installer'
echo '  2. Terminal installer'
echo '  3. Live root shell'
echo '  4. Reboot'
case " $(cat /proc/cmdline) " in
  *" owrt.mode=gui "*) mode=1;;
  *" owrt.mode=cli "*) mode=2;;
  *) mode=;;
esac
while true; do
  if [ -z "$mode" ]; then printf '\nSelect [1-4]: '; read -r mode || mode=3; fi
  case "$mode" in
    1) xinit /usr/bin/python3 "$INSTALLER" gui -- /usr/bin/Xorg :0 vt1 -nolisten tcp -keeptty -ac
       echo "GUI closed. Choose terminal mode if graphics could not start.";;
    2) python3 "$INSTALLER";;
    3) /bin/sh;;
    4) reboot -f;;
    *) echo 'Invalid choice';;
  esac
  mode=
done
