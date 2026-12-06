import logging
import time

from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
from typing import Optional

from watchdog.events import FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from postgrescodegen.classes import DbCredentials
from postgrescodegen.processor import process_changed_script_files


logger = logging.getLogger(__name__)
DEBOUNCE_SECONDS = 1.0


class WatcherHandler(FileSystemEventHandler):
    def __init__(
        self,
        internal_scripts_path: Path,
        user_scripts_path: Path,
        output_package_dir: Path,
        output_module_name: str,
        roll_scripts: bool,
        db_credentials: Optional[DbCredentials],
    ):
        self.internal_scripts_path = internal_scripts_path
        self.user_scripts_path = user_scripts_path.resolve()
        self.output_package_dir = output_package_dir
        self.output_module_name = output_module_name
        self.roll_scripts = roll_scripts
        self.db_credentials = db_credentials
        self._changed_files: Queue[Optional[Path]] = Queue()
        self._stopping = Event()
        self._worker = Thread(target=self._process_changes, daemon=True)

    def start(self) -> None:
        self._worker.start()

    def stop(self) -> None:
        self._stopping.set()
        self._changed_files.put(None)
        self._worker.join()

    def on_any_event(self, event: FileSystemEvent) -> None:
        if event.is_directory or event.event_type not in {
            "created",
            "modified",
            "deleted",
            "moved",
        }:
            return

        event_paths = [event.src_path]
        if destination := getattr(event, "dest_path", None):
            event_paths.append(destination)

        for event_path in event_paths:
            path = Path(event_path).resolve()
            if path.suffix.lower() == ".sql" and path.is_relative_to(
                self.user_scripts_path
            ):
                self._changed_files.put(path)

    def _process_changes(self) -> None:
        while not self._stopping.is_set():
            first_path = self._changed_files.get()
            if first_path is None:
                return

            changed_files = {first_path}
            while not self._stopping.is_set():
                try:
                    changed_path = self._changed_files.get(
                        timeout=DEBOUNCE_SECONDS
                    )
                except Empty:
                    break
                if changed_path is None:
                    return
                changed_files.add(changed_path)

            if self._stopping.is_set():
                return

            try:
                process_changed_script_files(
                    self.internal_scripts_path,
                    self.user_scripts_path,
                    self.output_package_dir,
                    self.output_module_name,
                    self.roll_scripts,
                    self.db_credentials,
                    changed_files,
                )
            except Exception:
                logger.exception("Failed to process changed SQL scripts")


def start_watcher(
    internal_scripts_path: Path,
    user_scripts_path: Path,
    output_package_dir: Path,
    output_module_name: str,
    roll_scripts: bool,
    db_credentials: Optional[DbCredentials],
):
    event_handler = WatcherHandler(
        internal_scripts_path,
        user_scripts_path,
        output_package_dir,
        output_module_name,
        roll_scripts,
        db_credentials,
    )
    observer = Observer()
    observer.schedule(event_handler, str(user_scripts_path), recursive=True)
    observer.start()
    event_handler.start()
    print(f"Watching script files in: {user_scripts_path}", flush=True)

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        observer.stop()
        observer.join()
        event_handler.stop()
