"""
:mod:`modellang_core.interop.lean` module.

Translate a typed subset of MODEL to and from Lean 4.

Notes
-----
Only generated Lean code is executed.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any, Self

from ..kernel import require
from ..language.records import Facts
from ..language.source import tree
from ..language.validation import checked
from ..lexical import ID
from ..parsing import ExpressionParser

# SECTION: CONSTANTS


DOMAINS = {'Entity': '', 'Nat': ': Natural', 'Int': ': Integer'}
RESERVED = set(
    'axiom variable theorem lemma def example import open end namespace where by sorry admit unsafe partial noncomputable mutual instance do let in if then else Prop Type Sort True False Nat Int Entity Bool String match with fun forall exists classical grind rfl omega decide simp _'.split(),
)
MODEL_OPERATORS = {'→': '⇒', '↔': '⇔'}
# Lean expressions are parsed by precedence, then printed with explicit grouping.
TOKEN = re.compile(rf'{ID}|[0-9]+|->|<->|<=|>=|!=|[∀∃:(),¬∧∨→↔=≠<>≤≥+*^∣]')
LEVEL = {
    '→': 2,
    '↔': 1,
    '∨': 3,
    '∧': 4,
    '=': 5,
    '≠': 5,
    '<': 5,
    '>': 5,
    '≤': 5,
    '≥': 5,
    '∣': 5,
    '+': 6,
    '*': 7,
    '^': 8,
}
ALIASES = {'->': '→', '<->': '↔', '<=': '≤', '>=': '≥', '!=': '≠'}
LEAN_OPERATORS = {MODEL_OPERATORS.get(op, op): op for op in LEVEL}


# !SECTION


# SECTION: CLASSES


class Reader(ExpressionParser[str]):
    """Translate the supported subset of Lean expressions into MODEL."""

    pattern = TOKEN
    invalid_token = 'unsupported Lean syntax near {rest:.30}'
    trailing_token = 'trailing Lean tokens near {token}'
    token_aliases = ALIASES
    precedence = LEVEL
    right_associative = frozenset({'→', '∧', '∨', '^'})

    # SECTION: Magic Methods (Object Lifecycle)

    def __init__(
        self: Self,
        text: str,
        functions: set[str],
        individuals: set[str],
        variables: Iterable[str],
    ) -> None:
        """
        Initialize the token stream and declarations in scope.

        Parameters
        ----------
        text : str
            Source text to interpret.
        functions : set of str
            Function symbols available to the reader.
        individuals : set of str
            Individual constants in scope.
        variables : iterable of str
            Variable names or declarations available in this scope.
        """
        super().__init__(text)
        self.functions = functions
        self.individuals = individuals
        self.bound = set(variables)

    # !SECTION

    # SECTION: Instance Methods

    def combine(
        self: Self,
        op: str,
        left: str,
        right: str,
    ) -> str:
        """
        Render an explicitly grouped MODEL expression.

        Parameters
        ----------
        op : str
            Lean operator spelling.
        left, right : str
            Translated operands.

        Returns
        -------
        str
            MODEL expression with unambiguous grouping.

        Raises
        ------
        ValueError
            If a comparison or equivalence is chained without grouping.
        """
        level = LEVEL[op]
        if level in (1, 5):
            require(
                LEVEL.get(self.peek()) != level,
                'parenthesize chained comparisons or equivalences',
            )
        symbol = MODEL_OPERATORS.get(op, op)
        return f'({left} {symbol} {right})'

    def primary(self: Self) -> str:
        """
        Translate a Lean operand or application to MODEL.

        Returns
        -------
        str
            MODEL spelling of the operand.
        """
        t = self.take()
        if t == '(':
            body = self.expr()
            self.take(')')
            return body
        if t in ('∀', '∃'):
            v = ident(self.take())
            require(v not in self.bound, 'shadowed variable ' + v)
            self.take(':')
            typ = self.take()
            require(typ in DOMAINS, 'unsupported Lean type ' + typ)
            self.take(',')
            self.bound.add(v)
            body = self.expr()
            self.bound.remove(v)
            return f'({t} ?{v}{DOMAINS[typ]}. {body})'
        if t == '¬':
            return f'(¬{self.expr(5)})'
        if t.isdigit():
            return t
        if t in self.bound:
            return '?' + t
        if t in self.individuals:
            return t
        require(t in self.functions, 'unknown or unsupported Lean expression ' + t)
        return f'{t}({self.primary()})'

    # !SECTION

    read = ExpressionParser.parse


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _declarations(
    source: str,
) -> list[tuple[int, list[str]]]:
    """
    Group proof continuations with their declaration's original line number.

    Parameters
    ----------
    source : str
        Lean module text.

    Returns
    -------
    list
        Numbered declaration headers and their continuation lines.

    Raises
    ------
    ValueError
        If a proof placeholder or misplaced declaration is encountered.
    """
    rows: list[tuple[int, list[str]]] = []
    in_proof = False
    for i, raw in enumerate(source.splitlines(), 1):
        line = raw.partition('--')[0].rstrip()
        if not line:
            continue
        if re.search(r'\b(sorry|admit|sorryAx)\b', line):
            raise ValueError(f'line {i}: proof placeholder')
        keyword = line.split(maxsplit=1)[0]
        if line[0].isspace():
            if not in_proof or keyword in ('axiom', 'def', 'theorem', 'lemma'):
                raise ValueError(f'line {i}: unexpected indentation')
            rows[-1][1].append(line.lstrip())
        else:
            in_proof = keyword in ('theorem', 'lemma') and ':=' in line
            rows.append((i, [line]))
    return rows


# !SECTION


# SECTION: FUNCTIONS


def command(
    argv: list[str],
) -> int:
    """
    Run the Lean command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.

    Raises
    ------
    ValueError
        Handled internally if the input does not match the selected translation
        direction.
    """
    parser = argparse.ArgumentParser(
        prog='model lean',
        description=(
            'Small, typed MODEL ↔ Lean 4 interchange language. Only '
            'generated Lean is run.'
        ),
    )
    parser.add_argument('action', choices=['export', 'import', 'verify', 'roundtrip'])
    parser.add_argument('file', type=Path)
    parser.add_argument('-o', '--output', type=Path, help='create a new output file')
    args = parser.parse_args(argv)
    try:
        text = args.file.read_text(encoding='utf8')
        if args.action in ('verify', 'export') and args.file.suffix == '.lean':
            raise ValueError(
                'expected MODEL source. Use roundtrip for a Lean input and regenerated proofs.',
            )
        if args.action == 'import':
            out = import_lean(text)
        elif args.action == 'export':
            out = export_lean(text, args.file)
        else:
            result = (verify_lean if args.action == 'verify' else roundtrip)(
                text,
                args.file,
            )
            out = json.dumps(result, indent=2, ensure_ascii=False) + '\n'
        if args.output:
            with args.output.open('x', encoding='utf8') as file:
                file.write(out)
        else:
            sys.stdout.write(out)
        return 0
    except (OSError, ValueError, RecursionError) as e:
        print(str(e), file=sys.stderr)
        return 1


def export_lean(
    source: str,
    path: Path | None = None,
) -> str:
    """
    Translate the supported MODEL fragment to Lean.

    Parameters
    ----------
    source : str
        MODEL ontology text including its language header.
    path : Path, optional
        Location of the source for resolving imports.

    Returns
    -------
    str
        Generated Lean module.

    Raises
    ------
    ValueError
        If the input uses unsupported constructs.
    """
    supported = {
        'ontology',
        'version',
        'namespace',
        'classes',
        'individuals',
        'instances',
        'is_a',
        'facts',
        'definitions',
        'natural_functions',
        'axioms',
        'lemmas',
        'theorems',
        'strategies',
    }
    for key, _, node in tree(source).mapping():
        node.check(key in supported, 'unsupported Lean export section ' + key)
    _, facts, rules, commands = checked(source, path)
    if (
        not isinstance(facts, Facts)
        or not hasattr(facts, 'module')
        or facts.module.minor < 4
    ):
        raise ValueError('expected a linked first-order ontology')
    require(
        not commands,
        'use named first-order formulas or the existing Horn exporter',
    )
    mod = facts.module
    ns = ident(mod.namespace)
    require(not facts.signatures, 'predicate signatures outside the Lean fragment')
    formulas = facts.schema['formulas']
    defs = {name for kind, name, _ in formulas if kind == 'definition'}
    lines = [
        '-- Generated by MODEL. Axioms are explicit assumptions.',
        f'namespace {ns}',
    ]
    used = set()
    hints = []

    def add(
        name: str,
        line: str,
        hint: bool = False,
    ) -> None:
        """
        Append a named Lean declaration and its source hint.

        Parameters
        ----------
        name : str
            Identifier to look up or declare.
        line : str
            Input line to interpret.
        hint : bool, optional
            Whether to include a generated proof hint.
        """
        ident(name)
        require(name not in used, 'duplicate Lean declaration ' + name)
        used.add(name)
        lines.append(line)
        if hint:
            hints.append(name)

    if (
        facts.declared
        or facts.schema['individuals']
        or any(re.search(r' : Entity,', render(t)) for _, _, t in formulas)
    ):
        lines.append('axiom Entity : Type')
        if not facts.schema['individuals']:
            add('modelInhabited', 'axiom modelInhabited : Nonempty Entity')
    for full in sorted(facts.declared - defs):
        k = short(full)
        add(k, f'axiom {k} : Entity → Prop')
    for full in facts.schema['individuals']:
        k = short(full)
        add(k, f'axiom {k} : Entity')
    for full, item in sorted(mod.math_ir.items()):
        require(
            item['section'] == 'natural_functions',
            'unsupported mathematical declaration',
        )
        k = short(full)
        add(
            k,
            f'def {k} ({short(item['parameter'])} : Nat) : Nat := {render(item['body'])}',
            True,
        )
    for kind, full, t in formulas:
        if kind == 'definition':
            k = short(full)
            add(
                k,
                f'def {k} ({short(t[1][0])} : Entity) : Prop := {render(t[2][2])}',
                True,
            )
    for i, atom in enumerate(sorted(facts), 1):
        name = f'modelFact{i}'
        add(name, f'axiom {name} : {render(('atom', *atom))}', True)
    for i, r in enumerate(sorted(rules, key=lambda r: r.name), 1):
        require(
            r.name.startswith(ns + '.is_a(') and len(r.body) == 1,
            'unsupported derived rule ' + r.name,
        )
        name = f'modelEdge{i}'
        a, b = short(r.body[0][2]), short(r.head[2])
        add(name, f'axiom {name} : (∀ x : Entity, (({a} x) → ({b} x)))', True)
    for kind, full, t in formulas:
        if kind == 'definition':
            continue
        k = short(full)
        statement = render(t)
        if kind == 'axiom':
            add(k, f'axiom {k} : {statement}', True)
        else:
            tactic = 'grind' + (' [' + ', '.join(hints) + ']' if hints else '')
            add(k, f'theorem {k} : {statement} := by\n  {tactic}')
    # Avoid accidental capture when dropping MODEL's '?' binder prefix.
    for line in lines:
        for v in re.findall(r'(?:∀ |∃ |def \w+ \()(\w+) :', line):
            require(v not in used, 'binder shadows a declaration: ' + v)
    require(used, 'no supported declarations')
    return '\n'.join([*lines, f'end {ns}', ''])


def ident(
    name: str,
) -> str:
    """
    Validate an identifier for Lean output.

    Parameters
    ----------
    name : str
        Identifier to look up or declare.

    Returns
    -------
    str
        Validated Lean name.
    """
    require(
        re.fullmatch(ID, name) and name not in RESERVED,
        'invalid or reserved Lean name ' + name,
    )
    return name


def import_lean(
    source: str,
) -> str:
    """
    Read Lean declarations as obligations without executing the input.

    Parameters
    ----------
    source : str
        Lean module text.

    Returns
    -------
    str
        Validated MODEL source.

    Raises
    ------
    ValueError
        If declarations cannot be represented safely.
    """
    sections: defaultdict[str, list[str]] = defaultdict(list)
    edges: defaultdict[str, list[str]] = defaultdict(list)
    namespace = None
    ended = entity = False
    seen: set[str] = set()
    functions: set[str] = set()
    individuals: set[str] = set()
    for i, parts in _declarations(source):
        line = ' '.join(parts)
        try:
            require(not ended, 'declaration after end')
            if line.startswith('namespace '):
                require(
                    not namespace and not seen and not entity,
                    'expected one namespace',
                )
                namespace = ident(line[10:].strip())
                continue
            if line.startswith('end '):
                require(line[4:].strip() == namespace, 'mismatched namespace')
                ended = True
                continue
            if re.fullmatch(r'axiom\s+Entity\s*:\s*Type', line):
                require(not entity, 'duplicate Entity')
                entity = True
                continue
            m = re.fullmatch(
                rf'(axiom|def|theorem|lemma)\s+({ID})\s*((?:\([^()]*\)\s*)*):\s*(.+)',
                line,
            )
            if not m:
                raise ValueError('expected an axiom, definition or theorem')
            kind, name, binders, tail = m.groups()
            ident(name)
            require(name not in seen, 'duplicate Lean declaration ' + name)
            seen.add(name)
            if line == 'axiom modelInhabited : Nonempty Entity':
                require(entity, 'declare Entity first')
                continue
            args: dict[str, str] = {}
            for group in re.findall(r'\(([^()]*)\)', binders):
                names, colon, typ = group.partition(':')
                typ = typ.strip()
                require(
                    colon and names.strip() and typ in DOMAINS,
                    'expected a typed binder',
                )
                for v in names.split():
                    require(v not in args, 'duplicate binder')
                    args[ident(v)] = typ

            if re.search(r'\bEntity\b', line.partition(':=')[0]):
                require(entity, 'declare Entity first')

            if kind == 'axiom' and tail in (
                'Entity',
                'Entity → Prop',
                'Entity -> Prop',
            ):
                require(entity and not args, 'declare Entity first')
                if tail == 'Entity':
                    individuals.add(name)
                    sections['individuals'].append('- ' + name)
                else:
                    functions.add(name)
                    sections['classes'].append('- ' + name)
                continue
            left, sep, right = tail.partition(':=')
            left = left.strip()
            if kind == 'def':
                require(sep and len(args) == 1, 'expected a unary definition')
                ((v, typ),) = args.items()
                section = {
                    ('Entity', 'Prop'): 'definitions',
                    ('Nat', 'Nat'): 'natural_functions',
                }.get((typ, left))
                if not section:
                    raise ValueError('unsupported definition type')
                body = Reader(right, functions, individuals, args).parse()
                sections[section].append(f'{name}(?{v}): {body}')
                functions.add(name)
                continue
            if kind == 'axiom':
                require(not sep, 'unexpected axiom body')
                section = 'axioms'
            else:
                require(sep and right.strip() not in ('', 'by'), 'missing proof body')
                section = 'theorems' if kind == 'theorem' else 'lemmas'
            value = Reader(left, functions, individuals, args).parse()
            for v, typ in reversed(args.items()):
                value = f'(∀ ?{v}{DOMAINS[typ]}. {value})'
            if kind == 'axiom' and re.fullmatch(r'modelFact[0-9]+', name):
                fact = re.fullmatch(rf'({ID})\(({ID})\)', value)
                if not fact or fact[2] not in individuals:
                    raise ValueError('invalid generated membership')
                sections['facts'].append(f'- {fact[2]} is_a {fact[1]}')
            elif kind == 'axiom' and re.fullmatch(r'modelEdge[0-9]+', name):
                edge = re.fullmatch(
                    rf'\(∀ \?x\. \(({ID})\(\?x\) ⇒ ({ID})\(\?x\)\)\)',
                    value,
                )
                if not edge:
                    raise ValueError('invalid generated class inclusion')
                sections.setdefault('is_a', [])  # Preserve declaration order.
                edges[edge[1]].append(edge[2])
            else:
                sections[section].append(f'{name}: {value}')
        except ValueError as exc:
            raise ValueError(f'line {i}: {exc}') from None
    require(not namespace or ended, 'missing namespace end')
    require(sections, 'no supported declarations')
    lines = ['ontology: ' + (namespace or 'Imported'), 'version: 1', '']
    for section, items in sections.items():
        if section == 'is_a':
            items = [f'{x}: [{', '.join(ys)}]' for x, ys in edges.items()]
        lines.append(section + ':')
        lines.extend('  ' + s for s in items)
    model = '\n'.join(lines) + '\n'
    export_lean(model)
    return model


def render(
    tree: str | tuple[Any, ...],
) -> str:
    """
    Render a bound expression in the supported Lean syntax.

    Parameters
    ----------
    tree : str or tuple
        Expression or proposition to translate.

    Returns
    -------
    str
        Lean expression with explicit grouping.
    """
    if isinstance(tree, str):
        return short(tree)
    op, *args = tree
    if op == 'math':
        return render(args[0])
    if op == 'literal':
        literal: str = args[0]
        require(literal.isdigit(), 'only natural literals are supported')
        return literal
    if op == 'var':
        return short(args[0])
    if op == 'atom':
        require(args[0] == 'isa', 'only unary class predicates are supported')
        return f'({short(args[2])} {short(args[1])})'
    if op == 'apply':
        require(len(args) == 2, 'expected unary function')
        return f'({short(args[0])} {render(args[1])})'
    if op in ('∀', '∃'):
        if len(args) == 2:
            names, body = args
            domain = 'Entity'
        else:
            name, typ, body = args
            require(
                typ in (('type', 'Natural'), ('type', 'Integer')),
                'expected Natural or Integer',
            )
            domain = 'Nat' if typ[1] == 'Natural' else 'Int'
            names = [name]
        result = render(body)
        for name in reversed(names):
            result = f'({op} {short(name)} : {domain}, {result})'
        return result
    if op == '¬':
        return f'(¬ {render(args[0])})'
    require(op in LEAN_OPERATORS and len(args) == 2, 'unsupported Lean operator ' + op)
    if op == '^':
        require(args[1][0] == 'literal', 'expected literal exponent')
    if op == '∣':
        require(
            args[0][0] == 'literal' and args[0][1].isdigit() and int(args[0][1]) > 0,
            'expected positive literal divisor',
        )
    return f'({render(args[0])} {LEAN_OPERATORS[op]} {render(args[1])})'


def roundtrip(
    source: str,
    path: Path | None = None,
) -> dict[str, object]:
    """
    Check recovery of the translated ontology and run Lean.

    Parameters
    ----------
    source : str
        MODEL ontology text including its language header.
    path : Path, optional
        Location of the source for resolving imports.

    Returns
    -------
    dict[str, object]
        Round-trip confirmation and verification evidence.

    Raises
    ------
    ValueError
        If the translation changes meaning or verification fails.
    """
    if path is not None and Path(path).suffix == '.lean':
        source = import_lean(source)
        path = None
    original = export_lean(source, path)
    back = import_lean(original)
    require(
        export_lean(back) == original,
        'canonical declarations changed during round trip',
    )
    return dict(roundtrip=True, **verify_lean(source, path))


def short(
    name: str,
) -> str:
    """
    Convert a qualified MODEL name to a Lean identifier.

    Parameters
    ----------
    name : str
        Identifier to look up or declare.

    Returns
    -------
    str
        Local identifier suitable for Lean output.
    """
    return ident(name.rpartition('.')[2].removeprefix('?'))


def verify_lean(
    source: str,
    path: Path | None = None,
) -> dict[str, object]:
    """
    Run Lean on generated code and audit theorem dependencies.

    Parameters
    ----------
    source : str
        MODEL ontology text including its language header.
    path : Path, optional
        Location of the source for resolving imports.

    Returns
    -------
    dict[str, object]
        Verification report for the generated module.

    Raises
    ------
    ValueError
        If translation, Lean execution, or the axiom audit fails.
    """
    code = export_lean(source, path)
    (ns,) = re.findall(r'^namespace (\w+)', code, re.M)
    names = re.findall(r'^theorem (\w+)', code, re.M)
    audit = ''.join(f'#print axioms {ns}.{k}\n' for k in names)
    try:
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / 'Generated.lean'
            file.write_text(code + audit, encoding='utf8')
            p = subprocess.run(
                ['lean', file.name],
                cwd=directory,
                capture_output=True,
                text=True,
                timeout=30,
            )
    except FileNotFoundError:
        raise ValueError('Lean 4 executable not found on PATH') from None
    except subprocess.TimeoutExpired:
        raise ValueError('Lean verification timed out') from None
    log = p.stdout + p.stderr
    require(
        p.returncode == 0 and 'sorryAx' not in log and "uses 'sorry'" not in log,
        'Lean verification failed\n' + log[:2500],
    )
    axioms = {}
    for name in names:
        full = ns + '.' + name
        m = re.search(
            r"'"
            + re.escape(full)
            + r"' (?:does not depend on any axioms|depends on axioms:\s*\[([^\]]*)\])",
            log,
        )
        if not m:
            raise ValueError('missing Lean axiom audit for ' + full)
        axioms[full] = [a.strip() for a in (m[1] or '').split(',') if a.strip()]
    return dict(
        namespace=ns,
        checked='generated Lean declarations',
        verified=names,
        dependencies=axioms,
    )


# !SECTION
