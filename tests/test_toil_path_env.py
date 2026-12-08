"""Regression tests for the toil submit PATH handling.

Covers the three runtime checks from PR #422's test plan as CI-executable
unit tests: get_submit_command() must never emit a leading empty PATH
entry (POSIX "search CWD first"), must prepend the venv bin when
RIDGEBACK_TOIL is an absolute path, and the legacy ACCESS-app branch must
prepend its conda env onto the inherited PATH without KeyError when the
venv prepend was skipped.
"""

import os
import subprocess
import sys
from getpass import getuser
from types import SimpleNamespace

from django.test import SimpleTestCase, override_settings

from submitter.toil_submitter import ToilJobSubmitter


class ToilRequiredSettingsTests(SimpleTestCase):
    def test_empty_toil_is_rejected(self):
        result = subprocess.run(
            [sys.executable, "-c", "import ridgeback.settings"],
            env={**os.environ, "RIDGEBACK_TOIL": ""},
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ImproperlyConfigured", result.stderr)
        self.assertIn("RIDGEBACK_TOIL", result.stderr)


def _fake_submitter(github="mskcc/some-app"):
    # get_submit_command only touches these attributes; the @userswitch
    # decorator short-circuits when self.user == getuser().
    return SimpleNamespace(
        user=getuser(),
        _command_line=lambda: ["toil-cwl-runner", "pipeline.cwl"],
        job_work_dir="/work",
        job_tmp_dir="/tmp",
        batch_system=SimpleNamespace(logfileName="toil.log"),
        batch_system_args_env="TOIL_SLURM_ARGS",
        _service_queue=lambda: [],
        _job_group=lambda: [],
        _tool_args=lambda: [],
        _leader_args=lambda: [],
        app=SimpleNamespace(github=github),
        job_id="job-1",
        partition="partition",
    )


def _submit_env(submitter):
    *_, env = ToilJobSubmitter.get_submit_command(submitter)
    return env


class ToilSubmitPathTests(SimpleTestCase):
    @override_settings(CWLTOIL="toil-cwl-runner", ACCESS_LEGACY_APP_ENV_MAP={})
    def test_bare_cwltoil_leaves_path_inherited(self):
        # Default bare command name: no PATH override at all (inherited from
        # the parent env) — crucially NOT ":<PATH>" with a CWD-search entry.
        env = _submit_env(_fake_submitter())
        self.assertNotIn("PATH", env)

    @override_settings(
        CWLTOIL="/opt/ridgeback-venv/bin/toil-cwl-runner",
        ACCESS_LEGACY_APP_ENV_MAP={},
    )
    def test_absolute_cwltoil_prepends_venv_bin(self):
        env = _submit_env(_fake_submitter())
        self.assertTrue(env["PATH"].startswith("/opt/ridgeback-venv/bin:"))
        self.assertIn(os.environ.get("PATH", ""), env["PATH"])
        self.assertFalse(env["PATH"].startswith(":"))

    @override_settings(
        CWLTOIL="toil-cwl-runner",
        ACCESS_LEGACY_APP_ENV_MAP={"legacy-app": "/opt/conda/env/bin"},
    )
    def test_legacy_app_prepends_conda_without_keyerror(self):
        # Bare CWLTOIL means env has no PATH yet; the legacy branch must fall
        # back to the inherited PATH instead of raising KeyError.
        env = _submit_env(_fake_submitter(github="mskcc/legacy-app-pipeline"))
        self.assertTrue(env["PATH"].startswith("/opt/conda/env/bin:"))
        self.assertIn(os.environ.get("PATH", ""), env["PATH"])
