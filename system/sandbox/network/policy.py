"""Pure allocation and policy generation shared with the unprivileged preview."""
from ipaddress import ip_network
from pathlib import Path
import re

EXIT = ip_network("10.231.0.0/16")
LAB = ip_network("10.232.0.0/16")
PRIVATE = [ip_network(cidr) for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]
SPECIAL = "0.0.0.0/8 100.64.0.0/10 127.0.0.0/8 169.254.0.0/16 192.0.0.0/24 192.0.2.0/24 192.88.99.0/24 198.18.0.0/15 198.51.100.0/24 203.0.113.0/24 224.0.0.0/3"
TABLE = "sandbox_network"
TEMPLATE = Path(__file__).resolve().parents[1] / "firewall/guard.nft"


def validate(req):
    if not isinstance(req, dict) or set(req) != {"name", "online", "lan", "group"}:
        raise ValueError("请求字段无效")
    if type(req["online"]) != bool or type(req["lan"]) != bool or type(req["group"]) != list:
        raise ValueError("请求类型无效")
    if not all(type(n) == str and re.fullmatch("[a-z0-9_-]{1,32}", n)
               for n in [req["name"], *req["group"]]):
        raise ValueError("名称无效")
    req["group"] = list(dict.fromkeys(req["group"]))
    if not 1 <= len(req["group"]) + int(req["online"] or req["lan"]) <= 4:
        raise ValueError("网络接口数量无效")


def uplink(routes, allowed):
    routes = [r for r in routes if not r.get("dev", "").startswith("sb-ext")]
    for r in routes:
        dst = r.get("dst", "default")
        if dst != "default" and any(ip_network(dst).overlaps(pool) for pool in (EXIT, LAB)):
            raise ValueError("地址池与已有路由冲突 " + dst)
    defaults = [r for r in routes if r.get("dst") == "default"]
    if not defaults:
        return None
    dev = min(defaults, key=lambda r: r.get("metric", 0)).get("dev")
    if dev not in allowed or not re.fullmatch("[a-zA-Z0-9_-]{1,15}", dev):
        return None
    lan = [ip_network(r["dst"]) for r in routes if r.get("dev") == dev
           and "type" not in r and r.get("scope") == "link" and r.get("protocol") == "kernel" and "dst" in r]
    return (dev, lan) if lan else None


def allocate(req, active):
    validate(req)
    if req["name"] in active:
        raise ValueError("实例重名")
    if len(active) >= 128:
        raise ValueError("实例过多")
    peers = list(active.values())
    used = {item["slot"] for item in peers}
    slot = next(i for i in range(1, 255) if i not in used)
    item = dict(req, slot=slot, groups={})
    if req["online"] or req["lan"]:
        item["exit"] = dict(dev=f"sb-ext{slot}", addr=str(EXIT[4*slot+2]), gateway=str(EXIT[4*slot+1]))
    existing = {name: g["id"] for peer in peers for name, g in peer["groups"].items()}
    for name in req["group"]:
        if name not in existing:
            ids = set(existing.values())
            if len(ids) >= 254:
                raise ValueError("组地址池已满")
            existing[name] = next(i for i in range(1, 255) if i not in ids)
        idx = existing[name]
        subnet = ip_network(f"{LAB[idx*256]}/24")
        item["groups"][name] = dict(id=idx, dev=f"sb-p{slot}g{idx}", bridge=f"sb-br{idx}",
                                    addr=str(subnet[slot]), subnet=str(subnet))
    return item


def rules(active, link):
    forward, nat = [], []
    for item in active.values():
        if "exit" not in item:
            continue
        dev, segments = link
        port, addr = item["exit"]["dev"], item["exit"]["addr"]
        match = f'iifname "{port}" oifname "{dev}" ip saddr {addr}'
        forward.append(f'iifname "{dev}" oifname "{port}" ip daddr {addr} ct state established,related accept')
        if item["lan"]:
            local = ", ".join(map(str, segments))
            forward.append(f"{match} ip daddr {{ {local} }} accept")
        if item["online"]:
            # Use individual tests to handle overlapping special and connected routes.
            for net in [*PRIVATE, *SPECIAL.split(), *segments]:
                forward.append(f"{match} ip daddr {net} drop")
            forward.append(f"{match} accept")
        nat.append(f'oifname "{dev}" ip saddr {addr} masquerade')
    return TEMPLATE.read_text().replace("@FORWARD@", "\n    ".join(forward)).replace(
        "@NAT@", "\n    ".join(nat))
