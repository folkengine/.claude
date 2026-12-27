# Java

## Two dials: language level and runtime

| Dial | Where it is set | What it means |
|---|---|---|
| **Floor (language level)** | `maven.compiler.release` (or `source`), `<java.version>` in a Spring Boot pom, Gradle `options.release`, `sourceCompatibility`, or a Gradle toolchain `languageVersion` with no `release` | What `javac` accepts and what class-file version comes out. This gates language features and which JDK APIs compile. |
| **Runtime** | the container image (`FROM eclipse-temurin:21`), `.java-version`, `.sdkmanrc`, `system.properties`, CI `java-version:` | The JVM that runs the code. It may be newer than the language level. |

- The gap between the two dials is the first thing to report. Code
  compiled for 11 and run on 21 already gets 21's collector and JIT, and
  is one config line away from ten years of language features.
- `target` alone (without `release`) does not stop the code from calling
  newer JDK APIs. Prefer `release`; mention it when only `source` and
  `target` are set.
- Multi-module builds: the root pom or the convention plugin rules. A
  module that overrides the level is a remark.

## LTS and the target of a bump

- A feature release ships every six months and gets six months of
  updates. An **LTS** release (the lookup lists them: 8, 11, 17, 21, 25,
  and so on) gets years.
- Recommend the **newest LTS** as the bump target unless the project
  already tracks every feature release. The survey marks features newer
  than the newest LTS as `bump-past-lts`: list them apart, as "what the
  next LTS will bring".
- **Preview, incubator and experimental features are not findings.** They
  need `--enable-preview` or an incubator module and can change in the
  next release. The saved JEP list marks them. One line under "Not worth
  it", naming the ones this code would want once they are final.

## What a bump costs

- **Framework minimums.** Spring Boot 3 needs 17 and moves `javax.*` to
  `jakarta.*`. Check what the frameworks in the pom need, and what the
  newest version of each supports.
- **Build tools and bytecode tools.** Each Gradle version supports JDKs
  up to some release. Lombok, ASM, ByteBuddy, JaCoCo, Mockito's inline
  mock maker and annotation processors all read class files and lag new
  releases. Name the ones in the build and say they need a check.
- **Removed and encapsulated APIs:** the survey's "Breaks or warns" list
  (the Java EE modules gone in 11, Nashorn gone in 15, internals sealed
  in 17, the Security Manager disabled in 24, final-field reflection
  warning from 26). Name `jdeprscan --release N` and
  `jdeps --jdk-internals` in Verification.
- **Default charset** is UTF-8 from 18: code that leaned on the platform
  charset changes behavior on Windows.
- **A library's users.** A JAR compiled with `--release 21` does not load
  on 17. For a published library the bump cuts users off; a multi-release
  JAR is the way to use new APIs without it. Cost 3 by the anchors.
- **Runtime without language level:** a newer JVM under unchanged
  bytecode delivers the "free with the upgrade" gains and risks only the
  removed-API list. Keep it apart from raising `release`.

## Lookups

| What | Where |
|---|---|
| Latest feature release and LTS list | `https://api.adoptium.net/v3/info/available_releases` |
| What each release holds | `https://openjdk.org/projects/jdk/<N>/` (the JEP list) |
| One feature in full | `https://openjdk.org/jeps/<number>` |
| When an API arrived | the `Since:` line in its javadoc under `https://docs.oracle.com/en/java/javase/<N>/docs/api/` |

Many library additions have no JEP (`Stream.toList()`, `String.isBlank()`,
`HashMap.newHashMap()`). The JEP list will not show them: the catalog and
the javadoc `Since:` line do.

## Reading the notes for this repo

- **Language JEPs** (records, sealed types, pattern matching, switch
  expressions, text blocks, unnamed variables, flexible constructors):
  `less-code` and `safer`. Their win grows with how much the code models
  data with plain classes and `instanceof` chains.
- **Runtime JEPs** (ZGC, generational Shenandoah, G1 changes, compact
  object headers, the AOT cache, virtual-thread scheduling): `speed`,
  no code change, delivered by the runtime dial. Quote the JEP's own
  numbers; do not bring any from memory.
