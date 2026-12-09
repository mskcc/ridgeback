"""Tests for the required Nextflow executable setting."""

import os
import subprocess
import sys

from django.test import SimpleTestCase


class NextflowRequiredSettingsTests(SimpleTestCase):
    def test_empty_nextflow_is_rejected(self):
        result = subprocess.run(
            [sys.executable, "-c", "import ridgeback.settings"],
            env={**os.environ, "RIDGEBACK_NEXTFLOW": ""},
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ImproperlyConfigured", result.stderr)
        self.assertIn("RIDGEBACK_NEXTFLOW", result.stderr)
