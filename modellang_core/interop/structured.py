"""
:mod:`modellang_core.interop.structured` module.

Translate tabular results into validated MODEL facts with row citations.

Notes
-----
Only an explicit false membership asserts negation. Missing cells contribute
neither a value nor evidence. SQL and SPARQL inputs are already evaluated.
"""

from __future__ import annotations

import csv
import io
import json
import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol, Self

from ..language.records import SCALARS
from ..language.validation import checked
from ..lexical import ID, NATURAL, POSITIVE
from ..ontology.identity import uri

# SECTION: CONSTANTS


FORMATS = {'csv', 'json', 'sql', 'sparql'}


# !SECTION


# SECTION: PROTECTED CONSTANTS


_XSD = 'http://www.w3.org/2001/XMLSchema#'


# !SECTION


# SECTION: PROTOCOLS


class Cursor(Protocol):
    """Describe the result metadata and iteration used by DB-API clients."""

    # SECTION: Properties

    @property
    def description(self: Self) -> Sequence[Sequence[object]] | None:
        """
        Identify the selected columns.

        Returns
        -------
        sequence or None
            Column metadata for a result set, if present.
        """
        ...

    # !SECTION

    # SECTION: Magic Methods (Iteration)

    def __iter__(self: Self) -> Iterator[Sequence[object]]:
        """
        Iterate over already selected records.

        Returns
        -------
        iterator
            Positional values in result order.
        """
        ...

    # !SECTION


# !SECTION


# SECTION: PROTECTED DATA CLASSES


@dataclass(frozen=True)
class _Field:
    """Bind one result column to a typed MODEL declaration."""

    column: str
    kind: str
    name: str
    target: str


# !SECTION


# SECTION: FUNCTIONS


def from_cursor(
    cursor: Cursor,
    mapping: str,
) -> str:
    """
    Read an executed DB-API cursor without changing its connection.

    Parameters
    ----------
    cursor : Cursor
        An unconsumed query result with unique column names.
    mapping : str
        JSON mapping document.

    Returns
    -------
    str
        Checked MODEL source.

    Raises
    ------
    ValueError
        If the cursor has no result set or mapping fails.
    """
    if not cursor.description:
        raise ValueError('expected SQL result columns')
    return _compile(
        _rows([col[0] for col in cursor.description], cursor),
        'sql',
        mapping,
    )


def import_data(
    text: str,
    fmt: str,
    mapping: str,
) -> str:
    """
    Map saved structured results into a self-contained ontology.

    Parameters
    ----------
    text : str
        CSV, JSON records, SQL rows, or SPARQL SELECT results.
    fmt : str
        One of csv, json, sql, or sparql.
    mapping : str
        JSON mapping document with an absolute source URI.

    Returns
    -------
    str
        Checked MODEL source with evidence for every asserted fact.

    Raises
    ------
    ValueError
        If the input, mapping, or resulting theory is invalid.
    """
    if fmt not in FORMATS:
        raise ValueError(f'unknown structured format {fmt}')
    if fmt == 'csv':
        reader = csv.reader(
            io.StringIO(text.removeprefix('\ufeff'), newline=''),
            strict=True,
        )
        try:
            return _compile(_rows(next(reader, []), reader), fmt, mapping)
        except csv.Error as exc:
            raise ValueError(f'CSV line {reader.line_num}: {exc}') from None
    data = json.loads(text, object_pairs_hook=_object)
    if fmt == 'json' and isinstance(data, list):
        return _compile(data, fmt, mapping)
    if fmt == 'sql' and isinstance(data, dict) and isinstance(data.get('rows'), list):
        return _compile(_rows(data.get('columns'), data['rows']), fmt, mapping)
    if fmt == 'sparql':
        match data:
            case {
                'head': {'vars': list(names)},
                'results': {'bindings': list(bindings)},
            }:
                columns = _columns(names)
                declared = set(columns)
                for index, row in enumerate(bindings, 1):
                    if (
                        not isinstance(row, dict)
                        or not row.keys() <= declared
                        or None in row.values()
                    ):
                        raise ValueError(f'invalid SPARQL binding at row {index}')
                return _compile(bindings, fmt, mapping, columns)
    raise ValueError(f'invalid {fmt} result set')


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _column(
    value: object,
) -> str:
    """
    Check that a column name can appear verbatim in a citation.

    Parameters
    ----------
    value : object
        Source field name.

    Returns
    -------
    str
        Single-line column name.

    Raises
    ------
    ValueError
        If the name cannot be used in a citation.
    """
    name = _text(value)
    if not re.fullmatch(r'[\w .-]+', name) or name.strip() != name:
        raise ValueError(f'invalid column {name!r}')
    return name


def _columns(
    names: object,
) -> list[str]:
    """
    Validate a positional result header before constructing dictionaries.

    Parameters
    ----------
    names : object
        Candidate column names.

    Returns
    -------
    list of str
        Unique nonempty names in source order.

    Raises
    ------
    ValueError
        If names are empty or repeated.
    """
    if (
        not isinstance(names, list)
        or not names
        or not all(isinstance(name, str) and name.strip() for name in names)
        or len(names) != len(set(names))
    ):
        raise ValueError('expected unique nonempty column names')
    return names


