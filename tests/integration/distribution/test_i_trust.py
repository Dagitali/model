"""
:mod:`tests.integration.distribution.test_i_trust` module.

Exercise offline publisher checks and source-bound dictionary evidence.
"""

import hashlib
import json
import subprocess
import sys
from typing import Self
from unittest.mock import patch

import pytest

from modellang_core.distribution.packages import Project
from modellang_core.kernel import digest
from tests import ROOT
from tests.support.cli import cli_error, cli_output
from tests.support.package_workspace import PackageWorkspace

# SECTION: TESTS


class TestDictionaryTrust(PackageWorkspace):
    """Verify dictionaries without running client or package commands."""

    def test_archive(self: Self) -> None:
        """Check a bundled graph without invoking proof or query execution."""
        app = self.root / 'jerry'
        policy = app / 'trust.toml'
        cli_output('lock', app, '--offline')
        cli_output('build', app)
        archive = app / 'dist/jerry-1.0.0.modelpkg'
        with (
            patch.object(Project, 'check') as check,
            patch('modellang_core.execution.run') as run,
        ):
            for target in (app, archive):
                assert 'supply --trust' in cli_error('verify-dictionaries', target)
                result = cli_output('verify-dictionaries', target, '--trust', policy)
                assert 'field-club digest' in result
                assert 'MIT Nature Museum glossary' in result
            args = ('verify-dictionaries', archive, '--trust', policy, '--sha256')
            expected = hashlib.sha256(archive.read_bytes()).hexdigest()
            assert 'VERIFIED' in cli_output(*args, expected)
            archive.write_bytes(archive.read_bytes() + b'changed')
            assert 'archive digest mismatch' in cli_error(*args, expected)
            check.assert_not_called()
            run.assert_not_called()

    def test_premises(
        self: Self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """
        Trace Horn premises and reject relabeled evidence after rehashing.

        Parameters
        ----------
        monkeypatch : pytest.MonkeyPatch
            Scope trust enforcement to this client.
        """
        app = self.root / 'jerry'
        monkeypatch.setenv('MODEL_TRUST_FILE', str(app / 'trust.toml'))
        cli_output('lock', app, '--offline')
        source = app / 'src/main.model'
        cli_output('prove', source, '--certificate')
        proof = source.with_suffix('.modelproof')
        doc = json.loads(proof.read_bytes())
        evidence = doc['payload']['provenance']
        assert evidence['facts'] == [
            {'premise': 'Lesson fact line 6', 'dictionaries': ['Rodents']},
        ]
        assert evidence['rules']['Lesson.mammal_animal'] == ['Fauna', 'Rodents']
        records = json.loads((app / 'model.lock').read_bytes())['packages']
        for ns in ('Fauna', 'Rodents'):
            package = evidence['manifest']['modules'][ns]['package']
            assert package['sha256'] == records[package['name']]['sha256']
        subprocess.run(
            [sys.executable, '-IS', ROOT / 'modellang_core/kernel.py', proof],
            check=True,
        )
        assert 'VERIFIED' in cli_output('verify', proof, '--against', source)
        evidence['facts'][0]['premise'] = 'false origin'
        doc['sha256'] = digest(doc['payload'])
        proof.write_bytes(json.dumps(doc).encode())
        assert 'does not match source' in cli_error(
            'verify',
            proof,
            '--against',
            source,
        )
        evidence['rules']['Lesson.mammal_animal'] = ['Fauna']
        doc['sha256'] = digest(doc['payload'])
        proof.write_bytes(json.dumps(doc).encode())
        assert 'invalid rule provenance' in cli_error('verify', proof)

    def test_repacked_dictionary(
        self: Self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """
        Reject substituted bytes despite a consistent replacement lock.

        Parameters
        ----------
        monkeypatch : pytest.MonkeyPatch
            Enable a consumer policy after repackaging.
        """
        app = self.root / 'jerry'
        source = self.root / 'rodents/src/main.model'
        source.write_bytes(source.read_bytes().replace(b'mice', b'rats'))
        cli_output('lock', app, '--offline')
        cli_output('build', app)
        archive = app / 'dist/jerry-1.0.0.modelpkg'
        monkeypatch.setenv('MODEL_TRUST_FILE', str(app / 'trust.toml'))
        target = self.root / 'copy'
        for args in [
            ('verify-dictionaries', archive),
            ('install', archive, '--target', target),
            ('sync', app, '--frozen', '--offline'),
            ('prove', app / 'src/main.model'),
        ]:
            assert 'untrusted dictionary digest' in cli_error(*args)
        assert not target.exists()


# !SECTION
