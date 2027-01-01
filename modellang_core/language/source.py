"""
:mod:`modellang_core.language.source` module.

Read source headers, indentation, table fields, and signed atoms.
"""

from __future__ import annotations

import re
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING, Never, Self

from ..lexical import ID as ID
from ..lexical import REF as REF
from ..lexical import SOURCE_TERM

if TYPE_CHECKING:
    from ..logic.horn import Atom

# SECTION: CONSTANTS


SOURCE_VERSION = '1'
CURRENT_HEADERS = (SOURCE_VERSION, '0.1.0')


# !SECTION


# SECTION: DATA CLASSES


@dataclass
class Node:
    """
    Preserve a source line and its nested declarations during parsing.

    Attributes
    ----------
    line : int
        One-based source line number.
    text : str
        Content at this indentation level.
    children : list
        Nested declarations in source order.
    """

    line: int
    text: str
    children: list[Node] = field(default_factory=list)

    # SECTION: Instance Methods

    def check(
        self: Self,
        condition: object,
        message: str,
    ) -> None:
        """
        Report a failed syntax condition at this node's source line.

        Parameters
        ----------
        condition : object
            Condition required for the operation to proceed.
        message : str
            Diagnostic to report when the check fails.

        Raises
        ------
        ValueError
            If the supplied condition is false.
        """
        if not condition:
            self.fail(message)

    def fail(
        self: Self,
        message: str,
    ) -> Never:
        """
        Reject a declaration at its original source line.

        Parameters
        ----------
        message : str
            Diagnostic without a line prefix.

        Raises
        ------
        ValueError
            Always, with the offending line and diagnostic.
        """
        raise ValueError(f'line {self.line}: {message}')

    def leaf(self: Self) -> str:
        """
        Require a node without children and read its text.

        Returns
        -------
        str
            Text of the validated leaf.

        Raises
        ------
        ValueError
            If this node contains indented children.
        """
        self.check(not self.children, 'unexpected nested block')
        return self.text

    @contextmanager
    def locate_errors(self: Self) -> Generator[None]:
        """
        Attach this declaration’s line unless a child already supplied one.

        Yields
        ------
        None
            Control while the expression is evaluated.

        Raises
        ------
        ValueError
            If the evaluator rejects the expression.
        """
        try:
            yield
        except ValueError as exc:
            if re.match(r'line [0-9]+:', str(exc)):
                raise
            self.fail(str(exc))

    def mapping(self: Self) -> Iterator[tuple[str, str, Node]]:
        """
        Iterate over keys, inline values, and child nodes.

        Yields
        ------
        tuple
            Field name, inline value, and source node.

        Raises
        ------
        ValueError
            If the block is empty or a field is repeated or malformed.
        """
        seen: dict[str, int] = {}
        self.check(self.children, 'expected a nonempty block')
        for child in self.children:
            key, sep, value = child.text.partition(':')
            key, value = key.strip(), value.strip()
            child.check(
                sep and key and bool(value) != bool(child.children),
                'expected key: value or key: followed by a block',
            )
            if key in seen:
                child.fail(f'duplicate key {key} (first declared on line {seen[key]})')
            seen[key] = child.line
            yield key, value, child

    # !SECTION


# !SECTION


# SECTION: FUNCTIONS


def atom(
    text: str,
) -> Atom:
    """
    Parse a signed atom and validate its negation.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    tuple
        Atom with the requested polarity.

    Raises
    ------
    ValueError
        If the literal has invalid negation syntax.
    """
    text = ' '.join(text.split())
    if text.startswith(('¬', 'not ')):
        from ..logic.horn import opposite

        body = text.removeprefix('¬').strip() if text.startswith('¬') else text[4:]
        if body.startswith(('¬', 'not ')):
            raise ValueError('expected one negation per literal')
        return opposite(atom(body))
    if m := re.fullmatch(rf'({SOURCE_TERM}) is_a ({REF})', text):
        return 'isa', m[1], m[2]
    if m := re.fullmatch(rf'({SOURCE_TERM}) has_a ({REF}) ({SOURCE_TERM})', text):
        return parse_atom(f'{m[1]} has {m[2]} {m[3]}')
    if m := re.fullmatch(rf'({SOURCE_TERM}) ({REF}|⊆|∈) ({SOURCE_TERM})', text):
        x, p, y = m.groups()
        if p not in {'isa', 'has_a', 'is_a', 'has', 'is'}:
            return ({'⊆': 'subset_of', '∈': 'member_of'}.get(p, p), x, y)
    return parse_atom(text)


def atoms(
    text: str,
    node: Node,
) -> tuple[Atom, ...]:
    """
    Read a group of atoms from inline or nested syntax.

    Parameters
    ----------
    text : str
        Source text to interpret.
    node : Node
        Parsed declaration with its source location.

    Returns
    -------
    tuple
        Atoms in statement order.
    """
    if text:
        return tuple(atom(s) for s in re.split(r'\s+and\s+|∧', text))
    result = []
    for child in node.children:
        child.check(child.leaf().startswith('- '), 'expected - followed by an atom')
        result.append(atom(child.text[2:]))
    node.check(result, 'missing atom')
    return tuple(result)


