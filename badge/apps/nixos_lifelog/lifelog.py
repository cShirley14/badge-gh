"""Small, Nix-inspired profile model; store paths are simulated."""

ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
PREFIXES = ("MET", "ORG", "SES", "SWG")
CATEGORY_LABELS = {
    "MET": "Person",
    "ORG": "Organization",
    "SES": "Session",
    "SWG": "Swag / Coffee",
}
MAX_GENERATIONS = 100  # largest state accepted on load (older badges may hold more)
# The badge keeps at most CAPACITY encounters. GitHub keeps every published one,
# so once entries are published the badge can drop the oldest to make room.
# state["published"] is the highest generation number already published.
CAPACITY = 30
# Longest tag a NEW entry may have. People found a third initial hard to enter,
# so Person (MET) takes exactly two. Saved 3-character MET tags remain valid.
NEW_TAG_MAX = {"MET": 2, "ORG": 3, "SES": 6, "SWG": 3}
def new_tag_max(prefix):
    return NEW_TAG_MAX[prefix]
KEEPSAKE_URL = "https://cshirley14.github.io/badge-gh/"


def fnv1a(text):
    value = 2166136261
    for byte in text.encode("utf-8"):
        value = ((value ^ byte) * 16777619) & 0xffffffff
    return "%08x" % value


def encounter_url(entry):
    return "%s#1.%s.%d.%s.%s" % (
        KEEPSAKE_URL, entry["id"], entry["gen"], entry["prefix"], entry["tag"])


def initial_state():
    return {"version": 1, "next_gen": 1, "current": None, "generations": []}


def copy_state(state):
    copy = {
        "version": state["version"], "next_gen": state["next_gen"],
        "current": state["current"],
        "generations": [dict(item) for item in state["generations"]],
    }
    if "published" in state:
        copy["published"] = state["published"]
    return copy


def published_upto(state):
    return state.get("published", 0)


def unpublished_count(state):
    upto = published_upto(state)
    return sum(1 for item in state["generations"] if item["gen"] > upto)


def mark_published(state):
    """Record that every generation now on the badge has been published."""
    if state["generations"]:
        state["published"] = max(published_upto(state),
                                  max(item["gen"] for item in state["generations"]))


def make_room(state):
    """Drop the oldest already-published entries (never the current one) until a
    new entry fits. They stay on GitHub. Returns the dropped generation numbers."""
    upto = published_upto(state)
    dropped = []
    for item in sorted(state["generations"], key=lambda item: item["gen"]):
        if len(state["generations"]) - len(dropped) < CAPACITY:
            break
        if item["gen"] <= upto and item["gen"] != state["current"]:
            dropped.append(item["gen"])
    if dropped:
        state["generations"] = [item for item in state["generations"] if item["gen"] not in dropped]
    return dropped


def validate(state):
    if not isinstance(state, dict) or state.get("version") != 1:
        raise ValueError("Unsupported lifelog state")
    entries = state.get("generations")
    current = state.get("current")
    next_gen = state.get("next_gen")
    if not isinstance(entries, list) or len(entries) > MAX_GENERATIONS:
        raise ValueError("Invalid generation list")
    if type(next_gen) is not int or next_gen < 1:
        raise ValueError("Invalid next generation")
    upto = state.get("published", 0)
    if type(upto) is not int or not 0 <= upto < next_gen:
        raise ValueError("Invalid published marker")
    seen = set()
    roots = set()
    encounter_ids = set()
    for item in entries:
        if not isinstance(item, dict):
            raise ValueError("Invalid generation")
        number = item.get("gen")
        parent = item.get("parent")
        prefix = item.get("prefix")
        tag = item.get("tag")
        encounter_id = item.get("id")
        if (type(number) is not int or number < 1 or number in seen or
                # A parent may be missing only if it was published and then
                # dropped from the badge to make room (it is kept on GitHub).
                (parent is not None and parent not in seen and
                 not (type(parent) is int and 1 <= parent <= upto)) or
                prefix not in PREFIXES or not isinstance(tag, str) or
                not 2 <= len(tag) <= (6 if prefix == "SES" else 3) or
                any(char not in ALPHABET for char in tag) or
                (encounter_id is not None and
                 (not isinstance(encounter_id, str) or len(encounter_id) != 16 or
                  any(char not in "0123456789abcdef" for char in encounter_id) or
                  encounter_id in encounter_ids)) or
                item.get("hash") != fnv1a("%d:%s:%s" % (number, prefix, tag)) or
                type(item.get("root")) is not bool):
            raise ValueError("Invalid generation data")
        if encounter_id is not None:
            encounter_ids.add(encounter_id)
        seen.add(number)
        if item["root"]:
            roots.add(number)
    if next_gen <= max(seen or {0}) or (current is not None and current not in roots):
        raise ValueError("Invalid current generation")
    if entries and current is None:
        raise ValueError("Missing current generation")
    return state


