"""Tests for scripts/bones.py and for the rules at the end of each pattern file.

Run: python3 -m unittest discover -s skills/skeletor/tests
"""
import contextlib
import http.server
import importlib.util
import io
import os
import pathlib
import re
import sys
import tempfile
import threading
import unittest
from unittest import mock

SKILL = pathlib.Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True


def load(name):
    spec = importlib.util.spec_from_file_location(name, SKILL / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bones = load("bones")
EVAL_MAP = SKILL / "evals" / "reconstitute-express-booking" / "files" / "SKELETON.md"


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)

    def file(self, text, name="x.bones"):
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return path

    def run_cli(self, *args):
        """-> (exit code, stdout, stderr)"""
        out, err, code = io.StringIO(), io.StringIO(), 0
        with mock.patch.object(sys, "argv", ["bones.py", *map(str, args)]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                bones.main()
            except SystemExit as e:
                code = e.code or 0
                if isinstance(code, str):  # Python prints a text exit to stderr and exits 1
                    print(code, file=err)
                    code = 1
        return code, out.getvalue(), err.getvalue()

    def sketch(self, text):
        return self.run_cli("check", self.file(text), "--sketch")


class Paths(Case):
    def test_paths_that_leave_the_folder_fail(self):
        for bad in ("../../x.js:1", "/Users/x/.claude/settings.json:1", "~/.zshrc:1", "src/../../x.js:1", "..\\x.js:1", "C:\\x.js:1", "C:/x.js:1"):
            for line in (f"part web {bad}", f"E-01 HTTP GET /a\n  web\n  @{bad}", f"E-01 HTTP GET /a\n  web\n  @a.js:1 => {bad}",
                         f"guard g @{bad}", f"port P db @{bad}"):
                with self.subTest(line=line):
                    code, out, _ = self.sketch(("" if line.startswith("part") else "part web\n") + line + "\n")
                    self.assertEqual(code, 1, out)
                    self.assertIn("inside the project", out)

    def test_ordinary_paths_pass(self):
        for good in ("src/a..b/x.js:1", "app/[...slug]/page.tsx:3", "src/", ".github/x.yml:2", "app/$id.tsx:1"):
            with self.subTest(good=good):
                self.assertEqual(self.sketch(f"part web {good}\n")[0], 0)

    def test_app_name_is_one_folder_name(self):
        for bad in ("../../evil", "/tmp/evil", "~", "..", "a/b", "a\\b", "-rf"):
            with self.subTest(bad=bad):
                self.assertEqual(self.sketch(f"app {bad}\npart web\n")[0], 1)
        self.assertEqual(self.sketch("app my-app_2.0\npart web\n")[0], 0)

    def test_root_does_not_open_a_file_outside_it(self):
        self.file("one\n", "outside.js")
        (self.dir / "root").mkdir()
        self.assertIsNotNone(bones.opens(self.dir / "root", "../outside.js:1"))
        self.assertIsNotNone(bones.opens(self.dir / "root", str(self.dir / "outside.js") + ":1"))


class Rules(Case):
    def test_an_odd_line_about_another_call_does_not_state_this_one(self):
        block = "part server > services\npart services\nrule server /> services\nodd {}\n"
        for text in ("webserver > services is how the proxy works", "my-server > services", "server > services/web", "server > services.old",
                     "server > services-old", "app/server > services"):
            with self.subTest(text=text):
                self.assertEqual(self.sketch(block.format(text))[0], 1)
        for text in ("server > services skips routes", "`server > services`: why", "It says server > services.", "(server > services)", "server > services"):
            with self.subTest(text=text):
                self.assertEqual(self.sketch(block.format(text))[0], 0)

    def test_an_odd_line_about_a_longer_port_name(self):
        block = "part a > !Store\nrule a /> !Store\nodd {}\n"
        self.assertEqual(self.sketch(block.format("a > !StoreArchive is fine"))[0], 1)
        self.assertEqual(self.sketch(block.format("a > !Store is not"))[0], 0)

    def test_every_circle_is_reported(self):
        block = "part a > b\npart b > a\npart c > d\npart d > c\nrule acyclic *\nodd a > b > a is known\n"
        code, out, _ = self.sketch(block)
        self.assertEqual(code, 1)
        self.assertIn("c > d > c", out)
        self.assertEqual(self.sketch(block + "odd c > d > c too\n")[0], 0)

    def test_a_second_circle_through_the_same_part(self):
        code, out, _ = self.sketch("part a > b, c\npart b > a\npart c > a\nrule acyclic *\nodd a > b > a is known\n")
        self.assertEqual(code, 1)
        self.assertIn("a > c > a", out)

    def test_circles_between_groups(self):
        code, out, _ = self.sketch("part x > y/in\npart y\npart y/in > x/in\npart x/in\nrule acyclic x*, y*\n")
        self.assertEqual(code, 1)
        self.assertIn("x* > y* > x*", out)

    def test_no_circle(self):
        self.assertEqual(self.sketch("part a > b, c\npart b > c\npart c\nrule acyclic *\n")[0], 0)

    def test_a_dense_chain_is_quick(self):
        names = [f"p{i}" for i in range(40)]
        self.assertEqual(self.sketch("".join(f"part {n} > {', '.join(names[i + 1:])}\n" if i < 39 else f"part {n}\n"
                                             for i, n in enumerate(names)) + "rule acyclic *\n")[0], 0)

    def test_brackets_in_a_name_are_not_a_pattern(self):
        code, out, _ = self.sketch("part web > app/[slug]\npart app/[slug]\nrule web /> app/[slug]\n")
        self.assertEqual(code, 1)
        self.assertIn("is broken by `web > app/[slug]`", out)
        self.assertEqual(self.sketch("part web > app/[slug]/x\npart app/[slug]/x\nrule web /> app/[slug]/*\n")[0], 1)

    def test_a_misspelled_bracket_name_is_an_error(self):
        code, out, _ = self.sketch("part web\nrule web /> app/[slgu]\n")
        self.assertEqual(code, 1)
        self.assertIn("is not a part", out)


class Spelling(Case):
    def both_ways(self, text):
        """compact and readable, each from the same start, must hold the same records"""
        for flags in (["--compact"], ["--readable"], ["--readable", "--compact"], ["--compact", "--readable"]):
            path = self.file(text)
            before = bones.Doc(path)
            self.assertEqual(before.bad, [])
            for flag in flags:
                code, out, _ = self.run_cli("fmt", path, flag)
                self.assertEqual(code, 0, out)
            after = bones.Doc(path)
            self.assertEqual(after.bad, [])
            self.assertEqual(bones.content(before.recs), bones.content(after.recs), path.read_text())

    def test_missing_fields_stay_missing(self):
        path = self.file("part web\n  at: src/\n  job: x\nendpoint E-01 HTTP GET /a\n  out: 200\n  via: web\n  at: a.js:1\n")
        before = self.run_cli("check", path)[1]
        self.assertIn("no `guard`", before)
        self.run_cli("fmt", path, "--compact")
        after = self.run_cli("check", path)[1]
        self.assertIn("no `guard`", after)
        self.assertIn("no `in`", after)

    def test_partial_signatures_read_back(self):
        for fields in ("guard: login", "in: name", "out: 200", "guard: none\n  out: 200", "guard: login\n  in: name", "fake: a.js:3", "fn: go\n  fake: a.js:3"):
            with self.subTest(fields=fields):
                self.both_ways(f"part web\nendpoint E-01 HTTP GET /a\n  {fields}\n  via: web\n")

    def test_commands_keep_their_marks(self):
        for run in ('run sh -c "node a.js" @package.json:3 > a', "run celery -Q $QUEUE @p.toml:2 > a", 'run x @p:1 > a x3 beside b $K "note"',
                    'entry sh -c "node a.js"\n  at: package.json:3\n  starts: a', "entry celery -Q $QUEUE\n  at: p:1\n  starts: a",
                    "entry cat a > b\n  at: p:1\n  starts: a"):
            with self.subTest(run=run):
                self.both_ways(f"part a\npart b\n{run}\n")

    def test_entry_is_taken_word_for_word(self):
        path = self.file('part a\nentry sh -c "node a.js" > log $HOME\n  at: p:1\n')
        self.assertEqual(bones.of(bones.Doc(path).recs, "run")[0]["command"], 'sh -c "node a.js" > log $HOME')

    def test_fmt_refuses_what_it_cannot_write(self):
        text = "part a\nentry celery -Q $QUEUE\n  starts:\n"
        path = self.file(text)
        code, out, _ = self.run_cli("fmt", path, "--compact")
        self.assertEqual(code, 1)
        self.assertIn(":2:", out)
        self.assertEqual(path.read_text(), text)

    def test_the_eval_map_survives(self):
        doc = bones.Doc(EVAL_MAP)
        self.both_ways("\n".join(doc.lines[doc.start:doc.stop]) + "\n")


class Render(Case):
    def test_render_never_removes_the_block(self):
        text = "# T\n\n<!-- bones:begin -->\n```bones\npart web\n```\n<!-- bones:end -->\n"
        path = self.file(text, "SKELETON.md")
        code, out, _ = self.run_cli("render", path)
        self.assertEqual(code, 1)
        self.assertEqual(path.read_text(), text)

    def test_marks_half_around_the_block(self):
        for text in ("<!-- bones:begin -->\n```bones\npart web\n<!-- bones:end -->\n```\n", "```bones\npart web\n# x\n```\n<!-- bones:begin -->\n<!-- bones:end -->\n"):
            path = self.file(text, "SKELETON.md")
            self.run_cli("render", path)
            self.assertIn("```bones\npart web", path.read_text())

    def test_a_sketch_draws_what_it_implies(self):
        code, out, _ = self.run_cli("render", self.file("part web > svc, !>Orders\nrule web /> svc\n"))
        self.assertEqual(code, 0)
        self.assertIn("no: `web > svc`", out)
        self.assertIn("Orders", out.split("```")[1])


class Same(Case):
    def same(self, a, b):
        return self.run_cli("same", self.file(a, "a.bones"), self.file(b, "b.bones"))

    def test_two_endpoints_with_one_name(self):
        block = "part a\npart b\nE-01 Worker order.created\n  {}\nE-02 Worker order.created\n  {}\n"
        self.assertEqual(self.same(block.format("a", "b"), block.format("b", "b"))[0], 1)
        self.assertEqual(self.same(block.format("a", "b"), block.format("a", "b"))[0], 0)
        self.assertEqual(self.same(block.format("a", "b"), "part a\npart b\nE-01 Worker order.created\n  b\n")[0], 1)

    def test_two_entry_points_with_one_command(self):
        block = "part a\npart b\nrun go @x:1 > {}\nrun go @y:1 > b\n"
        self.assertEqual(self.same(block.format("a"), block.format("b"))[0], 1)


class Contract(Case):
    def test_an_empty_contract_is_an_error(self):
        code, out, err = self.run_cli("contract", self.file("part web\nE-01 HTTP GET /a\n  web\n"))
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("no call", err)


class Server(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'"here"')

    def log_message(self, *args):
        pass


class Small(Case):
    def test_thick_arrows_for_circles_and_chains(self):
        def thick(text):
            drawing = self.run_cli("render", self.file(text))[1].split("```")[1]
            return len(re.findall("==>", drawing)), len(re.findall(" --> ", drawing))
        self.assertEqual(thick("part a > b, c\npart b > a\npart c\nrule acyclic *\n"), (2, 1))
        self.assertEqual(thick("part x > y/in\npart y\npart y/in > x/in\npart x/in\nrule acyclic x*, y*\n"), (2, 0))
        self.assertEqual(thick("part a > b, d\npart b > c\npart c\npart d\nrule a />> c\n"), (2, 1))
        self.assertEqual(thick("part a > b\npart b > !P, !Q\nrule a />> !P\n"), (2, 1))
        self.assertEqual(thick("part a > b\npart b > !>P, !<P\nrule a />> !>P\n"), (2, 1))
        self.assertEqual(thick("part a > b\npart b\nrule a /> b\n"), (1, 0))

    def test_ids_past_99(self):
        for width in (2, 3):
            ids = [f"E-{i:0{width}d}" for i in range(1, 101)]
            self.assertEqual(self.sketch("part a\n" + "".join(f"{i} CLI x{i}\n  a\n" for i in ids))[0], 0, width)
        self.assertEqual(self.sketch("part a\nE-01 CLI x\n  a\nE-03 CLI y\n  a\n")[0], 1)
        self.assertEqual(self.sketch("part a\nE-001 CLI x\n  a\n")[0], 1)

    def test_routes(self):
        for route, path, want in (
            ("/f/{path:path}", "/f/a/b.txt", True), ("/f/<path:p>", "/f/a/b", True), ("/f/{*rest}", "/f/a/b", True), ("/f/{rest...}", "/f/a/b", True),
            ("/r/{id}.json", "/r/7.json", True), ("/r/{id}.json", "/r/7.xml", False), ("/r/{id}", "/r/7/x", False), ("/r/:id", "/r/7?a=1", True),
            ("/r/:a-:b", "/r/1-2", True), ("/r/:id(\\d+)", "/r/7", True), ("/r/{id:[0-9]{4}}", "/r/2030", True), ("/r/<int:id>", "/r/7", True),
            ("/t:batch", "/t:batch", True), ("/t:batch", "/tx", False), ("/*", "/a/b.html", True), ("/a", "/b", False)):
            with self.subTest(route=route, path=path):
                self.assertEqual(bones.fits(f"GET {route}", "GET", path), want)

    def test_true_is_not_one(self):
        for name in ("bones", "rattle"):
            alike = load(name).alike
            for got, want, same in ((True, 1, False), (0, False, False), ({"a": [1]}, {"a": [True]}, False), (1, 1.0, True),
                                    ({"a": [True, None]}, {"a": [True, None]}, True), ([1], [1, 2], False), ({"a": 1}, {"b": 1}, False), ("x", "x", True)):
                with self.subTest(script=name, got=got, want=want):
                    self.assertEqual(alike(got, want), same)

    def test_a_dropped_call_is_a_failed_row(self):
        class Drops(Server):
            def do_GET(self):
                if self.path != "/drop":
                    super().do_GET()
        server = http.server.HTTPServer(("127.0.0.1", 0), Drops)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        row = '{0} HTTP GET {1}\n  a\n  ? GET {1}\n  = 200 "here"\n'
        path = self.file("part a\n" + row.format("E-01", "/a") + row.format("E-02", "/drop") + row.format("E-03", "/c"))
        code, out, _ = self.run_cli("rattle", path, f"http://127.0.0.1:{server.server_port}")
        self.assertEqual(code, 1)
        self.assertIn("FAIL E-02", out)
        self.assertIn("2 of 3", out)


class Proxy(Case):
    def test_local_calls_never_go_to_a_proxy(self):
        server = http.server.HTTPServer(("127.0.0.1", 0), Server)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_port}"
        env = {k: v for k, v in os.environ.items() if k.lower() != "no_proxy"}
        env.update(http_proxy="http://127.0.0.1:9", HTTP_PROXY="http://127.0.0.1:9")
        with mock.patch.dict(os.environ, env, clear=True):
            self.assertEqual(bones.send(base, {"method": "GET", "path": "/a"}), (200, b'"here"'))
            self.assertEqual(load("rattle").call(base, {"method": "GET", "path": "/a"}), (200, b'"here"'))


