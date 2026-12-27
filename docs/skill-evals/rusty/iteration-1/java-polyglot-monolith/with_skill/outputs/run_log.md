# Run log

## Commands

- Read `skills/rusty/SKILL.md`, `references/{java,anchors,report-template,todo-languages}.md`, `catalog/java.toml`, and grepped `scripts/rusty.py` for cache behavior
- `git status`, `git log` in the repo (not a git repository)
- `find . -type f | xargs wc -l`, `cat -n` of every file in the repo
- `python3 <skill-dir>/scripts/rusty.py survey .` (answered from cache)
- `python3 <skill-dir>/scripts/rusty.py survey . --cache-dir <scratchpad>/rusty-java-with/cache --notes-dir <scratchpad>/rusty-java-with/notes` (live lookups)
- `curl` for the URLs below, with `grep` and `python3 -I` to read them
- `grep -rnE "static void main|codec|synchronized" src pom.xml`
- A small `python3 -I` edit of the report's lint snippet; `cp` of the report to this folder

No build, test or benchmark was run.

## URLs fetched

By the survey (live):
- https://api.adoptium.net/v3/info/available_releases
- https://openjdk.org/projects/jdk/12/ through https://openjdk.org/projects/jdk/27/
- https://endoflife.date/api/ruby.json

By hand:
- https://endoflife.date/api/eclipse-temurin.json
- https://endoflife.date/api/oracle-jdk.json
- https://openjdk.org/jeps/400, /421, /444, /483, /491, /519
- https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/HexFormat.html, HashMap.html, concurrent/Executors.html, stream/Stream.html
- https://hub.docker.com/v2/repositories/library/eclipse-temurin/tags/21-jre, /25-jre
- https://hub.docker.com/v2/repositories/library/maven/tags/3.9-eclipse-temurin-21, /3.9-eclipse-temurin-25
- https://repo1.maven.org/maven2/ POMs for jakarta.persistence-api 3.1.0, junit-jupiter 5.10.2, commons-codec 1.16.0
- https://commons.apache.org/proper/commons-codec/apidocs/org/apache/commons/codec/binary/Hex.html

## Files created or changed in the repository

- Created: `docs/analysis/ANALYSIS_Language_Version.md`
