import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from postgrescodegen.classes import DbCredentials, PostgresFileResult
from postgrescodegen.processor import process_changed_script_files


class ProcessChangedScriptFilesTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        self.resources_path = self.root / "resources"
        self.user_scripts_path = self.root / "input"
        self.output_path = self.root / "output"
        self.credentials = DbCredentials(
            "localhost", 5432, "db", "user", "pass"
        )

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_function_change_rolls_only_changed_function_file(self):
        function_file = self.user_scripts_path / "functions" / "select.sql"
        files = PostgresFileResult([], [], [function_file])
        with (
            patch(
                "postgrescodegen.processor.get_postgres_files_in_directory",
                return_value=files,
            ),
            patch("postgrescodegen.processor.run_in_script_file") as run_script,
            patch(
                "postgrescodegen.processor.process_all_script_files"
            ) as process_all,
        ):
            process_changed_script_files(
                self.resources_path,
                self.user_scripts_path,
                self.output_path,
                "api.db",
                True,
                self.credentials,
                {function_file},
            )

        run_script.assert_called_once_with(self.credentials, function_file)
        process_all.assert_called_once_with(
            self.resources_path,
            self.user_scripts_path,
            self.output_path,
            "api.db",
            False,
            None,
        )

    def test_type_change_uses_full_ordered_roll(self):
        type_file = self.user_scripts_path / "types" / "type.sql"
        files = PostgresFileResult([type_file], [], [])
        with (
            patch(
                "postgrescodegen.processor.get_postgres_files_in_directory",
                return_value=files,
            ),
            patch("postgrescodegen.processor.run_in_script_file") as run_script,
            patch(
                "postgrescodegen.processor.process_all_script_files"
            ) as process_all,
        ):
            process_changed_script_files(
                self.resources_path,
                self.user_scripts_path,
                self.output_path,
                "api.db",
                True,
                self.credentials,
                {type_file},
            )

        run_script.assert_not_called()
        process_all.assert_called_once_with(
            self.resources_path,
            self.user_scripts_path,
            self.output_path,
            "api.db",
            True,
            self.credentials,
        )


if __name__ == "__main__":
    unittest.main()