# What each pattern file's "May use" table allows, in the part names of its sketch.
# "+" names an inside that the prose under the table speaks about.
ALLOWED = {
    "layered": {"web": "services", "services": "repositories clients", "repositories": "", "clients": "", "main": "*"},
    "hexagonal": {"core": "", "adapters/inbound/http": "core", "adapters/inbound/cli": "core", "adapters/outbound/memory_store": "core",
                  "adapters/outbound/log_mailer": "core", "main": "*"},
    "event-driven": {"queue": "", "store": "", "mailer": "", "web": "queue store", "worker": "queue store mailer", "main": "web queue store"},
    "cqrs": {"commands": "mailer projector", "queries": "queries/views", "queries/views": "queries", "mailer": "", "projector": "queries/views",
             "web": "commands queries queries/views", "main": "*"},
    "modular-monolith": {
        "catalog": "catalog/store", "catalog/web": "catalog", "catalog/store": "catalog",
        "notices": "notices/mailer", "notices/mailer": "notices",
        "lending": "lending/store catalog notices", "lending/web": "lending", "lending/store": "lending catalog notices",
        "main": "catalog lending notices catalog/web lending/web"},
}
TOUCHES = {
    "layered": {"Store": "repositories", "Mailer": "clients"},
    "hexagonal": {"Store": "adapters/outbound/memory_store adapters/outbound/log_mailer", "Mailer": "adapters/outbound/memory_store adapters/outbound/log_mailer"},
    "event-driven": {"Queue": "queue", "Store": "store", "Mailer": "mailer"},
    "cqrs": {"Store": "commands", "Views": "queries/views", "Mailer": "mailer"},
    "modular-monolith": {"CatalogStore": "catalog/store", "LendingStore": "lending/store", "Mailer": "notices/mailer"},
}


