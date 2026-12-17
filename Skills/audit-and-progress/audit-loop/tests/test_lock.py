"""Exercise the audit lock across real controller process boundaries."""

import select
import subprocess
import sys
from pathlib import Path

import pytest

LIB = Path(__file__).resolve().parent.parent / "lib" / "lock.py"


def run_lock(root, command="hold"):
    return subprocess.run(
        [sys.executable, str(LIB), command],
        cwd=root,
        input="",
        capture_output=True,
        text=True,
        timeout=5,
    )


@pytest.fixture
def holder(tmp_path):
    with subprocess.Popen(
        [sys.executable, str(LIB), "hold"],
        cwd=tmp_path,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as process:
        assert select.select([process.stdout], [], [], 5)[0], "no lock status"
        if process.stdout.readline() != "ok\n":
            _, error = process.communicate(timeout=5)
            pytest.fail(f"lock holder exited before acquiring: {error}")
        try:
            yield process
        finally:
            if process.poll() is None:
                process.communicate(timeout=5)


def test_second_controller_cannot_start_while_first_is_alive(tmp_path, holder):
    outcome = run_lock(tmp_path)
    assert outcome.returncode == 2
    assert "already running" in outcome.stderr
    assert holder.poll() is None


def test_closing_owned_handle_releases_lock(tmp_path, holder):
    holder.communicate(timeout=5)
    assert holder.returncode == 0
    assert run_lock(tmp_path).returncode == 0


def test_crashed_process_releases_lock(tmp_path, holder):
    holder.kill()
    holder.communicate(timeout=5)
    assert run_lock(tmp_path).returncode == 0


def test_bad_command_exits_2(tmp_path):
    assert run_lock(tmp_path, "bogus").returncode == 2
