# Performance notes

Last run: `python bench/bench_bits.py` on the production image, 2 M postings.

| Stage                         | Seconds | Share |
|-------------------------------|--------:|------:|
| `bits.flag_weight` (popcount) |    4.81 |   46% |
| `bits.runs` (adjacent pairs)  |    1.92 |   18% |
| `models.Posting` construction |    2.37 |   23% |
| everything else               |    1.35 |   13% |

Reconcile is CPU-bound. `flag_weight` is called once per posting and
dominates. Memory peaks at 1.9 GB, almost all of it `Posting` objects.
