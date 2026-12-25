"""
:mod:`modellang_core.biology` module.

Compile ranked taxa and anatomical components to ordinary typed facts.
"""

from __future__ import annotations

import argparse
import re
from collections import defaultdict, deque
from pathlib import Path
from typing import TYPE_CHECKING

from .commands import run_report
from .kernel import require
from .logic import ID, Program, Proof, close
from .syntax import Node

if TYPE_CHECKING:
    from .modules import Module

# SECTION: CONSTANTS (1 of 2)


STANDARD = Path(__file__).resolve().parent / 'stdlib' / 'biology.model'
NS = 'StdBiology.'
PHRASES = {
    'parent_taxon': 'has parent taxon',
    'subtaxon_of': 'is a subtaxon of',
    'classified_as': 'is classified as',
    'in_taxon': 'is in',
    'direct_part_of': 'is a direct part of',
    'has_component': 'has as a direct component',
    'part_of': 'is part of',
    'has_part': 'has as a part',
}


# !SECTION


# SECTION: FUNCTIONS (1 of 2)


def sentence(
    predicate: str,
    x: str,
    y: str,
    negative: bool = False,
) -> str:
    """
    Express a biological relationship as a signed sentence.

    Parameters
    ----------
    predicate : str
        Name of the biological relationship.
    x : str
        Subject of the biological relationship.
    y : str
        Object of the biological relationship.
    negative : bool, optional
        Whether to negate the relationship.

    Returns
    -------
    str
        English sentence with the requested polarity.
    """
    role = predicate.removeprefix(NS)
    phrase = PHRASES[role]
    if negative:
        phrase = phrase.replace('is ', 'is not ', 1).replace(
            'has ',
            'does not have ',
            1,
        )
    if role in ('has_component', 'has_part'):
        verb, tail = phrase.split(' as ')
        return f'{x} {verb} {y} as {tail}'
    return f'{x} {phrase} {y}'


# !SECTION


# SECTION: CONSTANTS (2 of 2)


RANKS = ('Domain', 'Kingdom', 'Phylum', 'Class', 'Order', 'Family', 'Genus', 'Species')
STRUCTURES = (
    'Cell',
    'Tissue',
    'Organ',
    'OrganSystem',
    'Heart',
    'MuscleTissue',
    'CardiacMuscleCell',
    'CardiovascularSystem',
)
REF = rf'{ID}(?:\.{ID})?'


# !SECTION


# SECTION: FUNCTIONS (2 of 2)


def read_block(
    module: Module,
    block: Node,
) -> None:
    """
    Compile taxonomic and anatomical declarations into facts.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    block : Node
        Root of the indented declarations to read.
    """
    alias = next(
        (key for key, dep in module.imports.items() if dep.path == STANDARD),
        None,
    )
    block.check(alias, 'biology requires a direct import of std.biology')
    prefix = alias + '.'
    facts = module.program[1]
    seen = set()
    for section, _, part in block.mapping():
        part.check(
            section in ('taxonomy', 'organisms', 'anatomy'),
            'expected taxonomy, organisms or anatomy',
        )
        for name, value, row in part.mapping():
            row.check(
                re.fullmatch(ID, name) and value,
                'expected a name and a declaration',
            )
            row.check(name not in seen, 'duplicate biology name ' + name)
            seen.add(name)
            relation = target = None
            if section == 'taxonomy':
                match = re.fullmatch(rf'({ID})(?: in ({REF}))?', value)
                row.check(
                    match and match[1].capitalize() in RANKS,
                    'expected RANK or RANK in PARENT',
                )
                kind = match[1].capitalize()
                relation, target = 'parent_taxon', match[2]
            elif section == 'organisms':
                row.check(re.fullmatch(REF, value), 'expected a taxon name')
                kind, relation, target = 'Organism', 'classified_as', value
            else:
                match = re.fullmatch(rf'({ID})(?: part_of ({REF}))?', value)
                row.check(
                    match and match[1] in STRUCTURES,
                    'expected an anatomical class optionally followed by part_of WHOLE',
                )
                kind, relation, target = match[1], 'direct_part_of', match[2]
            label = f'biology line {row.line}'
            facts.setdefault(('isa', name, prefix + kind), label)
            if target:
                facts.setdefault((prefix + relation, name, target), label)


def ranks(
    proof: Proof,
) -> dict[str, str]:
    """
    Index known taxa by rank.

    Parameters
    ----------
    proof : dict
        Derived atoms and their supporting evidence.

    Returns
    -------
    dict
        Rank assigned to each known taxon.
    """
    result = {}
    for p, x, y in proof:
        if p == 'isa' and y.startswith(NS) and y[len(NS) :] in RANKS:
            rank = y[len(NS) :]
            require(
                result.setdefault(x, rank) == rank,
                f'CONTRADICTION — conflicting ranks for {x}',
            )
    return result


