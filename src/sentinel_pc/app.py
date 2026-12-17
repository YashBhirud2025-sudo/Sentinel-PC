"""Application bootstrap and lifecycle wiring for Sentinel PC."""

from __future__ import annotations

import logging
import sys
from collections.abc import Sequence

from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication

from sentinel_pc import APP_NAME, __version__
from sentinel_pc.config.defaults import (
    LOW_OVERHEAD_OVERVIEW_INTERVAL_MS,
    LOW_OVERHEAD_PROCESS_INTERVAL_MS,
)
from sentinel_pc.config.settings import load_settings
from sentinel_pc.logging_setup import LOGGER_NAME, configure_logging
from sentinel_pc.services.collection_service import CollectionService, CollectionWorker
from sentinel_pc.ui.windows.main_window import MainWindow


def run_gui(argv: Sequence[str] | None = None) -> int:
    """Initialize logging, settings, worker service, and main Qt event loop."""
    configure_logging()
    logger = logging.getLogger(f"{LOGGER_NAME}.app")
    logger.info("Starting %s v%s (Release 1 MVP)", APP_NAME, __version__)

    load_result = load_settings()
    settings = load_result.settings

    overview_ms = (
        LOW_OVERHEAD_OVERVIEW_INTERVAL_MS
        if settings.low_overhead_mode
        else settings.overview_interval_ms
    )
    process_ms = (
        LOW_OVERHEAD_PROCESS_INTERVAL_MS
        if settings.low_overhead_mode
        else settings.process_interval_ms
    )

    qt_args = list(argv) if argv is not None else sys.argv
    existing_app = QApplication.instance()
    owns_app = existing_app is None
    app: QCoreApplication = existing_app if existing_app is not None else QApplication(qt_args)

    worker = CollectionWorker(
        overview_interval_ms=overview_ms,
        process_interval_ms=process_ms,
    )
    service = CollectionService(worker=worker)
    window = MainWindow(
        settings=settings,
        collection_service=service,
        startup_warning=load_result.warning,
    )

    app.aboutToQuit.connect(service.stop)
    window.show()
    service.start()

    try:
        if owns_app:
            return int(app.exec())
        return 0
    finally:
        service.stop()
        logger.info("Shutdown complete for %s", APP_NAME)
