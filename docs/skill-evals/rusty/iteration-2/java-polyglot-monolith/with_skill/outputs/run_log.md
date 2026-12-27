# Run log

## Commands
- Read SKILL.md and references/{java,anchors,report-template}.md
- Read every file in the repo (cat -n); `git status` / `git log` (not a git repo)
- `which -a java javac mvn`, `java -version`, `/usr/libexec/java_home -V`, `asdf list java`, `uname -m`, `sysctl`, `uptime`
- `python3 <skill-dir>/scripts/rusty.py survey .`
- `python3 <skill-dir>/scripts/rusty.py scratch <repo>` (throwaway copy, deleted at the end)
- In the copy: `javac --release 11|21|25 -Xlint:all`; `jdeprscan --release 25`; `jdeps --jdk-internals`
- M-1: HexBench / AltBench (Temurin 21), patched Checksum compiled `--release 17`
- M-2: IndexBench, variants current / newHashMap / explicit capacity, 3 rounds, run twice (first attempt under load ~55)
- M-3: local stub `Server` on 127.0.0.1:18431 (started and stopped by me), SupplierBench for pool of 200 / virtual threads / sendAsync on 21, plus one pass on 25 and 11. First passes hit connection resets and port exhaustion; rerun with warm-up and -Dhttp.maxConnections=500
- Cmp.java: compared current and records/sealed/switch rewrite; checked toList sort and text block
- `mvn -o -B -q -Dmaven.compiler.release=11|25 package` in the copy; `java -jar` on the result
- grep/rg over the copy's sources; checked for jars under ~/.m2 (used commons-codec 1.16.0 and jakarta.persistence-api 3.1.0)

## URLs fetched
- https://api.adoptium.net/v3/info/available_releases
- https://endoflife.date/api/ruby.json (by the survey)
- https://endoflife.date/api/eclipse-temurin.json
- https://endoflife.date/api/oracle-jdk.json
- https://openjdk.org/jeps/{400,421,444,491,514,515,516,519,522,523,534}
- https://openjdk.org/projects/jdk/{12..27}/ (served from the survey's cache)
- https://hub.docker.com/v2/repositories/library/{maven/tags/3.9-eclipse-temurin-21,maven/tags/3.9-eclipse-temurin-25,eclipse-temurin/tags/25-jre}

## Files created or changed in the repository
- docs/analysis/ANALYSIS_Language_Version.md (created)

## Outside the repository
- /private/tmp/claude-501/s/907979845696/scratchpad/notes-jeps/ (downloaded JEP pages)
- ~/.cache/rusty/ (survey cache)
