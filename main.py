from __future__ import annotations

import logging
import sys

from PySide6.QtWidgets import QApplication

from config.settings import LOG_DIR
from ui.main_window import MainWindow
from ui.theme import DARK_STYLESHEET
from utils.logging_config import configure_logging

logger = logging.getLogger(__name__)


def main() -> int:
    configure_logging(LOG_DIR)
    logger.info("Starting Object Vision Pro...")

    app = QApplication(sys.argv)
    app.setApplicationName("Object Vision Pro")
    app.setStyleSheet(DARK_STYLESHEET)

    window = MainWindow()
    window.show()

    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
