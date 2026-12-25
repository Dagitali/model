"""
:mod:`modellang_core.probability` module.

Exact distributions, evidence updates and universal finite-event identities.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from fractions import Fraction
from itertools import product
from operator import ge, le, ne
from typing import TYPE_CHECKING, Any, NamedTuple, NotRequired, Self, TypedDict

from . import information
from .contexts import bullets
from .contracts import Evaluation
from .kernel import require
from .logic import ID
from .modal import Checker, parse_formula
from .parsing import COMPARISONS
from .syntax import Node

if TYPE_CHECKING:
    import sympy as sp
    import z3

    from .modules import Module

# SECTION: CONSTANTS


NUMBER = r'-?(?:[0-9]+/[0-9]+|[0-9]+(?:\.[0-9]+)?)'
FUNCTIONS = (
    r'probability|independent|expectation|variance|standard_deviation|posterior|causal|adjusted|effect|'
    + '|'.join(information.MEASURES)
)
OPS = {**COMPARISONS, '!=': ne, '<=': le, '>=': ge}
# Match multi-character operators before their single-character prefixes.
COMPARISON_TOKENS = tuple(sorted(OPS, key=len, reverse=True))


# !SECTION


# SECTION: FUNCTIONS (1 of 2)


def relevant(
    text: str,
) -> bool:
    """
    Detect a probability operation in text.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    bool
        Whether a probability operator occurs.
    """
    return bool(re.search(rf'\b(?:{FUNCTIONS})\(', text))


def number(
    text: str,
    prob: bool = False,
) -> Fraction:
    """
    Parse an exact number and enforce probability bounds when required.

    Parameters
    ----------
    text : str
        Source text to interpret.
    prob : bool, optional
        Whether to enforce the closed unit interval.

    Returns
    -------
    Fraction
        Exact rational value.

    Raises
    ------
    ValueError
        If the denominator is zero or the probability is out of range.
    """
    require(re.fullmatch(NUMBER, text), 'expected an exact rational number: ' + text)
    try:
        value = Fraction(text)
    except ZeroDivisionError:
        raise ValueError('zero denominator') from None
    require(not prob or 0 <= value <= 1, 'probability outside [0,1]: ' + text)
    return value


def distribution(
    node: Node,
) -> dict[str, str]:
    """
    Normalize a finite distribution by outcome.

    Parameters
    ----------
    node : Node
        Parsed declaration with its source location.

    Returns
    -------
    dict
        Exact weights indexed by outcome.
    """
    entries = list(node.mapping())
    node.check(len(entries) == 1, 'expected one distribution')
    header, _, table = entries[0]
    m = re.fullmatch(r'distribution\[([0-9]+)\]\{value,probability\}', header)
    table.check(
        m and int(m[1]) == len(table.children) > 0,
        'expected distribution[N]{value,probability} with N rows',
    )
    outcomes = {}
    for row in table.children:
        cols = row.leaf().split(',')
        row.check(len(cols) == 2, 'expected value, probability')
        value = number(cols[0].strip())
        row.check(value not in outcomes, 'duplicate outcome')
        outcomes[value] = number(cols[1].strip(), True)
    node.check(sum(outcomes.values()) == 1, 'distribution probabilities must sum to 1')
    return {str(k): str(v) for k, v in outcomes.items()}


def bayes(
    name: str,
    node: Node,
) -> dict[str, Any]:
    """
    Record the hypothesis, evidence and posterior calculation.

    Parameters
    ----------
    name : str
        Identifier to look up or declare.
    node : Node
        Parsed declaration with its source location.

    Returns
    -------
    dict
        Posterior calculation with its evidence.
    """
    data = {k: (v, n) for k, v, n in node.mapping()}
    keys = {'priors', 'likelihoods', 'evidence', 'infer'}
    node.check(
        keys <= data.keys() <= keys | {'conditionally_independent', 'source'},
        'expected priors, likelihoods, evidence and infer',
    )
    if 'source' in data:
        node.check(data['source'][0], 'expected inline source text')
    priors = list(data['priors'][1].mapping())
    node.check(len(priors) == 1, 'expected one binary hypothesis per model')
    h, prior, _ = priors[0]
    node.check(
        re.fullmatch(ID, h) and list(bullets(data['infer'][1])) == [h],
        'infer must name the binary hypothesis',
    )
    p = number(prior, True)
    table = {}
    for event, _, row in data['likelihoods'][1].mapping():
        row.check(re.fullmatch(ID, event) and event != h, 'invalid evidence name')
        pair = {k: number(v, True) for k, v, _ in row.mapping()}
        row.check(set(pair) == {h, 'not ' + h}, 'likelihoods require both branches')
        table[event] = pair
    observations = list(bullets(data['evidence'][1]))
    node.check(observations, 'missing evidence')
    independent = data.get('conditionally_independent', ('false',))[0]
    node.check(independent in ('true', 'false'), 'expected true or false')
    node.check(
        len(observations) == 1 or independent == 'true',
        'multiple observations require explicit conditional independence',
    )
    seen = set()
    steps = []
    for obs in observations:
        event = obs.removeprefix('not ')
        node.check(
            event in table and event not in seen,
            'missing or repeated evidence: ' + obs,
        )
        seen.add(event)
        a, b = table[event][h], table[event]['not ' + h]
        if event != obs:
            a, b = 1 - a, 1 - b
        yes, no = p * a, (1 - p) * b
        node.check(yes + no > 0, 'zero-probability evidence: ' + obs)
        updated = yes / (yes + no)
        steps.append(
            dict(
                evidence=obs,
                prior=str(p),
                likelihood=str(a),
                alternative=str(b),
                joint=str(yes),
                other_joint=str(no),
                normalizer=str(yes + no),
                posterior=str(updated),
            ),
        )
        p = updated
    return dict(
        name=name,
        hypothesis=h,
        method='exact Bayes',
        source=data.get('source', ('',))[0],
        conditionally_independent=independent == 'true',
        steps=steps,
        value=str(p),
    )


def split(
    text: str,
    ops: Sequence[str],
) -> tuple[str, str, str] | None:
    """
    Locate the operator that divides the current expression.

    Parameters
    ----------
    text : str
        Source text to interpret.
    ops : sequence
        Operators eligible for splitting the expression.

    Returns
    -------
    tuple or None
        Left operand, operator and right operand when a split exists.
    """
    depth = 0
    choice: tuple[int, str] | None = None
    i = 0
    while i < len(text):
        c = text[i]
        if c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
        elif not depth and i:
            op = next((s for s in ops if text.startswith(s, i)), None)
            if op and not (op == '-' and text[:i].rstrip().endswith(('+', '-', '*'))):
                choice = i, op
                i += len(op)
                continue
        require(depth >= 0, 'unmatched parenthesis')
        i += 1
    require(depth == 0, 'unmatched parenthesis')
    if choice is None:
        return None
    index, op = choice
    return text[:index].strip(), op, text[index + len(op) :].strip()


def event(
    text: str,
    names: set[str] | None = None,
) -> tuple[Any, ...]:
    """
    Parse a Boolean event expression.

    Parameters
    ----------
    text : str
        Source text to interpret.
    names : set of str, optional
        Accumulate the atomic events needed for symbolic enumeration.

    Returns
    -------
    tuple
        Logical tree for the event.
    """
    t = parse_formula(text)

    def check(
        a: tuple[Any, ...],
    ) -> None:
        """
        Validate a component of the event expression.

        Parameters
        ----------
        a : object
            Left operand or item under consideration.
        """
        if a[0] in ('atom', 'member'):
            if names is not None:
                names.add(Checker.key(a))
            return
        require(a[0] in ('¬', '∧', '∨', '⇒', '⇔'), 'expected a Boolean event')
        for child in a[1:]:
            check(child)

    check(t)
    return t


def indicator(
    tree: tuple[Any, ...],
    assignment: dict[str, bool],
) -> bool:
    """
    Evaluate an event under a truth assignment.

    Parameters
    ----------
    tree : tuple
        Parsed expression with its operator and operands.
    assignment : dict
        Truth value assigned to each event.

    Returns
    -------
    bool
        Truth of the event in the supplied assignment.
    """
    op = tree[0]
    if op in ('atom', 'member'):
        return assignment[Checker.key(tree)]
    a = indicator(tree[1], assignment)
    if op == '¬':
        return not a
    b = indicator(tree[2], assignment)
    return {'∧': a and b, '∨': a or b, '⇒': not a or b, '⇔': a == b}[op]


# !SECTION


# SECTION: CLASSES


class ProbabilityData(TypedDict):
    """Store exact model inputs and optional linked probability results."""

    weights: dict[str, str]
    variables: dict[str, dict[str, str]]
    bayesian: dict[str, dict[str, Any]]
    evaluations: NotRequired[dict[str, Evaluation]]
    proofs: NotRequired[list[Evaluation]]
    causal: NotRequired[dict[str, dict[str, Any]]]
    pairs: NotRequired[dict[str, dict[str, Any]]]
    claims: NotRequired[dict[str, dict[str, Any]]]


class _Explanation(Evaluation, total=False):
    """Include a decimal approximation only when explicitly requested."""

    approximation: dict[str, str | int]


class _Mass(NamedTuple):
    """Cache an exact total alongside the worlds used to explain it."""

    total: Fraction
    worlds: dict[str, str]


class Engine:
    """Evaluate probability expressions over a finite model."""

    def __init__(
        self: Self,
        data: ProbabilityData,
        frame: dict[str, Any] | None,
    ) -> None:
        """
        Initialize event masses and caches for the selected frame.

        Parameters
        ----------
        data : ProbabilityData
            Linked probability models and distributions.
        frame : dict[str, object] or None
            Worlds, accessibility relations and local assertions.

        Raises
        ------
        ValueError
            If weighted worlds lack a modal frame.
        """
        self.data = data
        self.frame = frame
        self.weights = {k: Fraction(v) for k, v in data['weights'].items()}
        if self.weights and frame is None:
            raise ValueError('weighted worlds require a frame')
        self.checker = Checker(frame) if frame is not None and self.weights else None
        self.cache: dict[tuple[Any, ...], _Mass] = {}
        self.trace: list[dict[str, object]] = []
        self._rows: list[tuple[dict[str, bool], z3.ArithRef]] = []

    def mass(
        self: Self,
        tree: tuple[Any, ...],
    ) -> Fraction | z3.ArithRef:
        """
        Sum the masses of assignments satisfying an event.

        Parameters
        ----------
        tree : tuple
            Parsed expression with its operator and operands.

        Returns
        -------
        object
            Total probability of the event.

        Raises
        ------
        ValueError
            If a world has no weight model or its event is undetermined.
        """
        if self._rows:
            import z3

            matching = [v for row, v in self._rows if indicator(tree, row)]
            return z3.Sum(matching) if matching else z3.RealVal(0)
        if self.checker is None:
            raise ValueError('probability evaluation requires weighted worlds')
        if tree not in self.cache:
            hits = {}
            total = Fraction(0)
            for w, p in self.weights.items():
                if not p:
                    continue
                check = self.checker.check(self.checker.eval(w, tree))
                require(
                    check['status'] != 'UNKNOWN',
                    f'event is undetermined at {w}. Supply a fact or use valuation: complete',
                )
                if check['status'] == 'PROVED':
                    hits[w] = str(p)
                    total += p
            self.cache[tree] = _Mass(total, hits)
        return self.cache[tree].total

    def value(
        self: Self,
        s: str,
    ) -> Fraction | z3.ArithRef | sp.Expr:
        """
        Evaluate a probability expression or distribution statistic.

        Parameters
        ----------
        s : str
            Source text to interpret.

        Returns
        -------
        object
            Numeric or symbolic value.

        Raises
        ------
        ValueError
            If the expression or its required distribution is invalid.
        """
        s = s.strip()
        for ops in (('+', '-'), ('*',)):
            parts = split(s, ops)
            if parts:
                a, op, b = parts
                x, y = self.value(a), self.value(b)
                if op == '+':
                    return x + y
                if op == '-':
                    return x - y
                return x * y
        if s.startswith('(') and s.endswith(')'):
            return self.value(s[1:-1])
        if re.fullmatch(NUMBER, s):
            if self._rows:
                import z3

                return z3.RealVal(str(number(s)))
            return number(s)
        m = re.fullmatch(rf'({FUNCTIONS})\((.+)\)', s)
        if not m:
            raise ValueError('invalid probability expression: ' + s)
        fn, arg = m.groups()
        if fn == 'probability':
            a, sep, b = arg.partition(' given ')
            tree = event(a)
            if not sep:
                value = self.mass(tree)
                if not self._rows:
                    self.trace.append(
                        dict(
                            event=a,
                            worlds=self.cache[tree].worlds.copy(),
                            mass=str(value),
                        ),
                    )
                return value
            require(
                not self._rows,
                'conditional proofs require a distribution with positive evidence',
            )
            cond = event(b)
            denominator = self.mass(cond)
            require(
                denominator > 0,
                'conditional probability undefined for zero-probability evidence',
            )
            joint = ('∧', tree, cond)
            numerator = self.mass(joint)
            self.trace.append(
                dict(
                    event=a,
                    given=b,
                    worlds=self.cache[joint].worlds.copy(),
                    joint=str(numerator),
                    evidence_worlds=self.cache[cond].worlds.copy(),
                    denominator=str(denominator),
                ),
            )
            return numerator / denominator
        require(not self._rows, 'missing distribution')
        if fn in ('causal', 'effect', 'adjusted'):
            from . import causal

            value, trace = causal.evaluate(self.data.get('causal', {}), fn, arg)
            self.trace.append(trace)
            return value
        if fn in information.MEASURES:
            return information.evaluate(self, fn, arg)
        if fn == 'posterior':
            model = self.data['bayesian'].get(arg)
            if not model:
                raise ValueError('unknown Bayesian model ' + arg)
            self.trace.append(model.copy())
            return Fraction(model['value'])
        require(fn != 'independent', 'use independent as a standalone proposition')
        dist = self.data['variables'].get(arg)
        if not dist:
            raise ValueError('unknown random variable ' + arg)
        pairs = [(Fraction(x), Fraction(p)) for x, p in dist.items()]
        mean = sum(x * p for x, p in pairs)
        var = sum(p * (x - mean) ** 2 for x, p in pairs)
        self.trace.append(
            dict(variable=arg, distribution=dist, mean=str(mean), variance=str(var)),
        )
        if fn == 'expectation':
            return mean
        if fn == 'variance':
            return var
        from sympy import Rational, sqrt

        return sqrt(Rational(var.numerator, var.denominator))

    def assertion(
        self: Self,
        s: str,
    ) -> bool | z3.BoolRef | None:
        """
        Compare the two sides of a probabilistic assertion.

        Parameters
        ----------
        s : str
            Source text to interpret.

        Returns
        -------
        bool, z3.BoolRef or None
            Comparison result, symbolic constraint or undecidable order.

        Raises
        ------
        ValueError
            If the proposition lacks two events or a comparison.
        """
        if s.startswith('independent(') and s.endswith(')'):
            args = split(s[12:-1], (',',))
            if not args:
                raise ValueError('independent expects two events')
            a, _, b = args
            s = f'probability(({a}) and ({b})) = probability({a}) * probability({b})'
        parts = split(s, COMPARISON_TOKENS)
        if not parts:
            raise ValueError('expected a probability comparison')
        a, op, b = parts
        start = len(self.trace)
        x, y = self.value(a), self.value(b)
        if not self._rows:
            self.trace.append(dict(left=str(x), operator=op, right=str(y)))
        if any('measure' in step for step in self.trace[start:]):
            return information.compare(x, op, y)
        return OPS[op](x, y)

    def universal(
        self: Self,
        s: str,
    ) -> str:
        """
        Classify a claim across admissible probability distributions.

        Parameters
        ----------
        s : str
            Source text to interpret.

        Returns
        -------
        str
            Verdict over all admissible assignments.

        Raises
        ------
        ValueError
            If the event syntax or number of atomic events is invalid.
        """
        import z3

        names: set[str] = set()
        for m in re.finditer(r'\b(probability|independent)\(', s):
            depth = 1
            for i in range(m.end(), len(s)):
                depth += (s[i] == '(') - (s[i] == ')')
                if depth == 0:
                    break
            require(not depth, 'unclosed probability')
            body = s[m.end() : i]
            if m[1] == 'independent':
                args = split(body, (',',))
                if not args:
                    raise ValueError('independent expects two events')
                event(args[0], names)
                event(args[2], names)
            else:
                event(body, names)
        require(
            0 < len(names) <= 10,
            'symbolic identities require 1 to 10 Boolean events',
        )
        events = sorted(names)
        rows = [
            (dict(zip(events, bits, strict=True)), z3.Real(f'mass_{i}'))
            for i, bits in enumerate(product((False, True), repeat=len(events)))
        ]
        self._rows = rows
        try:
            claim = self.assertion(s)
        finally:
            self._rows = []
        masses = [v for _, v in rows]
        solver = z3.Solver()
        solver.set(timeout=5000)
        solver.add(
            *(v >= 0 for v in masses),
            z3.Sum(masses) == 1,
            z3.Not(claim),
        )
        status = solver.check()
        self.trace.append(
            dict(
                events=events,
                assignments=len(masses),
                assumptions='nonnegative masses summing to one',
            ),
        )
        if status == z3.sat:
            model = solver.model()
            self.trace.append(
                dict(
                    counterexample=[
                        dict(events=row, weight=weight)
                        for row, v in rows
                        if (weight := str(model.eval(v))) != '0'
                    ],
                ),
            )
            return 'REFUTED'
        if status == z3.unknown:
            self.trace.append(dict(reason=solver.reason_unknown()))
            return 'UNKNOWN'
        return 'PROVED'

    def result(
        self: Self,
        s: str,
        proof: bool = False,
        *,
        digits: int | None = None,
    ) -> _Explanation:
        """
        Record a calculation or proof with its supporting method.

        Parameters
        ----------
        s : str
            Source text to interpret.
        proof : bool, optional
            Whether to check a claim instead of computing a value.
        digits : int, optional
            Significant digits for a display approximation of a calculation.

        Returns
        -------
        Evaluation
            Evaluation or proof record.
        """
        self.trace = []
        method = 'exact finite enumeration'
        if (
            proof
            and not self.weights
            and re.search(r'\b(probability|independent)\(', s)
        ):
            require(
                not self.frame,
                'probability proofs over worlds require explicit weights',
            )
            status = self.universal(s)
            return dict(
                method='symbolic event masses',
                expression=s,
                status=status,
                trace=self.trace.copy(),
            )
        assertion = proof or s.startswith('independent(')
        value = self.assertion(s) if assertion else self.value(s)
        if assertion and value is not None:
            value = bool(value)
        if any('measure' in step for step in self.trace):
            method = 'exact Shannon expressions in bits'
        if s.startswith('posterior('):
            method = 'exact Bayes'
        if any('operation' in step for step in self.trace):
            method = 'exact causal inference'
        result: _Explanation = dict(
            method=method,
            expression=s,
            value=str(value),
            trace=self.trace.copy(),
        )
        if proof:
            result['status'] = (
                'UNKNOWN' if value is None else 'PROVED' if value else 'REFUTED'
            )
        elif digits is not None:
            require(1 <= digits <= 100, 'choose 1..100 significant digits')
            require(not assertion, 'use independent as a standalone proposition')
            from sympy import N

            result['approximation'] = dict(
                method='numerical approximation',
                significant_digits=digits,
                value=str(N(value, digits)),
            )
        return result


# !SECTION


# SECTION: FUNCTIONS (2 of 2)


def collect(
    module: Module,
    frame: dict[str, Any] | None,
) -> ProbabilityData:
    """
    Compile probability declarations and their supporting frame.

    Parameters
    ----------
    module : Module
        Module whose declarations are in scope.
    frame : dict
        Worlds, accessibility relations and local assertions.

    Returns
    -------
    dict
        Distributions, declarations and probability results.
    """
    blocks = module.graph_blocks
    data: ProbabilityData = dict(
        weights={},
        variables={},
        bayesian={},
        evaluations={},
    )
    if 'claims' in blocks:
        from .probability_language import decode, encode

        data['claims'] = {}
        for k, v, node in blocks['claims'].mapping():
            node.check(re.fullmatch(ID, k) and v, 'expected a labeled claim')
            english = decode(v)
            node.check(encode(english) == v, 'use the canonical claim expression')
            data['claims'][k] = dict(expression=v, english=english, asserted=False)
    if 'worlds' in blocks:
        for w, _, node in blocks['worlds'].mapping():
            entries = {k: v for k, v, _ in node.mapping()}
            if 'weight' in entries:
                data['weights'][w] = str(number(entries['weight'], True))
        if data['weights']:
            require(
                frame is not None and data['weights'].keys() == frame['worlds'].keys(),
                'every world requires a weight',
            )
            require(
                sum(map(Fraction, data['weights'].values())) == 1,
                'world weights must sum to 1',
            )
    for section in ('random_variables', 'bayesian'):
        if section not in blocks:
            continue
        for key, _, node in blocks[section].mapping():
            node.check(re.fullmatch(ID, key), 'invalid model name')
            if section == 'random_variables':
                data['variables'][key] = distribution(node)
            else:
                data['bayesian'][key] = bayes(key, node)
    if 'joint_distributions' in blocks:
        from .information import collect as collect_joint

        collect_joint(blocks['joint_distributions'], data)
    if 'causal' in blocks:
        from .causal import collect as collect_causal

        data['causal'] = collect_causal(blocks['causal'])
    engine = Engine(data, frame)
    if 'evaluate' in blocks:
        for key, text, _node in blocks['evaluate'].mapping():
            if relevant(text):
                data['evaluations'][key] = engine.result(text)
    data['proofs'] = [engine.result(claim, True) for claim in module.probability_proofs]
    return data


def engine(
    schema: dict[str, Any],
    scope: str,
) -> Engine:
    """
    Select the probability engine for a schema scope.

    Parameters
    ----------
    schema : dict
        Linked declarations grouped by reasoning domain.
    scope : str
        Namespace or context that limits the operation.

    Returns
    -------
    Engine
        Calculator for the selected namespace.

    Raises
    ------
    ValueError
        If the namespace lacks a probability model.
    """
    data = schema.get('probability', {}).get(scope)
    if data is None:
        raise ValueError('no probability model in ' + scope)
    return Engine(data, schema.get('modal', {}).get(scope))


def select(
    metadata: dict[str, Any],
    ir: dict[str, Any],
    fields: str,
    body: str,
    order: str | None,
    limit: int | None,
    plan: bool,
) -> dict[str, Any]:
    """
    Evaluate a stored probability query or report its plan.

    Parameters
    ----------
    metadata : dict
        Namespace, version and recording time of the selected revision.
    ir : dict
        Stored intermediate representation of the same revision.
    fields : str
        Projected event variable.
    body : str
        Probability condition and optional ordering.
    order : str, optional
        Explicit variable ordering, unsupported for probability queries.
    limit : int, optional
        Maximum number of rows to return.
    plan : bool
        Whether to describe the query plan.

    Returns
    -------
    dict
        Projected rows or an execution plan.

    Raises
    ------
    ValueError
        If the query is malformed or the worlds lack weights.
    """
    require(
        not order and re.fullmatch(rf'\?{ID}', fields),
        'project one event variable and order by its probability',
    )
    # Normalize the keyword once so ORDER BY can match the exact argument.
    body = re.sub(' given ', ' given ', body, flags=re.I)
    m = re.fullmatch(
        rf'probability\((?P<argument>(?-i:{re.escape(fields)})(?: given [^?]+?)?)\) '
        rf'(>=|<=|!=|=|<|>|≥|≤|≠) ({NUMBER})'
        r'(?: ORDER BY probability\((?-i:(?P=argument))\)(?: (ASC|DESC))?)?',
        body,
        re.I | re.ASCII,
    )
    if not m:
        raise ValueError(
            'expected probability(?event) >= threshold with optional matching ORDER BY',
        )
    argument, op, value, direction = m.groups()
    suffix = argument.removeprefix(fields)
    threshold = number(value, True)
    calculator = engine(ir, metadata['scope'])
    if calculator.frame is None or not calculator.weights:
        raise ValueError('event queries require weighted worlds')
    events = set()
    for facts in calculator.frame['worlds'].values():
        for _, text in facts:
            tree = parse_formula(text)
            if tree[0] == '¬':
                tree = tree[1]
            if tree[0] in ('atom', 'member'):
                events.add(Checker.key(tree))
    result = dict(**metadata, method='exact finite enumeration')
    if plan:
        return dict(
            **result,
            plan=[
                'load stored weighted frame',
                'enumerate signed event names',
                'compare exact rational masses',
            ],
            events=sorted(events),
        )
    rows = []
    for name in sorted(events):
        score = calculator.value(f'probability({name}{suffix})')
        if OPS[op](score, threshold):
            rows.append((name, score))
    if ' ORDER BY ' in body.upper():
        rows.sort(key=lambda r: r[1], reverse=(direction or 'ASC').upper() == 'DESC')
    if limit:
        rows = rows[:limit]
    return dict(
        **result,
        columns=[fields],
        rows=[[n] for n, _ in rows],
        probabilities={n: str(p) for n, p in rows},
    )


# !SECTION
