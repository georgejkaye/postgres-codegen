import os
import tempfile
import unittest
from pathlib import Path

from postgrescodegen.files import write_python_file


class WritePythonFileTests(unittest.TestCase):
    def test_unchanged_content_does_not_update_file_mtime(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output_root = Path(temporary_directory)
            output_file = write_python_file(
                output_root,
                "api.db.types.generated",
                "class Generated:\n    pass\n",
            )
            old_mtime_ns = 1_000_000_000
            os.utime(output_file, ns=(old_mtime_ns, old_mtime_ns))

            write_python_file(
                output_root,
                "api.db.types.generated",
                "class Generated:\n    pass\n",
            )

            self.assertEqual(output_file.stat().st_mtime_ns, old_mtime_ns)


if __name__ == "__main__":
    unittest.main()
