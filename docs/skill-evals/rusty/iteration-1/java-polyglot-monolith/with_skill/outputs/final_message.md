I wrote the report to `docs/analysis/ANALYSIS_Language_Version.md`. I changed no code or pins, and built and ran none of the project.

**Where you stand** (looked up 2026-12-27)

| Language | Your floor | Latest |
|---|---|---|
| Java | 11, though the production image already runs 21 (`Dockerfile:6`) | 27 (newest LTS 25) |
| Ruby | 3.1.4, **past end of life since 2025-03-26** | 4.0.10 |
| C++ | 14 | not looked up |

Ruby and C++ are only detected; I did not analyze their code.

**Top moves**

1. **Fix the checksum hex loop (speed).** `Checksum.hex` calls `String.format` for every byte, and your profile puts that method at 31% of CPU. On Java 17 or later use `HexFormat` and drop `commons-codec`. If you can't bump yet, the already declared `commons-codec` `Hex.encodeHexString` works on 11 today. 31% is the most you could gain; I did not measure the actual gain.
2. **Raise `release` to 21 (safer, less code).** Production already runs 21, so this changes `pom.xml`, `.java-version`, CI and the build image, not the runtime. It lets you seal `OrderEvent` so a missing event case fails the build instead of throwing.
3. **Decide on virtual threads for supplier calls (throughput).** Your profile shows all 200 pool threads blocked at peak. That 200 also limits how hard you hit suppliers, so pick an explicit limit before switching. I'd run it on a Java 25 runtime.

Two smaller speed and safety fixes work on 11 now: size the `HashMap` in `OrderIndex.rebuild` correctly, and close the report file properly instead of relying on `finalize()`.

**Check these before acting**

- **No tests:** there is no `src/test`, so CI only proves the code compiles. The report lists the tests to write first.
- **The container may not start:** I found no `main` method and no `Main-Class` setting, but the Dockerfile runs `java -jar`. Something may be missing from this checkout.
- **A tempting rewrite that breaks:** switching to `Stream.toList()` at `OrderIndex.java:33` would throw, because the next line sorts the list.

**Choices I made:** I covered the whole repo in normal mode, not `deep`, which downloads plugins and writes build output. I recommend 21 rather than 25 as the floor because it unlocks the findings that matter and you already run it.
