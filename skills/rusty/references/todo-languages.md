# Languages not covered yet: Ruby and C++

`/rusty` detects both, lists their version pins, and stops. In a report
they get one line each under **Coverage**:

> Ruby 3.2 (`.ruby-version:1`): detected, not covered by /rusty yet.

Do not write findings for them. The method needs a checked feature
catalog and a way to cost a bump; without those, a finding is a guess
that looks like a result.

## What works today

| | Ruby | C++ |
|---|---|---|
| Detected by | `*.rb`, `Gemfile`, `*.gemspec` | `*.cpp`, `*.cc`, `*.cxx`, `*.hpp`, `*.hh`, `*.hxx`, `CMakeLists.txt`, `meson.build` |
| Pins read | `.ruby-version`, `Gemfile` `ruby "..."`, gemspec `required_ruby_version`, `.tool-versions`, CI `ruby-version:`, `FROM ruby:` | `CMAKE_CXX_STANDARD`, `CXX_STANDARD`, `cxx_std_NN`, `-std=c++NN` in CMake, Meson and Makefiles |
| Latest release | fetched from `https://endoflife.date/api/ruby.json` and shown | not looked up |
| Catalog, scan, notes | none | none |

## How to add a language

1. **Pins.** Extend the language's method in `Pins` (`scripts/rusty.py`)
   until every way of stating the version is read with the right role.
2. **Latest and notes.** Add `_latest_<lang>` and `_notes_<lang>` to
   `Releases`, with the URLs in `URLS`.
3. **Catalog.** Write `catalog/<lang>.toml` (the fields are explained at
   the top of `catalog/rust.toml`). Give every entry an `evidence` string
   and teach `CatalogCheck` where to find it, so that
   `rusty.py verify-catalog` proves each `since`.
4. **Switch it on.** Set `"supported": True` in `LANGS`.
5. **Reference.** Write `references/<lang>.md`: the dials, what a bump
   costs, the lookups, the linter for `deep` mode, the traps.
6. **Tests and an eval case.** Add a test class in `tests/test_rusty.py`
   and a case under `evals/` with a small fixture repo.
7. **SKILL.md.** Move the language's row in the Languages table to
   "covered" and add it to the description.

## TODO: Ruby

- [ ] **Floor rule.** A gem's floor is `required_ruby_version` in the
  gemspec. An application's floor is `ruby "..."` in the `Gemfile`, else
  `.ruby-version`. Read `Gemfile.lock`'s `RUBY VERSION` block as the
  toolchain.
- [ ] **Notes source.** `NEWS.md` on the release branch, and
  `doc/NEWS/NEWS-<version>.md` for older releases, both under
  `https://raw.githubusercontent.com/ruby/ruby/`. Check the paths before
  wiring them in.
- [ ] **The feed runs behind.** On 2026-12-27 the endoflife.date feed
  still said 4.0.10 two days after Ruby 4.1.0 came out. The survey now
  warns when the newest release it knows is about a year old. For real
  coverage, read the release list at
  `https://www.ruby-lang.org/en/downloads/releases/` as well.
- [ ] **Release rhythm.** One release each 25 December; each gets about
  three years of support. The end-of-life dates are in the endoflife.date
  feed that is already fetched.
- [ ] **Linter for `deep`.** RuboCop with `AllCops: TargetRubyVersion`
  set to the floor and then to the latest: the `Style/*` cops are gated by
  it, like ruff's `UP` rules. `rubocop-performance` for the speed cops.
- [ ] **Catalog seeds.** Check every one against NEWS before it goes in:
  `filter_map` and `tally` (2.7); pattern matching, endless methods and
  `Hash#except` (3.0); the hash shorthand `{x:, y:}` and the anonymous
  block argument (3.1); `Data.define` for value objects and anonymous
  `*` / `**` forwarding (3.2); `Range#overlap?` (3.3); the `it` block
  parameter (3.4); `Set` as a core class.
- [ ] **Free gains.** YJIT by release (3.1 experimental, 3.2 production
  ready, faster in each release since) and the newer JIT work. It is
  opt-in (`--yjit`, `RUBY_YJIT_ENABLE`), so the finding is a deploy flag.
- [ ] **Breaks.** Keyword-argument separation (3.0), default gems that
  became bundled gems release by release (they need a `Gemfile` line),
  frozen string literal warnings (3.4), the `Hash#inspect` format change
  (3.4).
- [ ] **Traps.** Rails pins its own minimum Ruby; a Rails app's bump is
  bounded by its Rails version.

## TODO: C++

- [ ] **Two axes.** The *standard* (C++11, 14, 17, 20, 23, 26) is the
  floor. The *compilers* that must build the code are a second limit: a
  feature is usable only when the oldest compiler in CI implements it.
  The survey reads the first axis only.
- [ ] **More pins.** `set_property(... CXX_STANDARD ...)`, Bazel
  `--cxxopt=-std=`, MSVC `/std:c++NN`, `compile_flags.txt`,
  `.clang-tidy`, Conan and vcpkg settings, and the compiler versions in
  CI images.
- [ ] **Latest standard.** No JSON feed. The source is
  `https://isocpp.org/std/status`; read it by hand, or keep a small
  dated table in the catalog's `[meta]` and print its age.
- [ ] **Compiler support.** The tables at
  `https://en.cppreference.com/w/cpp/compiler_support` say which GCC,
  Clang and MSVC version has each feature. The catalog needs a
  `compilers = { gcc = "11", clang = "14", msvc = "19.30" }` field per
  entry, and the scan needs the compiler pins to compare against.
- [ ] **Linter for `deep`.** `clang-tidy` with `modernize-*` and
  `performance-*`. It needs `compile_commands.json`, which means a
  configured build.
- [ ] **Catalog seeds.** Check each against cppreference before it goes
  in: `std::string_view`, structured bindings, `std::optional`,
  `std::variant`, `if constexpr`, `std::filesystem` (17); `std::span`,
  ranges, concepts, `<=>`, `std::format`, `<bit>` (`std::popcount`,
  `std::bit_cast`), `std::jthread`, `constexpr` containers, designated
  initializers (20); `std::expected`, `std::print`, `std::flat_map`,
  deducing `this`, `std::mdspan`, `[[assume]]`, `std::unreachable`,
  `std::ranges::to` (23).
- [ ] **Old idioms to find.** `const std::string&` parameters that only
  read (`string_view`), pointer-plus-length pairs (`span`), `std::pair`
  or out-parameters for results (structured bindings, `expected`),
  `boost::optional` / `boost::variant` / `boost::filesystem`
  (`drops-dep`), `printf` and `ostringstream` formatting (`std::format`),
  hand-written `__builtin_popcount` (`<bit>`), SFINAE with `enable_if`
  (concepts).
- [ ] **Traps.** ABI: mixing standards across a library boundary. A
  standard bump can change the meaning of existing code (`<=>` rewriting
  comparisons, `u8` literals becoming `char8_t` in 20).
