# Language Version Analysis: orders-service

> Written by `/rusty`. Run `/rusty` again to refresh this file in place.

| | |
|---|---|
| Date | 2026-12-27 |
| Commit | not a git repo |
| Scope | whole repo (Java analysed; Ruby and C++ pins only) |
| Mode | normal; three speed findings timed in a throwaway copy, on a busy machine |
| Lookups | Adoptium releases, endoflife.date (Ruby, Temurin) and ruby-lang.org live on 2026-12-27; openjdk.org JEP lists 12 to 27 from cache (under 12 hours old); JDK 25 and 27 GA dates from openjdk.org, live |
| Δ since last run | first run |

## TL;DR

Java is written for **11** while the production container already runs **21**; the latest release is **27** and the newest LTS is **25**. Raise the floor to 21: nobody is cut off, and it unlocks the two profiled hot spots. `HexFormat` cut `Checksum.hex` from 8445 ns to 36 ns per 32-byte digest (speed; harness on JDK 21, Apple M1), and virtual threads took 1000 supplier calls from 544 ms to 158 ms (speed; fastest pass against a local 100 ms stub on a loaded machine, with no concurrency limit). `Report` can drop its `finalize()` today (safer). Separately, the Ruby script's floor, 3.1.4, has been end of life since 2025-03-26.

## Version standing

| Language | Floor | Built with | Latest stable | Gap | Floor end of life | Pins agree? |
|---|---|---|---|---|---|---|
| Java | 11 (`pom.xml:10`) | 11 (runs on 21) | 27 (GA 2026-09-15); newest LTS 25 (GA 2025-09-16) | 16 releases | 2032-01-31 (Temurin builds) | no |
| Ruby | 3.1.4 (`tools/reconcile/Gemfile:2`) | 3.1.4 | 4.1.0 (2026-12-25) | 3.1 to 4.1 | 2025-03-26, **past** | yes |
| C++ | 14 (`native/pricing/CMakeLists.txt:3`) | not stated | not looked up | unknown | n/a | one pin |

Sources: Java from `api.adoptium.net/v3/info/available_releases` and `openjdk.org/projects/jdk/<N>/`; end of life from `endoflife.date/api/eclipse-temurin.json`; Ruby from `ruby-lang.org/en/downloads/releases/`.

### Pins

| Where | Says | Role |
|---|---|---|
| `pom.xml:10` | `maven.compiler.release` 11 | floor |
| `.java-version:1` | 11 | developer JDK |
| `.github/workflows/build.yml:11` | `java-version: '11'` | CI |
| `Dockerfile:1` | `maven:3.9-eclipse-temurin-11` | build image |
| `Dockerfile:6` | `eclipse-temurin:21-jre` | **runtime** |
| `tools/reconcile/.ruby-version:1`, `Gemfile:2` | 3.1.4 | Ruby |
| `native/pricing/CMakeLists.txt:3` | `CMAKE_CXX_STANDARD 14` | C++ floor |

### Pin findings

1. **CI never tests the runtime that production uses.** CI and the image build use 11 (`build.yml:11`, `Dockerfile:1`); the service runs on 21 (`Dockerfile:6`).
2. **The language level is ten releases behind the runtime** (11 against 21). `README.md:6-7` says the container is the deployment and nothing else depends on the JAR, so the floor can follow the runtime.

---

## Java: ready now

The floor (11) already allows these. Also checked: collection factories, string helpers, `Files.readString`, `java.net.http.HttpClient` (see Not worth it).

### RN-1. try-with-resources: `Report` stops relying on `finalize()`

**Since** 7 (explicit `FileWriter` charset: 11) · **Win** safer · **Payoff** 3 · **Cost** 2 · **Sites** 1 of 1 · **Lint** `javac -Xlint:removal` on JDK 27 · **TODO-LANG-4**

**Today** (`src/main/java/com/acme/orders/Report.java:11`, `:29`):

```java
public Report(String path) throws IOException {
    this.out = new FileWriter(path);
}
...
@Override
protected void finalize() throws Throwable {
    out.close();
}
```

**With try-with-resources** (not compiled or run in this audit):

