#!/bin/sh
# BusyBox udhcpc lease handler; only the selected network interface is changed.
case "${1:-}" in
  bound|renew)
    prefix=$(python3 -c 'import ipaddress,sys; print(ipaddress.IPv4Network("0.0.0.0/"+sys.argv[1]).prefixlen)' "${subnet:-255.255.255.0}") || exit 1
    ip -4 addr flush dev "$interface" || exit 1
    ip addr add "$ip/$prefix" dev "$interface" || exit 1
    ip route flush dev "$interface" scope global
    for g in $router; do ip route replace default via "$g" dev "$interface" && break; done
    : >/etc/resolv.conf
    for d in $dns; do printf 'nameserver %s\n' "$d" >>/etc/resolv.conf; done ;;
  deconfig) ip -4 addr flush dev "$interface" ;;
esac
