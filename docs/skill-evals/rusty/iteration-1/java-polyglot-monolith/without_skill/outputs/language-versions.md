# Language versions and upgrade opportunities

Checked 2026-12-27. No code was changed.

## Summary

| Language | Where | Repo is on | Latest release | Suggested target |
|---|---|---|---|---|
| Java, compile and CI | `pom.xml`, `.java-version`, `build.yml`, Dockerfile build stage | 11 | 27 (27.0.1.1). Latest LTS: 25 (25.0.5.1) | 25 LTS |
| Java, production runtime | Dockerfile, final stage | **21** | as above | 25 LTS |
| Ruby | `.ruby-version`, `Gemfile` | 3.1.4 (3.1 has been end-of-life since 2025-03-26) | 4.1.0 (2026-12-25) | 4.0.10 |
| C++ | `CMakeLists.txt` | C++14 | C++23 is the last one confirmed as published by ISO. The committee finished C++26 in March 2026 | C++20, low priority |

Java 27 is not an LTS release and its updates end in March 2027. Java 11 still gets
updates (11.0.33.1, November 2026), so the reason to move is the features, not an
emergency.

What to do, in order:

1. **Fix `Checksum.hex`.** It is 31% of intake CPU in `docs/PERF.md`. It can be fixed today on Java 11.
2. **Put build, CI and runtime on Java 25.** Today CI compiles for and tests on 11 while production runs 21.
3. **Move `SupplierClient` to virtual threads**, with a limit on concurrent supplier calls.
4. Tidy up with newer syntax. This simplifies the code but will not make it measurably faster.
5. Upgrade Ruby, because 3.1 is end-of-life. No speed reason.

## Java

### The version mismatch

`Dockerfile` builds with `maven:3.9-eclipse-temurin-11` and runs on
`eclipse-temurin:21-jre`. Production has been on a Java 21 runtime, while CI
checks the code on Java 11 only. Two consequences:

- Behaviour that changed between 11 and 21 is already live and was not tested in CI.
  One example: since Java 18 the default charset is UTF-8 (JEP 400). This affects
  `new FileWriter(path)` in `Report.java` and `new String(...)` in `SupplierClient.java`.
- Virtual threads are in the production JVM, but `release 11` stops the code using them.

To move to 25, change these together:

| File | Change |
|---|---|
| `pom.xml` | `maven.compiler.release` 11 to 25 |
| `.java-version` | `25` |
| `.github/workflows/build.yml` | `java-version: '25'` |
| `Dockerfile` | `maven:3.9-eclipse-temurin-25` and `eclipse-temurin:25-jre` |

The unchanged sources pass `mvn package` with `release 25` on JDK 25.0.1
(Maven 3.9.9), with one removal warning for `finalize()`. Both image tags exist on
Docker Hub. The images were not built here (no Docker daemon).

### 1. `Checksum.hex` (speed, high value)

`String.format("%02x", b)` parses a format string for each of the 32 bytes of every digest.

On Java 17 or later:

```java
static String hex(byte[] bytes) {
    return HexFormat.of().formatHex(bytes);
}
```

On Java 11, before any upgrade:

```java
private static final char[] DIGITS = "0123456789abcdef".toCharArray();

static String hex(byte[] bytes) {
    char[] out = new char[bytes.length * 2];
    for (int i = 0; i < bytes.length; i++) {
        out[2 * i] = DIGITS[(bytes[i] >> 4) & 0xf];
        out[2 * i + 1] = DIGITS[bytes[i] & 0xf];
    }
    return new String(out);
}
```

`commons-codec` is declared in `pom.xml` and has `Hex.encodeHexString`, but the
Dockerfile copies only the thin JAR into the image. Calling it would fail at run
time unless the packaging changes too.

Time to hex-encode one 32-byte digest, on an Apple M1 laptop (warmed loop, best of
12 rounds, not JMH, so read these as orders of magnitude):

| JDK | `String.format` loop | `HexFormat` | commons-codec `Hex` |
|---|---:|---:|---:|
| 21.0.2 | 8286 ns | 38 ns | 54 ns |
| 25.0.1 | 2286 ns | 19 ns | 39 ns |

