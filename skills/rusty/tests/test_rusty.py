#!/usr/bin/env python3
"""Tests for the /rusty survey script. Each one builds a tiny repo and runs the real script.

    python3 -m unittest discover -s skills/rusty/tests

They never touch the network: release data comes from a cache folder the test fills.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
SKILL = Path(__file__).resolve().parent.parent
SCRIPT = SKILL / "scripts" / "rusty.py"
sys.path.insert(0, str(SKILL / "scripts"))

import rusty  # noqa: E402

RUST_CHANNEL = 'manifest-version = "2"\ndate = "2026-12-24"\n\n[pkg.rust]\nversion = "1.101.0 (4fe83d837 2026-12-22)"\n'
RUST_NOTES = """Version 1.101.0 (2026-12-24)
==========================

Language
--------
- [Stabilize the `#[optimize]` attribute](https://example.invalid/1)

Stabilized APIs
---------------
- [`<[T]>::split_once`](https://example.invalid/2)

Version 1.100.1 (2026-11-27)
==========================

- [library: fix a regression](https://example.invalid/3)

Version 1.100.0 (2026-11-12)
==========================

Language
--------
- [Stabilize never type](https://example.invalid/4)

Version 1.80.0 (2024-07-25)
==========================

Stabilized APIs
---------------
- [`LazyLock`](https://example.invalid/5)
"""
PYTHON_CYCLES = json.dumps([
    {"cycle": "3.15", "latest": "3.15.3", "releaseDate": "2026-10-09", "latestReleaseDate": "2026-12-08",
     "eol": "2031-10-31"},
    {"cycle": "3.14", "latest": "3.14.11", "releaseDate": "2025-10-07", "eol": "2030-10-31"},
    {"cycle": "3.8", "latest": "3.8.20", "releaseDate": "2019-10-14", "eol": "2024-10-07"},
    {"cycle": "3.99", "latest": "3.99.0", "releaseDate": "2999-01-01", "eol": "2999-12-31"},
])
JAVA_RELEASES = json.dumps({"available_lts_releases": [8, 11, 17, 21, 25], "most_recent_feature_release": 27,
                            "most_recent_lts": 25})
JDK_NEW_PAGE = ('<h2 id="Features">Features</h2><table><tr><td>523:</td><td><a href="/jeps/523">Make G1 the '
                'Default</a></td></tr><tr><td>531:</td><td><a href="/jeps/531">Lazy Constants (Third '
                'Preview)</a></td></tr></table><h2 id="Schedule">Schedule</h2><a href="/jeps/3">JEP 3</a>')
JDK_OLD_PAGE = ('<h2 id="Features">Features</h2><blockquote><a href="https://openjdk.org/jeps/320">Remove the '
                'Java EE and\nCORBA Modules</a><br/><a href="https://openjdk.org/jeps/321">HTTP Client '
                '(Standard)</a></blockquote><h2 id="Schedule">Schedule</h2>')


class RepoCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="rusty-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.root = self.tmp / "repo"
        self.root.mkdir()
        self.cache = self.tmp / "cache"
        self.cache.mkdir()
        self.notes = self.tmp / "notes"

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def seed(self, url, text):
        rusty.Web(self.cache).path(url).write_text(text)

    def seed_all(self):
        self.seed(rusty.URLS["rust-channel"], RUST_CHANNEL)
        self.seed(rusty.URLS["rust-notes"], RUST_NOTES)
        self.seed(rusty.URLS["python-cycles"], PYTHON_CYCLES)
        self.seed(rusty.URLS["java-releases"], JAVA_RELEASES)
        self.seed(rusty.URLS["java-notes"].format(version=27), JDK_NEW_PAGE)

    def run_script(self, *args):
        done = subprocess.run([sys.executable, str(SCRIPT), *args, "--offline", "--cache-dir", str(self.cache)],
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def run_cli(self, *args):
        """Runs the script as given and returns the finished process, pass or fail."""
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)

    def survey(self, *args):
        return json.loads(self.run_script("survey", str(self.root), "--json", "--notes-dir", str(self.notes), *args))

    def feature(self, data, lang, name):
        return next(item for item in data["languages"][lang]["scan"] if item["id"] == name)

    def snapshot(self):
        return sorted((str(p.relative_to(self.root)), p.stat().st_mtime_ns, p.stat().st_size)
                      for p in self.root.rglob("*") if p.is_file())


class CatalogTest(unittest.TestCase):
    def test_catalogs_are_well_formed(self):
        for lang in ("rust", "python", "java"):
            catalog = rusty.Catalog(lang)
            self.assertEqual([], catalog.problems(), lang)
            self.assertGreater(len(catalog.features), 20, lang)
            self.assertIsNotNone(catalog.covers, lang)

    def test_every_scanning_entry_can_find_something(self):
        for lang in ("rust", "python", "java"):
            for feature in rusty.Catalog(lang).features:
                if feature["kind"] in ("feature", "breaks"):
                    patterns = feature.get("find", []) + feature.get("seq", []) + feature.get("find_manifest", [])
                    self.assertTrue(patterns, f"{feature['id']} has no pattern; make it kind = manual or free")


class VersionsTest(unittest.TestCase):
    def test_parse(self):
        parse = rusty.Versions.parse
        self.assertEqual((1, 100), parse("1.100.1", "rust"))
        self.assertEqual((3, 12), parse("3.12", "python"))
        self.assertEqual((8,), parse("1.8", "java"))
        self.assertEqual((8,), parse("1_8", "java"))
        self.assertEqual((21,), parse("21.0.2-tem", "java"))
        self.assertIsNone(parse("stable", "rust"))

    def test_python_floor(self):
        floor = rusty.Versions.python_floor
        self.assertEqual((3, 9), floor(">=3.9"))
        self.assertEqual((3, 9), floor(">=3.9,<4.0"))
        self.assertEqual((3, 10), floor("^3.10"))
        self.assertEqual((3, 11), floor("~=3.11"))
        self.assertEqual((3, 12), floor("==3.12.*"))
        self.assertIsNone(floor("<4"))


class RustTest(RepoCase):
    def setUp(self):
        super().setUp()
        self.seed_all()
        self.write("Cargo.toml", '[package]\nname = "demo"\nrust-version = "1.70"\nedition = "2021"\n\n'
                                 '[dependencies]\nlazy_static = "1"\n')
        self.write("clippy.toml", 'msrv = "1.65"\n')
        self.write("rust-toolchain.toml", '[toolchain]\nchannel = "1.100.1"\n')
        self.write("src/lib.rs", "\n".join([
            "lazy_static! { static ref X: u32 = 1; }",
            "fn f(a: Option<u32>, b: Option<u32>) -> bool {",
            "    if let Some(x) = a {",
            "        if let Some(y) = b {",
            "            return x == y;",
            "        }",
            "    }",
            "    a.map_or(false, |v| v > 1)",
            "}",
            "// lazy_static! in a comment does not count",
        ]) + "\n")

    def test_standing_and_remarks(self):
        rust = self.survey()["languages"]["rust"]
        self.assertEqual([1, 70], rust["standing"]["floor"])
        self.assertEqual([1, 100], rust["standing"]["built_with"])
        self.assertEqual([2021], rust["standing"]["edition"])
        self.assertEqual([1, 101], rust["latest"]["version"])
        self.assertEqual("2026-12-24", rust["latest"]["date"])  # the release day, not the commit day
        remarks = " ".join(rust["remarks"])
        self.assertIn("Linters assume 1.65", remarks)
        self.assertIn("Developers build with 1.100", remarks)

    def test_buckets(self):
        data = self.survey()
        lazy = self.feature(data, "rust", "rust.lazy-lock")
        self.assertEqual("bump", lazy["bucket"])
        self.assertEqual(2, lazy["sites"])  # the macro call and the Cargo.toml dependency
        self.assertEqual("ready", self.feature(data, "rust", "rust.is-some-and")["bucket"])
        self.assertEqual(1, self.feature(data, "rust", "rust.is-some-and")["sites"])
        chains = self.feature(data, "rust", "rust.let-chains")
        self.assertEqual("bump", chains["bucket"])
        self.assertEqual(1, chains["sites"])

    def test_edition_blocks_a_feature_the_version_allows(self):
        self.write("Cargo.toml", '[package]\nname = "demo"\nrust-version = "1.90"\nedition = "2021"\n')
        self.assertEqual("edition", self.feature(self.survey(), "rust", "rust.let-chains")["bucket"])

    def test_nested_manifest_does_not_set_the_floor(self):
        self.write("docs/sample/Cargo.toml", '[package]\nname = "s"\nrust-version = "1.56"\nedition = "2018"\n')
        rust = self.survey()["languages"]["rust"]
        self.assertEqual([1, 70], rust["standing"]["floor"])
        self.assertEqual([2021], rust["standing"]["edition"])
        self.assertIn("Nested manifests declare another floor", " ".join(rust["remarks"]))

    def test_notes_are_saved_outside_the_repo(self):
        rust = self.survey()["languages"]["rust"]
        saved = Path(rust["notes"]["files"][0])
        self.assertTrue(saved.is_file())
        self.assertNotIn(str(self.root), str(saved))
        text = saved.read_text()
        self.assertIn("Version 1.101.0", text)
        self.assertIn("Version 1.80.0", text)
        self.assertNotIn("Version 1.70", text)

    def test_survey_never_writes_to_the_repo(self):
        before = self.snapshot()
        self.survey()
        self.run_script("pins", str(self.root))
        self.assertEqual(before, self.snapshot())

    def test_path_scope(self):
        self.write("other/x.rs", "lazy_static! { static ref Y: u32 = 2; }\n")
        whole = self.feature(self.survey(), "rust", "rust.lazy-lock")["sites"]
        scoped = self.feature(self.survey("--path", "other"), "rust", "rust.lazy-lock")["sites"]
        self.assertEqual(3, whole)
        self.assertEqual(2, scoped)  # other/x.rs and the manifest

    def test_shipping_code_sorts_before_tests_and_examples(self):
        self.write("examples/a.rs", "lazy_static! { static ref Z: u32 = 3; }\n")
        files = [site["file"] for site in self.feature(self.survey(), "rust", "rust.lazy-lock")["examples"]]
        self.assertLess(files.index("src/lib.rs"), files.index("examples/a.rs"))

    def test_markdown_report(self):
        text = self.run_script("survey", str(self.root), "--notes-dir", str(self.notes))
        self.assertIn("Floor: **1.70**", text)
        self.assertIn("Needs a bump", text)
        self.assertIn("`rust.lazy-lock`", text)
        self.assertIn("`src/lib.rs:1`", text)


class OfflineTest(RepoCase):
    def test_no_lookup_is_said_plainly(self):
        self.write("Cargo.toml", '[package]\nname = "demo"\nrust-version = "1.70"\nedition = "2021"\n')
        self.write("src/lib.rs", "fn main() {}\n")
        data = self.survey()
        self.assertIsNone(data["languages"]["rust"]["latest"])
        text = self.run_script("survey", str(self.root))
        self.assertIn("lookup failed", text)
        self.assertIn("Do not fill this in from memory", text)

    def test_floating_channel_and_missing_floor(self):
        self.write("Cargo.toml", '[package]\nname = "demo"\nedition = "2021"\n')
        self.write("rust-toolchain.toml", '[toolchain]\nchannel = "stable"\n')
        self.write("src/lib.rs", "fn main() {}\n")
        rust = self.survey()["languages"]["rust"]
        self.assertIsNone(rust["standing"]["floor"])
        remarks = " ".join(rust["remarks"])
        self.assertIn("No floor is declared", remarks)
        self.assertIn("Floating channels", remarks)
        self.assertEqual("floor-unknown", self.feature(self.survey(), "rust", "rust.lazy-lock")["bucket"])


class PythonTest(RepoCase):
    def setUp(self):
        super().setUp()
        self.seed_all()
        self.write("pyproject.toml", '[project]\nname = "demo"\nrequires-python = ">=3.8"\n'
                                     'dependencies = [\n  "tomli>=2",\n]\n\n[tool.ruff]\ntarget-version = "py38"\n')
        self.write(".github/workflows/ci.yml", "jobs:\n  t:\n    strategy:\n      matrix:\n"
                                               '        python-version: ["3.10", "3.12"]\n')
        self.write("app/main.py", "\n".join([
            "from typing import Optional, List",
            "import tomli",
            "def f(x: Optional[int]) -> List[int]:",
            "    return [x] if x else []",
            "def g(xs, ys):",
            "    return list(zip(xs, ys))",
        ]) + "\n")

    def test_standing(self):
        python = self.survey()["languages"]["python"]
        self.assertEqual([3, 8], python["standing"]["floor"])
        self.assertEqual([3, 15], python["latest"]["version"])  # the cycle dated 2999 is not out yet
        remarks = " ".join(python["remarks"])
        self.assertIn("end of life on 2024-10-07", remarks)
        self.assertIn("the floor 3.8 is never tested", remarks)

    def test_buckets(self):
        data = self.survey()
        self.assertEqual("bump", self.feature(data, "python", "python.union-syntax")["bucket"])
        self.assertEqual(1, self.feature(data, "python", "python.union-syntax")["sites"])
        self.assertEqual(2, self.feature(data, "python", "python.builtin-generics")["sites"])
        tomllib = self.feature(data, "python", "python.tomllib")
        self.assertEqual("bump", tomllib["bucket"])
        self.assertEqual(2, tomllib["sites"])  # the import and the dependency line
        self.assertEqual(1, self.feature(data, "python", "python.zip-strict")["sites"])
        free = self.feature(data, "python", "python.faster-cpython-311")
        self.assertEqual(("free", "bump"), (free["kind"], free["bucket"]))

    def test_setup_cfg_and_python_version_file(self):
        (self.root / "pyproject.toml").unlink()
        self.write("setup.cfg", "[options]\npython_requires = >=3.9\n")
        self.write(".python-version", "3.12.4\n")
        python = self.survey()["languages"]["python"]
        self.assertEqual([3, 9], python["standing"]["floor"])
        self.assertEqual([3, 12], python["standing"]["built_with"])


class JavaTest(RepoCase):
    def setUp(self):
        super().setUp()
        self.seed_all()
        self.write("pom.xml", "<project>\n <properties>\n  <maven.compiler.release>11</maven.compiler.release>\n"
                              " </properties>\n</project>\n")
        self.write("src/main/java/A.java", "\n".join([
            "class A {",
            "  Object f(Object o, java.util.List<String> xs) {",
            "    if (o instanceof String) {",
            "      String s = (String) o;",
            "      return s;",
            "    }",
            "    return xs.stream().collect(Collectors.toList());",
            "  }",
            "}",
        ]) + "\n")

    def test_standing_and_buckets(self):
        data = self.survey()
        java = data["languages"]["java"]
        self.assertEqual([11], java["standing"]["floor"])
        self.assertEqual([27], java["latest"]["version"])
        self.assertEqual([25], java["latest"]["lts"])
        self.assertEqual(1, self.feature(data, "java", "java.pattern-instanceof")["sites"])
        self.assertEqual("bump", self.feature(data, "java", "java.pattern-instanceof")["bucket"])
        self.assertEqual(1, self.feature(data, "java", "java.stream-to-list")["sites"])
        self.assertEqual("ready", self.feature(data, "java", "java.http-client")["bucket"])
        self.assertEqual("bump-past-lts", self.feature(data, "java", "java.g1-throughput")["bucket"])

    def test_runtime_image_newer_than_the_language_level(self):
        self.write("Dockerfile", "FROM maven:3.9-eclipse-temurin-11 AS build\nFROM eclipse-temurin:21-jre\n")
        remarks = " ".join(self.survey()["languages"]["java"]["remarks"])
        self.assertIn("A container image runs 21 but the floor is 11", remarks)

    def test_collectors_to_list_is_not_counted_as_the_new_form(self):
        self.assertEqual(0, self.feature(self.survey(), "java", "java.stream-to-list")["adopted"])

    def test_gradle_pins(self):
        (self.root / "pom.xml").unlink()
        self.write("build.gradle", "java {\n  sourceCompatibility = JavaVersion.VERSION_1_8\n}\n")
        self.assertEqual([8], self.survey()["languages"]["java"]["standing"]["floor"])
        self.write("build.gradle", "java { toolchain { languageVersion = JavaLanguageVersion.of(17) } }\n")
        self.assertEqual([17], self.survey()["languages"]["java"]["standing"]["floor"])

    def test_jep_pages_old_and_new_layout(self):
        self.seed(rusty.URLS["java-notes"].format(version=11), JDK_OLD_PAGE)
        releases = rusty.Releases(rusty.Web(self.cache, offline=True))
        self.assertEqual([(523, "Make G1 the Default"), (531, "Lazy Constants (Third Preview)")],
                         releases.java_jeps(27))
        self.assertEqual([(320, "Remove the Java EE and CORBA Modules"), (321, "HTTP Client (Standard)")],
                         releases.java_jeps(11))

    def test_preview_jeps_are_marked(self):
        releases = rusty.Releases(rusty.Web(self.cache, offline=True))
        files, outline = releases.notes("java", (26,), (27,), self.notes)
        self.assertIn("1 final JEPs, 1 preview or incubator", outline[0])
        self.assertIn("[not final", Path(files[0]).read_text())


class CacheSafetyTest(RepoCase):
    """The cache says what "the latest release" is, so nobody else may be able to write it."""

    def test_default_cache_is_in_the_users_own_folder(self):
        home = self.tmp / "home"
        home.mkdir()
        env = {**os.environ, "HOME": str(home)}
        env.pop("XDG_CACHE_HOME", None)
        done = subprocess.run(
            [sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1]); import rusty; "
             "print(rusty.Web().cache)", str(SKILL / "scripts")], capture_output=True, text=True, env=env)
        self.assertEqual(str(home / ".cache" / "rusty"), done.stdout.strip(), done.stderr)
        self.assertEqual(0o700, (home / ".cache" / "rusty").stat().st_mode & 0o777)

    @unittest.skipUnless(os.name == "posix", "POSIX permissions")
    def test_a_cache_others_can_write_is_not_used(self):
        self.seed(rusty.URLS["rust-channel"], RUST_CHANNEL)
        self.cache.chmod(0o777)
        self.addCleanup(self.cache.chmod, 0o700)
        web = rusty.Web(self.cache, offline=True)
        self.assertFalse(web.private)
        self.assertIsNone(web.get(rusty.URLS["rust-channel"]))
        self.assertIn("other users can write to it", " ".join(result for _, result in web.log))

    def test_a_cache_that_is_a_link_is_not_used(self):
        real = self.tmp / "elsewhere"
        real.mkdir()
        link = self.tmp / "linked-cache"
        link.symlink_to(real)
        self.assertFalse(rusty.Web(link, offline=True).private)

    def test_a_linked_entry_is_not_read(self):
        secret = self.tmp / "secret.txt"
        secret.write_text(RUST_CHANNEL)
        web = rusty.Web(self.cache, offline=True)
        web.path(rusty.URLS["rust-channel"]).symlink_to(secret)
        self.assertIsNone(web.get(rusty.URLS["rust-channel"]))

    def test_a_write_replaces_a_planted_link_and_leaves_its_target_alone(self):
        victim = self.tmp / "victim.txt"
        victim.write_text("keep me")
        web = rusty.Web(self.cache)
        entry = web.path("https://example.invalid/x")
        entry.symlink_to(victim)
        web._write(entry, "fresh")
        self.assertEqual("keep me", victim.read_text())
        self.assertFalse(entry.is_symlink())
        self.assertEqual("fresh", entry.read_text())
        self.assertEqual([], [p.name for p in self.cache.iterdir() if p.name.startswith(".part-")])


class FreshnessTest(RepoCase):
    def test_latest_release_is_asked_live_even_when_the_cache_is_new(self):
        self.seed_all()
        asked = []
        web = rusty.Web(self.cache)

        class Reply:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def read(self):
                return b'[pkg.rust]\nversion = "1.102.0 (abcdef012 2027-02-04)"\n'

        real = rusty.urllib.request.urlopen
        rusty.urllib.request.urlopen = lambda request, timeout=0: asked.append(request.full_url) or Reply()
        self.addCleanup(setattr, rusty.urllib.request, "urlopen", real)
        latest = rusty.Releases(web).latest("rust")
        self.assertEqual([rusty.URLS["rust-channel"]], asked)
        self.assertEqual((1, 102), latest["version"])
        self.assertEqual("live", web.log[-1][1])
        self.assertIn("RELEASES.md", rusty.URLS["rust-notes"])
        web.get(rusty.URLS["rust-notes"])  # notes may come from the cache
        self.assertEqual(1, len(asked))


class ReportCheckTest(RepoCase):
    GOOD = """# Language Version Analysis: x

| | |
|---|---|
| Mode | normal |

## TL;DR
ok
## Version standing
ok
## Python: ready now

### RN-1. bit_count

**Since** 3.10 · **Win** speed · **Payoff** 3 · **Cost** 1 · **TODO-LANG-1**
**Speed** measured (M-1): 0.66 s to 0.10 s

**Today** (`src/bits.py:2`):

```python
    return bin(x).count("1")
```

**With `int.bit_count()`:**

```python
def flag_weight(x):
    return x.bit_count()
```

## Not worth it
none
## TODO checklist
- [ ] **TODO-LANG-1** use bit_count (RN-1)
## Verification
run the tests
## Measurements
### M-1. flag_weight (for RN-1)

```diff
-    return bin(x).count("1")
+    return x.bit_count()
```

```text
before 0.66 s
after  0.10 s
```

## Coverage
all
## Notes (human)
"""

    def check(self, text):
        self.write("src/bits.py", "def flag_weight(x):\n    return bin(x).count('1')\n")
        report = self.write("docs/analysis/ANALYSIS_Language_Version.md", text)
        done = self.run_cli("check-report", str(self.root), str(report))
        return done.returncode, done.stdout

    def test_a_clean_report_passes(self):
        code, out = self.check(self.GOOD)
        self.assertEqual(0, code, out)
        self.assertIn("Form is clean", out)

    def test_it_finds_the_slips_that_test_runs_kept_making(self):
        bad = (self.GOOD
               .replace("def flag_weight(x):\n    return x.bit_count()", "    if x:\n  return x.bit_count()")
               .replace("`src/bits.py:2`", "`src/bits.py:99` and `src/nope.py:1`")
               .replace("## Not worth it\nnone\n", "")
               .replace("measured (M-1)", "measured (M-2)")
               .replace("**Win** speed · ", "")
               .replace("(RN-1)\n", "(RN-1)\n- [ ] **TODO-LANG-1** again\n")
               .replace("### M-1. flag_weight (for RN-1)", "### M-3. b\n### M-4. c\n### M-5. d\n### M-1. a"))
        code, out = self.check(bad)
        self.assertEqual(1, code)
        for wanted in ("the Python sample does not parse", "`src/bits.py:99` is past the end",
                       "`src/nope.py:1` names no file", "required section missing: '## Not worth it'",
                       "no '### M-2' block", "names no win", "TODO-LANG-1 is defined twice",
                       "4 measurement blocks", "M-3 shows no raw output", "M-3 shows no trial patch"):
            self.assertIn(wanted, out)

    def test_an_excerpt_of_todays_code_may_be_a_fragment(self):
        fragment = self.GOOD.replace('    return bin(x).count("1")', "  } else if (a) {\n...")
        code, out = self.check(fragment.replace("```python\n  } else", "```java\n  } else"))
        self.assertEqual(0, code, out)

    def test_a_cut_off_replacement_in_a_brace_language_is_found(self):
        cut = self.GOOD.replace("```python\ndef flag_weight(x):\n    return x.bit_count()",
                                "```rust\nlet r = PRODUCTS.binary_search(&key\n    .ok();")
        code, out = self.check(cut)
        self.assertEqual(1, code)
        self.assertIn("brackets that do not match", out)


class RubyLatestTest(RepoCase):
    FEED = json.dumps([{"cycle": "4.0", "latest": "4.0.10", "releaseDate": "2025-12-25",
                        "latestReleaseDate": "2026-11-18", "eol": "2029-03-31"}])
    PAGE = ("<tr>\n<td>Ruby 4.1.0</td>\n<td>2026-12-25</td>\n</tr>\n"
            "<tr>\n<td>Ruby 4.2.0-preview1</td>\n<td>2026-12-26</td>\n</tr>\n"
            "<tr>\n<td>Ruby 9.9.9</td>\n<td>2999-01-01</td>\n</tr>\n"
            "<tr>\n<td>Ruby 4.0.10</td>\n<td>2026-11-18</td>\n</tr>\n")

    def latest(self, page):
        self.seed(rusty.URLS["ruby-cycles"], self.FEED)
        if page is not None:
            self.seed(rusty.URLS["ruby-releases"], page)
        return rusty.Releases(rusty.Web(self.cache, offline=True)).latest("ruby")

    def test_the_official_list_wins_when_it_is_ahead_of_the_feed(self):
        latest = self.latest(self.PAGE)
        self.assertEqual("4.1.0", latest["full"])  # not the preview, not the future row
        self.assertEqual("2026-12-25", latest["date"])
        self.assertEqual(rusty.URLS["ruby-releases"], latest["source"])
        self.assertIn("4.0", latest["eol"])  # end-of-life dates still come from the feed

    def test_the_feed_stands_when_the_list_is_missing_or_not_ahead(self):
        self.assertEqual("4.0.10", self.latest(None)["full"])
        self.assertEqual("4.0.10", self.latest("<td>Ruby 4.0.10</td>\n<td>2026-11-18</td>")["full"])


class NotesFolderTest(RepoCase):
    def test_notes_go_to_one_folder_inside_the_private_cache(self):
        web = rusty.Web(self.cache, offline=True)
        first, again = web.notes_folder(), web.notes_folder()
        self.assertEqual(str(self.cache / "notes"), first)
        self.assertEqual(first, again)
        self.assertEqual(0o700, Path(first).stat().st_mode & 0o777)


class ScratchTest(RepoCase):
    def test_copy_holds_the_repo_files_and_leaves_the_repo_alone(self):
        self.write("Cargo.toml", '[package]\nname = "x"\n')
        self.write("src/lib.rs", "pub struct T;\n")
        outside = self.tmp / "outside.txt"
        outside.write_text("not ours")
        (self.root / "link").symlink_to(outside)
        before = self.snapshot()
        done = self.run_cli("scratch", str(self.root))
        self.assertEqual(0, done.returncode, done.stderr)
        target = Path(done.stdout.splitlines()[0].split(": ", 1)[1])
        self.addCleanup(shutil.rmtree, target, True)
        self.assertEqual(before, self.snapshot())
        self.assertNotIn(self.root, [target, *target.parents])
        self.assertEqual("pub struct T;\n", (target / "src/lib.rs").read_text())
        self.assertTrue((target / "link").is_symlink())  # copied as a link, not followed
        self.assertEqual(0o700, target.stat().st_mode & 0o777)

    def test_copy_refuses_a_folder_inside_the_repo(self):
        self.write("a.py", "x = 1\n")
        done = self.run_cli("scratch", str(self.root), "--into", str(self.root / "copy"))
        self.assertNotEqual(0, done.returncode)
        self.assertIn("outside the repo", done.stderr)


class UntrustedRepoTest(RepoCase):
    """The repo under audit may be one that someone else wrote."""

    def test_listing_files_cannot_start_a_program_named_in_the_repos_git_config(self):
        command = rusty.Repo.GIT_SAFE
        self.assertEqual("git", command[0])
        for setting in ("core.fsmonitor=false", "core.hooksPath=/dev/null"):
            self.assertEqual("-c", command[command.index(setting) - 1])
        self.assertIn("--no-optional-locks", command)

    def test_a_link_that_leaves_the_repo_is_not_read(self):
        secret = self.tmp / "secret.py"
        secret.write_text("TOKEN = 'do-not-print'\n")
        self.write("src/ok.py", "x = 1\n")
        (self.root / "src" / "leak.py").symlink_to(secret)
        (self.root / "src" / "alias.py").symlink_to(self.root / "src" / "ok.py")
        repo = rusty.Repo(self.root)
        self.assertNotIn("src/leak.py", repo.files)
        self.assertEqual([], repo.lines("src/leak.py"))
        self.assertEqual([], repo.lines("../secret.py"))
        self.assertIn("src/alias.py", repo.files)  # a link that stays in the repo is fine
        self.assertEqual(["x = 1"], repo.lines("src/alias.py"))

    def test_a_report_cannot_point_the_checker_at_a_file_outside_the_repo(self):
        (self.tmp / "secret.py").write_text("a\nb\nc\n")
        self.write("src/ok.py", "x = 1\n")
        (self.root / "leak.py").symlink_to(self.tmp / "secret.py")
        report = self.tmp / "report.md"
        report.write_text("# r\n")
        check = rusty.ReportCheck(self.root, report)
        self.assertIsNone(check.resolve("../secret.py"))
        self.assertIsNone(check.resolve(str(self.tmp / "secret.py")))
        self.assertIsNone(check.resolve("leak.py"))
        self.assertEqual(self.root / "src/ok.py", check.resolve("src/ok.py"))
        self.assertEqual(self.root / "src/ok.py", check.resolve("ok.py"))


class SplitLineTest(RepoCase):
    def test_a_call_split_over_two_lines_is_still_a_site(self):
        self.seed_all()
        self.write("Cargo.toml", '[package]\nname = "x"\nedition = "2024"\nrust-version = "1.100"\n')
        self.write("src/lib.rs", "pub struct T;\nimpl T {\n    pub fn check(v: Option<u8>) {\n"
                                 "        assert!(matches!(v, Some(_)));\n        assert!(\n"
                                 "            matches!(v, Some(1) | Some(2)),\n"
                                 '            "split by the formatter"\n        );\n    }\n}\n')
        hit = self.feature(self.survey("--lang", "rust"), "rust", "rust.assert-matches")
        self.assertEqual(2, len(hit["sites"]) if isinstance(hit["sites"], list) else hit["sites"])


class ReleaseDateTest(RepoCase):
    def test_python_shows_the_day_of_the_patch_release_not_of_the_line(self):
        self.seed_all()
        latest = rusty.Releases(rusty.Web(self.cache, offline=True)).latest("python")
        self.assertEqual("3.15.3", latest["full"])
        self.assertEqual("2026-12-08", latest["date"])
        self.assertEqual("2026-10-09", latest["line_date"])

    def test_a_failed_fetch_is_tried_once_more(self):
        calls = []
        real_fetch, real_wait = rusty.Web._fetch, rusty.RETRY_WAIT
        rusty.RETRY_WAIT = 0
        rusty.Web._fetch = staticmethod(
            lambda url: calls.append(url) or ((None, "HTTP 503") if len(calls) == 1 else ("notes", None)))
        self.addCleanup(setattr, rusty.Web, "_fetch", staticmethod(real_fetch))
        self.addCleanup(setattr, rusty, "RETRY_WAIT", real_wait)
        web = rusty.Web(self.cache)
        self.assertEqual("notes", web.get("https://example.invalid/notes"))
        self.assertEqual(2, len(calls))
        self.assertEqual("live", web.log[-1][1])


class ReleaseDueTest(unittest.TestCase):
    def test_warns_when_the_newest_known_release_is_a_cycle_old(self):
        due = rusty.Survey.release_due
        ruby = {"full": "4.0.10", "date": "2026-11-20", "line_date": "2025-12-25"}
        self.assertIn("a newer release may be out", due("ruby", ruby, "2026-12-27"))
        self.assertIn("ruby-lang.org", due("ruby", ruby, "2026-12-27"))
        self.assertIsNone(due("ruby", ruby, "2026-06-01"))
        self.assertIsNone(due("rust", {"full": "1.101.0", "date": "2026-12-22"}, "2026-12-27"))
        self.assertIsNotNone(due("rust", {"full": "1.101.0", "date": "2026-12-22"}, "2027-02-01"))
        self.assertIsNone(due("java", {"full": "27", "date": None}, "2026-12-27"))
        self.assertIsNone(due("rust", None, "2026-12-27"))


class TodoLanguagesTest(RepoCase):
    def test_ruby_and_cpp_are_detected_but_not_analysed(self):
        self.seed_all()
        self.write(".ruby-version", "3.2.2\n")
        self.write("Gemfile", 'source "https://rubygems.org"\nruby "3.2.2"\n')
        self.write("lib/a.rb", "puts 1\n")
        self.write("CMakeLists.txt", "set(CMAKE_CXX_STANDARD 14)\n")
        self.write("src/a.cpp", "int main() {}\n")
        data = self.survey()
        self.assertEqual(1, len(data["languages"]["cpp"]["pins"]))
        for lang, floor in (("ruby", [3, 2]), ("cpp", [14])):
            entry = data["languages"][lang]
            self.assertFalse(entry["supported"])
            self.assertNotIn("scan", entry)
            self.assertEqual(floor, entry["standing"]["floor"])
        text = self.run_script("survey", str(self.root))
        self.assertEqual(2, text.count("**Not analysed yet.**"))


if __name__ == "__main__":
    unittest.main()
