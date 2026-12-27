I wrote the report to `/private/tmp/claude-501/s/907979845696/scratchpad/runs/java-with/orders-service/docs/analysis/ANALYSIS_Language_Version.md`. It is the only file I changed in the repo.

**Where you stand**

| Language | This repo | Latest |
|---|---|---|
| Java | level 11, but the production image runs 21 | 27 (newest LTS: 25) |
| Ruby | 3.1.4, end of life since 2025-03-26 | 4.1.0 |
| C++ | 14 | not looked up |

Ruby and C++ got version checks only; this audit does not analyse their code yet.

**Top three moves**

1. **Raise the Java level to 21.** Production already runs it and nothing else depends on the JAR. It means changing `pom.xml`, `.java-version`, CI and the build image.
2. **Use `HexFormat` in `Checksum.hex`** (31% of intake CPU in your profile). A 32-byte digest went from 8445 ns to 36 ns in my harness. If the bump has to wait, the `commons-codec` you already declare does it on 11 (39 ns).
3. **Use virtual threads in `SupplierClient`.** 1000 calls went from 544 ms to 158 ms against a 100 ms local stub, with no gain at 100 calls. This also removes the 200-call cap, so decide first what limits calls to a supplier.

On today's Java 11 you can also replace `finalize()` in `Report` with `close()`.

**How far to trust the numbers:** they are rough timings (no JMH) on an M1 that was often heavily loaded, so I quote the fastest passes. `HashMap.newHashMap` showed no gain above the noise, so I did not recommend it. The virtual-thread test used plain HTTP only, not HTTPS or DNS lookups.

**Two things you should know beyond versions**
- As the source stands, the container cannot start: `java -jar` prints `no main manifest attribute`, there is no `main` method, and dependencies are not bundled. If part of the build lives elsewhere, ignore this.
- There are no tests, so add some before applying the changes.

I did not ask you anything along the way: I treated the service as an application (per the README) and recommended 21 rather than 25 as the language level. Moving the runtime to 25 is a separate, optional step.
