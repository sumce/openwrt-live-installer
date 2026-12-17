#!/bin/sh
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
export HOME=/root
export LANG=C.UTF-8
export TERM=linux
cd /root
GUI=/opt/openwrt-installer/installer.py
clear
echo 'OpenWrt Live Installer'
echo '  1. Graphical installer'
echo '  2. Terminal installer'
echo '  3. Live root shell'
echo '  4. Reboot'
echo 'USB & active disks are protected. No automatic disk writes.'
case " $(cat /proc/cmdline) " in
  *" owrt.mode=gui "*) mode=1;;
  *" owrt.mode=cli "*) mode=2;;
  *) mode=;;
esac
while true; do
  if [ -z "$mode" ]; then printf '\nSelect [1-4]: '; read -r mode || mode=3; fi
  case "$mode" in
    1) xinit /usr/bin/python3 "$GUI" gui -- /usr/bin/Xorg :0 vt1 -nolisten tcp -keeptty -ac
       echo "GUI closed. Choose terminal mode if graphics could not start.";;
    2) python3 "$GUI";;
    3) /bin/sh;;
    4) reboot -f;;
    *) echo 'Invalid choice';;
  esac
  mode=
done