```java
public class Report implements AutoCloseable {
    ...
    public Report(String path) throws IOException {
        this.out = new FileWriter(path, StandardCharsets.UTF_8);
    }
    ...
    @Override
    public void close() throws IOException {
        out.close();
    }
}
// caller:
try (Report report = new Report(path)) {
    report.write(orders);
}
```

The file is closed only when the collector gets around to it, if ever. Finalization is deprecated for removal (JEP 421, JDK 18). No caller of `Report` is in this repo, so check whoever constructs it. The explicit charset changes nothing on the 21 runtime (UTF-8 is the default from 18); it makes a build or test run on 11 write the same bytes.

### RN-2. `javac -Xlint:all`: deprecated calls

**Since** 9 · **Win** safer · **Payoff** 1 · **Cost** 1 · **Sites** 1 · **Lint** `-Xlint:all` · **TODO-LANG-5**

`Report.java:20` has `Integer count = new Integer(0);`, boxed again on every `count + 1`. Make it `int count = 0;`. On JDK 11 `javac -Xlint:all --release 11` reports two warnings, this one and `finalize()`:

```text
Report.java:20: warning: [deprecation] Integer(int) in Integer has been deprecated
Report.java:30: warning: [deprecation] finalize() in Object has been deprecated
```

## Java: needs a bump

### What the bump costs

- **Bump to:** 21. It unlocks everything below and is what production already runs.
- **Pins to change:** `pom.xml:10`, `.java-version:1`, `.github/workflows/build.yml:11`, `Dockerfile:1` (to `maven:3.9-eclipse-temurin-21`; the tag exists on Docker Hub). `Dockerfile:6` stays.
- **Who is cut off:** nobody (application). Developers need a JDK 21 installed.
- **Breaks or warns on the way:** nothing breaks to compile; the unchanged sources compiled with `--release 27`. New warnings: `finalize()` marked for removal (`Report.java:30`), `new URL(String)` deprecated since 20 (`SupplierClient.java:31`). The replacement `URI.create(address).toURL()` is **stricter**: a URL with a space, which `new URL` accepts, throws `IllegalArgumentException`. Check the supplier URLs before changing it.
- **Dependencies:** `commons-codec` 1.16.0 and `jakarta.persistence-api` 3.1.0 were on the class path of the JDK 21 trial builds. No tests exist, so JUnit was not exercised. `OrderEntity.java:7` mentions Hibernate, which is not in `pom.xml`: whatever supplies it was not checked.
- **Verdict:** worth it.

### NB-1. `HexFormat`: the checksum hot path

**Since** 17 (floor 11: needs the bump) · **Win** speed, less-code · **Payoff** 3 · **Cost** 2 · **Sites** 1 of 1 · **Lint** none · **TODO-LANG-2**

**Speed** measured (M-1): 8445 ns → 36 ns per 32-byte digest; `Checksum.of` on a 256-character payload 8882 ns → 243 ns (fastest passes, JDK 21) · **Hot path** `docs/PERF.md`: 31% of intake CPU, once per order event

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

**With `HexFormat`** (add `import java.util.HexFormat;`):

```java
static String hex(byte[] bytes) {
    return HexFormat.of().formatHex(bytes);
}
```

`String.format` parses its pattern once per byte. Output was identical in the comparison in M-1.

**If the bump has to wait:** `org.apache.commons.codec.binary.Hex.encodeHexString(bytes)` works on 11 today, gave the same output and measured 39 ns (M-1). `commons-codec` is already in `pom.xml:16`. After moving to `HexFormat`, delete that dependency: nothing in `src/` imports it.

### NB-2. Sealed interface, records and pattern `switch` for order events

**Since** records 16, sealed 17, pattern switch 21, switch expressions 14 (floor 11: needs the bump) · **Win** safer, less-code · **Payoff** 2 · **Cost** 2 · **Sites** 3 event classes, 3 `instanceof` casts, 1 old `switch` · **Lint** none · **TODO-LANG-3**

**Today** (`EventHandler.java:7-17`; the classes are at `OrderEvent.java:7-47`):

```java
if (event instanceof OrderEvent.Placed) {
    OrderEvent.Placed placed = (OrderEvent.Placed) event;
    return "placed " + placed.orderId + " for " + placed.total;
} else if (event instanceof OrderEvent.Shipped) {
...
throw new IllegalArgumentException("unknown event " + event);
```

