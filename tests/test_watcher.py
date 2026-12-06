import tempfile
import time
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch

from watchdog.events import FileModifiedEvent

from postgrescodegen.watcher import WatcherHandler


class WatcherHandlerTests(unittest.TestCase):
    def test_sql_change_burst_is_debounced_and_non_sql_is_ignored(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            input_path = root / "input"
            input_path.mkdir()
            sql_file = input_path / "functions" / "select.sql"
            text_file = input_path / "README.txt"
            processed = Event()
            calls = []

            def process_changes(*args):
                calls.append(args)
                processed.set()

            with (
                patch("postgrescodegen.watcher.DEBOUNCE_SECONDS", 0.05),
                patch(
                    "postgrescodegen.watcher.process_changed_script_files",
                    side_effect=process_changes,
                ),
            ):
                handler = WatcherHandler(
                    root / "resources",
                    input_path,
                    root / "output",
                    "api.db",
                    False,
                    None,
                )
                handler.start()
                try:
                    handler.on_any_event(FileModifiedEvent(str(text_file)))
                    handler.on_any_event(FileModifiedEvent(str(sql_file)))
                    time.sleep(0.02)
                    handler.on_any_event(FileModifiedEvent(str(sql_file)))

                    self.assertTrue(processed.wait(timeout=1))
                    time.sleep(0.1)
                finally:
                    handler.stop()

            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][-1], {sql_file.resolve()})


if __name__ == "__main__":
    unittest.main()
