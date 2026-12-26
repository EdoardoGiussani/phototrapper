"""Start the Phototrapper application. Run with:  python main.py"""

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from phototrapper import ffmpeg_tools, settings
from phototrapper.library import Library
from phototrapper.main_window import MainWindow


def choose_library_folder() -> Path | None:
    """Use the remembered library folder, or ask the user for one on first run."""
    folder = settings.get_library_folder()
    if folder is None:
        chosen = QFileDialog.getExistingDirectory(None, "Choose the folder where videos will be stored")
        if not chosen:
            return None
        folder = Path(chosen)
        settings.set_library_folder(folder)
    return folder


def main() -> int:
    app = QApplication(sys.argv)

    if ffmpeg_tools.find_ffmpeg() is None:
        QMessageBox.warning(None, "ffmpeg missing",
                            "ffmpeg was not found. Cutting and exporting will not work.\n"
                            "See README.md for how to install it.")

    folder = choose_library_folder()
    if folder is None:
        return 0

    window = MainWindow(Library(folder))
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