**With all four** (the code that was compiled and compared):

```java
public sealed interface OrderEvent {
    long orderId();
    record Placed(long orderId, Money total) implements OrderEvent { }
    record Shipped(long orderId, String carrier) implements OrderEvent { }
    record Cancelled(long orderId, int reasonCode) implements OrderEvent { }
}
```

```java
public String describe(OrderEvent event) {
    return switch (event) {
        case OrderEvent.Placed p -> "placed " + p.orderId() + " for " + p.total();
        case OrderEvent.Shipped s -> "shipped " + s.orderId() + " with " + s.carrier();
        case OrderEvent.Cancelled c -> "cancelled " + c.orderId() + ": " + reason(c.reasonCode());
        case null -> throw new IllegalArgumentException("unknown event " + event);
    };
}

String reason(int code) {
    return switch (code) {
        case 1 -> "customer request";
        case 2 -> "payment failed";
        case 3, 4 -> "out of stock";
        default -> "other";
    };
}
```

A new event type that `describe` forgets becomes a compile error instead of a runtime `IllegalArgumentException`. Keep `case null`: without it a null event throws `NullPointerException` instead. Old and new printed the same lines for six events (null included) and nine reason codes (`diff` reported `identical: 7 lines`). Two differences that run does not show: records compare by value where the classes compared by identity, and their constructors become public. Leave `Money` a class (see Not worth it).

## Java: free with the upgrade

Production already runs 21, so the runtime gains up to 21 are in place there. These need a newer **runtime** (`Dockerfile:6`), not a new floor:

| Since | Gain | Note for this service |
|---|---|---|
| 24 | Virtual threads no longer pin inside `synchronized` (JEP 491) | Relevant to DP-1 |
| 24, 25 | Ahead-of-time class loading and method profiles (JEP 483, 514, 515) | Needs a training run in the image build |
| 25 | Compact object headers (JEP 519), flag `-XX:+UseCompactObjectHeaders` | Not measured here |

25 is the LTS to move the runtime to. 27 is not an LTS (Temurin end of life 2027-03-09).

---

## Decision points

### DP-1. Virtual threads in `SupplierClient`

**Since** 21 (floor 11: needs the bump) · **Win** speed · **Payoff** 3 · **Cost** 3 (changes thread scheduling and removes a concurrency limit) · **Sites** 1 of 1 · **TODO-LANG-6**

**Speed** measured (M-2): 1000 calls 544 ms → 158 ms; 100 calls 109 ms → 112 ms, no gain (fastest passes, 100 ms local stub, load about 45) · **Hot path** `docs/PERF.md`: 74% of wall time blocked, all 200 pool threads busy at peak, requests queue

**Trigger: already met** by that profile. The decision is what limits calls to a supplier once the pool no longer does.

```java
// SupplierClient.java:16, today
private final ExecutorService pool = Executors.newFixedThreadPool(200);
// timed
private final ExecutorService pool = Executors.newVirtualThreadPerTaskExecutor();
```

- The gain appears only above 200 calls in flight. The figure comes from removing the cap against a stub that never slows down; real suppliers may throttle.
- If a supplier needs a cap, add a `Semaphore` per supplier around `fetch`. That variant was not timed.
- The JDK 21 run printed no pinned-thread traces, over plain HTTP to `127.0.0.1`. HTTPS and DNS lookups were not exercised; load-test those on 21, or run on 25.

## Not worth it

- **`HashMap.newHashMap` in `OrderIndex.rebuild` (`:14`, 19):** it sits on a 9% frame, but M-3 showed no gain above the noise. Fastest pass at 50,000 orders: 0.444 ms old, 0.375 ms new, while the old code's own fastest passes ranged from 0.444 to 1.031 ms. Re-measure on a quiet machine before deciding.
- **`Money` to a record (`Money.java`, 16):** one class, and it would change the audit log. A record prints `Money[cents=1250, currency=EUR]`; `EventHandler` today writes `Money{cents=1250, currency=EUR}`. Callers would also need `cents()` for `getCents()`.
- **`OrderEntity` to a record:** not possible; JPA needs the no-arg constructor and setters.
- **`Stream.toList()` (16):** 1 of 2 sites qualifies (`OrderIndex.java:26`). At `:33` the list is sorted at `:34`, and `toList().sort` throws `UnsupportedOperationException`.
- **`java.net.http.HttpClient` (11):** no dependency to drop, and by default it returns a 404 body or a 302 as a normal reply, where the current code throws `FileNotFoundException` for a 404. An error page would be read as a stock answer. If adopted, check the status code and set the redirect policy.
- **`getLast()` (`OrderIndex.java:39`, 21):** one site, taste; the exception on an empty list changes type.
- **Text block (`Report.java:16`, 15), `var`, unnamed variables:** taste.
- **Structured concurrency, primitive patterns, lazy constants, Vector API:** preview or incubator in 27.

