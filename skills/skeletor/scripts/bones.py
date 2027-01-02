#!/usr/bin/env python3
"""bones.py: read, check, and render the `bones` block of a bone map.

  bones.py check    FILE [--sketch | --full] [--root DIR] [--skeleton DIR]
  bones.py render   FILE
  bones.py fmt      FILE --compact | --readable
  bones.py contract FILE
  bones.py rattle   FILE http://127.0.0.1:PORT
  bones.py same     FILE OTHER [--strict]

FILE is a SKELETON.md that holds one ```bones block, or a bare file of bones.

check     reads the block and reports what doesn't add up, rules included.
          --sketch asks only for names, calls, and rules. --full also asks for
          what a rebuild on another machine needs: a call and a fixed answer
          for every endpoint, and declared guards. --root DIR opens every
          path:line in the original. --skeleton DIR opens every fake's
          path:line and counts the FAKE: marks. Exit 0 when nothing is wrong
          (notes don't count), 1 when something is, 2 when FILE can't be read.
render    writes the diagram and tables the block describes, between the
          bones:begin and bones:end marks (for a bare file, prints them).
fmt       rewrites the block in the compact or the readable spelling. Both say
          the same thing, and every command reads either. Exit 1, with the
          file as it was, when a record would not read back the same.
contract  prints every call and its fixed answer as JSON, for a smoke test.
          Exit 1 when there are none.
rattle    sends every HTTP call to a running skeleton on this machine and
          compares each answer with the block's. Exit 0 when all match.
same      compares the bones of two files: parts, calls, ports, guards,
          endpoints, paths, answers, rules. Line numbers, fakes, and wording
          don't count unless --strict. Exit 0 when they are the same bones.
          It reads two maps, never the code.

The notation is described in references/bones.md.
"""
import argparse
import http.client
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request

BEGIN = "<!-- bones:begin: bones.py render wrote this from the block above. Change the block, not this. -->"
END = "<!-- bones:end -->"
BURIED = "the bones block is between the bones:begin and bones:end marks, where render would erase it; move the block out"
ID = re.compile(r"^E-\d+$")
NONE = ("-", "none", "")
SKIP_DIRS = {".git", "node_modules", "target", ".venv", "venv", "dist", "build", "__pycache__"}
FIELDS = {
    "app": ("commit", "stack"),
    "part": ("role", "at", "calls", "uses", "sends", "receives", "job"),
    "run": ("at", "starts", "copies", "beside", "env", "note"),
    "guard": ("at", "job"),
    "port": ("role", "system", "at", "ops", "carries", "env"),
    "endpoint": ("guard", "in", "out", "via", "at", "fn", "fake", "call", "answer"),
    "type": ("role", "fields"),
    "rule": ("why",),
    "odd": ("at",),
    "left": ("at",),
    "unbuilt": ("why",),
}
LISTS = ("calls", "uses", "sends", "receives", "starts", "ops", "carries", "env", "via")
FLOW = {">": "sends", "<": "receives"}
RULE_FORMS = "a rule is `A /> B` (never calls), `A />> B` (never reaches), `only A > B`, `layers A > B > C`, or `acyclic A, B`"


class Problem(Exception):
    pass


# ---------------------------------------------------------------- reading

def new(kind, line, **given):
    rec = {"kind": kind, "line": line}
    for name in FIELDS.get(kind, ()):
        if name not in ("call", "answer"):
            rec[name] = [] if name in LISTS else None
    if kind == "endpoint":
        rec["tries"] = []
    rec.update(given)
    return rec


def names(text):
    return [n.strip() for n in text.split(",") if n.strip()]


def settings(text):
    return [n.lstrip("$") for n in re.split(r"[,\s]+", text) if n.lstrip("$")]


def pull_quote(text):
    """Split off a trailing "note"."""
    m = re.search(r'(?:^|\s)"([^"]*)"\s*$', text)
    return (text[: m.start()].rstrip(), m.group(1).strip()) if m else (text, None)


def pull_settings(text):
    """Split off trailing $NAME words."""
    found = []
    words = text.split()
    while words and re.match(r"^\$\w+,?$", words[-1]):
        found.insert(0, words.pop().strip("$,"))
    return " ".join(words), found


def spaced(role):
    """`ServiceLayer` or `Service_Layer` -> `Service Layer`."""
    if "_" in role:
        return role.replace("_", " ").strip()
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", role)


def joined(role):
    """`Service Layer` -> `ServiceLayer`, or `Service_Layer` if that wouldn't read back the same."""
    tight = role.replace(" ", "")
    return tight if spaced(tight) == role else role.replace(" ", "_")


def named(token):
    """`services:ServiceLayer` -> ("services", "Service Layer")."""
    name, _, role = token.partition(":")
    return name, (spaced(role) if role else None)


def port_word(word):
    """`!>Orders` -> (">", "Orders"); `!Orders` -> ("", "Orders")."""
    word = word.lstrip("!")
    way = word[0] if word[:1] in FLOW else ""
    return way, word.lstrip("<>")


def touch(rec, way, name):
    """Note on a part that it uses (""), sends to (">"), or receives from ("<") a port."""
    if name not in rec["uses"]:
        rec["uses"].append(name)
    if way and name not in rec[FLOW[way]]:
        rec[FLOW[way]].append(name)


def calls_and_ports(rec, text):
    """`services, !Store, !>Orders` onto a part: what it calls, and the ports it touches."""
    for name in names(text):
        if name.startswith("!"):
            touch(rec, *port_word(name))
        else:
            rec["calls"].append(name)


def plain(rec):
    """The ports a part uses with no direction given."""
    return [u for u in rec["uses"] if u not in rec["sends"] and u not in rec["receives"]]


def path_line(text):
    """One line of an endpoint's path: steps joined by ` > `."""
    steps = []
    for step in re.split(r"\s+>\s+", text.strip()):
        stops = []
        for stop in step.split(","):
            words = stop.split()
            if not words or words[0].startswith("!"):
                raise Problem("each step of a path is a part, then the ports it touches there")
            ports, way = [], ""
            for w in words[1:]:
                if w in ("uses", "sends", "receives"):
                    way = {"uses": "", "sends": ">", "receives": "<"}[w]
                elif w.startswith("!"):
                    ports.append("".join(port_word(w)))
                elif w != "and":
                    ports.append(way + w)
            stops.append((words[0], ports))
        steps.append(stops)
    if any(len(stops) > 1 for stops in steps[:-1]):
        raise Problem("only the last step of a path may be a list; write a second path line for the other branch")
    return steps


def rule_form(text):
    """`core /> *` -> ("never", ["core"], ["*"])."""
    word, _, rest = text.partition(" ")
    if word == "layers":
        layers = [names(layer) for layer in re.split(r"\s+>\s+", rest.strip())] if rest.strip() else []
        if len(layers) < 2 or not all(layers):
            raise Problem("`layers` lists two or more layers, top first: `layers web > services > repositories`")
        return ("layers", layers)
    if word == "acyclic":
        if not names(rest):
            raise Problem("`acyclic` lists the parts or groups that must not call each other in a circle")
        return ("acyclic", names(rest))
    only = word == "only"
    m = re.match(r"^(.*?)\s+(/>>|/>|>)\s+(.*)$", rest if only else text)
    if not m or only != (m.group(2) == ">") or not names(m.group(1)) or not names(m.group(3)):
        raise Problem(RULE_FORMS)
    kind = "only" if only else {"/>": "never", "/>>": "unreachable"}[m.group(2)]
    return (kind, names(m.group(1)), names(m.group(3)))


def put(rec, name, value):
    value = (value or "").strip()
    if name == "via":
        rec["via"].append(path_line(value))
        return
    if name == "call":
        rec["tries"].append([value, None])
        return
    if name == "answer":
        if not rec["tries"] or rec["tries"][-1][1] is not None:
            raise Problem("an answer comes straight after the call it answers")
        rec["tries"][-1][1] = value
        return
    if name in ("uses", "sends", "receives"):
        for port in names(value):
            touch(rec, {"uses": "", "sends": ">", "receives": "<"}[name], port.lstrip("!<>"))
        return
    if rec[name] not in (None, []):
        raise Problem(f"`{name}` is given twice")
    if name == "copies":
        value = "+" if value in ("many", "+") else value
        if not re.match(r"^(\d+|\+)$", value):
            raise Problem("`copies` is a number, or `many`")
    if name == "env":
        rec[name] = settings(value)
    elif name in LISTS:
        rec[name] = [n.lstrip("!") for n in names(value)]
    elif name in ("guard", "in") and value in NONE:
        rec[name] = "none"
    elif name == "fields":
        rec[name] = value[1:-1].strip() if value.startswith("{") and value.endswith("}") else value
    else:
        rec[name] = value


