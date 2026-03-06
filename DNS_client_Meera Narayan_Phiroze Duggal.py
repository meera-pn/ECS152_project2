import socket
import struct
import time
import sys
import random


ROOT_SERVERS = [
    "198.41.0.4",    #a.root-servers.net
    "199.9.14.201",  #b.root-servers.net
    "192.33.4.12",   #c.root-servers.net
]

DNS_PORT = 53
TIMEOUT  = 10        
BUFFER   = 4096


TYPE_A     = 1
TYPE_NS    = 2
TYPE_CNAME = 5
TYPE_AAAA  = 28

TYPE_NAMES = {1: "A", 2: "NS", 5: "CNAME", 28: "AAAA"}


def build_dns_query(domain: str, qtype: int = TYPE_A) -> bytes:
    transaction_id = random.randint(0, 65535)

    flags     = 0x0000   #no recursion
    qdcount   = 1        
    ancount   = 0
    nscount   = 0
    arcount   = 0

    #pack header
    header = struct.pack('!HHHHHH',
                         transaction_id,
                         flags,
                         qdcount, ancount, nscount, arcount)

    qname = b''
    for label in domain.split('.'):
        #pack length byte followed by label bytes
        qname += struct.pack('!B', len(label)) + label.encode()
    qname += b'\x00'   #root terminator

    question = qname + struct.pack('!HH', qtype, 1)

    return header + question



