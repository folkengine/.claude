I wrote the report to `docs/analysis/language-versions.md`. No code was changed.

| Language | Repo | Latest | Suggested |
|---|---|---|---|
| Java | 11 for build and CI, **21 in production** | 27 (latest LTS: 25) | 25 |
| Ruby | 3.1.4 (end-of-life since March 2025) | 4.1.0 | 4.0.10 |
| C++ | C++14 | C++23 published; C++26 finished by the committee | C++20, low priority |

What matters most:

1. **`Checksum.hex`**, 31% of intake CPU in `docs/PERF.md`. `HexFormat` (Java 17+) took 38 ns per digest against 8286 ns for the current loop on JDK 21, in a rough laptop benchmark. You don't need to upgrade first: the report has a plain Java 11 loop with identical output (not timed).
2. **The Java version mismatch.** The Dockerfile compiles on 11 but runs on 21, so CI never tests the runtime you ship. The unchanged code also packages cleanly for 25.
3. **`SupplierClient`** can use virtual threads. Throughput only improves if you also allow more than 200 concurrent supplier calls, so that limit is your decision. I have no load-test numbers for it.

The newer syntax (records, pattern `switch`, `toList()`) makes the code simpler, not noticeably faster. One trap: turning `Money` into a record would change the audit log text unless you keep its `toString()`.

Check these before upgrading:
- There are no tests, so nothing would catch a change in behavior.
- The container looks unable to start: there is no `main` method, no `Main-Class` in the JAR, and dependencies aren't bundled. This copy may be partial.

I read "this repo's languages" as all three present: Java, Ruby and C++. The report's measurements and compile checks ran on copies or in a scratch folder. Docker images were not built, and Ruby 4.1.0 was not tried.
