# Run log (rusty, java-polyglot-monolith, with_skill)

Repo: /private/tmp/claude-501/s/907979845696/scratchpad/runs/java-with/orders-service

## Clock (PST, 2026-12-27)
- 08:20:49 run started
- 08:21:33 scratch copy made, building started
- 08:22:18 harnesses built
- 08:22 - 08:25 first timing run (M-1, M-3 complete; M-2 harness failed with connection reset and its second process hung)
- 08:25:28 - 08:25:52 M-2 rerun with a fixed harness
- 08:26 - 08:27:16 M-3 repeated (3 rounds)
- 08:27:38 behaviour comparisons done; building and timing ended (about 6 minutes)
- 08:28:06 scratch copy deleted
- 08:28:13 hung first-attempt background task stopped (TaskStop, my own task; one hung PID also killed at 08:25)

## Commands
- Read SKILL.md, references/java.md, anchors.md, report-template.md, todo-languages.md
- git status / git log (not a git repo), find, cat of all repo files, uptime
- python3 <skill-dir>/scripts/rusty.py survey <repo>
- /usr/libexec/java_home -V; ls ~/.asdf/installs/java; java -version for Homebrew JDKs
- python3 <skill-dir>/scripts/rusty.py scratch <repo>
- In the scratch copy: javac -Xlint:all --release 11/27; mvn -q -DskipTests package; java -jar (failed: no main manifest attribute); mvn dependency:tree
- In the scratch copy: trial patches (python3 -I edits), javac of harnesses, java HexBench / IndexBench / SupplierBench / Same, java Behave.java
- Maven ran against the user's ~/.m2 and may have added plugin or dependency files there
- kill <hung SupplierBench pid>; rm -rf <scratch copy>
- cp of the report to the outputs folder

## URLs fetched
By the survey script:
- https://api.adoptium.net/v3/info/available_releases (live)
- https://openjdk.org/projects/jdk/12/ through /27/ (from the 12-hour cache)
- https://endoflife.date/api/ruby.json (live)
- https://www.ruby-lang.org/en/downloads/releases/ (live)
By curl:
- https://openjdk.org/projects/jdk/27/
- https://openjdk.org/projects/jdk/25/
- https://endoflife.date/api/eclipse-temurin.json
- https://hub.docker.com/v2/repositories/library/maven/tags/3.9-eclipse-temurin-21
- https://hub.docker.com/v2/repositories/library/maven/tags/3.9-eclipse-temurin-25
Maven may have contacted its configured repository.

## Files created or changed in the repository
- docs/analysis/ANALYSIS_Language_Version.md (created)
