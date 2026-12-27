I wrote the report to `/private/tmp/claude-501/s/907979845696/scratchpad/runs/java-with/orders-service/docs/analysis/ANALYSIS_Language_Version.md`. It is the only file I added to the repo; no code or pins changed.

**Where you stand:** the Java code is written for 11 (pom, CI, `.java-version`, build image), but the production image runs it on 21. The latest release is 27 and the newest LTS is 25. CI never tests on the JVM you ship on.

**Top three moves**

1. **`HexFormat` in `Checksum.hex` (needs 17).** This is 31% of CPU in your profile. A 32-byte hex went from about 8,500 ns to 36 ns here, with identical output.
2. **Stop blocking one thread per supplier call.** With 400 concurrent calls against a 200 ms stub, a wave took 414-476 ms now, 221-282 ms with virtual threads (needs 21) and 227-254 ms with `HttpClient.sendAsync` (works on 11, but errors and URL parsing behave differently). The gain comes from lifting the 200-call cap, so first decide how many calls your suppliers can take.
3. **Records, a sealed `OrderEvent` and pattern `switch` (needs 21).** These simplify the code. Keep `Money.toString`, because it ends up in the audit log. `OrderEntity` should stay a class.

**Is the bump worth it?** Yes. Go to 21 first, which production already runs, then to 25 as a separate step. If 21 has to wait, `commons-codec` is already declared (and unused) and hex-encodes in 38 ns on 11.

**Checked and rejected:** `HashMap.newHashMap` in `OrderIndex.rebuild` showed no measurable gain. Switching to `Stream.toList()` would make the sort in `largest()` throw.

**Also seen:** the built JAR will not start with `java -jar` (`no main manifest attribute`). Ignore that if this is a cut-down copy of the repo.

**How far to trust the numbers:** they are rough timings (no JMH) on an M1 laptop that was busy with other work, and the 200 ms supplier delay is my assumption. The repo has no tests, so building with release 25 only shows that it compiles and packages.

**Choices I made:** I ran the normal mode, covering the whole repo. Ruby and C++ are listed with their pins but not analysed; the Ruby 3.1.4 pin is past end of life.