All three gave identical output for 100,000 random digests. The Java 11 loop above
matched `String.format` on another 100,000 (JDK 11); it was not timed.

The 31% is a share of production CPU, so expect most of that share back and confirm
it with a new profile. SHA-256 itself stays (about 300 ns for a 512-byte payload here).

### 2. `SupplierClient`: virtual threads (throughput, high value, Java 21+)

`PERF.md` says all 200 pool threads are blocked at peak and requests queue behind them.
A virtual thread that is blocked on I/O does not hold a platform thread.

```java
private final ExecutorService pool = Executors.newVirtualThreadPerTaskExecutor();
private final Semaphore inFlight = new Semaphore(200);   // tune to what suppliers accept

pending.add(pool.submit(() -> {
    inFlight.acquire();
    try {
        return fetch(url);
    } finally {
        inFlight.release();
    }
}));
```

- **The limit is the real decision.** With a semaphore of 200, requests queue exactly as
  they do now, only more cheaply. Throughput rises only when the limit goes above
  200. Without any limit, the suppliers get the whole burst at once. Set the number
  per supplier if their capacities differ.
- Virtual threads do not make a single supplier call any faster.
- Use 25 rather than 21: since Java 24 (JEP 491), blocking inside `synchronized`
  no longer pins a virtual thread to its carrier.
- Not load-tested. A local HTTP test dropped connections with both kinds of pool,
  so it gave no usable numbers. Load-test against a stub supplier before rollout.
- On Java 11 the stopgap is a larger fixed pool, or `java.net.http.HttpClient.sendAsync`.

Also replace `new URL(address)` (deprecated since Java 20) with
`URI.create(address).toURL()`. `URI` is stricter: an address with unescaped spaces
or similar characters now throws `IllegalArgumentException`, so check the
configured supplier URLs.

Structured concurrency would suit `stockFor`, but it is still a preview API in
Java 27. Leave it for now.

### 3. `OrderIndex.rebuild` (speed, measure first, Java 19+)

`new HashMap<>(orders.size())` sets the table capacity, not the number of entries it
can hold. Depending on the size, the map resizes once while it fills.
`HashMap.newHashMap(orders.size())` avoids that.

| Orders | JDK 21: old / new | JDK 25: old / new |
|---:|---:|---:|
| 1,000 | 8 / 7 us | 5 / 3 us |
| 100,000 | 1189 / 674 us | 689 / 432 us |
| 700,000 | 7179 / 4454 us | 3965 / **5054** us |

Usually faster, but not in every run. The benchmark is crude and the keys are
synthetic. `rebuild` is 9% of CPU, so measure with real order counts.
On Java 11 the equivalent is `new HashMap<>((int) (orders.size() / 0.75f) + 1)`.

### 4. Simplifications (no meaningful speed gain)

| Where | Change | Since | Watch out for |
|---|---|---|---|
| `OrderEvent` | `sealed interface` with three `record`s | 17 | Fields become accessors (`placed.orderId()`). Equality changes from identity to value |
| `EventHandler.describe` | pattern `switch` with record patterns; drops the casts and the final `throw` | 21 | A new event type becomes a compile error, which is what you want. A `null` event now throws `NullPointerException` |
| `EventHandler.reason` | `switch` expression, `case 3, 4 ->` | 14 | none |
| `Money` | `record Money(long cents, String currency)` | 16 | **Keep the current `toString()`.** It goes into the audit log through `describe`, and a record prints `Money[...]`. `getCents()` becomes `cents()` |
| `OrderIndex.customers` | `.toList()` | 16 | The list is unmodifiable. The method's comment says callers only read it |
| `OrderIndex.largest` | `.sorted(...).limit(limit).toList()` | 16 | Do not just swap in `.toList()` and keep `all.sort(...)`: that throws at run time |
| `OrderIndex.newest` | `ordered.getLast()` | 21 | An empty list throws `NoSuchElementException`, not `IndexOutOfBoundsException` |
| `Report.write` header | text block | 15 | none |
| `Report` count | use `orders.size()`; remove `new Integer(0)` | any | The constructor is deprecated |
| `Report.finalize` | implement `AutoCloseable`, use try-with-resources | 7 | See below |

