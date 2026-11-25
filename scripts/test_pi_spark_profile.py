"""Fail-closed boundaries of the dedicated Spark worker installation."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

import pi_spark_profile as spark


@pytest.fixture
def install_inputs(tmp_path):
    root = tmp_path / 'profile'
    provider = tmp_path / 'models.json'
    provider.write_text(json.dumps({'providers': {'spark': {
        'baseUrl': 'https://spark.example/v1', 'apiKey': '!grep ^KEY= /keys | cut -d= -f2-',
        'api': 'openai-completions', 'models': [{'id': 'qwen-test'}]}}}))
    return root, Path(__file__), Path(sys.executable), tmp_path, provider


def test_installer_is_repeatable_and_does_not_grant(install_inputs):
    args = install_inputs
    root = args[0]
    spark.install(*args)
    first = (root / 'bin/pi').stat().st_ino
    spark.install(*args)
    assert (root / 'bin/pi').stat().st_ino == first
    assert not list((root / 'grants').iterdir())
    entry = root / 'bin/pi'
    entry.chmod(0o700)
    entry.write_bytes(entry.read_bytes() + b'\n')
    entry.chmod(0o500)
    with pytest.raises(ValueError):
        spark.install(*args)
    refused = subprocess.run([root/'start'], capture_output=True, timeout=4)
    assert refused.returncode != 0 and b'pin mismatch' in refused.stderr
    assert not list((root/'desktop').iterdir())
    assert not (root/'bin/pi_orca_transport.py').exists()


def test_refused_in_place_enable_leaves_no_optional_files(install_inputs):
    root = install_inputs[0]
    spark.install(*install_inputs, role_grants=True)
    with pytest.raises(ValueError, match='differs'):
        spark.install(*install_inputs, role_grants=True, transport=True)
    assert not (root/'bin/pi_orca_transport.py').exists() and not (root/'control').exists()


@pytest.mark.parametrize('module', ['pi_orca_transport.py', 'pi_revision_packet.py', 'pi_handoff_protocol.py'])
def test_transport_only_with_roles_and_pins_checked_before_startup(install_inputs, module):
    root = install_inputs[0]
    with pytest.raises(ValueError, match='role grants'):
        spark.install(*install_inputs, transport=True)
    assert not root.exists()
    spark.install(*install_inputs, role_grants=True, transport=True)
    spark.install(*install_inputs, role_grants=True, transport=True)
    assert not list((root/'control').iterdir()) and not list((root/'grants').iterdir())
    assert 'bin/'+module in json.loads((root/'pins.json').read_text())
    installed = root/'bin'/module
    mode = installed.stat().st_mode & 0o777
    if mode == 0o500:
        installed.chmod(0o400)
        denied = subprocess.run([root/'start'], capture_output=True, timeout=4)
        assert denied.returncode and b'unsafe launcher installation' in denied.stderr
    installed.chmod(0o600)
    installed.write_bytes(installed.read_bytes()+b'\n')
    installed.chmod(mode)
    refused = subprocess.run([root/'start'], capture_output=True, timeout=4)
    assert refused.returncode != 0 and b'pin mismatch' in refused.stderr
    assert not list((root/'desktop').iterdir())


@pytest.mark.parametrize('bad', ['http://spark.example/v1', 'https://u:p@spark.example/v1',
                                  'https://spark.example:8080/v1', 'https://spark.example/v1?q=1'])
def test_non_https_or_overbroad_endpoint_is_refused(bad):
    with pytest.raises(ValueError):
        spark.endpoint_host(bad)


def test_resolver_is_data_not_shell(tmp_path):
    key = tmp_path / 'keys'
    key.write_text('OTHER=never\nTOKEN=fixture\n')
    key.chmod(0o600)
    spec = f'!grep ^TOKEN= {key} | cut -d= -f2-'
    assert spark.credential(spec) == b'fixture'
    with pytest.raises(ValueError):
        spark.credential(spec + '; echo never')
    key.chmod(0o644)
    with pytest.raises(ValueError):
        spark.credential(spec)


@pytest.mark.parametrize('role', ['coordinator', 'tester', 'reviewer'])
def test_nonworker_spark_requires_explicit_role_profile(tmp_path, role):
    cwd = tmp_path/'workspaces'/role
    state = tmp_path/'roles'/role
    (cwd/'.git').mkdir(parents=True)
    state.mkdir(mode=0o700, parents=True)
    (tmp_path/'grants').mkdir()
    grant = tmp_path/'grants'/f'{role}.json'
    grant.write_text(json.dumps(dict(role=role, workspace=str(cwd), state=str(state))))
    grant.chmod(0o600)
    with pytest.raises(ValueError):
        spark.assigned(tmp_path, cwd)
    assert spark.assigned(tmp_path, cwd, role_grants=True)[0] == grant


def test_crossed_assignment_is_refused_before_provider_access(tmp_path):
    root = tmp_path / 'root'
    for name in ('workspaces/a/.git', 'workspaces/b/.git', 'roles/a', 'roles/b', 'grants'):
        (root / name).mkdir(parents=True, mode=0o700)
    grant = root / 'grants/a.json'
    grant.write_text(json.dumps(dict(role='worker', workspace=str(root/'workspaces/b'), state=str(root/'roles/b'))))
    grant.chmod(0o600)
    with pytest.raises(ValueError, match='assignment'):
        spark.assigned(root, root / 'workspaces/a')
