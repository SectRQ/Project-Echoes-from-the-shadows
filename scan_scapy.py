#!/usr/bin/env python3
"""
Simple ARP network scanner: finds IP <-> MAC mappings on the LAN.

Requirements:
    pip install scapy

Run as root/Administrator:
    sudo python3 arp_scan.py
    or
    sudo python3 arp_scan.py --network 192.168.1.0/24
"""

import argparse
import ipaddress
import socket
import sys

try:
    from scapy.all import srp, Ether, ARP, conf  # scapy-based scanner
except Exception as e:
    sys.exit("scapy is required. Install with: pip install scapy\nError: " + str(e))


def detect_local_network(default_prefix=24):
    """
    Try to find the primary local IP and return a network in CIDR form (string).
    Uses a UDP socket trick to determine outbound interface IP.
    """
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # doesn't actually send data to 8.8.8.8, just uses routing table to pick the interface
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
    except Exception:
        # fallback: try gethostname (may return 127.0.0.1 on some systems)
        local_ip = socket.gethostbyname(socket.gethostname())
    finally:
        s.close()

    try:
        net = ipaddress.ip_network(f"{local_ip}/{default_prefix}", strict=False)
    except Exception:
        raise RuntimeError("Could not compute local network. Please pass --network manually.")
    return str(net)


def arp_scan(network_cidr, timeout=2):
    """
    Performs an ARP scan of the given network CIDR using scapy.
    Returns list of (ip, mac) tuples.
    """
    # Ensure scapy doesn't print verbose output
    conf.verb = 0
    # Compose a broadcast Ethernet frame with ARP request for the network
    # scapy accepts a CIDR string in pdst
    packet = Ether(dst="ff:ff:ff:ff:ff:ff") / ARP(pdst=str(network_cidr))
    answered, _ = srp(packet, timeout=timeout, retry=1)
    results = []
    for snd, rcv in answered:
        ip = rcv.psrc
        mac = rcv.hwsrc
        results.append((ip, mac))
    return results


def main():
    parser = argparse.ArgumentParser(description="ARP network scanner (IP -> MAC).")
    parser.add_argument("--network", "-n", help="Network CIDR to scan, e.g. 192.168.1.0/24")
    parser.add_argument("--timeout", "-t", type=float, default=2.0, help="ARP timeout (seconds)")
    args = parser.parse_args()

    if args.network:
        net = args.network
    else:
        try:
            net = detect_local_network()
        except RuntimeError as e:
            print("Auto-detect failed:", e)
            print("Please provide a network, for example: --network 192.168.1.0/24")
            sys.exit(1)

    print(f"Scanning network: {net}  (you may need to run as root/Administrator)\n")
    try:
        entries = arp_scan(net, timeout=args.timeout)
    except PermissionError:
        sys.exit("Permission error: you likely need to run this script as root/Administrator.")
    except Exception as e:
        sys.exit("Scan failed: " + str(e))

    # Sort results by IP
    entries_sorted = sorted(entries, key=lambda x: socket.inet_aton(x[0]))

    if not entries_sorted:
        print("No hosts found (try increasing --timeout or check network).")
        return

    # Print a table
    print(f"{'IP Address':<18} {'MAC Address':<20}")
    print("-" * 40)
    for ip, mac in entries_sorted:
        print(f"{ip:<18} {mac:<20}")


if __name__ == "__main__":
    main()