class Patterns(Case):
    """The `rule` lines of a pattern forbid exactly what its table doesn't allow."""

    def block(self, pattern):
        text = (SKILL / "references" / "patterns" / f"{pattern}.md").read_text(encoding="utf-8")
        return re.search(r"```bones\n(.*?)```", text, re.S).group(1)

    def test_each_sketch_adds_up(self):
        for pattern in ALLOWED:
            with self.subTest(pattern=pattern):
                code, out, _ = self.sketch(self.block(pattern))
                self.assertEqual(code, 0, out)

    def test_rules_match_the_table(self):
        for pattern, allowed in ALLOWED.items():
            recs, bad = bones.read(self.block(pattern).split("\n"), 1)
            self.assertEqual(bad, [])
            parts = {r["name"]: r for r in bones.of(recs, "part")}
            self.assertEqual(set(parts), set(allowed), pattern)
            ports = [r["name"] for r in bones.of(recs, "port")]
            rules = [r["form"] for r in bones.of(recs, "rule") if r["form"][0] != "acyclic"]

            def broken(part, **extra):
                only = {n: dict(r, calls=[], uses=[], sends=[], receives=[]) for n, r in parts.items()}
                only[part].update(extra)
                return any(bones.breaks(form, only, ports)[0] for form in rules)

            for a in parts:
                for b in parts:
                    if a != b:
                        with self.subTest(pattern=pattern, call=f"{a} > {b}"):
                            self.assertEqual(broken(a, calls=[b]), not (allowed[a] == "*" or b in allowed[a].split()))
                for p in ports:
                    with self.subTest(pattern=pattern, call=f"{a} > !{p}"):
                        self.assertEqual(broken(a, uses=[p]), a not in TOUCHES[pattern][p].split())


if __name__ == "__main__":
    unittest.main()
