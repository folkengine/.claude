# Language Version Analysis: orders-service

> Written by `/rusty`. Run `/rusty` again to refresh this file in place.

| | |
|---|---|
| Date | 2026-12-27 |
| Commit | not a git repo |
| Scope | whole repo (Java analysed; Ruby and C++ detected, not covered) |
| Mode | normal; three speed candidates timed in a throwaway copy (M-1, M-2, M-3) |
| Lookups | live on 2026-12-27: Adoptium releases, endoflife.date, JEP pages quoted below; the per-release JEP lists for JDK 12 to 27 came from cache (under 12 hours old) |
| Δ since last run | first run |

## TL;DR

The Java code is written for **11** but production already runs it on **21**; the latest release is **27** and the newest LTS is **25**. The two big speed items are `Checksum.hex` (31% of CPU in the profile), where `HexFormat` (Java 17) was about 240 times faster here, and the supplier thread pool, where virtual threads (Java 21) or `HttpClient.sendAsync` (already available on 11) cut a 400-call wave from about 420 ms to about 240 ms; the second needs a decision about how much load your suppliers can take. Records, a sealed `OrderEvent` and pattern `switch` would shorten the event code and let the compiler check it. **Raising the level is worth it**: go to 21 first (production already runs it), then to 25 as its own step. If the bump has to wait, the `commons-codec` dependency you already declare fixes the hex hot path on 11 today (37.7 ns against about 8,500 ns).

## Version standing

| Language | Floor | Built with | Latest stable | Gap | Floor end of life | Pins agree? |
|---|---|---|---|---|---|---|
| Java | 11 (`pom.xml:10`) | 11 (runs on 21) | 27 (released 2026-09-22, Temurin); newest LTS 25 | 16 releases | Temurin 11: 2032-01-31; Oracle premier support ended 2023-09-30 | **no**: runtime is 21 |
| Ruby (not covered) | 3.1.4 (`tools/reconcile/Gemfile:2`) | 3.1.4 | 4.0.10 (released 2026-11-18) | 3.1 to 4.0 | **2025-03-26, past** | yes |
| C++ (not covered) | C++14 (`native/pricing/CMakeLists.txt:3`) | not stated | not looked up | n/a | n/a | only one pin |

