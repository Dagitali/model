"""
:mod:`modellang_core.logic.modal` module.

Evaluate modal formulas on finite Kripke frames.

Notes
-----
World facts constrain valuations. Laws range over all admissible valuations.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from functools import lru_cache
from types import ModuleType
from typing import TYPE_CHECKING, Any, Self

from ..kernel import require
from ..lexical import ID
from ..parsing import COMPARISONS, CONNECTIVES, TreeParser
from ..source_syntax import Node, bullets, fields
from ..temporal import day

if TYPE_CHECKING:
    import z3

    from ..modules import Module
    from ..syntax import Facts

# SECTION: CONSTANTS


ALIASES = {
    **CONNECTIVES,
    'necessarily': '□',
    'possibly': '◇',
    'impossibly': 'impossible',
    'contingently': 'contingent',
    'actually': '@',
    '[]': '□',
    '<>': '◇',
    '!': '¬',
    '&': '∧',
    '|': '∨',
    'subset_of': '⊆',
}
PREFIX = {'□', '◇', 'impossible', 'contingent', '@', '¬'}
TOKEN = re.compile(rf'{ID}|-?[0-9]+|<->|<=>|->|=>|<>|\[\]|[□◇@¬∧∨⇒⇔⊆()!&|=><≥≤≠]')
SECTIONS = {'worlds', 'accessibility', 'agents', 'modal', 'laws', 'counterfactuals'}


# !SECTION


# SECTION: CLASSES (1 of 2)


class _ModalParser(TreeParser):
    """Resolve modal prefixes, membership, and comparisons within a frame."""

    pattern = TOKEN
    token_aliases = ALIASES
    invalid_token = 'invalid modal expression {text}'
    missing_token = 'incomplete modal expression {text}'
    trailing_token = 'unexpected token in {text}'

    def identifier(
        self: Self,
        token: str,
    ) -> str:
        """
        Validate an identifier in a modal expression.

        Parameters
        ----------
        token : str
            Candidate identifier.

        Returns
        -------
        str
            Validated symbol name.
        """
        require(
            re.fullmatch(ID, token) and token not in PREFIX,
            'expected identifier in ' + self.text,
        )
        return token

    def primary(self: Self) -> tuple[Any, ...]:
        """
        Parse a single modal operand.

        Returns
        -------
        tuple
            Modal operation or atomic proposition.
        """
        token = self.take()
        if token == 'impossible':
            return '¬', ('◇', self.expr(5))
        if token in PREFIX:
            return token, self.expr(5)
        if token == '(':
            body = self.expr()
            require(self.take() == ')', 'unclosed parentheses in ' + self.text)
            return body
        name = self.identifier(token)
        match self.peek():
            case 'knows' | 'believes':
                return self.take(), name, self.expr(5)
            case '(':
                self.take()
                member = self.identifier(self.take())
                require(self.take() == ')', 'expected unary membership')
                return 'member', name, member
            case '⊆':
                self.take()
                return 'subset', name, self.identifier(self.take())
            case '=' | '<' | '>' | '≤' | '≥' | '≠':
                op, value = self.take(), self.take()
                require(re.fullmatch('-?[0-9]+', value), 'expected integer')
                return 'compare', name, op, int(value)
            case _:
                return 'atom', name


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _formulas(
    node: Node,
    locations: list[tuple[Node, str, bool]],
    *,
    inline: str = '',
    complete: bool = False,
) -> list[str]:
    """
    Collect formulas with their source rows and valuation restrictions.

    Parameters
    ----------
    node : Node
        Declaration containing a list of formulas.
    locations : list
        Source rows to check once all agents have been collected.
    inline : str, optional
        Bracketed names in a world's facts field.
    complete : bool, optional
        Restrict world premises to signed atoms and memberships.

    Returns
    -------
    list of str
        Original expressions for the frame and its evidence.
    """
    if inline:
        with node.locate_errors():
            texts = array(inline)
        rows = [node] * len(texts)
    else:
        texts = list(bullets(node))
        rows = node.children
    for row, text in zip(rows, texts, strict=True):
        locations.append((row, text, complete))
    return texts


def _signed_atom(
    tree: tuple[Any, ...],
) -> tuple[Any, ...]:
    """
    Check a complete valuation premise and strip its optional negation.

    Parameters
    ----------
    tree : tuple
        Parsed world premise.

    Returns
    -------
    tuple
        Boolean atom or membership for the explicit valuation.
    """
    atom = tree[1] if tree[0] == '¬' else tree
    require(
        atom[0] in ('atom', 'member'),
        'complete worlds accept only signed Boolean facts',
    )
    return atom


# !SECTION


# SECTION: FUNCTIONS (1 of 2)


@lru_cache(maxsize=512)
def parse_formula(
    text: str,
) -> tuple[Any, ...]:
    """
    Parse a modal formula with nested operators.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    tuple
        Tree of modal operations and operands.
    """
    return _ModalParser(text).parse()


def agent_snapshot(
    frame: dict[str, Any],
) -> dict[str, dict[str, dict[str, list[str]]]]:
    """
    Copy the agent relations for inspection or countermodel output.

    Parameters
    ----------
    frame : dict
        Compiled frame, which may share a knowledge cell or uniform belief
        list across several worlds.

    Returns
    -------
    dict
        Agent relations with an independent successor list for each world.
    """
    return {
        name: {
            kind: {world: list(targets) for world, targets in edges.items()}
            for kind, edges in relations.items()
        }
        for name, relations in frame.get('agents', {}).items()
    }


def array(
    value: str,
) -> list[str]:
    """
    Read a list of distinct names.

    Parameters
    ----------
    value : str
        Bracketed list of identifiers.

    Returns
    -------
    list
        Validated names in input order.
    """
    require(value.startswith('[') and value.endswith(']'), 'expected a bracketed list')
    names = fields(value[1:-1]) if value[1:-1].strip() else []
    require(
        len(set(names)) == len(names) and all(re.fullmatch(ID, x) for x in names),
        'expected distinct identifiers',
    )
    return names


def collect(
    module: Module,
    facts: Facts,
) -> dict[str, Any]:
    """
    Compile world facts, accessibility, and modal laws.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    facts : dict
        Ground assertions and associated schema metadata.

    Returns
    -------
    dict
        Frame with its world constraints and laws.
    """
    blocks = module.graph_blocks
    if 'worlds' not in blocks:
        first = next(node for key, node in blocks.items() if key in SECTIONS)
        first.fail('modal sections require worlds')
    options = {}
    option_nodes = {}
    domain = []
    if 'modal' in blocks:
        for key, value, row in blocks['modal'].mapping():
            row.check(
                key in {'actual', 'system', 'valuation', 'domain'},
                'unknown modal option',
            )
            if key == 'domain':
                with row.locate_errors():
                    domain = array(value)
            elif key == 'valuation':
                row.check(
                    value in ('open', 'complete'),
                    'expected open or complete valuation',
                )
            options[key] = value
            option_nodes[key] = row
    locations: list[tuple[Node, str, bool]] = []
    worlds = {}
    rows = {}
    allowed = {'facts', 'context', 'at'}
    if module.minor >= 21:
        allowed.add('weight')
    for name, _, node in blocks['worlds'].mapping():
        node.check(
            re.fullmatch(ID, name) and name not in module.contexts,
            'invalid or ambiguous world ' + name,
        )
        rows[name] = node
        data = {k: (v, n) for k, v, n in node.mapping()}
        for key, (_, row) in data.items():
            row.check(key in allowed, 'unknown world field')
        premises: list[list[str]] = []
        if 'facts' in data:
            value, row = data['facts']
            items = _formulas(
                row,
                locations,
                inline=value,
                complete=options.get('valuation') == 'complete',
            )
            premises.extend([name + ' fact', item] for item in items)
        if 'context' in data:
            ctx, row = data['context']
            row.check(ctx in module.contexts, 'unknown context ' + ctx)
            while ctx:
                group = module.contexts[ctx]
                premises.extend([ctx + ' assumption', s] for s in group['assumes'])
                ctx = group['parent']
        if 'at' in data:
            when, row = data['at']
            with row.locate_errors():
                t = day(when)
            slices = [
                x for x in facts.schema.get('slices', []) if x['start'] <= t < x['end']
            ]
            row.check(slices, 'at requires a dated timeline')
            for p, x, y, label, _ in slices[0]['proof']:
                if p == 'isa' and all(
                    v.startswith(module.namespace + '.') for v in (x, y)
                ):
                    premises.append(
                        [when + ' ' + label, f'{y.split('.')[1]}({x.split('.')[1]})'],
                    )
        worlds[name] = premises
    actual = options.get(
        'actual',
        'Actual' if 'Actual' in worlds else next(iter(worlds)),
    )
    if 'actual' in option_nodes:
        option_nodes['actual'].check(actual in worlds, 'unknown actual world ' + actual)
    edges: dict[str, list[str]] = {w: [] for w in worlds}
    if 'accessibility' in blocks:
        for w, value, node in blocks['accessibility'].mapping():
            node.check(w in worlds, 'unknown world ' + w)
            rows[w] = node
            with node.locate_errors():
                edges[w] = array(value)
    frame: dict[str, Any] = dict(
        actual=actual,
        worlds=worlds,
        edges=edges,
        system=options.get('system', 'K'),
        valuation=options.get('valuation', 'open'),
        domain=domain,
        goals=[],
        laws=[],
        scenarios={},
    )
    validate_frame(frame, system_node=option_nodes.get('system'), rows=rows)
    if 'agents' in blocks:
        blocks['agents'].check(
            module.minor >= 27,
            'agents require a typed ontology with worlds',
        )
        frame['agents'] = collect_agents(blocks['agents'], worlds)
    if 'prove' in blocks:
        for w, _, node in blocks['prove'].mapping():
            if w in module.contexts:
                continue
            node.check(w in worlds and node.children, 'unknown proof world ' + w)
            frame['goals'].extend([w, s] for s in _formulas(node, locations))
    if 'laws' in blocks:
        frame['laws'] = _formulas(blocks['laws'], locations)
    if 'counterfactuals' in blocks:
        for label, _, node in blocks['counterfactuals'].mapping():
            node.check(re.fullmatch(ID, label), 'invalid scenario name')
            d = {k: (v, n) for k, v, n in node.mapping()}
            node.check(
                {'assuming', 'infer'}
                <= d.keys()
                <= {'assuming', 'infer', 'from', 'select', 'rules'},
                'expected assuming and infer',
            )
            base = d['from'][0] if 'from' in d else actual
            if 'from' in d:
                d['from'][1].check(base in worlds, 'unknown scenario origin')
            policy = d['select'][0] if 'select' in d else None
            selection = d['select'][1] if 'select' in d else node
            selection.check(
                policy == 'accessible' or (policy is None and 'rules' in d),
                'declare select: accessible or local rules',
            )
            scenario: dict[str, str | list[str] | None] = dict(
                origin=base,
                select=policy,
            )
            for k in ('assuming', 'infer', 'rules'):
                if k in d:
                    row = d[k][1]
                    row.check(row.children, 'expected nonempty ' + k)
                    scenario[k] = _formulas(row, locations)
                else:
                    scenario[k] = []
            frame['scenarios'][label] = scenario
    # References depend on the complete frame. Independent goals and laws
    # may assign different sorts to a name. Evaluation checks shared scopes.
    if locations:
        checker = Checker(frame, law=True)
        for row, text, complete in locations:
            checker.sorts.clear()
            with row.locate_errors():
                tree = parse_formula(text)
                if complete:
                    _signed_atom(tree)
                checker.validate_references(tree)
    return frame


def collect_agents(
    block: Node,
    worlds: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """
    Validate knowledge partitions and belief relations by agent.

    Parameters
    ----------
    block : Node
        Root of the indented declarations to read.
    worlds : dict
        Worlds declared in the frame.

    Returns
    -------
    dict
        Relations indexed by agent and modality.
    """
    agents = {}
    for name, _, node in block.mapping():
        node.check(
            re.fullmatch(ID, name) and name not in ALIASES and name not in PREFIX,
            'invalid or reserved agent ' + name,
        )
        relations = {}
        for kind, value, section in node.mapping():
            section.check(
                kind in ('knowledge', 'belief'),
                'expected knowledge or belief',
            )
            edges = {}
            origins: dict[str, Node] = {}
            if kind == 'knowledge':
                section.check(not value, 'expected a list of knowledge cells')
                for row, text in zip(section.children, bullets(section), strict=True):
                    with row.locate_errors():
                        cell = array(text)
                    row.check(cell, 'empty knowledge cell for ' + name)
                    for w in cell:
                        row.check(w in worlds, 'unknown knowledge world ' + w)
                        row.check(
                            w not in edges,
                            'overlapping knowledge cells at ' + w,
                        )
                        edges[w] = cell
            else:
                if value:
                    with section.locate_errors():
                        targets = array(value)
                    edges = dict.fromkeys(worlds, targets)
                else:
                    for w, text, row in section.mapping():
                        row.check(w in worlds, 'unknown belief world ' + w)
                        origins[w] = row
                        with row.locate_errors():
                            edges[w] = array(text)
                for w, targets in edges.items():
                    row = origins.get(w, section)
                    row.check(targets, f'{name} needs a nonempty belief set at {w}')
                    for v in targets:
                        row.check(v in worlds, 'unknown belief target ' + v)
            missing = worlds.keys() - edges.keys()
            section.check(
                not missing,
                f'{name} missing {kind} worlds: ' + ', '.join(sorted(missing)),
            )
            if origins:
                # A uniform belief list already satisfies KD45.
                # Serial + transitive + Euclidean iff each successor shares
                # its origin's nonempty successor set.
                sets = {w: frozenset(targets) for w, targets in edges.items()}
                for w, targets in edges.items():
                    for v in targets:
                        origins[w].check(
                            sets[w] == sets[v],
                            f'KD45 requires identical belief sets for {name} at {w} and accessible {v}',
                        )
            relations[kind] = edges
        agents[name] = relations
    return agents


def validate_frame(
    frame: dict[str, Any],
    *,
    system_node: Node | None = None,
    rows: dict[str, Node] | None = None,
) -> None:
    """
    Check the declared worlds and accessibility relation.

    Parameters
    ----------
    frame : dict
        Worlds, accessibility relations, and local assertions.
    system_node : Node, optional
        Declaration of the modal system.
    rows : dict, optional
        Accessibility rows or world declarations for omitted rows.
    """
    edges = frame['edges']
    system = frame['system']
    check = system_node.check if system_node else require
    check(
        system in ('K', 'D', 'T', 'B', 'S4', 'S5'),
        'unknown modal system ' + system,
    )
    checks = {name: node.check for name, node in (rows or {}).items()}
    for w, targets in edges.items():
        check = checks.get(w, require)
        if system == 'D':
            check(targets, f'D requires seriality at {w}')
        if system in ('T', 'B', 'S4', 'S5'):
            check(w in targets, f'{system} requires reflexivity at {w}')
        for v in targets:
            check(v in edges, 'unknown accessible world ' + v)

    # Check all targets before following an edge to test frame properties.
    for w, targets in edges.items():
        for v in targets:
            if system in ('B', 'S5'):
                check = checks.get(v, require)
                check(w in edges[v], f'{system} requires symmetry: missing {v} → {w}')
            if system in ('S4', 'S5'):
                check = checks.get(w, require)
                for u in edges[v]:
                    check(
                        u in targets,
                        f'{system} requires transitivity: missing {w} → {u}',
                    )


# !SECTION


# SECTION: CLASSES (2 of 2)


class Checker:
    """
    Translate modal formulas at individual worlds into solver constraints.
    """

    def __init__(
        self: Self,
        frame: dict[str, Any],
        *,
        law: bool = False,
    ) -> None:
        """
        Initialize the solver cache for one frame and evaluation mode.

        Parameters
        ----------
        frame : dict
            Worlds, accessibility relations, and local assertions.
        law : bool, optional
            Whether to check the formula across all valuations.
        """
        import z3 as z

        self.z = z
        self.frame = frame
        self.law = law
        self.vars: dict[tuple[str, str], z3.ExprRef] = {}
        self.sorts: dict[str, bool] = {}
        self.cache: dict[tuple[str, tuple[Any, ...]], z3.BoolRef] = {}
        self.premises = []
        self.explicit = set()
        if not law:
            for w, items in frame['worlds'].items():
                for label, text in items:
                    tree = parse_formula(text)
                    if frame['valuation'] == 'complete':
                        self.explicit.add((w, self.key(_signed_atom(tree))))
                    self.premises.append(
                        (f'{w} / {label} / {text}', self.eval(w, tree)),
                    )

    @staticmethod
    def key(
        t: tuple[Any, ...],
    ) -> str:
        """
        Identify a proposition or a comparison in the valuation.

        Parameters
        ----------
        t : object
            Term or expression subtree being processed.

        Returns
        -------
        str
            Name used to identify the valuation entry.
        """
        return t[1] if t[0] == 'atom' else f'{t[1]}({t[2]})'

    def var(
        self: Self,
        w: str,
        key: str,
        integer: bool = False,
    ) -> z3.ExprRef:
        """
        Allocate a typed solver variable for a world and symbol.

        Parameters
        ----------
        w : str
            World in which to evaluate the formula.
        key : str
            Lookup key in the current scope.
        integer : bool, optional
            Whether the symbol denotes an integer.

        Returns
        -------
        z3.ExprRef
            Cached variable of the requested sort.
        """
        if (w, key) not in self.vars:
            self.vars[w, key] = (self.z.Int if integer else self.z.Bool)(
                'modal:' + w + ':' + key,
            )
        return self.vars[w, key]

    def relation(
        self: Self,
        t: tuple[Any, ...],
    ) -> dict[str, list[str]]:
        """
        Select the accessibility relation for an agent operator.

        Parameters
        ----------
        t : tuple
            Parsed expression with its operator and operands.

        Returns
        -------
        dict
            Accessible worlds indexed by the starting world.
        """
        kind = 'knowledge' if t[0] == 'knows' else 'belief'
        agents: dict[str, dict[str, dict[str, list[str]]]] = self.frame.get(
            'agents',
            {},
        )
        require(t[1] in agents, 'unknown agent ' + t[1])
        require(kind in agents[t[1]], f'{t[1]} has no {kind} relation')
        return agents[t[1]][kind]

    def validate_references(
        self: Self,
        t: tuple[Any, ...],
    ) -> None:
        """
        Check names and sorts even in branches with no accessible worlds.

        Parameters
        ----------
        t : tuple
            Parsed expression with its operator and operands.
        """
        op = t[0]
        if op in ('knows', 'believes'):
            self.relation(t)
        elif op == 'member' and self.frame['domain']:
            require(t[2] in self.frame['domain'], 'individual outside modal domain')
        elif op == 'subset':
            require(
                self.frame['domain'],
                'class inclusion needs a nonempty modal domain',
            )
        elif op in ('atom', 'compare'):
            integer = op == 'compare'
            require(
                self.sorts.setdefault(t[1], integer) == integer,
                'mixed Boolean and integer use of ' + t[1],
            )
        for child in t[1:]:
            if isinstance(child, tuple):
                self.validate_references(child)

    def eval(
        self: Self,
        w: str,
        t: tuple[Any, ...],
    ) -> z3.BoolRef:
        """
        Translate a formula at a world and cache the result.

        Parameters
        ----------
        w : str
            World in which to evaluate the formula.
        t : tuple
            Parsed expression with its operator and operands.

        Returns
        -------
        z3.ExprRef
            Constraint for the formula in this world.
        """
        self.validate_references(t)
        return self._translate(w, t)

    def _translate(
        self: Self,
        w: str,
        t: tuple[Any, ...],
    ) -> z3.BoolRef:
        """
        Translate a validated formula at the worlds it reaches.

        Parameters
        ----------
        w : str
            World at which to interpret the formula.
        t : tuple
            Validated modal syntax tree.

        Returns
        -------
        z3.BoolRef
            Constraint for this world and formula.
        """
        if (w, t) in self.cache:
            return self.cache[w, t]
        z = self.z
        op = t[0]
        if op in ('atom', 'member'):
            result = self.var(w, self.key(t))
        elif op == 'subset':
            domain = self.frame['domain']
            result = z.And(
                *(
                    z.Implies(self.var(w, f'{t[1]}({x})'), self.var(w, f'{t[2]}({x})'))
                    for x in domain
                ),
            )
        elif op == 'compare':
            result = COMPARISONS[t[2]](self.var(w, t[1], True), t[3])
        elif op in ('knows', 'believes'):
            result = z.And(*(self._translate(v, t[2]) for v in self.relation(t)[w]))
        elif op in ('□', '◇', 'contingent', 'impossible'):
            children = [self._translate(v, t[1]) for v in self.frame['edges'][w]]
            result = {
                '□': z.And(*children),
                '◇': z.Or(*children),
                'contingent': z.And(z.Or(*children), z.Not(z.And(*children))),
                'impossible': z.Not(z.Or(*children)),
            }[op]
        elif op == '@':
            result = self._translate(self.frame['actual'], t[1])
        elif op == '¬':
            result = z.Not(self._translate(w, t[1]))
        else:
            a, b = self._translate(w, t[1]), self._translate(w, t[2])
            result = {'∧': z.And, '∨': z.Or, '⇒': z.Implies, '⇔': lambda x, y: x == y}[
                op
            ](a, b)
        self.cache[w, t] = result
        return result

    def solver(
        self: Self,
        extra: Sequence[tuple[str, z3.BoolRef]] = (),
    ) -> tuple[z3.Solver, dict[str, str]]:
        """
        Create a solver and the labels for its assumptions.

        Parameters
        ----------
        extra : sequence, optional
            Additional constraints for this check.

        Returns
        -------
        tuple
            Configured solver and premise labels.
        """
        z = self.z
        solver = z.Solver()
        solver.set(timeout=5000)
        constraints = self.premises + list(extra)
        if not self.law and self.frame['valuation'] == 'complete':
            constraints.extend(
                (f'{w} / absent {p}', z.Not(v))
                for (w, p), v in self.vars.items()
                if (w, p) not in self.explicit and z.is_bool(v)
            )
        labels = {}
        for i, (label, expr) in enumerate(constraints):
            labels[f'premise_{i}'] = label
            solver.assert_and_track(expr, f'premise_{i}')
        return solver, labels

    def check(
        self: Self,
        claim: z3.BoolRef,
        extra: Sequence[tuple[str, z3.BoolRef]] = (),
    ) -> dict[str, Any]:
        """
        Determine the verdict and extract support or a countermodel.

        Parameters
        ----------
        claim : z3.ExprRef
            Boolean condition to establish in the current frame.
        extra : sequence, optional
            Additional constraints for this check.

        Returns
        -------
        dict
            Proof support, countermodel, or reason for uncertainty.

        Raises
        ------
        ValueError
            If the modal premises are inconsistent.
        """
        from .prover import core_labels

        z = self.z
        solver, labels = self.solver(extra)

        ok = solver.check()
        require(ok != z.unknown, 'inconclusive premise check')
        if ok == z.unsat:
            raise ValueError(
                'inconsistent modal premises: '
                + ', '.join(core_labels(solver, labels)),
            )
        with solver:
            solver.add(z.Not(claim))
            result = solver.check()
            if result == z.unsat:
                return dict(
                    status='PROVED',
                    support=core_labels(solver, labels)
                    or ['frame and logical definitions'],
                )
            if result == z.unknown:
                return dict(status='UNKNOWN', reason=solver.reason_unknown())
            model = solver.model()
        assignment: dict[str, dict[str, bool | int]] = {
            w: {} for w in self.frame['worlds']
        }
        for (w, p), var in sorted(self.vars.items()):
            value = model.eval(var, model_completion=True)
            assignment[w][p] = z.is_true(value) if z.is_bool(var) else value.as_long()
        answer: dict[str, Any] = dict(
            status='REFUTED',
            countermodel=dict(
                assignment=assignment,
                accessibility={
                    w: list(edges) for w, edges in self.frame['edges'].items()
                },
                **(
                    {'agents': agent_snapshot(self.frame)}
                    if 'agents' in self.frame
                    else {}
                ),
                actual=self.frame['actual'],
                domain=list(self.frame['domain']),
            ),
        )
        # One countermodel refutes a law. A local goal can still be undecided.
        if not self.law:
            with solver:
                solver.add(claim)
                result = solver.check()
                if result != z.unsat:
                    answer['status'] = 'UNKNOWN'
                if result == z.unknown:
                    answer['reason'] = solver.reason_unknown()
        return answer


# !SECTION


# SECTION: FUNCTIONS (2 of 2)


def query(
    frame: dict[str, Any],
    world: str,
    text: str,
) -> dict[str, object]:
    """
    Check a formula at a particular world.

    Parameters
    ----------
    frame : dict[str, object]
        Worlds, accessibility relations, and local assertions.
    world : str
        World in which to evaluate the formula.
    text : str
        Source text to interpret.

    Returns
    -------
    dict[str, object]
        Verdict with independent snapshots of the trace and countermodel
        when available.
    """
    require(world in frame['worlds'], 'unknown world ' + world)
    checker = Checker(frame)
    tree = parse_formula(text)
    answer = checker.check(checker.eval(world, tree))
    if frame.get('agents'):
        # Traverse the question separately from premise evaluation. The solver
        # may have cached a subformula while processing the world's facts.
        steps = []
        visited = set()

        def walk(
            w: str,
            t: tuple[Any, ...],
        ) -> None:
            """
            Visit subformulas at the worlds needed for evaluation.

            Parameters
            ----------
            w : str
                World in which to evaluate the formula.
            t : tuple
                Parsed expression with its operator and operands.
            """
            if (w, t) in visited:
                return
            visited.add((w, t))
            op = t[0]
            if op in ('knows', 'believes'):
                alternatives = checker.relation(t)[w]
                steps.append(
                    dict(world=w, agent=t[1], operator=op, worlds=list(alternatives)),
                )
                for v in alternatives:
                    walk(v, t[2])
            elif op in ('□', '◇', 'contingent', 'impossible'):
                for v in frame['edges'][w]:
                    walk(v, t[1])
            elif op == '@':
                walk(frame['actual'], t[1])
            else:
                for child in t[1:]:
                    if isinstance(child, tuple):
                        walk(w, child)

        walk(world, tree)
        if steps:
            answer['alternatives'] = steps
    return dict(world=world, formula=text, **answer)


def evaluate(
    frame: dict[str, Any],
) -> list[dict[str, Any]]:
    """
    Evaluate the obligations attached to a frame.

    Parameters
    ----------
    frame : dict
        Worlds, accessibility relations, and local assertions.

    Returns
    -------
    list
        Evaluation records for the requested obligations.
    """
    results = []
    checker = Checker(frame)
    checker.check(checker.z.BoolVal(True))
    for w, text in frame['goals']:
        results.append(query(frame, w, text))
    for text in frame['laws']:
        law = Checker(frame, law=True)
        tree = parse_formula(text)
        for w in frame['worlds']:
            answer = law.check(law.eval(w, tree))
            if answer['status'] != 'PROVED':
                results.append(dict(world=w, formula=text, kind='law', **answer))
                break
        else:
            results.append(dict(world='all worlds', formula=text, kind='law', **answer))
    for label, s in frame['scenarios'].items():
        origin = s['origin']
        selected = s['select'] == 'accessible'
        targets = frame['edges'][origin] if selected else [origin]
        for goal in s['infer']:
            # A rule-only scenario has its own valuation and shares only the frame.
            c = Checker(
                frame
                if selected
                else dict(
                    frame,
                    valuation='open',
                    worlds={w: [] for w in frame['worlds']},
                ),
            )
            z = c.z

            def conjunction(
                w: str,
                c: Checker = c,
                s: dict[str, Any] = s,
                z: ModuleType = z,
            ) -> z3.BoolRef:
                """
                Conjoin the local clauses at a world.

                Parameters
                ----------
                w : str
                    World in which to evaluate the formula.
                c : Checker, optional
                    Evaluator bound to the current frame.
                s : object, optional
                    Local statements for the current world.
                z : module, optional
                    Solver bindings for symbolic operations.

                Returns
                -------
                z3.ExprRef
                    Combined constraint for the local statements.
                """
                return z.And(
                    *(c.eval(w, parse_formula(t)) for t in s['assuming'] + s['rules']),
                )

            pairs = [(conjunction(w), c.eval(w, parse_formula(goal))) for w in targets]
            require(pairs, 'no accessible world for ' + label)
            if selected:
                expr = z.And(*(z.Implies(a, b) for a, b in pairs))
                exists = z.Or(*(a for a, _ in pairs))
                solver, _ = c.solver()
                compatible = solver.check(exists)
                require(
                    compatible != z.unsat,
                    'no compatible accessible world for ' + label,
                )
                if compatible == z.unknown:
                    answer = dict(status='UNKNOWN', reason=solver.reason_unknown())
                else:
                    answer = c.check(
                        expr,
                        [(label + ' / compatible accessible worlds', exists)],
                    )
            else:
                answer = c.check(
                    pairs[0][1],
                    [
                        (label + ' / ' + t, c.eval(origin, parse_formula(t)))
                        for t in s['assuming'] + s['rules']
                    ],
                )
            results.append(
                dict(world=origin, formula=goal, kind='scenario ' + label, **answer),
            )
    return results


# !SECTION