## Seen on the way

1. **The container cannot start from this source** (`Dockerfile:8`). `mvn -q -DskipTests package` succeeds, then `java -jar` on the result prints `no main manifest attribute`. There is no `main` method in `src/`, and the JAR does not bundle its dependencies. If part of the source or build lives elsewhere, ignore this.
2. **No tests** (`pom.xml:25-30`, `.github/workflows/build.yml:12`). JUnit is declared, `src/test` does not exist, so `mvn verify` checks only that the code compiles.

## TODO checklist

- [ ] **TODO-LANG-1** Raise the floor to 21: `pom.xml:10`, `.java-version:1`, `build.yml:11`, `Dockerfile:1` (needed by 2, 3, 6)
- [ ] **TODO-LANG-2** `Checksum.hex` to `HexFormat`; then remove `commons-codec` from `pom.xml` (NB-1)
- [ ] **TODO-LANG-3** Sealed `OrderEvent` with records, pattern and expression switches (NB-2)
- [ ] **TODO-LANG-4** Make `Report` `AutoCloseable`, delete `finalize()`, name the charset (RN-1)
- [ ] **TODO-LANG-5** Turn on `-Xlint:all`; replace `new Integer(0)` (RN-2)
- [ ] **TODO-LANG-6** Decide the supplier concurrency limit, then use virtual threads (DP-1)

### Superseded

None.

## Verification

- **All:** `mvn verify` and `javac -Xlint:all`. It runs no tests today, so add tests for `Checksum.of`, `EventHandler.describe` and `Report` before changing them.
- **TODO-LANG-1:** build the image and let CI pass on 21.
- **TODO-LANG-2:** assert a known SHA-256 hex string; re-run the async-profiler session from `docs/PERF.md` and compare the `Checksum.hex` share.
- **TODO-LANG-3:** pin the audit lines, null included, before the rewrite.
- **TODO-LANG-4:** test that the file is complete after `close()`.
- **TODO-LANG-6:** load-test against a supplier stub with real latency and HTTPS; watch supplier error rates and `-Djdk.tracePinnedThreads=short` on 21.

## Measurements

Apple M1, 8 cores, macOS 27.2.1; Temurin 21.0.12 and Zulu 11.0.21; `-XX:+UseG1GC`. Throwaway copy of the repo (not a git repo), since deleted. No JMH: rough harnesses that call the real classes. Other processes loaded the machine (1-minute load from about 4 to 52), so fastest passes are quoted.

### M-1. `Checksum.hex` and `Checksum.of` (for NB-1)

- **Harness:** `HexBench`, 1024 random 32-byte arrays; 3 warm-up and 7 timed passes of 200,000 calls
- **Command:** `java -XX:+UseG1GC -Xms512m -Xmx512m -cp out/<variant>:<deps> com.acme.orders.HexBench <label>`
- **Result:** hex 8445 ns → 36 ns on 21 (commons-codec on 11: 9059 ns → 39 ns)
- **Same answers:** one digest over 100,000 random arrays of 0 to 199 bytes, all 256 byte values and the empty array; identical for all five variants

```diff
-        StringBuilder out = new StringBuilder();
-        for (byte b : bytes) {
-            out.append(String.format("%02x", b));
-        }
-        return out.toString();
+        return HexFormat.of().formatHex(bytes);
```

