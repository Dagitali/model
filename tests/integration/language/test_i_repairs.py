"""
:mod:`tests.integration.language.test_i_repairs` module.

Compare editor code actions, CLI candidates, and SDK errors.
"""

from typing import Self

import pytest

from modellang_core import v1
from modellang_core.reasoning.validation import SDKError
from tests.support.cli import invoke_json
from tests.support.editor import EditorSuite

# SECTION: TESTS


class TestRepairs(EditorSuite):
    """Prevent stale actions and preserve SDK v1 fields."""

    filename = 'demo.model'
    source = (
        'ontology: Demo\nversion: 1\nclasses:\n  - Mouse\ninstances:\n  Jerry: Moue\n'
    )

    def test_actions(self: Self) -> None:
        """Offer the same correction and reject a stale client diagnostic."""
        (row,) = self.diagnostics
        cli = invoke_json(
            dict,
            'diagnose',
            '-',
            '--json',
            source=self.source,
            expected=2,
        )['diagnostics'][0]
        assert row['data']['candidates'] == cli['candidates']
        args = dict(context=dict(diagnostics=[row]), range=row['range'])
        (action,) = self.request('codeAction', **args)
        (change,) = action['edit']['documentChanges']
        assert change['textDocument'] == self.doc
        assert change['edits'] == [dict(range=row['range'], newText='Mouse')]
        self.change(self.source + '# updated')
        assert self.request('codeAction', **args) == []

    def test_sdk(self: Self) -> None:
        """Preserve the SDK code and original diagnostic fields."""
        with pytest.raises(SDKError) as failure:
            v1.check(source=self.source)
        assert failure.value.code == 'MODEL_ERROR'
        assert failure.value.details == dict(path='<stdin>', line=6, column=10)

    def test_utf16(self: Self) -> None:
        """Convert astral code points to UTF-16 offsets for VS Code."""
        self.change('ontology: Demo\nversion: 1\nclasses:\n  - Mouse # 🐭  \n')
        (row,) = self.diagnostics
        (action,) = self.request(
            'codeAction',
            context=dict(diagnostics=[row]),
            range=row['range'],
        )
        edit = action['edit']['documentChanges'][0]['edits'][0]
        assert edit['range'] == dict(
            start=dict(line=3, character=14),
            end=dict(line=3, character=16),
        )
        assert edit['newText'] == ''


# !SECTION
