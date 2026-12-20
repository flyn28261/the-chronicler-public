"""Pure data layer for partial, timestamped, rendered Foundry observations."""

from datetime import datetime, timezone
import re
from cosmere_rows import recover, actor_names

GROUPS = {
    "Stats",
    "Resources",
    "Inventory",
    "Abilities",
    "Skills",
    "Goals & connections",
    "Effects & injuries",
    "Biography",
    "Character",
    "Chat",
    "Combat",
}


def validate_rows(rows):
    if not isinstance(rows, list) or len(rows) > 100:
        raise ValueError("Invalid structured rows")
    out = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid structured row")
        d = {}
        for k, n in [
            ("group", 40),
            ("label", 180),
            ("value", 700),
            ("extra", 700),
            ("key", 500),
        ]:
            v = row.get(k, "")
            if not isinstance(v, str) or len(v) > n:
                raise ValueError("Invalid structured field")
            d[k] = v
        if d["group"] not in GROUPS or not all(d[k] for k in ("label", "value", "key")):
            raise ValueError("Invalid structured row")
        out.append(d)
    return out


def component_rows(fragments):
    """Recover explicitly rendered Cosmere values from component-local paths.
    Never pair numbers across widgets or infer active state from condition names.
    """
    groups = {}
    for f in fragments:
        key = f.get("key", "")
        value = f.get("text", "").strip()
        m = re.search(
            r"(?:^|/)(app-actor-resource:\d+|app-actor-details:\d+|app-actor-attributes:\d+)(?=/)",
            key,
        )
        if m:
            groups.setdefault(key[: m.end()], []).append((key[m.end() + 1 :], value))
    result = []

    def add(group, label, value):
        result.append(
            dict(
                group=group, label=label, value=value, extra="", key=group + "/" + label
            )
        )

    for component, pairs in groups.items():
        vals = [v for _, v in pairs]
        if "app-actor-resource:" in component:
            if (
                len(vals) == 4
                and vals[0] in ("Health", "Focus", "Investiture")
                and vals[2] == "/"
                and all(re.fullmatch(r"\d+", x) for x in (vals[1], vals[3]))
            ):
                add("Resources", vals[0], vals[1] + "/" + vals[3])
        elif "app-actor-attributes:" in component:
            # Each defense is under its own physical/cognitive/spiritual group.
            for i, v in enumerate(vals):
                if v in ("Physical", "Cognitive", "Spiritual"):
                    prefix = pairs[i][0].rsplit("/", 2)[0] + "/"
                    local = [x for k, x in pairs if k.startswith(prefix)]
                    if local.count("DEF") == 1:
                        j = local.index("DEF")
                        if j + 1 < len(local) and re.fullmatch(r"\d+", local[j + 1]):
                            add("Stats", v + " defense", local[j + 1])
        else:
            for i, v in enumerate(vals):
                if v == "Deflect" and i and re.fullmatch(r"\d+", vals[i - 1]):
                    add("Stats", "Deflect", vals[i - 1])
                elif (
                    v in ("Move", "Sense")
                    and i >= 2
                    and vals[i - 1] == "ft"
                    and re.fullmatch(r"\d+", vals[i - 2])
                ):
                    add(
                        "Stats",
                        {"Move": "Movement", "Sense": "Sense"}[v],
                        vals[i - 2] + " ft",
                    )
                elif v == "Recover" and i and re.fullmatch(r"d\d+", vals[i - 1], re.I):
                    add("Stats", "Recovery die", vals[i - 1])
    return result


