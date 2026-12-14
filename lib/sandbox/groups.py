import json


def membership(live):
    groups = {}
    for name, work in live.items():
        try:
            state = json.loads((work / "lease").read_text())
        except FileNotFoundError:
            continue
        for key, info in state["groups"].items():
            groups.setdefault((key, info["subnet"]), []).append(f"{name}({info['addr']})")
    for (name, subnet), members in sorted(groups.items()):
        print(name, subnet, ", ".join(sorted(members)), sep="\t")