def _compile(
    rows: Iterable[Mapping[str, object]],
    fmt: str,
    mapping: str,
    columns: Iterable[str] = (),
) -> str:
    """
    Render declarations, unique facts, and all their supporting rows.

    Parameters
    ----------
    rows : iterable
        Records keyed by source column.
    fmt : str
        Source representation.
    mapping : str
        Mapping document.
    columns : iterable, optional
        Declared variables, including unbound SPARQL variables.

    Returns
    -------
    str
        Source validated by the regular MODEL compiler.

    Raises
    ------
    ValueError
        If a declaration, row, or assertion is invalid.
    """
    spec = json.loads(mapping, object_pairs_hook=_object)
    if not isinstance(spec, dict) or spec.keys() != {
        'ontology',
        'source',
        'subject',
        'class',
        'columns',
    }:
        raise ValueError(
            'mapping requires ontology, source, subject, class, and columns',
        )
    ontology = _identifier(spec['ontology'])
    domain = _identifier(spec['class'])
    source = uri(_text(spec['source']))
    key = _column(spec['subject'])
    fields = _fields(spec['columns'])
    classes = {domain}
    lines = [f'ontology: {ontology}', 'version: 1']
    for kind in ('attribute', 'relation'):
        declarations = [field for field in fields if field.kind == kind]
        if declarations:
            lines.append(kind + 's:')
        for field in declarations:
            lines.extend(
                [
                    f'  {field.name}:',
                    f'    domain: {domain}',
                    f'    range: {field.target}',
                ],
            )
            if kind == 'relation':
                classes.add(field.target)
    classes.update(field.name for field in fields if field.kind == 'membership')
    lines.append('classes:')
    lines.extend(f'  - {name}' for name in sorted(classes))
    identifiers: dict[str, str] = {}
    evidence: dict[str, list[tuple[int, str]]] = {}
    seen = set(columns)
    for index, row in enumerate(rows, 1):
        if not isinstance(row, Mapping):
            raise ValueError(f'row {index}: expected an object')
        seen.update(row)
        column = key
        try:
            subject = _entity(row.get(key), identifiers, fmt)
            evidence.setdefault(f'{subject} is_a {domain}', []).append((index, key))
            for field in fields:
                column = field.column
                value = row.get(column)
                if value is None or (fmt == 'csv' and value == ''):
                    continue
                if field.kind == 'relation':
                    obj = _entity(value, identifiers, fmt)
                    evidence.setdefault(f'{obj} is_a {field.target}', []).append(
                        (index, column),
                    )
                    fact = f'{subject} {field.name} {obj}'
                else:
                    literal = _scalar(value, field.target, fmt)
                    if field.kind == 'membership':
                        sign = '¬' if literal == 'false' else ''
                        fact = f'{sign}{subject} is_a {field.name}'
                    else:
                        fact = f'{subject} has_a {field.name} {literal}'
                evidence.setdefault(fact, []).append((index, column))
        except ValueError as exc:
            raise ValueError(
                f'{fmt.upper()} row {index}, column {column}: {exc}',
            ) from None
    if not evidence:
        raise ValueError('empty result set')
    missing = {field.column for field in fields} - seen
    if missing and fmt != 'json':
        raise ValueError('unknown mapped columns: ' + ', '.join(sorted(missing)))
    for fact, origins in evidence.items():
        if fact.startswith('¬') and fact[1:] in evidence:
            other, label = evidence[fact[1:]][0]
            index, column = origins[0]
            raise ValueError(
                f'{fmt.upper()} row {index}, column {column}: {fact} conflicts '
                f'with row {other}, column {label}',
            )
    if identifiers:
        lines.append('uris:')
        lines.extend(f'  {name}: <{address}>' for name, address in identifiers.items())
    lines.append('facts:')
    lines.extend(f'  - {fact}' for fact in evidence)
    lines.append('provenance:')
    for number, (fact, origins) in enumerate(evidence.items(), 1):
        for index, column in origins:
            lines.extend(
                [
                    f'  row_{index}_fact_{number}:',
                    f'    statement: {fact}',
                    f'    source: <{source}>',
                    f'    citation: {fmt.upper()} row {index}, column {column}',
                ],
            )
    result = '\n'.join(lines)
    checked(result, None)
    return result


def _entity(
    value: object,
    identifiers: dict[str, str],
    fmt: str,
) -> str:
    """
    Preserve absolute IRIs and distinguish them from local identifiers.

    Parameters
    ----------
    value : object
        Source key or SPARQL binding.
    identifiers : dict
        IRI overrides for the generated document.
    fmt : str
        Input format.

    Returns
    -------
    str
        Unqualified MODEL individual.

    Raises
    ------
    ValueError
        If the key cannot identify an individual.
    """
    if fmt == 'sparql':
        if not isinstance(value, dict):
            raise ValueError('expected bound IRI or identifier')
        match value:
            case {'type': 'uri', 'value': str(address)} if len(value) == 2:
                value = uri(address)
            case {'type': 'literal', 'value': str(local)} if len(value) == 2:
                value = local
            case _:
                raise ValueError('expected bound IRI or identifier')
    if type(value) is int or isinstance(value, str) and re.fullmatch(NATURAL, value):
        if int(value) < 0:
            raise ValueError('expected nonnegative key')
        return f'Key_{value}'
    name = _text(value)
    if ':' in name:
        identifier = 'IRI_' + name.encode().hex()
        identifiers[identifier] = uri(name)
        return identifier
    if name.startswith(('IRI_', 'Key_')):
        raise ValueError('reserved generated identifier')
    return _identifier(name)