Sources: [Adoptium available releases](https://api.adoptium.net/v3/info/available_releases) (latest 27, LTS 8, 11, 17, 21, 25); [endoflife.date Temurin](https://endoflife.date/api/eclipse-temurin.json), [Oracle JDK](https://endoflife.date/api/oracle-jdk.json), [Ruby](https://endoflife.date/api/ruby.json).

### Pins

| Where | Says | Role |
|---|---|---|
| `pom.xml:10` | `maven.compiler.release` 11 | floor (language level) |
| `.java-version:1` | 11 | developer JDK |
| `.github/workflows/build.yml:11` | 11 (Temurin) | CI |
| `Dockerfile:1` | `maven:3.9-eclipse-temurin-11` | build image |
| `Dockerfile:6` | `eclipse-temurin:21-jre` | **production runtime** |

### Pin findings

- **Production runs a JVM that nothing tests on.** CI (`build.yml:11`) and the build image (`Dockerfile:1`) use 11; the service runs on 21 (`Dockerfile:6`). A behaviour difference between the two shows up first in production.
- **The level is ten releases behind the runtime.** The README says the container is the only deployment and nothing depends on the JAR, so raising the level to 21 cuts nobody off.
- The Ruby floor is past end of life (no security fixes). Not analysed further.

---

## Java: ready now

The floor (11) allows these. None is a speed win. The one ready-now option for speed, `HttpClient.sendAsync`, is under Decision points because it changes how much load reaches the suppliers.

### RN-1. Explicit charset: name UTF-8 where bytes become text

| | |
|---|---|
| Since | `FileWriter(String, Charset)` 11 (floor 11: allowed) |
| Win | safer |
| Payoff | 2: "Makes code shorter or safer at ten or more sites, or across one core module." Taken as the lower of 2 and 3: it removes a wrong-charset bug, but only off production |
| Cost | 1: "Mechanical. [...] no change in behavior, the floor stays where it is." True for production |
| Sites | 2 in 2 files (the survey found the first; the second was found by reading) |
| Hot path | none |
| Lint | none in `javac` |
| TODO | TODO-LANG-3 |

**Today** (`src/main/java/com/acme/orders/Report.java:12`, `SupplierClient.java:35`):

```java
this.out = new FileWriter(path);
return new String(body.readAllBytes());
```

**With an explicit charset:**

```java
this.out = new FileWriter(path, StandardCharsets.UTF_8);
return new String(body.readAllBytes(), StandardCharsets.UTF_8);
```

Both use the platform charset on 11 and UTF-8 from 18 ([JEP 400](https://openjdk.org/jeps/400)). Production on 21 is therefore already UTF-8, while a developer or CI machine on 11 follows its locale. This makes them agree. If a supplier declares another charset in `Content-Type`, neither today's code nor this line honours it.

### RN-2. try-with-resources: replace `finalize()` in `Report`

| | |
|---|---|
| Since | `AutoCloseable` and try-with-resources 7 (floor 11: allowed) |
| Win | safer |
| Payoff | 2: "safer [...] across one core module." Lower than 3: `write` already flushes, so this is a file handle held open, not lost data |
| Cost | 2: "Needs judgment at each site, or changes behavior in an edge case that tests can pin." |
| Sites | 1 |
| Hot path | none |
| Lint | `javac -Xlint:deprecation,removal` |
| TODO | TODO-LANG-4 |

**Today** (`Report.java:29`):

```java
@Override
protected void finalize() throws Throwable {
    out.close();
}
```

**With `AutoCloseable`:**

```java
public class Report implements AutoCloseable {
    ...
    @Override
    public void close() throws IOException {
        out.close();
    }
}
```

Callers then write `try (Report report = new Report(path)) { ... }`. There is no caller in this repo, so check for one outside `src/`. Finalization is deprecated for removal ([JEP 421](https://openjdk.org/jeps/421)): still enabled by default, to be disabled and then removed in later releases.

## Java: needs a bump

### What the bump costs

- **Bump to:** the findings below need at most **21** (`HexFormat` 17, records 16, pattern `switch` 21, virtual threads 21). Recommended target is **25**, the newest LTS, in two steps: (1) level, CI and build image to 21, which production already runs; (2) everything to 25, which also changes the production JVM.
- **Pins to change:** `pom.xml:10`, `.java-version:1`, `.github/workflows/build.yml:11`, `Dockerfile:1`, and for 25 also `Dockerfile:6`. The tags `maven:3.9-eclipse-temurin-21`, `maven:3.9-eclipse-temurin-25` and `eclipse-temurin:25-jre` exist on Docker Hub (checked today).
- **Who is cut off:** nobody. It is an application and nothing depends on the JAR (`README.md:6`).
- **Breaks or warns on the way** (from `javac -Xlint:all` on 21 and 25, and `jdeprscan --release 25`; all warnings, nothing fails to compile):
  - `Report.java:20` `new Integer(0)`: deprecated (`javac` 21 reports it as `[removal]`, 25 as `[deprecation]`). Use `int count = 0`.
  - `Report.java:30` `finalize()`: deprecated for removal. See RN-2.
  - `SupplierClient.java:31` `new URL(String)`: deprecated since 20. `URI.create(address).toURL()` is **not** a drop-in: it rejects addresses that `new URL` accepts, such as one with a space (seen in M-3).
  - `jdeps --jdk-internals`: nothing found.
- **Dependencies:** nothing needed changing to build. `mvn -o package` with `release` 25 succeeded on JDK 25 in the throwaway copy. There are **no tests in the repo**, so that proves compilation and packaging only.
- **Verdict:** worth it.

### NB-1. `HexFormat`: hex encode the checksum without `String.format`

| | |
|---|---|
| Since | 17 (floor 11: needs the bump) |
| Win | speed, less-code |
| Speed claim | measured (M-1: `hex` of 32 bytes about 8,500 ns → 36 ns; all of `Checksum.of` about 8,700 ns → 174 ns) |
| Payoff | 3: "Speeds up a path that a benchmark or profile in the repo shows hot." |
| Cost | 2: "needs a floor bump that stays inside the project's support policy (an application...)" |
| Sites | 1 real of 1 hit; `HexFormat` used 0 times |
| Hot path | `docs/PERF.md:5`: `Checksum.hex`, 31% CPU, once per order event |
| Lint | none |
| TODO | TODO-LANG-1 |

**Today** (`src/main/java/com/acme/orders/Checksum.java:19`):

```java
static String hex(byte[] bytes) {
    StringBuilder out = new StringBuilder();
    for (byte b : bytes) {
        out.append(String.format("%02x", b));
    }
    return out.toString();
}
```

**With `HexFormat`:**

```java
static String hex(byte[] bytes) {
    return HexFormat.of().formatHex(bytes);
}
```

`String.format` reads its pattern and builds a formatter once per byte, 32 times per event. The output is identical (M-1). Removing nearly all of the 31% from the profile is *reasoned* from the timing; re-profile to confirm it.

**Without a bump:** `org.apache.commons.codec.binary.Hex.encodeHexString(bytes)` is on the class path already (`pom.xml:15-19`), timed at 37.7 ns, and gave the same output on 100,000 random inputs. If you take that route now and move to `HexFormat` later, the dependency can then be removed.

### NB-2. Records for the event types and `Money`

| | |
|---|---|
| Since | 16 (floor 11: needs the bump) |
| Win | less-code, safer |
| Payoff | 2: "Makes code shorter or safer [...] across one core module." (the domain model) |
| Cost | 2: "changes behavior in an edge case that tests can pin." |
| Sites | 4 classes in 2 files: `OrderEvent.java:7`, `:21`, `:35`, `Money.java:6`; records used 0 times |
| Hot path | none |
| Lint | none |
| TODO | TODO-LANG-5 |

**Today** (`src/main/java/com/acme/orders/OrderEvent.java:21`):

```java
final class Shipped implements OrderEvent {
    final long orderId;
    final String carrier;

    Shipped(long orderId, String carrier) {
        this.orderId = orderId;
        this.carrier = carrier;
    }

    public long orderId() {
        return orderId;
    }
}
```

**With records:**

```java
record Shipped(long orderId, String carrier) implements OrderEvent {}
```

```java
public record Money(long cents, String currency) {
    @Override
    public String toString() {
        return "Money{cents=" + cents + ", currency=" + currency + "}";
    }
}
```

- **Keep `Money.toString`.** `EventHandler.java:9` puts it into the audit log line; a record's default would change that line to `Money[cents=..., currency=...]`.
- `getCents()` and `getCurrency()` become `cents()` and `currency()`. No caller in this repo uses them.
- `hashCode` values may change. Nothing here stores them.
- The event records' constructors and accessors become at least as visible as the record.
- **`OrderEntity` does not qualify.** It is a JPA entity and needs the no-argument constructor and setters (`OrderEntity.java:7-17`).

### NB-3. Sealed `OrderEvent` with pattern `switch` and switch expressions

| | |
|---|---|
| Since | switch expressions 14, sealed 17, pattern `switch` 21 (floor 11: needs the bump) |
| Win | safer, less-code |
| Payoff | 2: "safer [...] across one core module." |
| Cost | 2: "changes behavior in an edge case that tests can pin." |
| Sites | 1 `instanceof` chain (3 branches) and 1 `switch` in `EventHandler.java` |
| Hot path | none |
| Lint | the compiler itself, once the interface is sealed |
| TODO | TODO-LANG-6 |

**Today** (`src/main/java/com/acme/orders/EventHandler.java:7`):

```java
if (event instanceof OrderEvent.Placed) {
    OrderEvent.Placed placed = (OrderEvent.Placed) event;
    return "placed " + placed.orderId + " for " + placed.total;
} else if (event instanceof OrderEvent.Shipped) {
    ...
}
throw new IllegalArgumentException("unknown event " + event);
```

**With a sealed interface** (`public sealed interface OrderEvent`, with the records of NB-2):

```java
return switch (event) {
    case OrderEvent.Placed p -> "placed " + p.orderId() + " for " + p.total();
    case OrderEvent.Shipped s -> "shipped " + s.orderId() + " with " + s.carrier();
    case OrderEvent.Cancelled c -> "cancelled " + c.orderId() + ": " + reason(c.reasonCode());
};
```

and in `reason` (`EventHandler.java:20-37`):

```java
return switch (code) {
    case 1 -> "customer request";
    case 2 -> "payment failed";
    case 3, 4 -> "out of stock";
    default -> "other";
};
```

A new event type then fails to compile until it is handled, where today it throws at run time. The rewrite of NB-2 and NB-3 together was compiled on 21 and compared with the current code on 49 inputs: one difference, `describe(null)` throws `NullPointerException` where it threw `IllegalArgumentException`.

## Java: free with the upgrade

Production already runs 21, so runtime gains up to 21 are **already in place**. Raising the level alone adds none. These come with a newer **runtime** (`Dockerfile:6`):

| From | What | Source | How |
|---|---|---|---|
| 24 | Virtual threads no longer pin inside `synchronized` (matters only if D-1 takes virtual threads; no pinning was reported on 21 in M-3) | [JEP 491](https://openjdk.org/jeps/491) | automatic |
| 25 | Compact object headers. The JEP reports 22% less heap and 8% less CPU for SPECjbb2015 in one setting | [JEP 519](https://openjdk.org/jeps/519) | `-XX:+UseCompactObjectHeaders` |
| 24, 25 | Ahead-of-time cache for faster start-up and warm-up. The JEP cites 41% faster start for Spring PetClinic | [JEP 516](https://openjdk.org/jeps/516), [515](https://openjdk.org/jeps/515) | needs a training run in the image build |
| 26 (past LTS) | G1 throughput, 5 to 15% in code that writes many references | [JEP 522](https://openjdk.org/jeps/522) | automatic |
| 27 (past LTS) | Compact object headers on by default | [JEP 534](https://openjdk.org/jeps/534) | automatic |

None of these numbers was measured on this service.

---

## Decision points

### D-1. The supplier fan-out: stop holding one thread per blocked call

| | |
|---|---|
| Since | `HttpClient.sendAsync` 11 (ready now); virtual threads 21 (needs the bump) |
| Win | speed |
| Speed claim | measured (M-3: 400 concurrent calls, 414 to 476 ms → 221 to 282 ms with virtual threads, 227 to 254 ms with `sendAsync`) |
| Payoff | 3: "Speeds up a path that a benchmark or profile in the repo shows hot." |
| Cost | 3: "a change in meaning that tests cannot easily pin (... thread scheduling ...)" |
| Sites | 1 (`SupplierClient.java:16`, used by `:18-37`) |
| Hot path | `docs/PERF.md:6,10-12`: 74% of wall time blocked, all 200 threads busy at peak, requests queue |
| TODO | TODO-LANG-2 |

**The trigger is already met** by the profile. What has to be decided first is the limit: the pool of 200 is also the only thing capping how many calls hit your suppliers at once. Removing it is where the speed comes from. Pick the number they can take and enforce it with a `Semaphore` (at 200 you get today's behaviour and today's speed). Raising the fixed pool size is the no-new-feature alternative and was not timed.

**Option A, virtual threads (recommended, after step 1 of the bump).** One line, and the same answers as today on every case tried:

```java
private final ExecutorService pool = Executors.newVirtualThreadPerTaskExecutor();
```

**Option B, `HttpClient.sendAsync` (if the bump must wait).** Works on 11 but is a rewrite, and it behaves differently:

- `new URL` accepted an address with a space; `URI.create` throws `IllegalArgumentException`.
- A 404 threw `FileNotFoundException`, a 500 `IOException`. `HttpClient` returns the body unless you check the status yourself.
- It does not follow redirects unless told to (`followRedirects(NORMAL)`).
- `setReadTimeout` limits each read; `HttpRequest.timeout` is a different limit, on waiting for the response.
- It can use HTTP/2; the trial pinned HTTP/1.1.

Either way, a failed supplier still fails the whole `stockFor` call, as now.

## Not worth it

- **`HashMap.newHashMap` (19) in `OrderIndex.java:14`:** `rebuild` is 9% of CPU, but no gain showed outside the spread (M-2). At 10,000 orders both calls pick the same table size. At some sizes (100,000 is one) the current call resizes once, so it is a reasonable tidy-up after the bump, not a speed item.
- **`Stream.toList()` (16), `OrderIndex.java:26` and `:33`:** taste (payoff 1). **A trap at `:33`:** `all.sort(...)` on `:34` throws `UnsupportedOperationException` on that list. `:26` returns the list to callers, who would no longer be able to change it.
- **`getLast()` (21), `OrderIndex.java:39`:** one site, taste; also changes the exception on an empty list.
- **Text block (15), `Report.java:16-18`:** one site, taste. (The survey's line-by-line patterns missed it.)
- **`HttpClient` as a style change only:** no dependency goes away. Its case is D-1.
- **`URI.create(...).toURL()` on its own:** payoff 1, and it changes which addresses are accepted.
- **Stream gatherers (24), scoped values (25), flexible constructor bodies (25), unnamed variables (22), `Math.clamp` (21):** no site that would use them.
- **FFM API (22):** there is no Java-to-native boundary in this code.
- **Preview or incubator, so not findings:** structured concurrency (still preview in 27, [JEP 533](https://openjdk.org/jeps/533)) would suit `stockFor` once final; primitive patterns; lazy constants; the Vector API.

## Seen on the way

Not about the language version.

1. **The JAR cannot be started as `Dockerfile:8` starts it.** `java -jar` on the built JAR prints `no main manifest attribute`; `pom.xml` sets no main class and no class in `src/` has a `main` method. It also packs no dependencies. If this repo is a cut-down copy, ignore this.
2. **`commons-codec` is declared and never imported** (`pom.xml:15-19`). Remove it, unless you use it for NB-1's stop-gap.
3. **Many supplier connections are not reused.** `HttpURLConnection` keeps 5 idle connections per host by default (`http.maxConnections`), and `SupplierClient.java:31` does not change it. In local testing, repeated waves ran out of local ports; whether production does is not known.

## TODO checklist

- [ ] **TODO-LANG-1** Raise level, CI and build image to 21 (`pom.xml:10`, `.java-version:1`, `build.yml:11`, `Dockerfile:1`), then use `HexFormat` in `Checksum.hex` (NB-1)
- [ ] **TODO-LANG-2** Decide the supplier concurrency limit, then move `SupplierClient` to virtual threads (D-1)
- [ ] **TODO-LANG-3** State UTF-8 in `Report.java:12` and `SupplierClient.java:35` (RN-1)
- [ ] **TODO-LANG-4** Make `Report` `AutoCloseable` and remove `finalize()` (RN-2)
- [ ] **TODO-LANG-5** Turn the three event classes and `Money` into records, keeping `Money.toString` (NB-2)
- [ ] **TODO-LANG-6** Seal `OrderEvent`; use `switch` in `EventHandler` (NB-3)
- [ ] **TODO-LANG-7** Turn on `-Xlint:deprecation,removal` and fix `new Integer(0)` (`Report.java:20`)
- [ ] **TODO-LANG-8** After 21 is in production, move all five pins to 25 and try compact object headers

### Superseded

None.

## Verification

- **Before anything:** the repo has no tests. Add some for `Checksum.of` (known SHA-256 values), `EventHandler.describe` (each event and reason code, including the `Money` text) and `SupplierClient` (200, empty, redirect, 404, 500).
- **After each TODO:** `mvn -q verify`.
- **TODO-LANG-1:** the checksum tests pass unchanged; re-run async-profiler and confirm `Checksum.hex` has dropped.
- **TODO-LANG-2:** load test at peak against a stub supplier; watch request latency, supplier error rate and open connections. On 21, run with `-Djdk.tracePinnedThreads=short`.
- **TODO-LANG-3, 4:** write a report containing non-ASCII names and compare the bytes.
- **TODO-LANG-5, 6:** the `describe` tests; `describe(null)` now throws `NullPointerException`.
- **TODO-LANG-7:** `mvn compile` shows no deprecation warnings.
- **TODO-LANG-8:** compare heap use and CPU under the same load before and after.

## Measurements

Setup: Apple M1, 8 cores, 16 GB, macOS 27.2.1. Temurin 21.0.12 (the production major version) unless stated, `-XX:+UseG1GC` for M-1 and M-2. Sources copied from the repo (no commit: not a git repo) to a throwaway folder. Rough timings, no JMH. **Other processes kept the machine busy (load average between about 8 and 90)**, so only large differences are trusted.

### M-1. `Checksum.hex` and `Checksum.of` (for NB-1)

- **Harness:** throwaway class calling the real methods on 1,024 random 32-byte digests and 1,024 small JSON payloads; 6 warm-up rounds, 7 passes of 0.3 s. Before: repo code compiled with `--release 11`. After: patched, `--release 17`. Both run on 21.
- **Command:** `java -XX:+UseG1GC -cp h-before:out11 com.acme.orders.HexBench` and `java -XX:+UseG1GC -cp h-after:out-hex com.acme.orders.HexBench`
- **Result:** `hex` 8,459 to 9,163 ns → 35.7 to 36.0 ns; `of` 8,503 to 10,228 ns → 173 to 175 ns (second round, 7 passes). The first round was disturbed by other load (before up to 25,381 ns, after 40 to 101 ns) and points the same way.
- **Same answers:** one SHA-256 over the output for empty input, single bytes 0, -1, 127, -128, short arrays, all 256 byte values, 100,000 random arrays of 0 to 64 bytes and four strings: identical (`bd6f58c9...`).

```diff
--- src/main/java/com/acme/orders/Checksum.java
+++ (trial)
+import java.util.HexFormat;
     static String hex(byte[] bytes) {
-        StringBuilder out = new StringBuilder();
-        for (byte b : bytes) {
-            out.append(String.format("%02x", b));
-        }
-        return out.toString();
+        return HexFormat.of().formatHex(bytes);
     }
```

```text
BEFORE pass 1  hex(32 bytes) 8738.6 ns/op   of(payload) 8883.0 ns/op
BEFORE pass 4  hex(32 bytes) 8465.9 ns/op   of(payload) 9002.1 ns/op
BEFORE pass 7  hex(32 bytes) 8478.5 ns/op   of(payload) 8654.0 ns/op
AFTER  pass 1  hex(32 bytes) 35.8 ns/op   of(payload) 173.9 ns/op
AFTER  pass 4  hex(32 bytes) 35.7 ns/op   of(payload) 173.2 ns/op
AFTER  pass 7  hex(32 bytes) 36.0 ns/op   of(payload) 175.3 ns/op
codec  pass 7  commons-codec Hex.encodeHexString(32 bytes) 37.6 ns/op
```

### M-2. `OrderIndex.rebuild` (checked and rejected)

- **Harness:** throwaway class calling the real `rebuild` with 10,000 and 100,000 entities; 6 warm-up rounds, 9 passes of 0.3 s; `-Xms1g -Xmx1g`. Variants: current (`--release 11`), `HashMap.newHashMap` (`--release 19`), and `new HashMap<>((int) Math.ceil(n / 0.75))` (`--release 11`).
- **Command:** `java -XX:+UseG1GC -Xms1g -Xmx1g -cp h-idx:<variant>:<jakarta.persistence jar> com.acme.orders.IndexBench`
- **Result:** no gain outside the spread. Best-conditions round shown; two later rounds ran under much heavier load, ranged from 67 to 702 us at 10,000 and 2,470 to 62,182 us at 100,000 across all variants, and settle nothing either way.
- **Same answers:** map size, key sum and distinct customers identical for 0, 1, 12, 13, 10,000 and 100,000 orders.

```diff
-        Map<Long, OrderEntity> fresh = new HashMap<>(orders.size());
+        Map<Long, OrderEntity> fresh = HashMap.newHashMap(orders.size());
```

```text
== out11 round 1
size=10000 us/rebuild: 47.7 47.0 47.4 47.1 49.2 50.6 56.1 67.0 59.2
size=100000 us/rebuild: 2427.6 2209.0 2056.4 1843.5 1976.4 2681.5 2659.8 4368.3 3141.9
== out-idx round 1   (newHashMap)
size=10000 us/rebuild: 100.9 141.5 162.2 68.0 98.1 76.9 189.4 79.3 50.6
size=100000 us/rebuild: 2612.5 2077.9 2966.2 2915.3 1951.6 2000.4 2757.0 1889.8 1735.6
== out-idxalt round 1 (explicit capacity)
size=10000 us/rebuild: 55.9 56.2 168.5 89.2 57.9 59.1 61.2 58.9 62.4
size=100000 us/rebuild: 3585.2 2773.2 2958.6 2623.6 2749.1 2383.0 2132.6 3792.0 5637.2
```

### M-3. `SupplierClient.stockFor` (for D-1)

- **Harness:** the real `stockFor` against a local stub in a separate JVM that answers after 200 ms; 4 or 8 caller threads, 50 URLs each; connections warmed in steps, 3 further waves discarded, 5 shown. The 200 ms latency is an assumption, not a production figure. `-Dhttp.maxConnections=500` was set for the two `HttpURLConnection` variants, because without it the local test failed with connection resets and exhausted ports.
- **Command:** `java -Dhttp.maxConnections=500 -cp h-sup:out11:<jakarta jar> com.acme.orders.SupplierBench` (current); `... -Djdk.tracePinnedThreads=short -cp out-vt:h-sup ...` (virtual threads); `java -cp out-hc:h-sup ...` (`sendAsync`)
- **Result:** at 200 calls (equal to the pool) no difference. At 400 calls the current code needs two waves through the pool: 414 to 476 ms → 221 to 282 ms (virtual threads) and 227 to 254 ms (`sendAsync`). This gain follows from lifting the limit; the real figure depends on the real suppliers.
- **Same answers:** 200, empty body, non-ASCII body, redirect, 404, 500, an address with a space and an empty list. Virtual threads matched the current code on all. `sendAsync` differed on the exception type for 404 and 500, and rejected the address with a space.

```diff
-    private final ExecutorService pool = Executors.newFixedThreadPool(200);
+    private final ExecutorService pool = Executors.newVirtualThreadPerTaskExecutor();
```

The `sendAsync` trial replaced `fetch` with:

```java
private final HttpClient client = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1)
        .connectTimeout(Duration.ofSeconds(2)).followRedirects(HttpClient.Redirect.NORMAL).build();

private CompletableFuture<String> fetch(String address) {
    HttpRequest request = HttpRequest.newBuilder(URI.create(address)).timeout(Duration.ofSeconds(5)).build();
    return client.sendAsync(request, HttpResponse.BodyHandlers.ofString()).thenApply(response -> {
        if (response.statusCode() >= 400) {
            throw new UncheckedIOException(new IOException("HTTP " + response.statusCode() + " for " + address));
        }
        return response.body();
    });
}
```

```text
== pool200, round 1
8 callers x 50 urls, 200 ms supplier, ms per wave: 462 420 419 476 434
== virtual threads, round 1
8 callers x 50 urls, 200 ms supplier, ms per wave: 245 234 258 246 242
== sendAsync, round 1
8 callers x 50 urls, 200 ms supplier, ms per wave: 238 240 240 227 229
== pool200, round 2
4 callers x 50 urls, 200 ms supplier, ms per wave: 208 210 209 211 209
8 callers x 50 urls, 200 ms supplier, ms per wave: 416 420 414 416 420
== virtual threads, round 2
4 callers x 50 urls, 200 ms supplier, ms per wave: 208 213 216 215 212
8 callers x 50 urls, 200 ms supplier, ms per wave: 282 255 242 221 229
== sendAsync, round 2
8 callers x 50 urls, 200 ms supplier, ms per wave: 246 254 251 250 240
```

## Coverage

- **Scanned:** 8 Java files, `pom.xml`, `Dockerfile`, CI workflow, `.java-version`, `README.md`, `docs/PERF.md`. All Java files were read in full.
- **Not covered yet:** Ruby (`tools/reconcile`, 3.1.4, past end of life) and C++ (`native/pricing`, C++14). Pins only; no findings.
- **Not done:** no profile of production was taken here; the profile figures are from `docs/PERF.md`. `deep` mode would add an OpenRewrite dry run for migration site counts.

## Notes (human)