def head(text, line):
    word, _, rest = text.partition(" ")
    rest = rest.strip()
    if word == "endpoint":
        word, _, rest = rest.partition(" ")
        rest = rest.strip()
        if not ID.match(word):
            raise Problem("`endpoint` is followed by an ID such as E-01")
    if ID.match(word):
        etype, _, what = rest.partition(" ")
        if not etype or not what.strip():
            raise Problem(f"{word} needs a kind and the endpoint as a caller sees it: `{word} HTTP GET /books`")
        return new("endpoint", line, id=word, etype=etype, text=what.strip())
    if word == "app":
        rest, stack = pull_quote(rest)
        words = rest.split()
        if not words:
            raise Problem("`app` needs a name")
        rec = new("app", line, name=words[0], stack=stack)
        for extra in words[1:]:
            if not extra.startswith("@"):
                raise Problem(f"can't read `{extra}` after the app's name; the stack goes in quotes")
            rec["commit"] = extra[1:]
        return rec
    if word == "part":
        rest, job = pull_quote(rest)
        m = re.match(r'^(\S+)(?:\s+([^\s>]\S*))?(?:\s+>\s*(.*))?$', rest)
        if not m:
            raise Problem('a part reads `part <name> <path> > <what it calls> "<its job>"`')
        name, role = named(m.group(1))
        rec = new("part", line, name=name, role=role, at=m.group(2), job=job)
        calls_and_ports(rec, m.group(3) or "")
        return rec
    if word == "entry":
        if not rest:
            raise Problem("an entry point needs the command that starts it")
        return new("run", line, command=rest)
    if word == "run":
        rest, note = pull_quote(rest)
        rest, env = pull_settings(rest)
        words, copies, beside = rest.split(), None, None
        while True:
            if words and copies is None and re.match(r"^x(\d+|\+)$", words[-1]):
                copies = words.pop()[1:]
            elif len(words) >= 2 and beside is None and words[-2] == "beside":
                beside = words.pop()
                words.pop()
            else:
                break
        rest = " ".join(words)
        m = re.match(r"^(.*)\s@(\S+)(?:\s+>\s*(.*))?$", rest)
        if not m:
            m2 = re.match(r"^(.*?)\s+>\s+(.*)$", rest)
        rec = new("run", line, command=(m.group(1) if m else m2.group(1) if m2 else rest).strip(), note=note, env=env,
                  copies=copies, beside=beside)
        if m:
            rec["at"], rec["starts"] = m.group(2), names(m.group(3) or "")
        elif m2:
            rec["starts"] = names(m2.group(2))
        if not rec["command"]:
            raise Problem("an entry point needs the command that starts it")
        return rec
    if word == "guard":
        rest, job = pull_quote(rest)
        name, _, rest = rest.partition(" ")
        rest = rest.strip()
        if not name or (rest and (not rest.startswith("@") or " " in rest)):
            raise Problem('a guard reads `guard <name> @<path:line> "<what it checks>"`')
        return new("guard", line, name=name, at=rest[1:] or None, job=job)
    if word == "port":
        rest, env = pull_settings(rest)
        carries = re.search(r"\s\{([^}]*)\}\s*$", rest)
        if carries:
            rest = rest[: carries.start()]
        ops = re.search(r"\s\(([^)]*)\)\s*$", rest)
        if ops:
            rest = rest[: ops.start()]
        name, _, rest = rest.partition(" ")
        if not name:
            raise Problem("`port` needs a name")
        name, role = named(name)
        system, found, at = (" " + rest).rpartition(" @")
        rec = new("port", line, name=name, role=role, env=env, ops=names(ops.group(1)) if ops else [],
                  carries=names(carries.group(1)) if carries else [])
        rec["system"] = (system if found else rest).strip() or None
        rec["at"] = at.strip() if found else None
        return rec
    if word == "type":
        name, _, rest = rest.partition(" ")
        if not name:
            raise Problem("`type` needs a name")
        name, role = named(name)
        rec = new("type", line, name=name, role=role)
        if rest.strip():
            put(rec, "fields", rest)
        return rec
    if word == "rule":
        rest, why = pull_quote(rest)
        expr = " ".join(rest.split())
        return new("rule", line, expr=expr, why=why, form=rule_form(expr))
    if word in ("odd", "left"):
        rec = new(word, line)
        if rest.startswith("@"):
            rec["at"], _, rest = rest[1:].partition(" ")
        rec["text"] = rest.strip()
        return rec
    if word == "unbuilt":
        ident, _, why = rest.partition(" ")
        if not ID.match(ident):
            raise Problem("`unbuilt` is followed by the ID of an endpoint")
        return new("unbuilt", line, id=ident, why=why.strip() or None)
    raise Problem(f"`{word}` doesn't start any kind of record")


def under(rec, text):
    """A line indented under a record: `name: value`, or the compact marks."""
    kind = rec["kind"]
    m = re.match(r"^([a-z]+):\s*(.*)$", text)
    if m and m.group(1) in FIELDS.get(kind, ()):
        put(rec, m.group(1), m.group(2))
    elif kind == "endpoint" and text.startswith("["):
        m = re.match(r"^\[([^\]]*)\]\s*(.*?)\s+->\s+(.*)$", text)
        if not m:
            raise Problem("the signature line reads `[guard] in -> out`")
        for name, value in zip(("guard", "in", "out"), m.groups()):
            put(rec, name, value)
    elif kind == "endpoint" and text.startswith("@"):
        place, arrow, fake = text[1:].partition("=>")
        words = place.split()
        if not words or len(words) > 2:
            raise Problem("the place line reads `@path:line handler_name => path:line`")
        put(rec, "at", words[0])
        if len(words) == 2:
            put(rec, "fn", words[1])
        if arrow:
            put(rec, "fake", fake)
    elif kind == "endpoint" and text.startswith("? "):
        put(rec, "call", text[2:])
    elif kind == "endpoint" and (text.startswith("= ") or text == "="):
        put(rec, "answer", text[1:])
    elif kind == "endpoint":
        put(rec, "via", text)
    elif kind == "port" and text[0] in "({$":
        m = re.match(r"^(?:\(([^)]*)\))?\s*(?:\{([^}]*)\})?\s*((?:\$\w+[,\s]*)*)$", text)
        if not m:
            raise Problem("under a port: `(operations)`, `{types it carries}`, and `$SETTINGS`")
        if m.group(1) is not None:
            put(rec, "ops", m.group(1))
        if m.group(2) is not None:
            put(rec, "carries", m.group(2))
        if m.group(3).strip():
            put(rec, "env", m.group(3))
    else:
        raise Problem(f"can't read this line under a `{kind}` record")


def read(lines, first):
    """Lines of bones -> (records in order, problems found while reading)."""
    recs, bad, cur = [], [], None
    for i, raw in enumerate(lines):
        n, text = first + i, raw.strip()
        if not text:
            continue
        try:
            if text.startswith("#"):
                recs.append({"kind": "comment", "line": n, "text": text})
            elif raw[0] in " \t":
                if cur is None:
                    raise Problem("an indented line with no record above it")
                if cur["kind"] != "unread":
                    under(cur, text)
            else:
                cur = {"kind": "unread"}
                cur = head(text, n)
                recs.append(cur)
        except Problem as e:
            bad.append((n, str(e)))
    return recs, bad


class Doc:
    def __init__(self, path):
        self.path = pathlib.Path(path)
        try:
            self.lines = self.path.read_text(encoding="utf-8").split("\n")
        except OSError as e:
            sys.exit(print(f"{path}: {e.strerror}") or 2)
        opens = [i for i, l in enumerate(self.lines) if re.match(r"^`{3,}\s*bones\s*$", l)]
        self.bare = not opens
        if len(opens) > 1:
            sys.exit(print(f"{path}: {len(opens)} bones blocks; a bone map has one") or 2)
        if self.bare:
            if self.path.suffix.lower() in (".md", ".markdown"):
                sys.exit(print(f"{path}: no ```bones block") or 2)
            self.start, self.stop = 0, len(self.lines) - (self.lines[-1] == "")
        else:
            self.start = opens[0] + 1
            closes = [i for i in range(self.start, len(self.lines)) if self.lines[i].startswith("```")]
            if not closes:
                sys.exit(print(f"{path}: the bones block is never closed") or 2)
            self.stop = closes[0]
        self.recs, self.bad = read(self.lines[self.start:self.stop], self.start + 1)

    def region(self):
        """(first, last) line indexes of the rendered part, or None."""
        a = [i for i, l in enumerate(self.lines) if l.startswith("<!-- bones:begin")]
        b = [i for i, l in enumerate(self.lines) if l.startswith("<!-- bones:end")]
        return (a[0], b[0]) if a and b and a[0] < b[0] else None

    def buried(self):
        """Does the rendered part cover any of the block? Writing it would then erase the block."""
        region = self.region()
        return not self.bare and region is not None and region[0] <= self.stop and region[1] >= self.start - 1


