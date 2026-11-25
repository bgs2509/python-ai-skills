"""Host transport boundaries; use no desktop, credentials or network."""
from contextlib import ExitStack
import json
import os
import uuid

import pytest

import pi_orca_transport as tr


@pytest.fixture
def setup(tmp_path, monkeypatch):
    root = tmp_path/'profile'
    root.mkdir(mode=0o700)
    for name in ('control', 'grants', 'roles', 'workspaces', 'desktop'):
        (root/name).mkdir(mode=0o700, parents=True)
    for role in ('coordinator', 'tester'):
        w = root/'workspaces'/role
        (w/'.git').mkdir(parents=True)
        s = root/'roles'/role
        s.mkdir(mode=0o700)
        f = root/'grants'/f'{role}.json'
        f.write_text(json.dumps(dict(role=role, workspace=str(w), state=str(s))))
        f.chmod(0o600)
    tr.publish(root/'policy.json', {'roleGrants': True, 'hostTransport': True})
    tr.publish(root/'pins.json', {'bin/pi_orca_transport.py': 'fixture', 'bin/pi_revision_packet.py': 'fixture',
                                  'bin/pi_handoff_protocol.py':'fixture'})
    monkeypatch.setenv('ORCA_USER_DATA_PATH', str(root/'desktop'))
    monkeypatch.setenv('ORCA_TERMINAL_HANDLE', 'term_owner')
    monkeypatch.chdir(root/'workspaces/coordinator')
    return root


def test_no_other_profile_or_role_can_dispatch(setup, monkeypatch):
    monkeypatch.chdir(setup/'workspaces/tester')
    with pytest.raises(ValueError):
        tr.owner(setup)
    monkeypatch.chdir(setup/'workspaces/coordinator')
    monkeypatch.setenv('ORCA_USER_DATA_PATH', '/other')
    with pytest.raises(ValueError):
        tr.owner(setup)


def test_stray_executable_cannot_enable_transport(setup):
    (setup/'policy.json').unlink()
    tr.publish(setup/'policy.json', {'roleGrants': True})
    with pytest.raises(ValueError, match='not enabled'):
        tr.owner(setup)


def test_request_id_cannot_name_a_path(setup):
    with pytest.raises(ValueError):
        tr.slot(setup, '../grants')


def test_at_most_one_publication_and_no_symlink_read(setup):
    path = setup/'control/file'
    tr.publish(path, {'first': True})
    with pytest.raises(FileExistsError):
        tr.publish(path, {'first': False})
    alias = path.with_name('alias')
    alias.symlink_to(path)
    with pytest.raises(OSError):
        tr.read(alias)
    assert tr.read(path) == {'first': True}


def test_revision_fences_recreated_grant(setup):
    identity = tr.owner(setup)
    grant = setup/'grants/coordinator.json'
    replacement = grant.with_suffix('.next')
    replacement.write_bytes(grant.read_bytes())
    replacement.chmod(0o600)
    os.replace(replacement, grant)
    assert tr.owner(setup) != identity


@pytest.mark.parametrize(('outcome','sha'), [('ready','a'*40), ('succeeded','deadbeef'),
                                           ('failed','x'*40), ('failed','a'*40+'\n')])
def test_only_fixed_outcomes_and_full_git_revision(outcome, sha):
    with pytest.raises(ValueError):
        tr.outcome_fields(outcome, sha)


def test_uncertain_start_cannot_replay(setup, monkeypatch):
    calls = []
    def lost(*args, **kwargs):
        calls.append(args)
        raise TimeoutError
    monkeypatch.setattr(tr, 'native', lost)
    key = uuid.uuid4().hex
    with pytest.raises(TimeoutError):
        tr.dispatch(setup, key, 'tester', 'Verify the fixture.')
    with pytest.raises(FileExistsError):
        tr.dispatch(setup, key, 'tester', 'Verify the fixture.')
    assert len(calls) == 1 and tr.slot(setup, key).is_dir()


def test_pane_rejects_intent_after_coordinator_grant_replacement(setup, monkeypatch):
    key = uuid.uuid4().hex
    origin = tr.owner(setup)
    target = tr.grant_record(setup, 'tester')
    monkeypatch.chdir(setup/'workspaces/tester')
    monkeypatch.setenv('ORCA_TERMINAL_HANDLE', 'term_tester')
    d = tr.slot(setup, key)
    d.mkdir(mode=0o700)
    with ExitStack() as stack:
        pane = tr.Pane(setup, target['revision'], stack)
        tr.publish(d/'binding', dict(origin=origin, target=target, pane=pane.path.name,
                                      terminal='term_tester', request=key))
        tr.publish(d/'intent', tr.outcome_fields('failed', 'b'*40))
        tr.publish(pane.path/'request', key)
        grant = setup/'grants/coordinator.json'
        grant.touch()
        with pytest.raises(ValueError, match='assignment changed'):
            pane.poll()
        assert pane.process is None and not (d/'sent').exists()
    assert not pane.path.exists()


def test_no_result_from_dispatch_identity_mismatch(setup, monkeypatch):
    b = dict(dispatchId='ctx_fixture', taskId='task_fixture', runId='run_fixture', terminal='term_tester')
    monkeypatch.setattr(tr, 'native', lambda *args: {**b, 'terminal': 'term_other'})
    with pytest.raises(ValueError, match='identity'):
        tr.observe(setup, b)


def test_start_refuses_unassigned_target_and_raw_control_chars(setup, monkeypatch):
    monkeypatch.setattr(tr, 'native', lambda *a, **kw: pytest.fail('unexpected native command'))
    for target, brief in [('unassigned', 'test'), ('../tester','test'), ('tester', '\x1b[2J'),
                          ('tester', 'x'*8193)]:
        key = uuid.uuid4().hex
        with pytest.raises(ValueError):
            tr.dispatch(setup, key, target, brief)
        assert not tr.slot(setup, key).exists()