def enrich_rows(record):
    existing = record.get("structured", [])
    if record.get("kind") in ("chat", "combat"):
        return existing
    recovered, replaced = recover(record)
    # Drop controls/section headers, not actual named rows. Prefer component-local values.
    headers = {
        "Weapons",
        "Armor",
        "Equipment",
        "Loot",
        "Goals",
        "Connections",
        "Add New Goal",
        "Add New Connection",
        "Hide Completed",
        "Conditions",
        "Injuries",
        "Temporary Effects",
        "Passive Effects",
        "Inactive Effects",
        "Basic Actions",
        "Miscellaneous Actions",
        "Stoneward Actions",
        "Stormlight Actions",
        "Warrior Actions",
        "Surges",
    }
    recovered_names = {
        (r["label"].casefold()) for r in recovered if r["group"] == "Skills"
    }
    existing = [
        r
        for r in existing
        if (r["group"], r["key"]) not in replaced
        and not (
            r["label"] in headers
            and r["group"]
            in ("Inventory", "Abilities", "Goals & connections", "Effects & injuries")
            and (
                "li:0" in r["key"]
                or r["label"].startswith("Add New")
                or r["value"]
                in (
                    "Quantity unconfirmed",
                    "Action · Cost · Uses",
                    "Duration",
                    "Source",
                    "Observed",
                )
            )
        )
        and not (r["group"] == "Character" and r["label"].casefold() in recovered_names)
        and not (
            r["group"] == "Effects & injuries"
            and any(
                x["group"] == r["group"] and x["label"] == r["label"] for x in recovered
            )
        )
    ]
    seen = {(r["group"], r["label"].casefold()) for r in existing + recovered}
    return (
        existing
        + recovered
        + [
            r
            for r in component_rows(record.get("fragments", []))
            if (r["group"], r["label"].casefold()) not in seen
        ]
    )


def chat_class(record, start, now):
    """Never treat capture time as event time; unknown stays unknown."""
    try:
        t = datetime.fromisoformat(record.get("event_time", "").replace("Z", "+00:00"))
        if t.tzinfo is None or t > now:
            return "unknown"
        return "historical" if t < start else "session"
    except (ValueError, TypeError):
        pass
    age = record.get("event_age", "").strip().lower()
    if age:
        units = {
            "d": 86400,
            "day": 86400,
            "days": 86400,
            "h": 3600,
            "hour": 3600,
            "hours": 3600,
            "m": 60,
            "min": 60,
            "minute": 60,
            "minutes": 60,
            "s": 1,
            "second": 1,
            "seconds": 1,
            "w": 604800,
            "week": 604800,
            "weeks": 604800,
        }
        matches = re.findall(
            r"(\d+)\s*(days?|hours?|minutes?|seconds?|weeks?|min|[dhmsw])\b", age
        )
        if (
            matches
            and sum(int(n) * units[u] for n, u in matches)
            > (now - start).total_seconds() + 2
        ):
            return "historical"
    return "unknown"


