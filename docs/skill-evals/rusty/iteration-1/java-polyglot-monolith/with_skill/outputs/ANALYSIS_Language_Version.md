# Language Version Analysis: orders-service

> Written by `/rusty`. Run `/rusty` again to refresh this file in place.

| | |
|---|---|
| Date | 2026-12-27 |
| Commit | not a git repo |
| Scope | whole repo |
| Mode | normal |
| Lookups | live on 2026-12-27 |
| Δ since last run | first run |

## TL;DR

Java code is written for 11 (`pom.xml:10`), the production image already runs it on 21, and the latest release is 27 (newest LTS 25). Fix the hottest frame first: `Checksum.hex` is 31% of intake CPU, and `HexFormat` (17) or the already declared `commons-codec` (today, on 11) replaces its per-byte `String.format` (**speed**). Then raise `release` to 21, which needs no production runtime change and lets the compiler check that every order event is handled (**safer**). The largest latency item is the 200-thread supplier pool (74% wall time, all threads blocked at peak): virtual threads fit it, but it is a concurrency change to decide on, not a mechanical edit. The bump is worth it: this is an application and nothing else depends on the JAR (`README.md:6-7`).

## Version standing

| Language | Floor | Built with | Latest stable | Gap | Floor end of life | Pins agree? |
|---|---|---|---|---|---|---|
| Java | 11 (`pom.xml:10`) | 11 (runs on 21) | 27 (newest LTS 25) | 16 releases | Temurin 11: 2032-01-31 | no: runtime 21, everything else 11 |
| Ruby (not covered) | 3.1.4 (`tools/reconcile/Gemfile:2`) | 3.1.4 | 4.0.10 (released 2025-12-25) | 3.1 to 4.0 | **2025-03-26, passed** | yes |
| C++ (not covered) | 14 (`native/pricing/CMakeLists.txt:3`) | not pinned | not looked up | unknown | not looked up | only one pin |