```text
old-11 java 11.0.21: hex(32 bytes) median 9870 ns (min 9059 max 27559); of(256 chars) median 11182 ns (min 10399 max 26362)
codec-11 java 11.0.21: hex(32 bytes) median 41 ns (min 39 max 70); of(256 chars) median 1525 ns (min 1464 max 1579)
old-21 java 21.0.12: hex(32 bytes) median 8719 ns (min 8445 max 17031); of(256 chars) median 9842 ns (min 8882 max 21421)
hexformat-21 java 21.0.12: hex(32 bytes) median 37 ns (min 36 max 40); of(256 chars) median 251 ns (min 243 max 267)
old-11 answers digest c424ffdf1159eb4ebeb592179a2765cc29f4bf2f447bd6a034df125cd368df51
hexformat-21 answers digest c424ffdf1159eb4ebeb592179a2765cc29f4bf2f447bd6a034df125cd368df51
```

### M-2. `SupplierClient.stockFor` (for DP-1)

- **Harness:** `SupplierBench`, 32 local stub servers that answer after 100 ms; 2 warm-up and 5 timed passes. A first attempt with one server failed on the baseline with `Connection reset by peer` (the stub's listen queue), so its numbers were discarded.
- **Command:** `java -XX:+UseG1GC -Djdk.tracePinnedThreads=short -cp out/<variant>:<deps> com.acme.orders.SupplierBench <label>`
- **Result:** 1000 calls 544 ms → 158 ms (fastest of 5)
- **Same answers:** replies as expected and in order; empty list and a 404 behave the same

```diff
-    private final ExecutorService pool = Executors.newFixedThreadPool(200);
+    private final ExecutorService pool = Executors.newVirtualThreadPerTaskExecutor();
```

```text
fixed200-21 java 21.0.12: stockFor(100 urls, 100 ms stub) median 110 ms (min 109 max 113); replies as expected and in order: true
fixed200-21 java 21.0.12: stockFor(1000 urls, 100 ms stub) median 564 ms (min 544 max 635); replies as expected and in order: true
fixed200-21 404 -> ExecutionException cause FileNotFoundException
virtual-21 java 21.0.12: stockFor(100 urls, 100 ms stub) median 113 ms (min 112 max 117); replies as expected and in order: true
virtual-21 java 21.0.12: stockFor(1000 urls, 100 ms stub) median 182 ms (min 158 max 203); replies as expected and in order: true
virtual-21 404 -> ExecutionException cause FileNotFoundException
virtual-21 pinned-thread trace lines: 0
```

### M-3. `OrderIndex.rebuild` (Not worth it)

- **Harness:** `IndexBench`, 50,000 orders (the old sizing resizes once) and 80,000 (it does not: a control); 3 rounds
- **Command:** `java -XX:+UseG1GC -Xms1g -Xmx1g -cp out/<variant>:<deps> com.acme.orders.IndexBench <label>`
- **Result:** no gain shown; run-to-run spread is larger than the difference
- **Same answers:** `customers()` and `largest()` matched for 0, 1, 12, 13, 1000 and 50,000 orders

```diff
-        Map<Long, OrderEntity> fresh = new HashMap<>(orders.size());
+        Map<Long, OrderEntity> fresh = HashMap.newHashMap(orders.size());
```

```text
round 1 old-21: rebuild(n=50000) median 2.562 ms (min 1.031 max 7.576)
round 2 old-21: rebuild(n=50000) median 0.620 ms (min 0.444 max 5.016)
round 3 old-21: rebuild(n=50000) median 1.576 ms (min 0.797 max 8.395)
round 1 newHashMap-21: rebuild(n=50000) median 0.598 ms (min 0.392 max 4.129)
round 2 newHashMap-21: rebuild(n=50000) median 0.454 ms (min 0.375 max 3.912)
round 3 newHashMap-21: rebuild(n=50000) median 0.896 ms (min 0.565 max 5.670)
```

## Coverage

- **Java:** all 8 source files, `pom.xml`, Dockerfile, CI, `docs/PERF.md`. The catalog covers through 27.
- **Ruby 3.1.4** (`tools/reconcile/.ruby-version:1`, `Gemfile:2`): detected, not covered by /rusty yet. Its floor is past end of life.
- **C++ 14** (`native/pricing/CMakeLists.txt:3`): detected, not covered by /rusty yet; latest standard not looked up.
- `deep` mode would add an OpenRewrite dry run, `jdeprscan` and `jdeps`.

## Notes (human)

