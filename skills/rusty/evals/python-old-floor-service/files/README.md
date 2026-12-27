# ledgerd

Double-entry ledger service. It ingests postings from supplier feeds,
reconciles them against accounts, and writes daily reports.

## Run

    pip install -e .
    ledgerd serve --config ledgerd.toml

It runs in production from the `Dockerfile` in this repo. We deploy the
image only; nobody installs `ledgerd` as a library.

## Performance

`bench/bench_bits.py` measures the reconcile inner loop. See
`docs/PERF.md` for the last recorded numbers.