def bullets(
    node: Node,
) -> Iterator[str]:
    """
    Iterate over the text of indented list items.

    Parameters
    ----------
    node : Node
        Parsed declaration with its source location.

    Yields
    ------
    str
        List entry without its leading bullet.
    """
    for item in node.children:
        item.check(item.leaf().startswith('- '), 'expected a list item')
        yield item.text[2:].strip()


def day(
    s: str,
) -> int:
    """
    Convert an ISO calendar date to an ordinal.

    Parameters
    ----------
    s : str
        Source text to interpret.

    Returns
    -------
    int
        Ordinal day in the proleptic Gregorian calendar.

    Raises
    ------
    ValueError
        If the value is not a valid ISO calendar date.
    """
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', s):
        raise ValueError('expected YYYY-MM-DD')
    return date.fromisoformat(s).toordinal()


def document_level(
    source: str,
) -> int:
    """
    Select the parser for the document's declaration mode.

    Parameters
    ----------
    source : str
        Source text to interpret.

    Returns
    -------
    int
        Parser level appropriate to this document.
    """
    header = source_header(source)
    if header == SOURCE_VERSION and re.search(
        r'(?m)^(?:declarations *: *implicit *(?:#.*)?$|ontology +\w+ *\.)',
        source,
    ):
        return 2
    return source_level(header)


def fields(
    text: str,
) -> list[str]:
    """
    Split a table header into trimmed field names.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    list
        Column names in source order.
    """
    return [s.strip() for s in text.split(',')]


def is_legacy(
    source: str,
) -> bool:
    """
    Recognize a period-terminated ontology header on the first code line.

    Parameters
    ----------
    source : str
        Source with comments and blank lines retained.

    Returns
    -------
    bool
        Whether the first statement selects the legacy grammar.
    """
    for raw in source.splitlines():
        if line := raw.partition('#')[0].strip():
            return re.match(r'ontology\s+\w+\s*\.', line) is not None
    return False


def normalize_newlines(
    source: str,
) -> str:
    """
    Match the universal newline handling of UTF-8 source files.

    Parameters
    ----------
    source : str
        Text supplied by an editor or Python caller.

    Returns
    -------
    str
        Source with CRLF and CR converted to LF, preserving final newlines.
    """
    return source.replace('\r\n', '\n').replace('\r', '\n')


def parse_atom(
    text: str,
) -> Atom:
    """
    Read an atom with MODEL references and terms.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    tuple
        Predicate, subject, and object.
    """
    from ..logic.horn import parse_atom as read_atom

    return read_atom(text, REF, SOURCE_TERM)


def source_header(
    source: str,
) -> str | None:
    """
    Read the version header without shifting source positions.

    Parameters
    ----------
    source : str
        Source text to interpret.

    Returns
    -------
    str or None
        Header value, or None if the declaration is absent.
    """
    match = re.search(r'(?m)^version *: *([^ #\n]+) *(?:#.*)?$', source)
    return match[1] if match else None


def source_level(
    version: str | None,
) -> int:
    """
    Map a supported source header to its parser feature level.

    Parameters
    ----------
    version : str or None
        Version token, or None when the header is absent.

    Returns
    -------
    int
        Parser level, or zero for an unrecognized header.
    """
    if version in CURRENT_HEADERS:
        return 27
    if version and re.fullmatch(r'0[.](?:[2-9]|1[0-9]|2[0-7])(?:[.]0)?', version):
        return int(version.split('.')[1])
    return 0


def tree(
    source: str,
) -> Node:
    """
    Build an indentation tree with original source line numbers.

    Parameters
    ----------
    source : str
        Source text to interpret.

    Returns
    -------
    Node
        Root node containing all top-level declarations.
    """
    root = Node(1, '')
    stack = [root]
    for line, raw in enumerate(source.splitlines(), 1):
        # A URI in angle brackets can contain a fragment identifier.
        raw = re.sub(
            r'<[A-Za-z][A-Za-z0-9+.\-]*:[^<>\s]*>|#.*',
            lambda m: '' if m[0].startswith('#') else m[0],
            raw,
        ).rstrip()
        if not raw:
            continue
        n = Node(line, raw.strip())
        spaces = len(raw) - len(raw.lstrip(' '))
        depth = spaces // 2
        n.check(
            '\t' not in raw and spaces % 2 == 0 and depth < len(stack),
            'use two spaces per level, without tabs or skipped levels',
        )
        n.check(depth <= 64, 'nesting exceeds 64 levels')
        stack = stack[: depth + 1]
        stack[-1].children.append(n)
        stack.append(n)
    return root


# !SECTION
