from zeroconf import ServiceInfo, Zeroconf
import socket

def start_mdns():
    hostname = "efs.local."  # let op de trailing dot (kan ook zonder, Zeroconf pakt't op)
    # betere manier om lokale IP van actief interface te vinden
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # verbinding naar publiek adres (geen data wordt verstuurd) om lokale interface te bepalen
        s.connect(("8.8.8.8", 80))
        ip_address = s.getsockname()[0]
    except Exception:
        ip_address = socket.gethostbyname(socket.gethostname())
    finally:
        s.close()

    service_info = ServiceInfo(
        "_http._tcp.local.",
        "EFS Web._http._tcp.local.",
        addresses=[socket.inet_aton(ip_address)],
        port=8000,
        properties={},
        server=hostname,
    )

    zeroconf = Zeroconf()
    zeroconf.register_service(service_info)
    print(f"[mDNS] Server bereikbaar op http://efs.local:8000 (advertised {ip_address})")