def send_dns_query(query: bytes, server_ip: str) -> tuple[bytes, float]:
    """
    Send query over UDP to server_ip:53.
    Returns (raw_response_bytes, rtt_ms).
    Times out after TIMEOUT seconds.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(TIMEOUT)
        t_start = time.time()
        sock.sendto(query, (server_ip, DNS_PORT))
        response, _ = sock.recvfrom(BUFFER)
        rtt = (time.time() - t_start) * 1000   #convert to ms
    return response, rtt


def parse_dns_response(data: bytes) -> dict:
    #unpack header
    (txn_id, flags,
     qdcount, ancount,
     nscount, arcount) = struct.unpack('!HHHHHH', data[:12])

    offset = 12

    #skip question
    for _ in range(qdcount):
        _, offset = decode_name(data, offset)
        offset += 4   

    #parse resource record 
    answers    = parse_records(data, offset, ancount)
    offset    += records_byte_length(data, offset, ancount)   # advance offset

    authority  = parse_records(data, offset, nscount)
    offset    += records_byte_length(data, offset, nscount)

    additional = parse_records(data, offset, arcount)

    return {
        'id':         txn_id,
        'flags':      flags,
        'answers':    answers,
        'authority':  authority,
        'additional': additional,
    }


def decode_name(data: bytes, offset: int) -> tuple[str, int]:
    labels  = []
    visited = set()

    while True:
        if offset in visited:
            raise ValueError("Pointer loop detected")
        visited.add(offset)

        length = data[offset]

        if length == 0:
            offset += 1
            break
        elif (length & 0xC0) == 0xC0:
            pointer = ((length & 0x3F) << 8) | data[offset + 1]
            name, _ = decode_name(data, pointer)
            labels.append(name)
            offset += 2
            break
        else:
            #reg label
            offset += 1
            labels.append(data[offset: offset + length].decode())
            offset += length

    return '.'.join(labels), offset


def parse_records(data: bytes, offset: int, count: int) -> list[dict]:
    records = []
    for _ in range(count):
        name, offset = decode_name(data, offset)
        rtype, rclass, ttl, rdlength = struct.unpack('!HHIH', data[offset: offset + 10])
        offset += 10

        rdata = data[offset: offset + rdlength]
        value = parse_rdata(rtype, rdata, data, offset)

        records.append({
            'name':  name,
            'type':  TYPE_NAMES.get(rtype, str(rtype)),
            'ttl':   ttl,
            'value': value,
        })
        offset += rdlength

    return records


def parse_rdata(rtype: int, rdata: bytes, full_packet: bytes, rdata_offset: int) -> str:
    if rtype == TYPE_A:
        #convert 4 bytes - dotted-decimal IP string
        return '.'.join(str(b) for b in rdata)

    elif rtype == TYPE_AAAA:
        #convert 16 bytes - IPv6 string
        return socket.inet_ntop(socket.AF_INET6, rdata)

    elif rtype in (TYPE_NS, TYPE_CNAME):
        #decode compressed domain name using the full packet and correct offset
        name, _ = decode_name(full_packet, rdata_offset)
        return name

    return rdata.hex()   


def records_byte_length(data: bytes, offset: int, count: int) -> int:
    start = offset
    for _ in range(count):
        _, offset = decode_name(data, offset)
        rdlength = struct.unpack('!H', data[offset + 8: offset + 10])[0]
        offset += 10 + rdlength
    return offset - start



def print_query_block(server_ip: str, domain: str):
    print("--------------------------------------------")
    print(f"Querying {server_ip} for {domain}")
    print("--------------------------------------------")


def print_records(parsed: dict):
    for section in ('answers', 'authority', 'additional'):
        for rec in parsed[section]:
            print(f"{rec['type']} : {rec['value']}")



def resolve(domain: str, depth: int = 0) -> str | None:
    if depth > 10:
        print("[!] Max recursion depth reached")
        return None

    current_server = ROOT_SERVERS[0]

    while True:
        print_query_block(current_server, domain)

        #try each root server if one times out
        response = None
        for server in [current_server] + ROOT_SERVERS:
            try:
                query = build_dns_query(domain, TYPE_A)
                response, rtt = send_dns_query(query, server)
                current_server = server
                break
            except socket.timeout:
                print(f"[!] Timeout querying {server}, trying next...")

        if response is None:
            print("[!] All servers timed out")
            return None

        parsed = parse_dns_response(response)

        print_records(parsed)
        print(f"RTT: {rtt:.2f} ms")
        for rec in parsed['answers']:
            if rec['type'] == 'A':
                return rec['value']

        for rec in parsed['answers']:
            if rec['type'] == 'CNAME':
                print(f"[>] Following CNAME to {rec['value']}")
                return resolve(rec['value'], depth + 1)

        next_ip = None
        for rec in parsed['additional']:
            if rec['type'] == 'A':
                next_ip = rec['value']
                break

        if next_ip is None:
            for rec in parsed['authority']:
                if rec['type'] == 'NS':
                    ns_name = rec['value']
                    print(f"[>] No glue record — resolving NS name: {ns_name}")
                    next_ip = resolve(ns_name, depth + 1)
                    break

        if next_ip is None:
            print("[!] Could not find a next nameserver to query")
            return None

        current_server = next_ip


def http_get(ip: str, domain: str, port: int = 80):
    print("--------------------------------------------")
    print(f"Making HTTP request to {ip}")
    print("--------------------------------------------")

    request = (
        f"GET / HTTP/1.1\r\n"
        f"Host: {domain}\r\n"
        f"Connection: close\r\n"
        f"\r\n"
    ).encode()

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(TIMEOUT)
        t_start = time.time()
        sock.connect((ip, port))
        sock.sendall(request)
        response = b''
        while True:
            chunk = sock.recv(BUFFER)
            if not chunk:
                break
            response += chunk
        rtt = (time.time() - t_start) * 1000

    status_line = response.split(b'\r\n')[0].decode(errors='replace')
    print(status_line)
    print(f"RTT: {rtt:.2f} ms")


def main():
    if len(sys.argv) != 2:
        print("Usage: python DNS_client_name1_name2.py <domain>")
        sys.exit(1)

    domain   = sys.argv[1]
    resolved = resolve(domain)

    if resolved:
        print(f"\nResolved {domain} → {resolved}\n")
        http_get(resolved, domain)
    else:
        print(f"[!] Could not resolve {domain}")


if __name__ == '__main__':
    main()