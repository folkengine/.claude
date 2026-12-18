import logging
import signal

from parcelo.worker.handlers import HANDLERS
from parcelo.worker.queue import take

log = logging.getLogger("parcelo.worker")
running = True


def stop(*_):
    global running
    running = False


def main():
    logging.basicConfig(level="INFO")
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    while running:
        job = take()
        if job is None:
            continue
        handler = HANDLERS.get(job["kind"])
        if handler is None:
            log.warning("no handler for %s", job["kind"])
            continue
        try:
            handler(job["data"])
        except Exception:
            log.exception("job %s failed", job["kind"])


if __name__ == "__main__":
    main()