`finalize()` is deprecated for removal (JEP 421). It is also a fault today: the
report file is closed only if and when the garbage collector runs the finalizer.
Callers must be changed to close the `Report`; none are in this repo.

`OrderEntity` should stay a class. JPA needs the no-argument constructor and a
non-final class, so it cannot be a record.

Sketches of all these rewrites, and of the virtual-thread `SupplierClient`, compiled
on JDK 21 and 25. Compiling does not show that behaviour is unchanged.

### 5. Runtime, no code change

- **Compact object headers** shrink each object header from 12 to 8 bytes. Opt in on 25
  with `-XX:+UseCompactObjectHeaders` (JEP 519). They are the default in 27 (JEP 534).
  Worth trying given the size of an in-memory order index.
- `-XX:+UseG1GC` is already the default on server-class machines. It is harmless.

## Ruby: `tools/reconcile/reconcile.rb`

3.1 is end-of-life. Set `.ruby-version` and the `ruby` line in `Gemfile` to 4.0.10.
4.1.0 is two days old at the time of writing; wait for a patch release or two.

The script printed the same result on 3.4.7 and on 4.0.10 with a three-row sample.
3.1.4 and 4.1.0 were not run, and `bundle install` was not run. The `csv` gem is
already listed in `Gemfile`, which newer Rubies require under Bundler.

Optional tidying, all of which also works on 3.1:

```ruby
orders = CSV.read(ARGV[0], headers: true).to_h { |row| [row["id"], row["total"].to_i] }
bank   = CSV.read(ARGV[1], headers: true).to_h { |row| [row["ref"], row["amount"].to_i] }

missing = orders.reject { |id, _| bank.key?(id) }
wrong   = orders.count  { |id, total| bank.key?(id) && bank[id] != total }

puts "missing: #{missing.size}, wrong amount: #{wrong}"
```

Speed is unlikely to matter for a monthly script.

## C++: `native/pricing/pricing.cpp`

There is no speed case. The loop is a short linear scan. Under C++20 the useful
changes are to the interface:

- `std::span<const Tier>` instead of `const std::vector<Tier>&`.
- `std::string_view` (C++17) instead of `const std::string&`.

The range-`for` loop that would replace the iterator loop needs only C++11, so it
can be done now. The current file compiles cleanly as C++14, 17, 20 and 23
(Apple clang 21, `-Wall -Wextra`). CMake 3.16 accepts C++20; C++23 would need
`cmake_minimum_required` 3.20.

Nothing in this repo calls `discounted`, and neither CI nor the Dockerfile builds
this directory. Find out whether it is in use before spending time on it.

## Noticed along the way (not version issues)

Check these before an upgrade, because they limit how much it can be verified:

- **There are no tests.** `src/test` does not exist, so `mvn verify` in CI only compiles
  and packages. Add tests for the audit-line text, checksum output and report format
  before the rewrites above.
- **The container looks unable to start.** No class has a `main` method, the built JAR
  has no `Main-Class` entry, and dependencies are not bundled, yet the Dockerfile runs
  `java -jar`. This checkout may be partial; compare with what is deployed.
- `reconcile.rb` keeps only the last row for a repeated id, and does not report bank
  rows that have no matching order. Confirm finance expects that.

## Sources

- Java releases: <https://api.adoptium.net/v3/info/available_releases>, <https://endoflife.date/api/eclipse-temurin.json>
- JDK changes: <https://openjdk.org/projects/jdk/26/>, <https://openjdk.org/projects/jdk/27/>, and JEPs 390, 400, 421, 444, 491, 519, 533, 534 at `https://openjdk.org/jeps/<number>`
- Ruby: <https://www.ruby-lang.org/en/downloads/branches/>, <https://www.ruby-lang.org/en/news/2026/12/25/ruby-4-1-0-released/>, <https://endoflife.date/api/ruby.json>
- C++: <https://isocpp.org/std/status>, <https://en.wikipedia.org/wiki/C%2B%2B26>