def of(recs, kind):
    return [r for r in recs if r["kind"] == kind]


def ports_of(ep, ways=False):
    """The ports an endpoint's path touches. With ways, as `Orders (sends)`."""
    seen, how = [], {}
    for steps in ep["via"]:
        for stops in steps:
            for _, ports in stops:
                for p in ports:
                    way, name = port_word(p)
                    if name not in seen:
                        seen.append(name)
                    if way and FLOW[way] not in how.setdefault(name, []):
                        how[name].append(FLOW[way])
    return [n + (f" ({', '.join(how[n])})" if how.get(n) else "") for n in seen] if ways else seen


def flows_of(ep, way):
    """The ports an endpoint's path sends to (">") or receives from ("<")."""
    found = []
    for steps in ep["via"]:
        for stops in steps:
            for _, ports in stops:
                found += [name for w, name in map(port_word, ports) if w == way and name not in found]
    return found


def sets_off(recs):
    """{endpoint id: the ids of the endpoints that receive what it sends}."""
    eps = of(recs, "endpoint")
    return {e["id"]: [o["id"] for o in eps if o is not e and set(flows_of(e, ">")) & set(flows_of(o, "<"))] for e in eps}


def guards_of(ep):
    return [] if ep["guard"] in (None, "none") else [g.strip() for g in re.split(r"[,+]", ep["guard"]) if g.strip()]


# ------------------------------------------------------- calls and answers

def http_call(text):
    """`POST /loans {"book_id": 1}` -> ("POST", "/loans", {...})."""
    m = re.match(r"^([A-Z]+)\s+(/\S*)(?:\s+(.+))?$", text or "")
    if not m:
        raise Problem("an HTTP call reads `METHOD /path {json body}`")
    try:
        return m.group(1), m.group(2), (json.loads(m.group(3)) if m.group(3) else None)
    except ValueError:
        raise Problem("the body of the call isn't JSON")


def http_answer(text):
    """`201 {"id": 1}` -> (201, {...}); `204` -> (204, None); `200 "ok"` -> (200, "ok")."""
    m = re.match(r"^(\d{3})(?:\s+(.+))?$", text or "")
    if not m:
        raise Problem("an HTTP answer reads `STATUS {json body}`")
    if not m.group(2):
        return int(m.group(1)), None
    try:
        return int(m.group(1)), json.loads(m.group(2))
    except ValueError:
        return int(m.group(1)), m.group(2).strip()


# A hole in a route: `{id}`, `<int:id>`, `:id`, `*`. `things:batch` is a name with a colon in it, not a hole.
HOLE = re.compile(r"\{(?:[^{}]|\{[^{}]*\})*\}|<[^<>]*>|(?<!\w):\w+(?:\([^)]*\))?[?*+]?|\*\w*")
# The holes that may hold a `/`: `*`, `{path:path}`, `<path:name>`, `{*rest}`, `{rest...}`, `{rest:.*}`, `:rest*`.
DEEP = re.compile(r"^\*|^\{\*|^<path:|:path\}$|\.\.\.\}$|:\.[*+]\}$|^:.*[*+]$")


def fits(endpoint, method, path):
    """Does a concrete call belong to this endpoint's method and path?"""
    words = endpoint.split()
    if len(words) < 2 or not words[1].startswith("/"):
        return True
    if words[0] != method:
        return False
    want, at = "", 0
    for m in HOLE.finditer(words[1]):
        want += re.escape(words[1][at:m.start()]) + (".*" if DEEP.search(m.group()) else "[^/]+")
        at = m.end()
    return re.fullmatch(want + re.escape(words[1][at:]), path.split("?")[0]) is not None


def contract(recs):
    out = []
    for e in of(recs, "endpoint"):
        for call, answer in e["tries"]:
            if e["etype"] == "HTTP":
                method, path, body = http_call(call)
                status, want = http_answer(answer)
                row = {"id": e["id"], "kind": "HTTP", "method": method, "path": path, "status": status}
                if body is not None:
                    row["body"] = body
                if want is not None:
                    row["answer"] = want
            else:
                row = {"id": e["id"], "kind": e["etype"], "call": call, "answer": answer}
            out.append(row)
    return out


# ------------------------------------------------------------------ rules

def matches(name, pattern):
    """`*` stands for any text. Every other character, brackets included, stands for itself."""
    return re.fullmatch(".*".join(map(re.escape, pattern.split("*"))), name) is not None


def pick(items, parts, ports):
    """Names, with or without a `*` -> (parts hit, ports hit, items that hit nothing)."""
    hit_parts, hit_ports, missed = [], [], []
    for item in items:
        if item.startswith("!"):
            way, pattern = port_word(item)
            found = [(way, n) for n in ports if matches(n, pattern)]
            hit_ports += [f for f in found if f not in hit_ports]
        else:
            found = [n for n in parts if matches(n, item)]
            hit_parts += [n for n in found if n not in hit_parts]
        if not found:
            missed.append(item)
    return hit_parts, hit_ports, missed


def reach(start, calls):
    seen, todo = [], list(calls.get(start, ()))
    while todo:
        name = todo.pop(0)
        if name not in seen and name != start:
            seen.append(name)
            todo += calls.get(name, ())
    return seen


def circles(edges):
    """Enough circles to show every call that is part of one, each starting at its first-listed member."""
    shown, out = set(), []
    for i in edges:
        for j in edges[i]:
            if (i, j) in shown:
                continue
            back, todo = {j: None}, [j]
            while todo and i not in back:
                at = todo.pop(0)
                for k in edges[at]:
                    if k not in back:
                        back[k] = at
                        todo.append(k)
            if i not in back:
                continue
            ring, at = [], i
            while at is not None:
                ring.insert(0, at)
                at = back[at]
            first = ring.index(min(ring))
            ring = ring[first:] + ring[:first]
            ring.append(ring[0])
            shown.update(zip(ring, ring[1:]))
            out.append(ring)
    return out


def breaks(form, parts, ports):
    """-> (the calls that break this rule, operands that name nothing)."""
    calls = {n: [c for c in r["calls"] if c in parts] for n, r in parts.items()}
    found, missed = [], []
    add = lambda text: found.append(text) if text not in found else None

    def touched(part, wanted):
        """The wanted (way, port) pairs that this part touches, as they'd be written."""
        rec = parts[part]
        return [f"!{way}{p}" for way, p in wanted if p in ports and p in (rec[FLOW[way]] if way else rec["uses"])]

    kind = form[0]
    if kind in ("never", "unreachable", "only"):
        a_parts, _, miss_a = pick(form[1], parts, ports)
        b_parts, b_ports, miss_b = pick(form[2], parts, ports)
        missed = miss_a + miss_b
        if kind == "never":
            for a in a_parts:
                [add(f"{a} > {b}") for b in calls[a] if b in b_parts]
                [add(f"{a} > {p}") for p in touched(a, b_ports)]
        elif kind == "only":
            for x in parts:
                if x not in a_parts:
                    [add(f"{x} > {b}") for b in calls[x] if b in b_parts]
                    [add(f"{x} > {p}") for p in touched(x, b_ports)]
        else:
            for a in a_parts:
                below = reach(a, calls)
                [add(f"{a} >> {b}") for b in below if b in b_parts]
                [add(f"{a} >> {p}") for x in [a] + below for p in touched(x, b_ports)]
    elif kind == "layers":
        level = {}
        for i, layer in enumerate(form[1]):
            l_parts, l_ports, miss = pick(layer, parts, ports)
            missed += miss
            level.update({n: i for n in l_parts})
            level.update({"!" + p: i for _, p in l_ports})
        for x in parts:
            if x in level:
                [add(f"{x} > {b}") for b in calls[x] if b in level and level[b] != level[x] + 1]
                [add(f"{x} > !{p}") for p in parts[x]["uses"] if "!" + p in level and level["!" + p] != level[x] + 1]
    elif kind == "acyclic":
        labels, groups = list(form[1]), []
        for item in form[1]:
            g_parts, _, miss = pick([item], parts, ports)
            missed += miss
            groups.append(g_parts)
        if len(groups) == 1:
            labels, groups = list(groups[0]), [[n] for n in groups[0]]
        edges = {i: [j for j, h in enumerate(groups) if j != i and any(c in h for n in g for c in calls[n])] for i, g in enumerate(groups)}

        for circle in circles(edges):
            add(" > ".join(labels[k] for k in circle))
    return found, missed


