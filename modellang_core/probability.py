"""
:mod:`modellang_core.probability` module.

Exact distributions, evidence updates and universal finite-event identities.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from fractions import Fraction
from itertools import product
from operator import eq, ge, gt, le, lt, ne
from typing import TYPE_CHECKING, Any, Self

from .contexts import bullets
from .contracts import Evaluation
from .information import MEASURES
from .kernel import require
from .logic import ID
from .modal import Checker, parse_formula
from .syntax import Node

if TYPE_CHECKING:
    import sympy as sp
    import z3

    from .modules import Module

# SECTION: CONSTANTS


NUMBER = r'-?(?:[0-9]+/[0-9]+|[0-9]+(?:\.[0-9]+)?)'
FUNCTIONS = (
    r'probability|independent|expectation|variance|standard_deviation|posterior|causal|adjusted|effect|'
    + '|'.join(MEASURES)
)
OPS = {
    '=': eq,
    '!=': ne,
    '≠': ne,
    '<': lt,
    '>': gt,
    '<=': le,
    '>=': ge,
    '≤': le,
    '≥': ge,
}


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
    object
        Selected split point and operation.
    """
    depth = 0
    choice = None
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
                choice = (text[:i].strip(), op, text[i + len(op) :].strip())
                i += len(op)
                continue
        require(depth >= 0, 'unmatched parenthesis')
        i += 1
    require(depth == 0, 'unmatched parenthesis')
    return choice