Sources: Java latest and LTS list from `https://api.adoptium.net/v3/info/available_releases`; Java end-of-life dates from `https://endoflife.date/api/eclipse-temurin.json` (Oracle's own premier support for 11 ended 2023-09-30, `.../oracle-jdk.json`); Ruby from `https://endoflife.date/api/ruby.json`.

### Pins

| Where | Says | Role |
|---|---|---|
| `pom.xml:10` | `maven.compiler.release` = 11 | floor |
| `.java-version:1` | 11 | toolchain |
| `.github/workflows/build.yml:11` | `java-version: '11'` | CI |
| `Dockerfile:1` | `maven:3.9-eclipse-temurin-11` | build image |
| `Dockerfile:6` | `eclipse-temurin:21-jre` | runtime image |
| `tools/reconcile/.ruby-version:1`, `Gemfile:2` | 3.1.4 | Ruby |
| `native/pricing/CMakeLists.txt:3` | `CMAKE_CXX_STANDARD 14` | C++ floor |

### Pin findings

- **Production runs a JVM that CI never uses.** CI (`build.yml:11`) and the build (`Dockerfile:1`) use 11; the service runs on 21 (`Dockerfile:6`). Behavior that differs between them, such as the default charset (UTF-8 since 18), is not exercised before release.
- **The floor is ten releases below the runtime.** Raising `release` to 21 changes nothing about what production runs.
- **The Ruby pin is past end of life** (2025-03-26). Ruby code is not analysed here, but the pin gets no security fixes.

---

## Java: ready now

### RN-1. Stop formatting each checksum byte with `String.format`

| | |
|---|---|
| Since | `commons-codec` `Hex.encodeHexString` since library 1.4; declared at `pom.xml:15-19` (floor 11: allowed) |
| Win | speed, less-code |
| Speed claim | reasoned: `String.format` parses the pattern and builds a formatter on each of the 32 calls per digest. The hot path is measured; the gain is not |
| Payoff | 3: "Speeds up a path that a benchmark or profile in the repo shows hot." |
| Cost | 1: "Mechanical. A linter autofix or a search-and-replace, no change in behavior, the floor stays where it is." |
| Sites | 1 real site in 1 file, of 1 pattern hit |
| Hot path | `Checksum.hex`, 31% CPU, once per order event (`docs/PERF.md:5,10`) |
| Lint | none |
| TODO | TODO-LANG-1 |

**Today** (`src/main/java/com/acme/orders/Checksum.java:19-25`):

```java
static String hex(byte[] bytes) {
    StringBuilder out = new StringBuilder();
    for (byte b : bytes) {
        out.append(String.format("%02x", b));
    }
    return out.toString();
}
```

**With the dependency already declared:**

```java
static String hex(byte[] bytes) {
    return org.apache.commons.codec.binary.Hex.encodeHexString(bytes);
}
```

Both give lower-case, two characters per byte. 31% is the ceiling of the gain, not the forecast. **If the bump to 21 (NB) can land soon, skip this and do NB-1**, which is the same size of edit with no dependency. No other source file imports `commons-codec`, so without RN-1 it is an unused dependency today.

### RN-2. Size the order index for its entry count

| | |
|---|---|
| Since | 1.2 (`HashMap(int)`); floor 11: allowed |
| Win | speed |
| Speed claim | documented mechanism, gain unmeasured: the `HashMap` docs say no rehash occurs when the initial capacity exceeds the entry count divided by the load factor (0.75) |
| Payoff | 2: "a speed gain that the release notes document but nobody measured here". Not 3: the frame is hot, but the resize happens only at some sizes |
| Cost | 1: "Mechanical ... no change in behavior, the floor stays where it is." |
| Sites | 1 real site of 1 hit |
| Hot path | `OrderIndex.rebuild`, 9% CPU (`docs/PERF.md:7`) |
| Lint | none |
| TODO | TODO-LANG-2 |

**Today** (`src/main/java/com/acme/orders/OrderIndex.java:14`):

```java
Map<Long, OrderEntity> fresh = new HashMap<>(orders.size());
```

**On 11:**

```java
Map<Long, OrderEntity> fresh = new HashMap<>((int) Math.ceil(orders.size() / 0.75));
```

The argument is a table capacity, not an entry count. The map still resizes once when the order count is above 75% of the next power of two (1,000 orders: yes; 600: no). After the bump, spell it `HashMap.newHashMap(orders.size())` (since 19).

### RN-3. Close the report file with try-with-resources, not `finalize()`

| | |
|---|---|
| Since | 7 (floor 11: allowed) |
| Win | safer |
| Payoff | 2: "Makes code shorter or safer ... across one core module." |
| Cost | 2: "changes behavior in an edge case that tests can pin" |
| Sites | 1 class (`Report`); no caller of it exists in this repo |
| Hot path | none (nightly) |
| Lint | `javac -Xlint:removal` on 18 and later |
| TODO | TODO-LANG-3 |

**Today** (`src/main/java/com/acme/orders/Report.java:29-32`):

```java
@Override
protected void finalize() throws Throwable {
    out.close();
}
```

**With `AutoCloseable`:**

```java
public class Report implements AutoCloseable {
    @Override
    public void close() throws IOException {
        out.close();
    }
}
// caller
try (Report report = new Report(path)) {
    report.write(orders);
}
```

The file handle is released only if and when the collector runs the finalizer. JEP 421 deprecates finalization for removal and names try-with-resources as the replacement. Any caller outside this repo must be changed too, or the file is never closed.

### RN-4. Name the charset

| | |
|---|---|
| Since | `FileWriter(String, Charset)` 11; `new String(byte[], Charset)` 1.6 (floor 11: allowed) |
| Win | safer |
| Payoff | 2, not the 3 of "wrong charset": production already defaults to UTF-8 on 21 |
| Cost | 2: "changes behavior in an edge case that tests can pin" |
| Sites | 2 real sites in 2 files (the pattern found 1; `SupplierClient.java:35` was found by reading) |
| Hot path | `SupplierClient.stockFor` (waiting, not CPU); no speed win |
| Lint | none in `javac` |
| TODO | TODO-LANG-4 |

**Today:**

```java
this.out = new FileWriter(path);                 // Report.java:12
return new String(body.readAllBytes());          // SupplierClient.java:35
```

**With the charset stated:**

```java
this.out = new FileWriter(path, StandardCharsets.UTF_8);
return new String(body.readAllBytes(), StandardCharsets.UTF_8);
```

These mean one thing on JDK 11 (platform charset) and another on 21 (UTF-8). If a supplier declares a non-UTF-8 charset in `Content-Type`, decode with that; check before assuming UTF-8.

### RN-5. Turn on compiler lint warnings

| | |
|---|---|
| Since | `javac -Xlint` (floor 11: allowed) |
| Win | safer, build |
| Payoff | 2: "Or tooling that catches a kind of mistake from now on" |
| Cost | 1: "Mechanical" |
| Sites | build-wide |
| Hot path | none |
| TODO | TODO-LANG-5 |

**Today:** `pom.xml` sets no compiler arguments.

**With** (add to `pom.xml`):

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-compiler-plugin</artifactId>
      <configuration>
        <showWarnings>true</showWarnings>
        <compilerArgs><arg>-Xlint:all</arg></compilerArgs>
      </configuration>
    </plugin>
  </plugins>
</build>
```

It reports the deprecated `new Integer(0)` (`Report.java:20`; replace with `int count = 0`) and, after the bump, `new URL(address)` (`SupplierClient.java:31`; replace with `URI.create(address).toURL()`, which rejects malformed input with a different exception).

## Java: needs a bump

### What the bump costs

- **Bump to:** `release` 21. It unlocks NB-1, NB-2 and virtual threads, is an LTS (Temurin support to 2031-09-30), and is what production already runs.
- **Pins to change:** `pom.xml:10`, `.java-version:1`, `.github/workflows/build.yml:11`, `Dockerfile:1` (to `maven:3.9-eclipse-temurin-21`; the tag exists). `Dockerfile:6` is already 21.
- **Who is cut off:** nobody. The service ships as its own container (`README.md:6-7`). Developers need JDK 21 locally.
- **Breaks or warns on the way:** nothing found that stops the build. Warnings: `new Integer(0)` (`Report.java:20`), `finalize()` (`Report.java:30`), `new URL(...)` (`SupplierClient.java:31`). CI's default charset becomes UTF-8, as production's already is (RN-4).
- **Dependencies:** `jakarta.persistence-api` 3.1.0, `junit-jupiter` 5.10.2 and `commons-codec` 1.16.0 are ordinary libraries with no need to change for this. No JPA provider is declared, although `OrderEntity.java:7` mentions Hibernate: check the version of whatever supplies it. Maven plugin versions are not pinned. None of this was built or run.
- **Verdict:** worth it. Raise the floor to 21; treat a runtime of 25 as a separate step (see "free with the upgrade").

### NB-1. `HexFormat` for the checksum

| | |
|---|---|
| Since | 17 (floor 11: needs the bump) |
| Win | speed, less-code, drops-dep |
| Speed claim | reasoned: no pattern parsing per byte. Confirm with the benchmark in Verification |
| Payoff | 3: "Speeds up a path that a benchmark or profile in the repo shows hot. Or removes a dependency from the build." |
| Cost | 2: "needs a floor bump that stays inside the project's support policy (an application...)" |
| Sites | 1 real site of 1 hit |
| Hot path | `Checksum.hex`, 31% CPU (`docs/PERF.md:5`) |
| Lint | none |
| TODO | TODO-LANG-7 |

**Today** (`Checksum.java:19-25`): the loop shown in RN-1.

**With `HexFormat`:**

```java
static String hex(byte[] bytes) {
    return java.util.HexFormat.of().formatHex(bytes);
}
```

Then delete `commons-codec` from `pom.xml:15-19`. Nothing else in the sources uses it, and the POMs of the other two direct dependencies do not bring it in.

### NB-2. Sealed events, records and a pattern `switch`

| | |
|---|---|
| Since | records 16, sealed 17, pattern `switch` 21 (floor 11: needs the bump) |
| Win | safer, less-code |
| Payoff | 3: "removes ... a panic path" |
| Cost | 2: "Needs judgment at each site, or changes behavior in an edge case that tests can pin." |
| Sites | 1 `instanceof` chain (3 branches, 3 casts) and 3 event classes in 2 files; new forms used 0 times |
| Hot path | none shown |
| Lint | the compiler: a missing case in a sealed `switch` is an error |
| TODO | TODO-LANG-8 |

**Today** (`EventHandler.java:6-17`, shortened):

```java
if (event instanceof OrderEvent.Placed) {
    OrderEvent.Placed placed = (OrderEvent.Placed) event;
    return "placed " + placed.orderId + " for " + placed.total;
} else if (event instanceof OrderEvent.Shipped) {
    ...
}
throw new IllegalArgumentException("unknown event " + event);
```

**With Java 21:**

```java
// OrderEvent.java
public sealed interface OrderEvent {
    long orderId();
    record Placed(long orderId, Money total) implements OrderEvent {}
    record Shipped(long orderId, String carrier) implements OrderEvent {}
    record Cancelled(long orderId, int reasonCode) implements OrderEvent {}
}

// EventHandler.java
return switch (event) {
    case OrderEvent.Placed p -> "placed " + p.orderId() + " for " + p.total();
    case OrderEvent.Shipped s -> "shipped " + s.orderId() + " with " + s.carrier();
    case OrderEvent.Cancelled c -> "cancelled " + c.orderId() + ": " + reason(c.reasonCode());
};
```

A new event type then fails the build instead of throwing in production. Edge cases to accept or pin: a `null` event throws `NullPointerException` instead of `IllegalArgumentException`; the records' constructors become public; events compare by value instead of identity. Keep `Money` as a class, or keep its `toString`, because it is part of the audit line. Sealing also stops any code outside this file from implementing `OrderEvent`; none in this repo does.

## Java: free with the upgrade

Production already runs 21, so it has the JVM gains up to 21 today; raising `release` adds none. A **runtime** of 25 (`Dockerfile:6`, no floor change needed) would bring:

| Gain | Needs | Source |
|---|---|---|
| Virtual threads no longer pin inside `synchronized` | runtime 24+ | JEP 491 |
| Compact object headers: JEP 519 reports SPECjbb2015 with 22% less heap and 8% less CPU in one setting | 25 with `-XX:+UseCompactObjectHeaders` at `Dockerfile:8` | JEP 519 |
| Ahead-of-time cache for start-up: JEP 483 reports 42% faster start for Spring PetClinic | 24+, plus a training run (an image build change) | JEP 483, 514, 515 |

Past the newest LTS: less G1 synchronization (26, JEP 522) and compact headers on by default (27, JEP 534). None of these figures was measured on this service.

---

## Decision points

### Virtual threads for supplier calls (TODO-LANG-9)

| | |
|---|---|
| Since | 21 (needs the bump) |
| Win | speed (throughput under load) |
| Speed claim | the blocked pool is measured; the gain from the change is reasoned |
| Payoff | 3: "Speeds up a path that a benchmark or profile in the repo shows hot." |
| Cost | 3: "a change in meaning that tests cannot easily pin (... thread scheduling ...)" |
| Sites | 1 (`SupplierClient.java:16`) |
| Hot path | `stockFor`, 74% wall; 200 threads blocked at peak, requests queue (`docs/PERF.md:6,10-12`) |

**Today:**

```java
private final ExecutorService pool = Executors.newFixedThreadPool(200);   // SupplierClient.java:16
...
pending.add(pool.submit(() -> fetch(url)));                               // SupplierClient.java:21
```

**With virtual threads and an explicit limit:**

```java
private final ExecutorService pool = Executors.newVirtualThreadPerTaskExecutor();
private final Semaphore inFlight = new Semaphore(MAX_SUPPLIER_CALLS);
...
pending.add(pool.submit(() -> {
    inFlight.acquire();
    try {
        return fetch(url);
    } finally {
        inFlight.release();
    }
}));
```

- **The 200 is also a limit on the suppliers.** Removing it without a semaphore sends them as many calls as arrive. JEP 444 says not to pool virtual threads and to limit concurrency with semaphores.
- It removes queueing for threads. It does not make a supplier answer sooner.
- Prefer a 25 runtime for this (JEP 491), especially with a JPA provider or other libraries that use `synchronized`.
- **Trigger:** already met by the profile. What is missing is a number for `MAX_SUPPLIER_CALLS` that the suppliers can take.

## Not worth it

- **`java.net.http.HttpClient`** (11, ready now): one site, payoff 1, cost 2. No dependency leaves, and error handling changes: `getInputStream()` throws on a 4xx or 5xx, while `HttpClient` returns the body, so an error page could be read as stock. Reconsider if you want HTTP/2.
- **`Money` as a record** (16): one class, payoff 1. `toString` would change from `Money{cents=..}` to `Money[cents=..]`, which alters the audit line (`EventHandler.java:9`), and `getCents()` becomes `cents()`.
- **`Stream.toList()`** (16): taste. It would be wrong at `OrderIndex.java:33`, because line 34 sorts the list in place and `toList()` is unmodifiable. Only `:26` is safe, if no caller changes the list.
- **Switch expression in `reason`** (14, `EventHandler.java:20-38`): one method over an `int`. Fine to do while editing the file for NB-2.
- **`getLast()`** (21, `OrderIndex.java:39`): one site; it also changes the exception on an empty list.
- **Text block for the report header** (15, `Report.java:16-18`): three lines, taste.
- **Records for `OrderEntity`:** JPA needs the no-arg constructor and setters.
- **Generational ZGC** (21): the service selects G1 (`Dockerfile:8`) and no pause problem is recorded.
- **Stream gatherers, scoped values, `var`, unnamed variables, `List.of`, `isBlank`, FFM:** no candidate sites.
- **Preview and incubator features** (structured concurrency, lazy constants, primitive patterns, Vector API): not final in 27. Structured concurrency is the one this code would want for `stockFor` once final.

## TODO checklist

- [ ] **TODO-LANG-1** Replace the `String.format` loop in `Checksum.hex` with `Hex.encodeHexString` (RN-1); skip if TODO-LANG-7 lands first
- [ ] **TODO-LANG-2** Size the map in `OrderIndex.rebuild` for its entry count (RN-2)
- [ ] **TODO-LANG-3** Make `Report` `AutoCloseable`, delete `finalize()`, update callers (RN-3)
- [ ] **TODO-LANG-4** State charsets at `Report.java:12` and `SupplierClient.java:35` (RN-4)
- [ ] **TODO-LANG-5** Turn on `-Xlint:all`; fix `new Integer(0)` and, after the bump, `new URL` (RN-5)
- [ ] **TODO-LANG-6** Raise `release`, `.java-version`, CI and the build image to 21 (bump block)
- [ ] **TODO-LANG-7** Use `HexFormat` in `Checksum.hex` and remove `commons-codec` (NB-1; after TODO-LANG-6)
- [ ] **TODO-LANG-8** Sealed `OrderEvent`, record events, pattern `switch` (NB-2; after TODO-LANG-6)
- [ ] **TODO-LANG-9** Decide the supplier concurrency limit, then move to virtual threads (decision point; after TODO-LANG-6)

### Superseded

None.

## Verification

This repo has no `src/test` folder, so `mvn verify` (`build.yml:12`) checks only that the code compiles. Write these tests before the edits:

| TODO | Proof of no harm | Proof of good |
|---|---|---|
| 1, 7 | `hex` of `{0x00, 0x0f, 0x7f, (byte) 0x80, (byte) 0xff}` is `000f7f80ff` | JMH benchmark of `Checksum.hex` on 32 bytes, before and after; then re-profile |
| 2 | `rebuild` keeps every order | allocation or JMH profile of `rebuild` at production order counts |
| 3, 4 | report output is byte-for-byte equal, including a non-ASCII customer name | file is closed after the try block |
| 5 | build passes | warnings listed, then gone |
| 6 | `mvn verify` on JDK 21, then a container smoke test | CI and production run the same release |
| 8 | pin the three `describe` lines before the change | adding a fourth record without a case fails to compile |
| 9 | load test with slow and failing suppliers | queue time and throughput before and after; supplier concurrency stays under the limit |

`jdeprscan --release 21 target/classes` and `jdeps --jdk-internals target/classes` after a build will confirm nothing was missed.

## Coverage

- **Scanned:** 8 Java files (all read), `pom.xml`, Dockerfile, CI, version files, `README.md`, `docs/PERF.md`.
- **Ruby** 3.1.4 (`tools/reconcile/.ruby-version:1`, `Gemfile:2`): detected, not covered by /rusty yet. The pin is past end of life.
- **C++** 14 (`native/pricing/CMakeLists.txt:3`): detected, not covered by /rusty yet.
- **Release notes:** the JEP lists for JDK 12 to 27 were fetched live. The catalog covers through 27.
- **Not done:** nothing was built, run or benchmarked. `deep` mode would add an OpenRewrite dry run, `jdeprscan` and `jdeps`.
- **Seen outside the scope of this audit:** no class in `src/main/java` has a `main` method and `pom.xml` configures no `Main-Class` or dependency packaging, yet `Dockerfile:8` runs `java -jar` on the plain JAR. As the files stand, the container would not start; check whether something is missing from this checkout.
- **Profile note:** 60% of CPU is listed as "JSON, logging, everything else" (`docs/PERF.md:8`), and no JSON or logging code is in this repo.

## Notes (human)