def add_generation(state, prefix, tag, encounter_id=None):
    if len(state["generations"]) >= CAPACITY:
        make_room(state)
    if len(state["generations"]) >= CAPACITY:
        raise ValueError("BADGE FULL - PUBLISH FIRST")
    if (prefix not in PREFIXES or not 2 <= len(tag) <= NEW_TAG_MAX[prefix]
            or any(char not in ALPHABET for char in tag)):
        raise ValueError("Invalid tag")
    number = state["next_gen"]
    entry = {
        "gen": number, "parent": state["current"], "prefix": prefix, "tag": tag,
        "hash": fnv1a("%d:%s:%s" % (number, prefix, tag)), "root": True,
    }
    if encounter_id is not None:
        entry["id"] = encounter_id
    state["generations"].append(entry)
    state["current"] = number
    state["next_gen"] = number + 1
    return entry


def switch_generation(state, number):
    if not any(item["gen"] == number and item["root"] for item in state["generations"]):
        raise ValueError("Generation is not a profile root")
    state["current"] = number


def rollback_problem(state, number):
    """Return why rolling back to `number` is not possible, or None if it is."""
    if number == state["current"]:
        return "ALREADY ON GEN %02d - PICK ANOTHER" % number
    if not any(item["gen"] == number and item["root"] for item in state["generations"]):
        return "GEN %02d IS NO LONGER A ROOT" % number
    return None
def delete_current_problem(state):
    """Return why the current generation can't be deleted, or None if it can."""
    current = state["current"]
    if current is None:
        return "NO GENERATIONS YET"
    if any(item["parent"] == current for item in state["generations"]):
        return "GEN %02d HAS NEWER ENTRIES" % current
    entry = next(item for item in state["generations"] if item["gen"] == current)
    if entry["parent"] is not None and not any(
            item["gen"] == entry["parent"] for item in state["generations"]):
        return "GEN %02d IS ONLY ON GITHUB" % entry["parent"]
    return None
def delete_current(state):
    """Delete the current generation and switch back to its parent.
    Like `nix-env --rollback` followed by deleting the old generation. The parent
    becomes a profile root again. Generation numbers are never reused."""
    problem = delete_current_problem(state)
    if problem:
        raise ValueError(problem)
    current = state["current"]
    entry = next(item for item in state["generations"] if item["gen"] == current)
    state["generations"] = [item for item in state["generations"] if item["gen"] != current]
    state["current"] = entry["parent"]
    for item in state["generations"]:
        if item["gen"] == entry["parent"]:
            item["root"] = True
    return current
def gc_summary(state):
    """Return (profile roots removed, entries deleted) for a collection now."""
    roots = sum(1 for item in state["generations"]
                if item["root"] and item["gen"] != state["current"])
    return roots, len(gc_preview(state))
def gc_preview(state):
    by_id = {item["gen"]: item for item in state["generations"]}
    reachable = set()
    current = state["current"]
    while current is not None and current in by_id:  # stop at a dropped (published) parent
        reachable.add(current)
        current = by_id[current]["parent"]
    return [item["gen"] for item in state["generations"] if item["gen"] not in reachable]


def collect(state):
    removed = gc_preview(state)
    state["generations"] = [item for item in state["generations"] if item["gen"] not in removed]
    for item in state["generations"]:
        item["root"] = item["gen"] == state["current"]
    return removed
