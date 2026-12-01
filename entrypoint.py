import os
import resource
import signal
import sys

from aihub.config import get_settings
from aihub.logging_config import setup_logging

settings = get_settings()
logger = setup_logging(
    debug=settings.server.debug,
    silence_probes=settings.server.silence_probes,
)

from aihub.main import app  # noqa: E402, F401


def _log_worker_info():
    pid = os.getpid()
    usage = resource.getrusage(resource.RUSAGE_SELF)
    rss_mb = usage.ru_maxrss / 1024 if sys.platform == "linux" else usage.ru_maxrss / (1024 * 1024)
    logger.info("worker_started", rss_mb=round(rss_mb, 1), **{"process.pid": pid, "process.parent_pid": os.getppid()})


def _on_signal(sig, frame):
    sig_name = signal.Signals(sig).name
    logger.warning(
        "worker_signal_received",
        signal_name=sig_name,
        **{"process.pid": os.getpid(), "error.type": sig_name},
    )
    sys.exit(128 + sig)


for _sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
    signal.signal(_sig, _on_signal)

_log_worker_info()


if __name__ == "__main__":
    import uvicorn

    logger.info(
        "server_starting",
        worker_count=settings.server.workers,
        **{"server.address": settings.server.host, "server.port": settings.server.port},
    )
    uvicorn.run(
        "entrypoint:app",
        workers=settings.server.workers,
        host=settings.server.host,
        port=settings.server.port,
        timeout_keep_alive=settings.server.timeout_keep_alive,
        reload=settings.server.debug,
        log_level="debug" if settings.server.debug else "info",
        log_config=None,  # keep the logwarden logging setup for uvicorn's loggers
    )