def _fields(
    value: object,
) -> list[_Field]:
    """
    Check mapping fields before processing any rows.

    Parameters
    ----------
    value : object
        Column mapping object.

    Returns
    -------
    list
        Typed declarations in mapping order.

    Raises
    ------
    ValueError
        If the column definitions are malformed.
    """
    if not isinstance(value, dict):
        raise ValueError('columns must be an object')
    fields = []
    for column, definition in value.items():
        column = _column(column)
        match definition:
            case {'membership': name} if len(definition) == 1:
                fields.append(
                    _Field(column, 'membership', _identifier(name), 'Boolean'),
                )
            case {'attribute': name, 'type': target} if (
                len(definition) == 2 and isinstance(target, str) and target in SCALARS
            ):
                fields.append(_Field(column, 'attribute', _identifier(name), target))
            case {'relation': name, 'type': target} if len(definition) == 2:
                fields.append(
                    _Field(column, 'relation', _identifier(name), _identifier(target)),
                )
            case _:
                raise ValueError(f'invalid mapping for column {column}')
    return fields


def _identifier(
    value: object,
) -> str:
    """
    Validate a MODEL identifier before source generation.

    Parameters
    ----------
    value : object
        Proposed name.

    Returns
    -------
    str
        Valid local identifier.

    Raises
    ------
    ValueError
        If the name is invalid.
    """
    name = _text(value)
    if not re.fullmatch(ID, name):
        raise ValueError(f'invalid MODEL identifier {name!r}')
    return name


def _object(
    pairs: list[tuple[str, object]],
) -> dict[str, object]:
    """
    Reject duplicate JSON keys before a value can overwrite its predecessor.

    Parameters
    ----------
    pairs : list
        JSON key-value pairs.

    Returns
    -------
    dict
        Unique fields.

    Raises
    ------
    ValueError
        If a key occurs more than once.
    """
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('duplicate JSON key')
    return result


def _rows(
    names: object,
    records: Iterable[Sequence[object]],
) -> Iterator[dict[str, object]]:
    """
    Bind positional results without truncating mismatched rows.

    Parameters
    ----------
    names : object
        Result column names.
    records : iterable
        Rows from CSV or SQL.

    Yields
    ------
    dict
        One complete record.

    Raises
    ------
    ValueError
        If the header or row width is invalid.
    """
    columns = _columns(names)
    for index, record in enumerate(records, 1):
        if (
            isinstance(record, (str, bytes))
            or not isinstance(record, Sequence)
            or len(record) != len(columns)
        ):
            raise ValueError(f'row {index}: expected {len(columns)} columns')
        yield dict(zip(columns, record, strict=True))


def _scalar(
    value: object,
    target: str,
    fmt: str,
) -> str:
    """
    Convert only exact, compatible scalar values.

    Parameters
    ----------
    value : object
        Input cell.
    target : str
        Declared MODEL scalar type.
    fmt : str
        Input format.

    Returns
    -------
    str
        Canonical scalar token.

    Raises
    ------
    ValueError
        If the cell violates its declared type.
    """
    if fmt == 'sparql':
        if (
            not isinstance(value, dict)
            or value.get('type') not in ('literal', 'typed-literal')
            or not value.keys() <= {'type', 'value', 'datatype'}
        ):
            raise ValueError(f'expected {target} literal')
        datatype = value.get('datatype')
        if datatype is not None:
            types = (
                ('boolean',)
                if target == 'Boolean'
                else ('integer', 'positiveInteger', 'nonNegativeInteger')
            )
            if datatype not in {_XSD + t for t in types}:
                raise ValueError(f'incompatible datatype {datatype}')
            if datatype == _XSD + 'positiveInteger' and value.get('value') == '0':
                raise ValueError('expected positiveInteger')
        value = _text(value.get('value'))
    token = str(value).lower() if isinstance(value, bool) else str(value)
    if target == 'Boolean':
        if token in ('true', 'false'):
            return token
        if fmt in ('sql', 'sparql') and token in ('0', '1'):
            return 'true' if token == '1' else 'false'
    elif re.fullmatch(POSITIVE if target == 'PositiveInteger' else NATURAL, token):
        return token
    raise ValueError(f'expected {target}, got {value!r}')


def _text(
    value: object,
) -> str:
    """
    Require nonempty text.

    Parameters
    ----------
    value : object
        Candidate value.

    Returns
    -------
    str
        Original text.

    Raises
    ------
    ValueError
        If the value is empty or not a string.
    """
    if not isinstance(value, str) or not value:
        raise ValueError('expected nonempty text')
    return value


# !SECTION