def collect(items):
    """Preserve per-actor fields; missing partial rows never imply deletion."""
    items = list(items)
    identify = actor_names(items)
    rows = {}
    combat = {}
    chat = {}
    stable_fragments = {}
    section_headers = {}
    resources = {}
    for r in items:
        kind = r.get("kind")
        stamp = r.get("captured", "")
        actor = identify(r)
        if kind == "chat":
            key = r.get("message_id") or ("unknown:" + r.get("text", ""))
            g = chat.setdefault(
                key,
                {
                    "group": "Chat",
                    "label": "Visible chat card",
                    "value": "",
                    "extra": "",
                    "key": key,
                    "actor": "",
                    "captured": stamp,
                    "event_class": r.get("event_class", "unknown"),
                    "event_time": r.get("event_time", ""),
                    "event_age": r.get("event_age", ""),
                    "fragments": {},
                },
            )
            for f in r.get("fragments", []):
                g["fragments"][f["key"]] = f["text"]
            if r.get("structured"):
                g["value"] = (
                    " · ".join(
                        x["value"] for x in r["structured"] if x["group"] == "Chat"
                    )
                    or g["value"]
                )
            elif g["fragments"]:
                g["value"] = " · ".join(g["fragments"].values())
            elif r.get("text"):
                g["value"] = r["text"]
            continue
        # Rehydrate changed fragments for stable-ID item/action rows only. Positional
        # skill/effect/goal rows are not merged across scrolls as if they had IDs.
        if kind in ("actions", "inventory"):
            touched = {}
            headers = {}
            for f in r.get("fragments", []):
                p = f.get("key", "")
                m = re.search(
                    r"(app-actor-(?:equipment|actions)-list:\d+/ul:\d+)/li:(id=[^/]+|0)/(.*)",
                    p,
                )
                if not m:
                    continue
                group, identity, field = m.groups()
                if identity == "0":
                    if field == "section:0/span:0/text:0":
                        section_headers[(actor, kind, group)] = f
                    continue
                k = (actor, kind, identity)
                fields = stable_fragments.setdefault(k, {})
                fields[field] = f
                touched[k] = group
            # Also rehydrate a row if the bridge emitted only a structured delta.
            for x in r.get("structured", []):
                prefix = kind + "/"
                if x["key"].startswith(prefix):
                    k = (actor, kind, "id=" + x["key"][len(prefix) :])
                    if k in stable_fragments and k not in touched:
                        sample = next(iter(stable_fragments[k].values()))["key"]
                        m = re.search(
                            r"(app-actor-(?:equipment|actions)-list:\d+/ul:\d+)/li:",
                            sample,
                        )
                        if m:
                            touched[k] = m.group(1)
            fs = {f["key"]: f for f in r.get("fragments", [])}
            for k, group in touched.items():
                for f in stable_fragments[k].values():
                    fs[f["key"]] = f
                h = section_headers.get((actor, kind, group))
                if h:
                    fs[h["key"]] = h
            r = {**r, "fragments": list(fs.values())}
        # Delta captures can carry only a changed numerator or denominator.
        if kind in (
            "character",
            "attributes",
            "actions",
            "inventory",
            "effects",
            "goals",
            "biography",
        ):
            touched = set()
            for f in r.get("fragments", []):
                match = re.match(r"(.*?app-actor-resource:\d+/)", f["key"])
                if not match:
                    continue
                group = (
                    actor,
                    r.get("session_id", ""),
                    r.get("section", kind),
                    match[1],
                )
                cache = resources.setdefault(group, {})
                if (
                    f["text"] in ("Health", "Focus", "Investiture")
                    and f["key"] in cache
                    and cache[f["key"]]["text"] != f["text"]
                ):
                    cache.clear()
                cache[f["key"]] = f
                touched.add(group)
            if touched:
                fs = {
                    f["key"]: f for group in touched for f in resources[group].values()
                }
                fs.update((f["key"], f) for f in r["fragments"])
                r = {**r, "fragments": list(fs.values())}
        for x in enrich_rows(r):
            if kind == "combat":
                continue
            k = (actor, x["group"], x["key"])
            if (
                x["group"] == "Effects & injuries"
                and x["extra"] == "Effect category unconfirmed"
                and k in rows
            ):
                x = {**x, "extra": rows[k]["extra"]}
            if (
                x["group"] == "Effects & injuries"
                and x["extra"] == ""
                and any(
                    a == actor
                    and g == x["group"]
                    and old["label"] == x["label"]
                    and old["extra"]
                    for (a, g, _), old in rows.items()
                )
            ):
                continue
            rows[k] = {**x, "actor": actor, "captured": stamp}
        if kind == "combat":
            # Keep changes as a timeline, not a roster assembled from stale fragments.
            key = (stamp, r.get("seconds"), r.get("text"))
            combat[key] = {
                "group": "Combat",
                "label": "Tracker observation",
                "value": r.get("text", ""),
                "extra": "",
                "actor": "",
                "captured": stamp,
                "key": str(key),
            }
    return list(rows.values()), list(chat.values()), list(combat.values())


def context_text(items):
    rows, chat, combat = collect(items)
    out = []
    for r in rows:
        out.append(
            f"{r['actor']} | {r['group']} | {r['label']}: {r['value']}"
            + (f" ({r['extra']})" if r["extra"] else "")
            + f" [observed {r['captured']}; may be stale]"
        )
    for r in chat:
        out.append(
            f"CHAT {r['event_class'].upper()} | {r['event_time'] or r['event_age'] or 'event time unverified'} | {r['value']}"
        )
    for r in combat:
        out.append(
            f"TRACKER observation {r['captured']} (not proof of new combat): {r['value']}"
        )
    return "\n".join(out)