def validate(
    proof: Proof,
) -> None:
    """
    Check direct and inferred rank order across the linked ontology.

    Parameters
    ----------
    proof : dict
        Derived atoms and their supporting evidence.
    """
    rank = ranks(proof)
    for p, x, y in proof:
        if p == NS + 'subtaxon_of' and x in rank and y in rank:
            require(
                RANKS.index(rank[x]) > RANKS.index(rank[y]),
                f'CONTRADICTION — {x} ({rank[x]}) must have a more specific rank than {y} ({rank[y]})',
            )


def describe(
    program: Program,
    op: str,
    name: str,
) -> str:
    """
    Describe the lineage or components of an entity.

    Parameters
    ----------
    program : Program
        Parsed ontology, facts, rules and commands.
    op : str
        Operation or operator to apply.
    name : str
        Identifier to look up or declare.

    Returns
    -------
    str
        Ordered lineage or list of related parts.
    """
    _, facts, rules, _ = program
    require(
        getattr(facts, 'has_biology', False),
        'load an ontology importing std.biology',
    )
    subject = facts.module.resolve(name, 'individual')
    proof, _ = close(facts, rules)

    def related(
        role: str,
    ) -> set[str]:
        """
        Collect objects linked by the requested relation.

        Parameters
        ----------
        role : str
            Relation whose objects are required.

        Returns
        -------
        set
            Distinct objects of the selected relationship.
        """
        return {y for p, x, y in proof if p == NS + role and x == subject}

    def local(
        token: str,
    ) -> str:
        """
        Remove the current ontology's namespace prefix.

        Parameters
        ----------
        token : str
            Source token to interpret.

        Returns
        -------
        str
            Name relative to the active ontology.
        """
        return token.removeprefix(facts.module.namespace + '.')

    if op == 'lineage':
        rank = ranks(proof)
        if ('isa', subject, NS + 'Taxon') in proof:
            items = related('subtaxon_of') | {subject}
        else:
            require(
                ('isa', subject, NS + 'Organism') in proof,
                'lineage requires an organism or taxon',
            )
            items = related('in_taxon')

        def order(
            item: str,
        ) -> tuple[int, str]:
            """
            Sort taxa by rank and then by name.

            Parameters
            ----------
            item : str
                Taxon identifier used for ordering.

            Returns
            -------
            tuple
                Rank position and tie-breaking identifier.
            """
            return (RANKS.index(rank[item]) if item in rank else len(RANKS), item)

        return (
            '\n'.join(
                f'{rank.get(t, 'Unranked')} · {local(t)}'
                for t in sorted(items, key=order)
            )
            or 'No recorded lineage.'
        )
    require(op in ('parts', 'containers'), 'expected lineage, parts or containers')
    require(
        ('isa', subject, NS + 'BiologicalEntity') in proof,
        'expected an organism or anatomical structure',
    )
    role, immediate = (
        ('has_part', 'has_component')
        if op == 'parts'
        else ('part_of', 'direct_part_of')
    )
    edges = defaultdict(set)
    for rel, x, y in proof:
        if rel == NS + immediate:
            edges[x].add(y)
    paths = {subject: ()}
    pending = deque([subject])
    while pending:
        parent = pending.popleft()
        for child in sorted(edges[parent]):
            if child not in paths:
                paths[child] = (*paths[parent], child)
                pending.append(child)
    rows = []
    for item in sorted(
        related(role),
        key=lambda t: (len(paths.get(t, ())) or len(paths) + 1, t),
    ):
        path = paths.get(item)
        if not path:
            rows.append(f'{role} · {local(item)}')
        elif len(path) == 1:
            rows.append('DIRECT · ' + local(item))
        else:
            via = ' → '.join(map(local, path[:-1]))
            rows.append(f'NESTED · {local(item)} via {via}')
    if rows:
        return '\n'.join(rows)
    return 'No recorded parts.' if op == 'parts' else 'No recorded containers.'


def command(
    argv: list[str],
) -> int:
    """
    Run the biology command.

    Parameters
    ----------
    argv : list[str]
        Command-line arguments following the command name.

    Returns
    -------
    int
        Process exit status, with zero indicating success.
    """
    from .validation import checked_file

    parser = argparse.ArgumentParser(
        prog='model biology',
        description='Explore classification and anatomy in a MODEL file.',
    )
    sub = parser.add_subparsers(dest='operation', required=True)
    for op, desc in (
        ('lineage', 'show higher taxa'),
        ('parts', 'list contained parts'),
        ('containers', 'list containing structures and organisms'),
    ):
        child = sub.add_parser(op, help=desc)
        child.add_argument('file', type=Path)
        child.add_argument('name')
    return run_report(
        parser,
        argv,
        lambda args: describe(checked_file(args.file), args.operation, args.name),
    )


# !SECTION