def broken_calls(form, found, parts, ports):
    """The single calls, as (part, part or !port), that the breaks of one rule are made of."""
    calls = {n: [c for c in r["calls"] if c in parts] for n, r in parts.items()}
    out = []
    for text in found:
        if form[0] == "acyclic":
            ring = [pick([name], parts, ports)[0] for name in text.split(" > ")]
            out += [(a, b) for here, there in zip(ring, ring[1:]) for a in here for b in calls[a] if b in there]
        elif form[0] == "unreachable":
            start, goal = text.split(" >> ")
            came, todo = {start: None}, [start]
            while todo:
                at = todo.pop(0)
                for c in calls[at]:
                    if c not in came:
                        came[c] = at
                        todo.append(c)
            ends = [goal]
            if goal.startswith("!"):
                way, port = port_word(goal)
                ends = [x for x in came if port in parts[x][FLOW[way] if way else "uses"]]
                out += [(x, goal) for x in ends]
            for at in ends:
                while came.get(at) is not None:
                    out.append((came[at], at))
                    at = came[at]
        else:
            out.append(tuple(text.split(" > ")))
    return out


def states(text, call):
    """Does this text hold exactly this call, and not one between parts with longer names?"""
    return re.search(r"(?<![\w/.$@~*+\]-])" + re.escape(call) + r"(?![\w/$@~*+\[-]|\.\w)", text) is not None


def rule_states(recs):
    """-> [(rule, the calls that break it, which of those an odd bone states)]."""
    parts = {r["name"]: r for r in of(recs, "part")}
    ports = [r["name"] for r in of(recs, "port")]
    odd = [r["text"] or "" for r in of(recs, "odd")]
    out = []
    for r in of(recs, "rule"):
        found, missed = breaks(r["form"], parts, ports)
        out.append((r, found, [b for b in found if any(states(text, b) for text in odd)], missed))
    return out


CATALOG = {}


def catalog_names():
    """Every pattern name in references/pattern-names.md and references/catalogs/*.md, by its squashed form.

    A name is the first cell of a row in a table whose heading row starts with Name or Pattern.
    """
    if CATALOG:
        return CATALOG
    base = pathlib.Path(__file__).resolve().parent.parent / "references"
    found = CATALOG
    for path in [base / "pattern-names.md"] + sorted((base / "catalogs").glob("*.md")):
        try:
            lines = path.read_text(encoding="utf-8").split("\n")
        except OSError:
            continue
        listing = False
        for line in lines:
            if not line.startswith("|"):
                listing = False
                continue
            first = line.strip().strip("|").split("|")[0].strip().strip("`*")
            if first in ("Name", "Pattern"):
                listing = True
            elif listing and first and not set(first) <= set("-: "):
                found.setdefault(squash(first), first)
    return found


def squash(role):
    """`Content-Based Router`, `ContentBasedRouter`, and `content based router` are one name."""
    return re.sub(r"[\s_-]+", "", role).lower()


def book_name(role):
    """The name as its catalog spells it, or as written if no catalog has it."""
    return catalog_names().get(squash(role), role) if role else role


def implied(recs):
    """A sketch may call a part or a port it never declares. Declare those."""
    parts, ports = {r["name"] for r in of(recs, "part")}, {r["name"] for r in of(recs, "port")}
    more = []
    for r in of(recs, "part"):
        for name in r["calls"]:
            if name not in parts:
                parts.add(name)
                more.append(new("part", r["line"], name=name))
        for name in r["uses"]:
            if name not in ports:
                ports.add(name)
                more.append(new("port", r["line"], name=name))
    return recs + more


# --------------------------------------------------------------- checking

