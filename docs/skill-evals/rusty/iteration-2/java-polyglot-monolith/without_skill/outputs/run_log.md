# Run log

Repository: /private/tmp/claude-501/s/907979845696/scratchpad/runs/java-without/orders-service (not a git repository)
No skills were used or read. Scratch work: /private/tmp/claude-501/s/907979845696/scratchpad/bench

## Files created or changed in the repository

- created: docs/analysis/language-versions.md (and the docs/analysis directory). Nothing else.

## Commands

- git status / git log (failed: not a repository); find and cat of all 19 repository files
- which / -version for java, javac, ruby, c++; /usr/libexec/java_home -V; asdf list java, ruby, maven; docker info (no daemon)
- javac -Xlint of src/main/java with JDK 11, 25, 27, at native release and --release 11
- javac compile of rewrite sketches (--release 21 and 25)
- Bench.java (hex and HashMap timing) on JDK 21.0.2 and 25.0.1; first attempt failed on a zsh quoting error
- Vt.java (local HTTP server, fixed pool vs virtual threads) on JDK 21 and 25; many failed connections, result discarded
- H.java (Java 11 hex loop equality check)
- mvn package on a scratch copy of the repo with JDK 25, release 11 and then release 25; inspected the JAR manifest
- reconcile.rb and a tidied version on sample CSVs with Ruby 3.4.7; original with Ruby 4.0.10
- c++ -std=c++14/17/20/23 -Wall -Wextra on pricing.cpp; C++20 span variant
- grep for callers of the public methods and of the native library

## URLs fetched

- https://endoflife.date/api/java.json (404)
- https://endoflife.date/api/eclipse-temurin.json
- https://endoflife.date/api/ruby.json
- https://api.adoptium.net/v3/info/available_releases
- https://www.ruby-lang.org/en/downloads/releases/
- https://www.ruby-lang.org/en/downloads/branches/
- https://www.ruby-lang.org/en/news/
- https://www.ruby-lang.org/en/news/2026/12/25/ruby-4-1-0-released/
- https://openjdk.org/jeps/{390,400,421,444,491,519,522,523,525,533,534}
- https://openjdk.org/projects/jdk/26/ and /27/
- https://www.oracle.com/java/technologies/java-se-support-roadmap.html
- https://isocpp.org/std/status
- https://isocpp.org/blog
- https://en.wikipedia.org/w/api.php (C++26 extract; generic user agent)
- https://www.iso.org/standard/83626.html (403)
- https://repo1.maven.org/maven2/ (commons-codec 1.16.0 and jakarta.persistence-api 3.1.0 JARs)
- https://hub.docker.com/v2/repositories/library/ (tag checks: maven 3.9-eclipse-temurin-25, eclipse-temurin 25-jre)
- Maven may also have downloaded plugins during mvn package
