"""The single window of the application."""

from pathlib import Path

from PySide6.QtCore import QEventLoop, Qt, QUrl, Signal
from PySide6.QtGui import QShortcut
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (
    QApplication, QCompleter, QFileDialog, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMainWindow, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from phototrapper import ffmpeg_tools
from phototrapper.library import Library
from phototrapper.trim_slider import TrimSlider


def format_time(milliseconds: int) -> str:
    """1234567 -> '20:34.5'"""
    seconds = milliseconds / 1000
    return f"{int(seconds // 60):02d}:{seconds % 60:04.1f}"


def parse_time(text: str) -> float:
    """'1:05.5' or '65.5' -> 65.5 seconds. Raises ValueError on bad input."""
    parts = text.strip().split(":")
    if len(parts) == 1:
        return float(parts[0])
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    raise ValueError(f"Cannot understand time '{text}'")


class ClickableVideo(QVideoWidget):
    """A video widget that tells when it is clicked."""

    clicked = Signal()

    def mousePressEvent(self, event) -> None:
        self.clicked.emit()


class MainWindow(QMainWindow):
    def __init__(self, library: Library):
        super().__init__()
        self.library = library
        self.current_video: str | None = None
        self.setWindowTitle(f"Phototrapper - {library.folder}")
        self.resize(1200, 700)

        self._build_player()
        self._build_ui()
        self.refresh_video_list()

    # ---- building the window ---------------------------------------------

    def _build_player(self) -> None:
        self.player = QMediaPlayer(self)
        self.audio = QAudioOutput(self)
        self.player.setAudioOutput(self.audio)
        self.video_widget = ClickableVideo()
        self.video_widget.clicked.connect(self.toggle_play)
        self.player.setVideoOutput(self.video_widget)
        self.player.positionChanged.connect(self._on_position_changed)
        self.player.durationChanged.connect(self._on_duration_changed)

    def _build_ui(self) -> None:
        # Left column: import button, filter, video list
        self.import_button = QPushButton("Import from SD card...")
        self.import_button.clicked.connect(self.import_from_sd_card)
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("Filter by name or label")
        self.filter_edit.textChanged.connect(self.refresh_video_list_keeping_selection)
        self.video_list = QListWidget()
        self.video_list.currentItemChanged.connect(self._on_video_selected)
        self.delete_button = QPushButton("Delete video")
        self.delete_button.clicked.connect(self.delete_video)

        left = QVBoxLayout()
        left.addWidget(self.import_button)
        left.addWidget(self.filter_edit)
        left.addWidget(self.video_list)
        left.addWidget(self.delete_button)

        # Right column: player, labels, cut, export
        right = QVBoxLayout()
        right.addWidget(self.video_widget, stretch=1)
        right.addLayout(self._build_player_controls())
        right.addWidget(self._build_labels_box())
        right.addWidget(self._build_cut_box())
        self.export_button = QPushButton("Export for YouTube...")
        self.export_button.clicked.connect(self.export_video)
        right.addWidget(self.export_button)

        layout = QHBoxLayout()
        layout.addLayout(left, stretch=1)
        layout.addLayout(right, stretch=3)
        central = QWidget()
        central.setLayout(layout)
        self.setCentralWidget(central)

    def _build_player_controls(self) -> QHBoxLayout:
        self.play_button = QPushButton("Play / Pause")
        self.play_button.clicked.connect(self.toggle_play)
        QShortcut(Qt.Key_Space, self, self.toggle_play)  # text fields still get their spaces
        self.slider = TrimSlider()
        self.slider.position_moved.connect(self.player.setPosition)
        self.slider.start_moved.connect(self._on_start_handle_moved)
        self.slider.end_moved.connect(self._on_end_handle_moved)
        self.time_label = QLabel("00:00.0")
        controls = QHBoxLayout()
        controls.addWidget(self.play_button)
        controls.addWidget(self.slider, stretch=1)
        controls.addWidget(self.time_label)
        return controls

    def _build_labels_box(self) -> QGroupBox:
        self.labels_list = QListWidget()
        self.labels_list.setMaximumHeight(80)
        self.label_edit = QLineEdit()
        self.label_edit.setPlaceholderText("New label (e.g. fox, night)")
        self.label_edit.returnPressed.connect(self.add_label)
        add_button = QPushButton("Add label")
        add_button.clicked.connect(self.add_label)
        remove_button = QPushButton("Remove selected")
        remove_button.clicked.connect(self.remove_label)

        row = QHBoxLayout()
        row.addWidget(self.label_edit)
        row.addWidget(add_button)
        row.addWidget(remove_button)
        layout = QVBoxLayout()
        layout.addWidget(self.labels_list)
        layout.addLayout(row)
        box = QGroupBox("Labels")
        box.setLayout(layout)
        return box

    def _build_cut_box(self) -> QGroupBox:
        # The handles on the slider always follow the text of these two fields
        self.start_edit = QLineEdit()
        self.start_edit.textChanged.connect(lambda text: self._move_handle(self.slider.set_start, text))
        self.end_edit = QLineEdit()
        self.end_edit.textChanged.connect(lambda text: self._move_handle(self.slider.set_end, text))
        start_now = QPushButton("Use current time")
        start_now.clicked.connect(lambda: self.start_edit.setText(format_time(self.player.position())))
        end_now = QPushButton("Use current time")
        end_now.clicked.connect(lambda: self.end_edit.setText(format_time(self.player.position())))
        cut_button = QPushButton("Cut (save as new video)")
        cut_button.clicked.connect(self.cut_video)

        layout = QHBoxLayout()
        layout.addWidget(QLabel("Start"))
        layout.addWidget(self.start_edit)
        layout.addWidget(start_now)
        layout.addWidget(QLabel("End"))
        layout.addWidget(self.end_edit)
        layout.addWidget(end_now)
        layout.addWidget(cut_button)
        box = QGroupBox("Cut (times as mm:ss.s or seconds)")
        box.setLayout(layout)
        return box

    # ---- video list -------------------------------------------------------

    def refresh_video_list(self) -> None:
        filter_text = self.filter_edit.text().lower()
        self.video_list.clear()
        for name in self.library.video_names():
            labels = self.library.labels_of(name)
            searchable = (name + " " + " ".join(labels)).lower()
            if filter_text and filter_text not in searchable:
                continue
            item = QListWidgetItem(f"{name}   [{', '.join(labels)}]")
            item.setData(Qt.UserRole, name)
            self.video_list.addItem(item)

    def refresh_video_list_keeping_selection(self) -> None:
        selected = self.current_video
        self.video_list.blockSignals(True)
        self.refresh_video_list()
        for row in range(self.video_list.count()):
            if self.video_list.item(row).data(Qt.UserRole) == selected:
                self.video_list.setCurrentRow(row)
        self.video_list.blockSignals(False)

    def _on_video_selected(self, item: QListWidgetItem | None, _previous=None) -> None:
        if item is None:
            self.current_video = None
            self.player.stop()
            return
        self.current_video = item.data(Qt.UserRole)
        self.player.setSource(QUrl.fromLocalFile(str(self.library.video_path(self.current_video))))
        self.player.play()
        self._on_duration_changed(self.player.duration())
        self.refresh_labels()

    def _require_video(self) -> bool:
        if self.current_video is None:
            QMessageBox.information(self, "No video", "Select a video first.")
            return False
        return True

    # ---- player -----------------------------------------------------------

    def toggle_play(self) -> None:
        if self.player.playbackState() == QMediaPlayer.PlayingState:
            self.player.pause()
        else:
            # Outside the chosen part, or (almost) at its end: play it from the start
            almost_end = self.slider.end - 100
            if not self.slider.start <= self.player.position() < almost_end:
                self.player.setPosition(self.slider.start)
            self.player.play()

    def _on_position_changed(self, position: int) -> None:
        self.slider.set_position(position)
        self.time_label.setText(format_time(position))
        playing = self.player.playbackState() == QMediaPlayer.PlayingState
        if playing and self.slider.end and position >= self.slider.end:  # end is 0 while a video is opening
            self.player.pause()

    def _on_duration_changed(self, duration: int) -> None:
        """A video was opened: choose all of it."""
        self.slider.set_duration(duration)
        self.start_edit.setText(format_time(0))
        self.end_edit.setText(format_time(duration))

    # ---- start and end of the cut -----------------------------------------

    def _on_start_handle_moved(self, milliseconds: int) -> None:
        self.start_edit.setText(format_time(milliseconds))
        self._show_frame(milliseconds)

    def _on_end_handle_moved(self, milliseconds: int) -> None:
        self.end_edit.setText(format_time(milliseconds))
        self._show_frame(milliseconds)

    def _show_frame(self, milliseconds: int) -> None:
        self.player.pause()
        self.player.setPosition(milliseconds)

    def _move_handle(self, set_value, text: str) -> None:
        try:
            set_value(round(parse_time(text) * 1000))
        except ValueError:
            pass  # the time is still being typed

    # ---- labels -----------------------------------------------------------

    def refresh_labels(self) -> None:
        self.labels_list.clear()
        if self.current_video:
            self.labels_list.addItems(self.library.labels_of(self.current_video))
        completer = QCompleter(self.library.all_labels())
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.label_edit.setCompleter(completer)

    def add_label(self) -> None:
        label = self.label_edit.text().strip().lower()
        if not label or not self._require_video():
            return
        labels = self.library.labels_of(self.current_video)
        if label not in labels:
            self.library.set_labels(self.current_video, labels + [label])
        self.label_edit.clear()
        self.refresh_labels()
        self.refresh_video_list_keeping_selection()

    def remove_label(self) -> None:
        item = self.labels_list.currentItem()
        if item is None or not self._require_video():
            return
        labels = [label for label in self.library.labels_of(self.current_video) if label != item.text()]
        self.library.set_labels(self.current_video, labels)
        self.refresh_labels()
        self.refresh_video_list_keeping_selection()

    # ---- actions ----------------------------------------------------------

    def _show_status(self, message: str) -> None:
        """Show a message at the bottom of the window, even while it is busy."""
        self.statusBar().showMessage(message)
        QApplication.processEvents(QEventLoop.ExcludeUserInputEvents)

    def import_from_sd_card(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Choose the SD card (or any folder with videos)")
        if not folder:
            return
        self.player.pause()
        self._show_status("Looking for new videos...")
        try:
            imported = self.library.import_from_folder(Path(folder), self._show_import_progress)
        except Exception as error:
            QMessageBox.critical(self, "Import failed", str(error))
            return
        finally:
            self.statusBar().clearMessage()
            self.refresh_video_list()
        QMessageBox.information(self, "Import finished", f"Imported {len(imported)} new video(s).")

    def _show_import_progress(self, number: int, total: int) -> None:
        self._show_status(f"Importing video {number} of {total}...")

    def delete_video(self) -> None:
        if not self._require_video():
            return
        answer = QMessageBox.question(self, "Delete", f"Delete '{self.current_video}' from the library?")
        if answer != QMessageBox.Yes:
            return
        self.player.stop()
        self.player.setSource(QUrl())  # release the file so it can be deleted
        self.library.remove_video(self.current_video)
        self.current_video = None
        self.refresh_video_list()

    def cut_video(self) -> None:
        if not self._require_video():
            return
        try:
            start = parse_time(self.start_edit.text())
            end = parse_time(self.end_edit.text())
        except ValueError as error:
            QMessageBox.warning(self, "Bad time", str(error))
            return
        if end <= start:
            QMessageBox.warning(self, "Bad time", "End must be after start.")
            return

        source = self.library.video_path(self.current_video)
        destination = self.library.videos_folder / f"{source.stem}_cut_{start:g}-{end:g}s.mp4"
        self.player.pause()
        self._show_status(f"Cutting {source.name}, please wait...")
        try:
            ffmpeg_tools.cut_video(source, destination, start, end)
        except Exception as error:
            QMessageBox.critical(self, "Cut failed", str(error))
            return
        finally:
            self.statusBar().clearMessage()
        self.library.add_video(destination, destination.name, labels=self.library.labels_of(self.current_video))
        self.refresh_video_list()
        QMessageBox.information(self, "Cut done", f"Saved as {destination.name}")

    def export_video(self) -> None:
        if not self._require_video():
            return
        source = self.library.video_path(self.current_video)
        labels = "_".join(self.library.labels_of(self.current_video))
        suggested_name = f"{source.stem}_{labels}.mp4" if labels else f"{source.stem}.mp4"
        destination, _ = QFileDialog.getSaveFileName(self, "Export for YouTube", suggested_name, "MP4 video (*.mp4)")
        if not destination:
            return
        self.player.pause()
        self._show_status(f"Exporting {source.name}, please wait...")
        try:
            ffmpeg_tools.export_for_youtube(source, Path(destination))
        except Exception as error:
            QMessageBox.critical(self, "Export failed", str(error))
            return
        finally:
            self.statusBar().clearMessage()
        QMessageBox.information(self, "Export done", f"Saved to {destination}")