def event(
    text: str,
) -> tuple[Any, ...]:
    """
    Parse a Boolean event expression.

    Parameters
    ----------
    text : str
        Source text to interpret.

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


class Engine:
    """Evaluate probability expressions over a finite model."""

    def __init__(
        self: Self,
        data: dict[str, object],
        frame: dict[str, object] | None,
    ) -> None:
        """
        Initialize event masses and caches for the selected frame.

        Parameters
        ----------
        data : dict[str, object]
            Content supplied for this operation.
        frame : dict[str, object] or None
            Worlds, accessibility relations and local assertions.
        """
        self.data = data
        self.frame = frame
        self.weights = {k: Fraction(v) for k, v in data['weights'].items()}
        self.checker = Checker(frame) if self.weights else None
        self.cache = {}
        self.trace = []
        self.symbolic = False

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
        """
        if self.symbolic:
            import z3

            matching = [v for row, v in self.rows if indicator(tree, row)]
            return z3.Sum(matching) if matching else z3.RealVal(0)
        require(self.weights, 'probability evaluation requires weighted worlds')
        if tree not in self.cache:
            hits = {}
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
            self.cache[tree] = hits
        return sum((Fraction(v) for v in self.cache[tree].values()), Fraction(0))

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
            if self.symbolic:
                import z3

                return z3.RealVal(str(number(s)))
            return number(s)
        m = re.fullmatch(rf'({FUNCTIONS})\((.+)\)', s)
        require(m, 'invalid probability expression: ' + s)
        fn, arg = m.groups()
        if fn == 'probability':
            a, sep, b = arg.partition(' given ')
            tree = event(a)
            if not sep:
                value = self.mass(tree)
                if not self.symbolic:
                    self.trace.append(
                        dict(event=a, worlds=self.cache[tree], mass=str(value)),
                    )
                return value
            require(
                not self.symbolic,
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
                    worlds=self.cache[joint],
                    joint=str(numerator),
                    evidence_worlds=self.cache[cond],
                    denominator=str(denominator),
                ),
            )
            return numerator / denominator
        require(not self.symbolic, 'missing distribution')
        if fn in ('causal', 'effect', 'adjusted'):
            from .causal import evaluate

            value, trace = evaluate(self.data.get('causal', {}), fn, arg)
            self.trace.append(trace)
            return value
        if fn in MEASURES:
            from .information import evaluate

            return evaluate(self, fn, arg)
        if fn == 'posterior':
            model = self.data['bayesian'].get(arg)
            require(model, 'unknown Bayesian model ' + arg)
            self.trace.append(model)
            return Fraction(model['value'])
        require(fn != 'independent', 'use independent as a standalone proposition')
        dist = self.data['variables'].get(arg)
        require(dist, 'unknown random variable ' + arg)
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
    ) -> bool | z3.BoolRef:
        """
        Compare the two sides of a probabilistic assertion.

        Parameters
        ----------
        s : str
            Source text to interpret.

        Returns
        -------
        object
            Truth of the comparison when determined.
        """
        if s.startswith('independent(') and s.endswith(')'):
            args = split(s[12:-1], (',',))
            require(args, 'independent expects two events')
            a, _, b = args
            s = f'probability(({a}) and ({b})) = probability({a}) * probability({b})'
        parts = split(s, ('>=', '<=', '!=', '≠', '≥', '≤', '=', '>', '<'))
        require(parts, 'expected a probability comparison')
        a, op, b = parts
        x, y = self.value(a), self.value(b)
        if not self.symbolic:
            self.trace.append(dict(left=str(x), operator=op, right=str(y)))
        if any('measure' in step for step in self.trace):
            from .information import compare

            return compare(x, op, y)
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
        """
        import z3

        names = set()

        def collect(
            t: tuple[Any, ...],
        ) -> None:
            """
            Accumulate the event variables in a formula.

            Parameters
            ----------
            t : object
                Term or expression subtree being processed.
            """
            if t[0] in ('atom', 'member'):
                names.add(Checker.key(t))
            else:
                for c in t[1:]:
                    collect(c)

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
                require(args, 'independent expects two events')
                collect(event(args[0]))
                collect(event(args[2]))
            else:
                collect(event(body))
        require(
            0 < len(names) <= 10,
            'symbolic identities require 1 to 10 Boolean events',
        )
        self.symbolic = True
        self.rows = [
            (dict(zip(sorted(names), bits, strict=False)), z3.Real(f'mass_{i}'))
            for i, bits in enumerate(product((False, True), repeat=len(names)))
        ]
        masses = [v for _, v in self.rows]
        solver = z3.Solver()
        solver.set(timeout=5000)
        solver.add(
            *(v >= 0 for v in masses),
            z3.Sum(masses) == 1,
            z3.Not(self.assertion(s)),
        )
        status = solver.check()
        self.trace.append(
            dict(
                events=sorted(names),
                assignments=len(masses),
                assumptions='nonnegative masses summing to one',
            ),
        )
        if status == z3.sat:
            model = solver.model()
            self.trace.append(
                dict(
                    counterexample=[
                        dict(events=row, weight=str(model.eval(v)))
                        for row, v in self.rows
                        if str(model.eval(v)) != '0'
                    ],
                ),
            )
        if status == z3.unknown:
            self.trace.append(dict(reason=solver.reason_unknown()))
        return (
            'PROVED'
            if status == z3.unsat
            else 'REFUTED'
            if status == z3.sat
            else 'UNKNOWN'
        )

    def result(
        self: Self,
        s: str,
        proof: bool = False,
    ) -> Evaluation:
        """
        Record a calculation or proof with its supporting method.

        Parameters
        ----------
        s : str
            Source text to interpret.
        proof : bool, optional
            Whether to check a claim instead of computing a value.

        Returns
        -------
        Evaluation
            Evaluation or proof record.
        """
        self.trace = []
        self.symbolic = False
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
                trace=self.trace,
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
        result: Evaluation = dict(
            method=method,
            expression=s,
            value=str(value),
            trace=self.trace,
        )
        if proof:
            result['status'] = (
                'UNKNOWN' if value is None else 'PROVED' if value else 'REFUTED'
            )
        return result


# !SECTION


# SECTION: FUNCTIONS (2 of 2)


def collect(
    module: Module,
    frame: dict[str, Any] | None,
) -> dict[str, Any]:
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
    data: dict[str, Any] = dict(
        weights={},
        variables={},
        bayesian={},
        evaluations={},
        proofs=[],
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
                data['weights'].keys() == frame['worlds'].keys(),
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
    for claim in module.probability_proofs:
        data['proofs'].append(engine.result(claim, True))
    return data


def engine(
    schema: dict[str, object],
    scope: str,
) -> Engine:
    """
    Select the probability engine for a schema scope.

    Parameters
    ----------
    schema : dict[str, object]
        Linked declarations grouped by reasoning domain.
    scope : str
        Namespace or context that limits the operation.

    Returns
    -------
    Engine
        Calculator for the selected namespace.
    """
    data = schema.get('probability', {}).get(scope)
    require(data is not None, 'no probability model in ' + scope)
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
    require(
        m,
        'expected probability(?event) >= threshold with optional matching ORDER BY',
    )
    argument, op, value, direction = m.groups()
    suffix = argument.removeprefix(fields)
    threshold = number(value, True)
    calculator = engine(ir, metadata['scope'])
    require(calculator.weights, 'event queries require weighted worlds')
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