- **Concurrency:** virtual threads pay for blocking I/O at scale, not
  for CPU work. Find what the thread pools actually run before
  recommending them.
- **Native and off-heap code:** the Foreign Function and Memory API
  replaces JNI glue, JNA and `Unsafe`. That is a Decision point.
- **Recompiling is itself a gain** in a few cases: string `+` compiles to
  `invokedynamic` from level 9, which is faster than the `StringBuilder`
  chains older levels emit.

## Measuring

Timing Java by hand is rough: the JIT needs warm-up, and a loop whose
result is not used can be removed. Say so next to the numbers, and trust
only large differences (2 times or more).

- **The repo has JMH benchmarks:** run the one that covers the site,
  before and after. Those numbers are the good kind.
- **No JMH:** write one small class in the copy with a `main` that calls
  the real method (copy the class next to it, or put the compiled
  classes on the class path), runs a warm-up of some seconds, then times
  several passes with `System.nanoTime()` and adds every result into a
  value that it prints. Run it with `java <File>.java` or
  `javac` + `java`. Label the result "rough, no JMH".
- **Which JDK:** list what is installed (`/usr/libexec/java_home -V` on
  macOS, `ls /usr/lib/jvm`, `sdk list java`) and time on the runtime
  version the service really uses when it is there. Write the JDK
  version in the Measurements setup line. Do not install a JDK.
- A feature above the language level is timed in a harness compiled for
  the newer level. That shows what the bump would buy; the finding stays
  in `needs a bump`.
- **Do not run the project's own build to measure** unless it is quick
  and offline: Maven and Gradle download plugins. A single-class harness
  needs no build tool.
- **Same answers:** compare old and new over many inputs in the same
  harness, with empty arrays, zero, negative values and the largest
  value included.

## `deep` mode

There is no cheap exact linter. With the user's go-ahead (these download
plugins and write under `target/` or `build/`):

```bash
mvn -q org.openrewrite.maven:rewrite-maven-plugin:dryRun \
  -Drewrite.recipeArtifactCoordinates=org.openrewrite.recipe:rewrite-migrate-java:RELEASE \
  -Drewrite.activeRecipes=org.openrewrite.java.migrate.UpgradeToJava21
jdeprscan --release <N> <jar or class dir>     # uses of deprecated JDK APIs
jdeps --jdk-internals <jar or class dir>       # uses of sealed-off internals
```

Read the dry-run patch for exact site counts; never apply it. Without a
go-ahead, stay with the survey and say under Coverage what `deep` would
add.

## Traps

- **Records are not beans.** No setters, no no-arg constructor, final,
  cannot extend a class, accessors are `x()` not `getX()`. JPA entities,
  classes bound by frameworks that need setters, and classes with
  subclasses do not qualify. DTOs, keys, events and value objects do.
- **`Stream.toList()` returns an unmodifiable list.**
  `collect(Collectors.toList())` returned an `ArrayList` in practice.
  Every site whose result is later sorted, added to, or handed to code
  that does so will throw. Open each site.
- **`List.of` rejects nulls** and throws on `contains(null)`.
- **Virtual threads:** before 24 a virtual thread blocked inside
  `synchronized` pins its carrier. Heavy `ThreadLocal` use and thread
  pools sized as a concurrency limit both need rework first.
- **`reversed()` is a view**, and `getFirst()` throws on an empty
  collection where `stream().findFirst()` gave an empty `Optional`.
- **Pattern `switch` order matters:** a broader pattern before a narrower
  one is a compile error, and `null` needs its own case.
- **Text blocks** strip incidental indentation and trailing spaces, and
  end with a newline unless the closing quotes sit on the last line.
- **`var`, unnamed variables and module imports are taste.** Bundle or
  drop them.
- **Lombok goes only when every annotation goes.** Records replace
  `@Value` and most `@Data`; `@Builder`, `@Slf4j` and the rest remain.