def check(recs, level="map"):
    """-> (problems, notes), each a list of (line, text)."""
    bad, notes = [], []
    err = lambda r, text: bad.append((r["line"], text))
    note = lambda r, text: notes.append((r["line"], text))
    sketch, full = level == "sketch", level == "full"
    if sketch:
        recs = implied(recs)
    apps, parts, runs, ports = of(recs, "app"), of(recs, "part"), of(recs, "run"), of(recs, "port")
    eps, types, guards = of(recs, "endpoint"), of(recs, "type"), of(recs, "guard")
    placed = lambda at: bool(at) and re.search(r":\d+$", at) is not None

    if len(apps) != 1 and not (sketch and not apps):
        bad.append((apps[1]["line"] if apps else 0, f"{len(apps)} `app` lines; a bone map has one"))
    for r in apps:
        if not re.match(r"^(?![-~])(?!\.+$)[^/\\:]+$", r["name"]):
            err(r, f"app `{r['name']}`: the name becomes a folder name, so it can't hold `/`, `\\`, or `:`, be only dots, or start with `-` or `~`")
    for r in recs:
        for name in ("at", "fake"):
            if r.get(name) and " " in r[name]:
                err(r, f"`{r[name]}`: a path can't hold a space")
            if r.get(name) and leaves(r[name]):
                err(r, f"`{r[name]}`: a path starts at the project root and stays inside the project")

    part_names, port_names, guard_names = {}, {}, {}
    for group, seen, word in ((parts, part_names, "part"), (ports, port_names, "port"), (guards, guard_names, "guard")):
        for r in group:
            if r["name"] in seen:
                err(r, f"{word} `{r['name']}` is declared twice")
            seen[r["name"]] = r
    for name in sorted(set(part_names) & set(port_names)):
        err(port_names[name], f"`{name}` is both a part and a port; give the port another name")

    for r in parts:
        who = f"part `{r['name']}`"
        if not r["at"] and not sketch:
            err(r, f"{who}: no path")
        if not r["job"] and not sketch:
            err(r, f"{who}: no job")
        for c in r["calls"]:
            if c not in part_names:
                err(r, f"{who} calls `{c}`, which is not a part" + (f"; a port is written !{c}" if c in port_names else ""))
        for u in r["uses"]:
            if u not in port_names:
                err(r, f"{who} uses `{u}`, which is not a port")

    calls = {n: [c for c in r["calls"] if c in part_names] for n, r in part_names.items()}
    for r in runs:
        who = f"entry point `{r['command']}`"
        if not placed(r["at"]) and not sketch:
            err(r, f"{who}: no path:line")
        if not r["starts"] and not r["note"]:
            err(r, f"{who}: doesn't say what it starts")
        for s in r["starts"]:
            if s not in part_names:
                err(r, f"{who} starts `{s}`, which is not a part")
        mine = [s for s in r["starts"] if s in part_names]
        if r["beside"]:
            there = r["beside"]
            if there not in part_names:
                err(r, f"{who} runs beside `{there}`, which is not a part")
            elif there in mine or not any(there in o["starts"] for o in runs if o is not r):
                err(r, f"{who} runs beside `{there}`, which no other entry point starts")
            else:
                for s in mine:
                    for a, b in ((s, there), (there, s)):
                        if b in calls[a]:
                            err(r, f"`{s}` and `{there}` run beside each other as separate processes, so `{a} > {b}` can't be a call; they can share a port")
        if r["copies"] and r["copies"] != "1":
            for s in mine:
                for x in [s] + reach(s, calls):
                    for port in part_names[x]["receives"]:
                        if port in port_names and squash(port_names[port]["role"] or "") == "publishsubscribechannel":
                            note(r, f"`{s}` runs as several copies and receives from !{port}, a Publish-Subscribe Channel: every copy gets every message")
    started = {s: r for r in runs for s in r["starts"]}
    for a, r in started.items():
        for b in calls.get(a, ()):
            other = started.get(b)
            if other and other is not r and other["beside"] != a and r["beside"] != b:
                note(r, f"`{a}` and `{b}` are started by different entry points, so `{a} > {b}` crosses a process: check it isn't really a port")

    for r in guards:
        who = f"guard `{r['name']}`"
        if not placed(r["at"]) and not sketch:
            err(r, f"{who}: no path:line")
        if not r["job"] and not sketch:
            err(r, f"{who}: doesn't say what it checks")

    for r in ports:
        who = f"port `{r['name']}`"
        if not r["system"] and not sketch:
            err(r, f"{who}: no outside system")
        if not placed(r["at"]) and not sketch:
            err(r, f"{who}: no path:line")
        if not r["ops"] and not sketch:
            note(r, f"{who}: no operations listed")
        if not any(r["name"] in p["uses"] for p in parts):
            note(r, f"{who}: no part uses it")
        elif eps and not any(r["name"] in ports_of(e) for e in eps):
            note(r, f"{who}: no endpoint's path touches it")
        sent = any(r["name"] in p["sends"] for p in parts)
        got = any(r["name"] in p["receives"] for p in parts)
        if sent != got:
            note(r, f"{who}: parts here " + ("send to it and none receives from it" if sent else "receive from it and none sends to it")
                 + "; the other end is outside this block")
        for t in r["carries"]:
            if t not in {x["name"] for x in types} and not sketch:
                err(r, f"{who} carries `{t}`, which is not a declared type")
        if squash(r["role"] or "") == "datatypechannel" and len(r["carries"]) != 1:
            (err if r["carries"] else note)(r, f"{who} is a Datatype Channel, so it carries exactly one type: `{{TypeName}}`")

    unbuilt = {r["id"] for r in of(recs, "unbuilt")}
    order = list(guard_names)
    ids, gaps = {}, {}
    for e in eps:
        who = e["id"]
        if who in ids:
            err(e, f"{who} is used twice")
        ids[who] = e
        for name in ("guard", "in", "out"):
            if not e[name] and not sketch:
                err(e, f"{who}: no `{name}`" + (" (write `-` for none)" if name != "out" else ""))
        if not placed(e["at"]) and not sketch:
            err(e, f"{who}: no path:line in the original")
        if e["fake"] and not placed(e["fake"]):
            err(e, f"{who}: the fake has no path:line")
        if not e["via"]:
            err(e, f"{who}: no path through the parts")
        for steps in e["via"]:
            for stops in steps:
                for part, used in stops:
                    if part not in part_names:
                        err(e, f"{who}: `{part}` is not a part")
                        continue
                    for marked in used:
                        way, p = port_word(marked)
                        if p not in port_names:
                            err(e, f"{who}: `{p}` is not a port")
                        elif p not in part_names[part]["uses"]:
                            gaps.setdefault(f"`{part}` touches !{p}, but `part {part}` doesn't list it", []).append(e)
                        elif way and p not in part_names[part][FLOW[way]]:
                            gaps.setdefault(f"`{part}` {FLOW[way]} on !{p}, but `part {part}` doesn't list `!{way}{p}`", []).append(e)
            for a, b in zip(steps, steps[1:]):
                for callee, _ in b:
                    caller = a[0][0]
                    if caller in part_names and callee in part_names and callee not in part_names[caller]["calls"]:
                        gaps.setdefault(f"`{caller} > {callee}`, but `part {caller}` doesn't list that call", []).append(e)
        for port in flows_of(e, "<"):
            carried = port_names[port]["carries"] if port in port_names else []
            if carried and not sketch and e["in"] and not any(
                    re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", e["in"]) for t in carried):
                err(e, f"{who} receives from !{port}, which carries {', '.join(carried)}, but its `in` names none of them")
        wears = guards_of(e)
        if guards:
            for g in wears:
                if g not in guard_names:
                    err(e, f"{who}: `{g}` is not a declared guard")
            known = [order.index(g) for g in wears if g in guard_names]
            if known != sorted(known):
                err(e, f"{who}: its guards are out of order; they are declared {', '.join(order)}")
        elif wears and full:
            err(e, f"{who}: to rebuild from, each guard needs a `guard` record, in the order the app applies them")
        for call, answer in e["tries"]:
            if answer is None:
                err(e, f"{who}: the call `{call}` has no answer")
            elif e["etype"] == "HTTP":
                try:
                    method, path, _ = http_call(call)
                    http_answer(answer)
                    if not fits(e["text"], method, path):
                        err(e, f"{who}: the call `{method} {path}` isn't a call to `{e['text']}`")
                except Problem as p:
                    err(e, f"{who}: {p}")
        if full and who not in unbuilt and not e["tries"]:
            err(e, f"{who}: to rebuild from, it needs a call and its fixed answer (`? …` then `= …`)")
    for text, found in gaps.items():
        more = len({e["id"] for e in found}) - 1
        err(found[0], f"{found[0]['id']}{f' and {more} more' if more else ''}: {text}")
    have = [e["id"] for e in eps]
    width = len(str(len(eps))) if have and len(have[0]) > 4 else 2  # E-01 … E-100, or E-001 … E-100
    want = [f"E-{i:0{width}d}" for i in range(1, len(eps) + 1)]
    if have != want and len(set(have)) == len(have):
        at = next(i for i, (h, w) in enumerate(zip(have, want)) if h != w)
        err(eps[at], f"endpoint IDs run {want[0]} to {want[-1]} in order with no gaps; found {have[at]} where {want[at]} belongs")

    for r in of(recs, "unbuilt"):
        if r["id"] not in ids:
            err(r, f"`unbuilt {r['id']}`: no such endpoint")
        if not r["why"]:
            err(r, f"`unbuilt {r['id']}`: doesn't say why")
    seen = set()
    for r in types:
        if r["name"] in seen:
            err(r, f"type `{r['name']}` is declared twice")
        seen.add(r["name"])
        if not r["fields"] and not sketch:
            err(r, f"type `{r['name']}`: no fields")
        mention = re.compile(r"(?<!\w)" + re.escape(r["name"]) + r"(?!\w)")
        if eps and not sketch and not any(mention.search(f"{e['in']} {e['out']}") for e in eps) and not any(
            mention.search(t["fields"] or "") for t in types if t is not r
        ) and not any(r["name"] in x["carries"] for x in ports):
            note(r, f"type `{r['name']}`: no endpoint's in or out mentions it")
    known = catalog_names()
    for r in parts + ports + types:
        if r["role"] and known and squash(r["role"]) not in known:
            note(r, f"`{r['name']}`: the pattern `{r['role']}` isn't in pattern-names.md or a catalog; check the spelling, or leave the name off")
    for r in of(recs, "odd"):
        if not r["text"] or (not r["at"] and not sketch):
            err(r, "an odd bone states the fact and its @path:line")
    for r in of(recs, "left"):
        if not r["text"]:
            err(r, "`left` says what was dropped")

    for r, found, stated, missed in rule_states(recs):
        for item in missed:
            if "*" in item:
                note(r, f"rule `{r['expr']}`: `{item}` matches nothing")
            else:
                kind = "port" if item.startswith("!") else "part"
                hint = f"; a port is written !{item}" if item in port_names else ""
                err(r, f"rule `{r['expr']}`: `{item}` is not a {kind}{hint}")
        for b in found:
            if b not in stated:
                err(r, f"rule `{r['expr']}` is broken by `{b}`; fix the block, or state `{b}` in an `odd` line")

    if runs:
        reached, todo = set(), [s for r in runs for s in r["starts"]]
        while todo:
            name = todo.pop()
            if name in part_names and name not in reached:
                reached.add(name)
                todo += part_names[name]["calls"]
        for r in parts:
            if r["name"] not in reached:
                note(r, f"part `{r['name']}`: no entry point reaches it")
    return bad, notes


def where(text):
    m = re.match(r"^(.*):(\d+)$", text)
    return (m.group(1), int(m.group(2))) if m else (text, None)


def leaves(text):
    """Does this path point outside the folder it is read against?"""
    rel = where(text)[0]
    return re.match(r"^(?:[\\/~]|[A-Za-z]:)", rel) is not None or ".." in re.split(r"[\\/]", rel)


def opens(base, text):
    """None if base/text is there (and has that line), else what's wrong."""
    rel, line = where(text)
    if leaves(text):
        return "not opened, it is not a path"
    target = pathlib.Path(base) / rel
    if not target.exists():
        return "no such path"
    if line is None:
        return None
    if target.is_dir():
        return "a line number on a folder"
    with open(target, "rb") as f:
        count = sum(1 for _ in f)
    return None if 1 <= line <= count else f"the file has {count} lines"


def check_paths(recs, root):
    bad = []
    for r in recs:
        if r.get("at") and r["kind"] != "comment":
            wrong = opens(root, r["at"])
            if wrong:
                bad.append((r["line"], f"@{r['at']}: {wrong} under {root}"))
    return bad


def check_skeleton(recs, folder):
    bad, notes = [], []
    unbuilt = {r["id"] for r in of(recs, "unbuilt")}
    built = [e for e in of(recs, "endpoint") if e["id"] not in unbuilt]
    for e in built:
        if not e["fake"]:
            bad.append((e["line"], f"{e['id']}: no fake (`=> path:line`), and it isn't listed as unbuilt"))
        else:
            wrong = opens(folder, e["fake"])
            if wrong:
                bad.append((e["line"], f"{e['id']}: => {e['fake']}: {wrong} under {folder}"))
    marks = 0
    for top, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if name in ("SKELETON.md", "README.md"):
                continue
            try:
                with open(os.path.join(top, name), encoding="utf-8", errors="ignore") as f:
                    marks += f.read(2_000_000).count("FAKE:")
            except OSError:
                pass
    if built and not marks:
        bad.append((0, f"no FAKE: mark anywhere under {folder}"))
    notes.append((0, f"FAKE: marks {marks} · endpoints built {len(built)} · ports {len(of(recs, 'port'))}; explain a difference"))
    return bad, notes


def sizes(recs):
    return {k: len(of(recs, kind)) for k, kind in (("endpoints", "endpoint"), ("ports", "port"), ("parts", "part"))}


def check_doc(doc):
    bad = []
    if doc.bare:
        return bad
    region = doc.region()
    if doc.buried():
        bad.append((region[0] + 1, BURIED))
    elif not region:
        bad.append((doc.stop + 1, "the tables aren't written yet: run `bones.py render`"))
    elif [l.rstrip() for l in doc.lines[region[0]:region[1] + 1]] != render(doc.recs).split("\n"):
        bad.append((region[0] + 1, "the tables don't match the block: run `bones.py render`"))
    for i, line in enumerate(doc.lines):
        if re.match(r"^\|\s*Size\s*\|", line):
            for word, count in sizes(doc.recs).items():
                m = re.search(rf"(\d+)\s+{word[:-1]}s?\b", line)
                if m and int(m.group(1)) != count:
                    bad.append((i + 1, f"the Size row says {m.group(1)} {word}; the block has {count}"))
    return bad


# -------------------------------------------------------------- rendering

def cell(text):
    return (text or "").replace("|", "\\|")


def code(text):
    return f"`{cell(text)}`" if text else ""


def table(heads, rows):
    out = ["| " + " | ".join(heads) + " |", "|" + "---|" * len(heads)]
    return out + ["| " + " | ".join(row) + " |" for row in rows]


CROWDED = 12


def diagram(recs):
    """-> (mermaid lines, the legend under it).

    One level only: parts, or modules when there are too many parts to read.
    Meaning is carried by shape and line style, never by color.
    """
    label = lambda text: '"' + text.replace('"', "#quot;") + '"'
    parts, ports, runs = of(recs, "part"), of(recs, "port"), of(recs, "run")
    modules = len(parts) > CROWDED and any("/" in r["name"] for r in parts)
    box = (lambda name: name.split("/")[0]) if modules else (lambda name: name)
    role = {r["name"]: book_name(r["role"]) for r in parts}
    boxes = []
    for r in parts:
        if box(r["name"]) not in boxes:
            boxes.append(box(r["name"]))
    pid = {name: f"p{i}" for i, name in enumerate(boxes, 1)}
    oid = {r["name"]: f"o{i}" for i, r in enumerate(ports, 1)}
    sid = {}
    for r in ports:
        sid.setdefault(r["system"] or r["name"], f"s{len(sid) + 1}")
    broken = set()
    for rule, found, _, _ in rule_states(recs):
        for caller, target in broken_calls(rule["form"], found, {r["name"]: r for r in parts}, [r["name"] for r in ports]):
            if target.startswith("!"):
                way, name = port_word(target)
                broken |= {(box(caller), "!" + name, w) for w in (way or "<>")}
            else:
                broken.add((box(caller), box(target)))
    tagged = lambda name, r: label(name + (f" \u00ab{r}\u00bb" if r else ""))
    out = ["```mermaid", "flowchart LR"]
    times = lambda r: "" if not r["copies"] else " \u00d7 many" if r["copies"] == "+" else f" \u00d7{r['copies']}"
    out += [f"  r{i}([{label(r['command'] + times(r))}])" for i, r in enumerate(runs, 1)]
    out += [f"  {pid[name]}[{tagged(name, role.get(name))}]" for name in boxes]
    out += [f"  {oid[r['name']]}[/{tagged(r['name'], book_name(r['role']))}/]" for r in ports]
    out += [f"  {node}[({label(system)})]" for system, node in sid.items()]
    edges = []
    for i, r in enumerate(runs, 1):
        edges += [(f"r{i}", pid[box(s)], False) for s in r["starts"] if box(s) in pid]
    for r in parts:
        a = box(r["name"])
        edges += [(pid[a], pid[box(c)], (a, box(c)) in broken) for c in r["calls"] if box(c) in pid and box(c) != a]
        edges += [(pid[a], oid[u], (a, "!" + u, ">") in broken) for u in plain(r) + r["sends"] if u in oid]
        edges += [(oid[u], pid[a], (a, "!" + u, "<") in broken) for u in r["receives"] if u in oid]
    seen = []
    for a, b, bad in edges:
        if (a, b) not in seen:
            seen.append((a, b))
            out.append(f"  {a} ==>|breaks a rule| {b}" if bad else f"  {a} --> {b}")
    out += [f"  {oid[r['name']]} -.-> {sid[r['system'] or r['name']]}" for r in ports]
    pairs = []
    for r in runs:
        for s in r["starts"]:
            pair = (box(s), box(r["beside"] or ""))
            if r["beside"] and pair[0] in pid and pair[1] in pid and pair[0] != pair[1] and pair not in pairs:
                pairs.append(pair)
                out.append(f"  {pid[pair[0]]} ---|beside| {pid[pair[1]]}")
    legend = ["rounded: an entry point"] * bool(runs) + ["box: a module" if modules else "box: a part"]
    flows = any(r["sends"] or r["receives"] for r in parts)
    legend += ["slanted box: a port", "cylinder: an outside system"] * bool(ports)
    legend += ["arrow: calls, or the way a message goes"] if flows else ["arrow: calls"]
    legend += ["dotted arrow: leaves the process"] * bool(ports)
    legend += ["line with no head: two processes on one machine"] * bool(pairs)
    legend += ["thick arrow: a call that breaks a rule"] * any(bad for _, _, bad in edges)
    text = "Legend: " + " · ".join(legend) + "."
    if modules:
        text += " Each module's insides are in the Parts table."
    return out + ["```"], text


def render(recs):
    parts, ports, runs, eps = of(recs, "part"), of(recs, "port"), of(recs, "run"), of(recs, "endpoint")
    out = [BEGIN]
    if parts:
        drawing, legend = diagram(recs)
        out += ["", "## Diagram", ""] + drawing + ["", legend]
        rows, roles = [], any(r["role"] for r in parts)
        for r in parts:
            said = [", ".join(r["calls"])] * bool(r["calls"])
            said += ["ports: " + ", ".join(plain(r))] * bool(plain(r))
            said += ["sends to: " + ", ".join(r["sends"])] * bool(r["sends"])
            said += ["receives from: " + ", ".join(r["receives"])] * bool(r["receives"])
            calls = "; ".join(said)
            rows.append([r["name"]] + ([cell(book_name(r["role"]))] if roles else []) + [code(r["at"]), cell(r["job"]), calls or "nothing"])
        out += ["", "## Parts", ""] + table(["Part"] + (["Pattern"] if roles else []) + ["Where", "Job, in one line", "Calls"], rows)
    if of(recs, "rule"):
        rows = []
        for r, found, stated, _ in rule_states(recs):
            kept = "yes" if not found else "no: " + ", ".join(code(b) for b in found)
            rows.append([code(r["expr"]), cell(r["why"]), kept])
        out += ["", "## Rules", ""] + table(["Rule", "Why", "Kept"], rows)
    if runs:
        env, many, near = any(r["env"] for r in runs), any(r["copies"] for r in runs), any(r["beside"] for r in runs)
        rows = []
        for r in runs:
            starts = r["note"] or ""
            if r["starts"]:
                starts = ", ".join(r["starts"]) + (f": {starts}" if starts else "")
            rows.append([code(r["command"]), code(r["at"]), cell(starts)]
                        + (["many" if r["copies"] == "+" else r["copies"] or "1"] if many else [])
                        + ([r["beside"] or ""] if near else []) + ([", ".join(map(code, r["env"]))] if env else []))
        heads = ["Command", "Where", "Starts"] + (["Copies"] if many else []) + (["Runs beside"] if near else []) + (["Settings it reads"] if env else [])
        out += ["", "## Entry points", ""] + table(heads, rows)
    if of(recs, "guard"):
        rows = [[r["name"], code(r["at"]), cell(r["job"])] for r in of(recs, "guard")]
        out += ["", "## Guards, in the order they run", ""] + table(["Guard", "Where", "What it checks"], rows)
    fakes, fns = any(e["fake"] for e in eps), any(e["fn"] for e in eps)
    after = sets_off(recs)
    later = any(after.values())
    rows = []
    for e in eps:
        rows.append([e["id"], e["etype"], code(e["text"]), cell(e["guard"]), "none" if e["in"] == "none" else code(e["in"]),
                     code(e["out"]), ", ".join(ports_of(e, ways=True)) or "none"] + ([", ".join(after[e["id"]])] if later else [])
                    + [code(e["at"])] + ([code(e["fn"])] if fns else []) + ([code(e["fake"])] if fakes else []))
    heads = (["ID", "Kind", "Endpoint", "Guard", "In", "Out", "Ports"] + (["May set off"] if later else []) + ["Where"]
             + (["Handler"] if fns else []) + (["Skeleton"] if fakes else []))
    out += ["", "## Endpoints", ""] + (table(heads, rows) if rows else ["none"])
    roles, loads = any(r["role"] for r in ports), any(r["carries"] for r in ports)
    rows = [[r["name"]] + ([cell(book_name(r["role"]))] if roles else []) + [cell(r["system"]), cell(", ".join(r["ops"]))]
            + ([", ".join(map(code, r["carries"]))] if loads else []) + [code(r["at"]), ", ".join(map(code, r["env"])) or "none"] for r in ports]
    heads = (["Port"] + (["Pattern"] if roles else []) + ["Outside system", "Operations"] + (["Carries"] if loads else [])
             + ["Where", "Settings it needs (names only)"])
    out += ["", "## Ports", ""] + (table(heads, rows) if rows else ["none"])
    if of(recs, "type"):
        out += ["", "## Boundary types", ""] + [f"- `{r['name']}`" + (f" ({book_name(r['role'])})" if r["role"] else "") + f": {r['fields']}" for r in of(recs, "type")]
    tries = [[e["id"], code(call), code(answer)] for e in eps for call, answer in e["tries"]]
    if tries:
        out += ["", "## Fixed answers", ""] + table(["ID", "Call", "Answer"], tries)
    if of(recs, "odd"):
        out += ["", "## Odd bones", ""] + [f"- {r['text']}" + (f" (`{r['at']}`)" if r["at"] else "") for r in of(recs, "odd")]
    left = [f"- {r['text']}" + (f" (`{r['at']}`)" if r["at"] else "") for r in of(recs, "left")]
    out += ["", "## Left behind", ""] + (left or ["none"])
    if of(recs, "unbuilt"):
        text = {e["id"]: e["text"] for e in eps}
        out += ["", "## Not built", ""] + [f"- {r['id']} `{text.get(r['id'], '?')}`: {r['why']}" for r in of(recs, "unbuilt")]
    return "\n".join(out + ["", END])


# ------------------------------------------------------------- spellings

def path_text(steps, readable):
    def stop(part, ports):
        if not readable:
            return " ".join([part] + ["!" + p for p in ports])
        words, last = [part], None
        for way, name in map(port_word, ports):
            verb = FLOW.get(way, "uses")
            words += [verb if verb != last else "and", name]
            last = verb
        return " ".join(words)
    return " > ".join(", ".join(stop(*s) for s in stops) for stops in steps)


def quote(text):
    return '"' + text.replace('"', "'") + '"'


def compact(recs):
    out, last = [], None
    tag = lambda r: r["name"] + (":" + joined(book_name(r["role"])) if r["role"] else "")
    for r in recs:
        k = r["kind"]
        if out and k != last and not (last == "comment"):
            out.append("")
        last = k
        if k == "comment":
            out.append(r["text"])
        elif k == "app":
            out.append(" ".join(["app", r["name"], "@" + (r["commit"] or "none")] + ([quote(r["stack"])] if r["stack"] else [])))
        elif k == "part":
            called = r["calls"] + ["!" + u for u in plain(r)] + ["!>" + u for u in r["sends"]] + ["!<" + u for u in r["receives"]]
            out.append(" ".join(["part", tag(r)] + ([r["at"]] if r["at"] else []) + (["> " + ", ".join(called)] if called else [])
                                + ([quote(r["job"])] if r["job"] else [])))
        elif k == "run":
            out.append(" ".join(["run", r["command"]] + (["@" + r["at"]] if r["at"] else []) + (["> " + ", ".join(r["starts"])] if r["starts"] else [])
                                + (["x" + r["copies"]] if r["copies"] else []) + (["beside " + r["beside"]] if r["beside"] else [])
                                + ["$" + e for e in r["env"]] + ([quote(r["note"])] if r["note"] else [])))
        elif k == "guard":
            out.append(" ".join(["guard", r["name"]] + (["@" + r["at"]] if r["at"] else []) + ([quote(r["job"])] if r["job"] else [])))
        elif k == "port":
            out.append(" ".join(["port", tag(r)] + ([r["system"]] if r["system"] else []) + (["@" + r["at"]] if r["at"] else [])
                                + (["(" + ", ".join(r["ops"]) + ")"] if r["ops"] else [])
                                + (["{" + ", ".join(r["carries"]) + "}"] if r["carries"] else []) + ["$" + e for e in r["env"]]))
        elif k == "endpoint":
            dash = lambda v: "-" if v == "none" else v
            # A mark line can't show that a field is missing, so then each field there is gets a line of its own.
            spelled = lambda fields: [f"  {name}: {r[name]}" for name in fields if r[name]]
            out.append(f"{r['id']} {r['etype']} {r['text']}")
            if r["guard"] and r["in"] and r["out"]:
                out.append(f"  [{dash(r['guard'])}] {dash(r['in'])} -> {r['out']}")
            else:
                out += spelled(("guard", "in", "out"))
            out += ["  " + path_text(steps, False) for steps in r["via"]]
            if r["at"]:
                out.append(f"  @{r['at']}" + (f" {r['fn']}" if r["fn"] else "") + (f" => {r['fake']}" if r["fake"] else ""))
            else:
                out += spelled(("fn", "fake"))
            for call, answer in r["tries"]:
                out += [f"  ? {call}"] + ([f"  = {answer}"] if answer is not None else [])
        elif k == "type":
            out.append(f"type {tag(r)} {{{r['fields'] or ''}}}")
        elif k == "rule":
            out.append(" ".join(["rule", r["expr"]] + ([quote(r["why"])] if r["why"] else [])))
        elif k in ("odd", "left"):
            out.append(" ".join([k] + (["@" + r["at"]] if r["at"] else []) + [r["text"]]))
        elif k == "unbuilt":
            out.append(f"unbuilt {r['id']} {r['why'] or ''}".rstrip())
    return out


def readable(recs):
    out = []
    heads = {"app": lambda r: f"app {r['name']}", "part": lambda r: f"part {r['name']}", "run": lambda r: f"entry {r['command']}",
             "guard": lambda r: f"guard {r['name']}", "port": lambda r: f"port {r['name']}",
             "endpoint": lambda r: f"endpoint {r['id']} {r['etype']} {r['text']}", "type": lambda r: f"type {r['name']}",
             "rule": lambda r: f"rule {r['expr']}", "odd": lambda r: f"odd {r['text']}", "left": lambda r: f"left {r['text']}",
             "unbuilt": lambda r: f"unbuilt {r['id']}"}
    line = lambda name, value: f"  {name + ':':<10}{value}"
    for r in recs:
        k = r["kind"]
        if k == "comment":
            out.append(r["text"])
            continue
        out.append(heads[k](r))
        for name in FIELDS[k]:
            if name == "via":
                out += [line("via", path_text(steps, True)) for steps in r["via"]]
            elif name == "call":
                for call, answer in r["tries"]:
                    out += [line("call", call)] + ([line("answer", answer)] if answer is not None else [])
            elif name != "answer":
                value = plain(r) if (k, name) == ("part", "uses") else "many" if (name, r[name]) == ("copies", "+") else r[name]
                value = book_name(value) if name == "role" else value
                value = ", ".join(value) if isinstance(value, list) else value
                if value:
                    out.append(line(name, value))
        out.append("")
    return out[:-1] if out and out[-1] == "" else out


def content(recs):
    """What the records say, without how or where they were written."""
    out = []
    for r in recs:
        said = {name: value for name, value in r.items() if name not in ("line", "form") and value not in (None, [], "")}
        if "role" in said:
            said["role"] = squash(said["role"])
        if "uses" in said:
            said["uses"] = sorted(said["uses"])
        if "via" in said:
            said["via"] = [path_text(steps, False) for steps in said["via"]]
        if said.get("commit") == "none":
            del said["commit"]
        out.append(said)
    return out


def altered(recs, lines):
    """The first record that would not read back the same from these lines, or None."""
    again, bad = read(lines, 1)
    before, after = content(recs), content(again)
    for i, said in enumerate(before):
        if i >= len(after) or after[i] != said:
            return recs[i]
    return recs[-1] if bad or len(after) != len(before) else None


# ------------------------------------------------------------ same bones

def signature(recs, strict):
    """The bones of a block, as {what: {field: value}}, for comparing two files."""
    bare = lambda at: where(at)[0] if at else None
    sig, several = {}, {}
    for r in of(recs, "app"):
        sig["the app"] = {"name": r["name"], **({"stack": r["stack"]} if strict else {})}
    for r in of(recs, "part"):
        sig[f"part {r['name']}"] = {"path": bare(r["at"]), "calls": sorted(r["calls"]), "uses": sorted(r["uses"]),
                                    "sends to": sorted(r["sends"]), "receives from": sorted(r["receives"]),
                                    **({"pattern": book_name(r["role"]), "job": r["job"]} if strict else {})}
    for r in of(recs, "run"):
        several.setdefault(f"entry point {r['command']}", []).append({"starts": sorted(r["starts"]), "settings": sorted(r["env"]), "copies": r["copies"] or "1",
                                              "beside": r["beside"], **({"note": r["note"]} if strict else {})})
    if of(recs, "guard"):
        sig["the guards"] = {"order": [r["name"] for r in of(recs, "guard")]}
    for r in of(recs, "port"):
        sig[f"port {r['name']}"] = {"path": bare(r["at"]), "settings": sorted(r["env"]), "carries": sorted(r["carries"]),
                                    **({"pattern": book_name(r["role"]), "outside system": r["system"], "operations": r["ops"]} if strict else {})}
    unbuilt = {r["id"] for r in of(recs, "unbuilt")}
    for e in of(recs, "endpoint"):
        tries = []
        for call, answer in e["tries"]:
            try:
                tries.append(json.dumps([http_call(call), http_answer(answer)], sort_keys=True) if e["etype"] == "HTTP" else f"{call} = {answer}")
            except Problem:
                tries.append(f"{call} = {answer}")
        several.setdefault(f"endpoint {e['etype']} {e['text']}", []).append({
            "guard": guards_of(e), "path through the parts": sorted(path_text(s, False) for s in e["via"]), "file": bare(e["at"]),
            "handler": e["fn"], "answers": tries, "built": e["id"] not in unbuilt, **({"in": e["in"], "out": e["out"]} if strict else {})})
    for r in of(recs, "type"):
        sig[f"type {r['name']}"] = {"fields": r["fields"], "pattern": book_name(r["role"])} if strict else {}
    for r in of(recs, "rule"):
        sig[f"rule {r['expr']}"] = {"why": r["why"]} if strict else {}
    # Two handlers of one event, or two entry points with one command, are two bones. Their order doesn't count.
    for what, found in several.items():
        found.sort(key=lambda fields: json.dumps(fields, sort_keys=True))
        sig.update({what + (f" (#{i} of that name)" if i > 1 else ""): fields for i, fields in enumerate(found, 1)})
    return sig


def differences(a, b, strict):
    mine, theirs = signature(a.recs, strict), signature(b.recs, strict)
    out = []
    for what in list(mine) + [w for w in theirs if w not in mine]:
        if what not in theirs:
            out.append(f"only in {a.path}: {what}")
        elif what not in mine:
            out.append(f"only in {b.path}: {what}")
        else:
            for name, value in mine[what].items():
                if value != theirs[what].get(name):
                    out.append(f"{what}: {name} differs\n    {a.path}: {value}\n    {b.path}: {theirs[what].get(name)}")
    return out


# ----------------------------------------------------------------- rattle

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def send(base, row):
    data = json.dumps(row["body"]).encode() if "body" in row else None
    req = urllib.request.Request(base + row["path"], data=data, method=row["method"],
                                 headers={"content-type": "application/json"} if data else {})
    try:
        with urllib.request.build_opener(NoRedirect, urllib.request.ProxyHandler({})).open(req, timeout=5) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def alike(got, want):
    """Equal as JSON. Python alone would call `true` and `1` equal."""
    if isinstance(got, bool) or isinstance(want, bool):
        return got is want
    if isinstance(got, dict) and isinstance(want, dict):
        return got.keys() == want.keys() and all(alike(got[k], want[k]) for k in want)
    if isinstance(got, list) and isinstance(want, list):
        return len(got) == len(want) and all(map(alike, got, want))
    return got == want


def rattle(doc, base):
    base = base.rstrip("/")
    if not re.match(r"^http://(127\.0\.0\.1|localhost|\[::1\])(:\d+)?$", base):
        sys.exit(print("rattle only calls a skeleton on this machine: http://127.0.0.1:PORT") or 2)
    rows = contract(doc.recs)
    web = [r for r in rows if r["kind"] == "HTTP"]
    if not web:
        sys.exit(print(f"{doc.path}: no HTTP call to send") or 2)
    end = time.time() + 20
    while True:
        try:
            send(base, web[0])
            break
        except (OSError, http.client.HTTPException):
            if time.time() > end:
                sys.exit(print(f"nothing answers at {base}") or 2)
            time.sleep(0.3)
    bad = 0
    for row in web:
        try:
            status, body = send(base, row)
        except (OSError, http.client.HTTPException) as e:
            bad += 1
            print("FAIL", row["id"], row["method"], row["path"])
            print(f"     want {row['status']} {json.dumps(row.get('answer'))}\n     got  no answer: {e or type(e).__name__}")
            continue
        text = body.decode(errors="replace")
        try:
            got = json.loads(text)
        except ValueError:
            got = text.strip()
        ok = status == row["status"] and ("answer" not in row or alike(got, row["answer"]))
        print("ok  " if ok else "FAIL", row["id"], row["method"], row["path"])
        if not ok:
            bad += 1
            print(f"     want {row['status']} {json.dumps(row.get('answer'))}\n     got  {status} {json.dumps(got)}")
    other = len(rows) - len(web)
    print(f"{len(web) - bad} of {len(web)} HTTP answers match" + (f"; {other} call{'s' * (other != 1)} of other kinds not sent, check them by hand" if other else ""))
    sys.exit(1 if bad else 0)


# ---------------------------------------------------------------- commands

def report(doc, found, label):
    for line, text in sorted(found):
        print(f"{doc.path}:{line}: {label}{text}" if line else f"{doc.path}: {label}{text}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], usage=__doc__)
    ap.add_argument("command", choices=("check", "render", "fmt", "contract", "rattle", "same"))
    ap.add_argument("file")
    ap.add_argument("other", nargs="?")
    for flag in ("--sketch", "--full", "--compact", "--readable", "--strict"):
        ap.add_argument(flag, action="store_true")
    ap.add_argument("--root")
    ap.add_argument("--skeleton")
    args = ap.parse_args()
    doc = Doc(args.file)

    if args.command == "check":
        level = "sketch" if args.sketch else "full" if args.full else "map"
        bad, notes = check(doc.recs, level)
        bad = doc.bad + bad
        if not doc.bad and level != "sketch":
            bad += check_doc(doc)
        if args.root:
            bad += check_paths(doc.recs, args.root)
        if args.skeleton:
            more, said = check_skeleton(doc.recs, args.skeleton)
            bad, notes = bad + more, notes + said
        report(doc, bad, "")
        report(doc, notes, "note: ")
        size = dict(sizes(doc.recs), **{"entry points": len(of(doc.recs, "run")), "rules": len(of(doc.recs, "rule"))})
        print(" · ".join(f"{n} {word if n != 1 else word[:-1]}" for word, n in size.items()))
        good = {"sketch": "the sketch adds up", "map": "the bones add up", "full": "the bones add up, and hold enough to rebuild from"}[level]
        print(f"{len(bad)} problem{'s' * (len(bad) != 1)}" if bad else good)
        sys.exit(1 if bad else 0)

    if doc.bad:
        report(doc, doc.bad, "")
        sys.exit(print("fix the block first") or 1)

    if args.command == "render":
        if doc.bare:
            print(render(implied(doc.recs)))
            return
        if doc.buried():
            sys.exit(print(f"{doc.path}: {BURIED}") or 1)
        text = render(doc.recs)
        region = doc.region()
        if region:
            doc.lines[region[0]:region[1] + 1] = text.split("\n")
        else:
            heads = [i for i in range(doc.start) if doc.lines[i].strip() == "## Bones"]
            at = heads[-1] if heads else doc.stop + 1
            doc.lines[at:at] = (text.split("\n") + [""]) if heads else ([""] + text.split("\n"))
        doc.path.write_text("\n".join(doc.lines), encoding="utf-8")
        print(f"wrote the diagram and tables into {doc.path}")
    elif args.command == "fmt":
        if args.compact == args.readable:
            sys.exit(print("fmt needs one of --compact or --readable") or 2)
        lines = compact(doc.recs) if args.compact else readable(doc.recs)
        lost = altered(doc.recs, lines)
        if lost:
            report(doc, [(lost["line"], "this record can't be written in the other spelling without changing it; nothing was rewritten")], "")
            sys.exit(1)
        doc.lines[doc.start:doc.stop] = lines
        doc.path.write_text("\n".join(doc.lines), encoding="utf-8")
        print(f"rewrote the block in {doc.path} in the {'compact' if args.compact else 'readable'} spelling")
    elif args.command in ("contract", "rattle"):
        try:
            if args.command == "contract":
                rows = contract(doc.recs)
                if not rows:
                    sys.exit(f"{doc.path}: no call with an answer in the block, so a smoke test would check nothing")
                print(json.dumps(rows, indent=1))
            elif not args.other:
                sys.exit(print("rattle needs the address of the running skeleton: http://127.0.0.1:PORT") or 2)
            else:
                rattle(doc, args.other)
        except Problem as p:
            sys.exit(print(f"{doc.path}: {p}; run `bones.py check` first") or 1)
    elif args.command == "same":
        if not args.other:
            sys.exit(print("same needs a second file") or 2)
        other = Doc(args.other)
        if other.bad:
            report(other, other.bad, "")
            sys.exit(print("fix the block first") or 1)
        found = differences(doc, other, args.strict)
        print("\n".join(found) if found else "the same bones")
        sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
