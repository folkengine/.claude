# Profile, order intake (async-profiler, 5 min, production load)

| Frame                                   | CPU share |
|-----------------------------------------|----------:|
| `Checksum.hex` (String.format per byte) |       31% |
| `SupplierClient.stockFor` (blocked I/O) |  wall 74% |
| `OrderIndex.rebuild`                    |        9% |
| JSON, logging, everything else          |       60% |

`Checksum.hex` runs once per order event. `SupplierClient` spends its time
waiting on supplier HTTP calls: the 200 pool threads are all blocked at
peak, and requests queue behind them.
