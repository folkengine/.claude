# orders-service

The order pipeline of the shop: it takes order events, keeps an index of
open orders, asks suppliers for stock, and writes a nightly report.

It is deployed as the container built by `Dockerfile`. Nothing else
depends on this JAR.

- `src/main/java` : the service (Java, Maven)
- `tools/reconcile` : a Ruby script that finance runs once a month
- `native/pricing` : a small C++ pricing kernel, built with CMake

See `docs/PERF.md` for the last profile.
