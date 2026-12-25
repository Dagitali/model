"""
:mod:`modellang_core.routing` module.

Validate inference requests and select engines without invoking them.
"""

import re
from dataclasses import dataclass

from .contracts import Operation, SDKError
from .logic import ID

# SECTION: CONSTANTS


ENGINES = ('logic', 'modal', 'probability', 'causal', 'information', 'fuzzy')
OPERATIONS = ('prove', 'select', 'evaluate')


MEASURES = (
    'entropy',
    'joint_entropy',
    'conditional_entropy',
    'mutual_information',
    'information_gain',
)
_NUMERIC_ENGINES = {
    'probability': 'probability',
    'independent': 'probability',
    'expectation': 'probability',
    'variance': 'probability',
    'standard_deviation': 'probability',
    'posterior': 'probability',
    'causal': 'causal',
    'adjusted': 'causal',
    'effect': 'causal',
    **dict.fromkeys(MEASURES, 'information'),
}
FUNCTIONS = '|'.join(_NUMERIC_ENGINES)


# !SECTION


# SECTION: FUNCTIONS


def is_fuzzy(
    text: str,
) -> bool:
    """
    Detect a fuzzy membership query.

    Parameters
    ----------
    text : str
        Source text to interpret.

    Returns
    -------
    bool
        Whether the expression refers to membership degrees.
    """
    return bool(re.search(r'\bdegree\(', text))


def is_probabilistic(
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


# !SECTION


# SECTION: DATA CLASSES


@dataclass(frozen=True)
class Request:
    """
    An expression and optional constraints on engine selection.

    Attributes
    ----------
    operation : Operation
        Requested inference operation.
    expression : str
        Expression submitted for evaluation.
    engine : str
        Requested reasoning engine.
    world : str or None
        Modal world in which to interpret the expression.
    """

    operation: Operation
    expression: str
    engine: str = 'auto'
    world: str | None = None

    def route(
        self: 'Request',
    ) -> list[str]:
        """
        Validate the request and choose compatible engines.

        Returns
        -------
        list of str
            Required engines in evaluation order.

        Raises
        ------
        SDKError
            If the request or engine constraint is invalid.
        """
        if self.operation not in OPERATIONS or self.engine not in ('auto', *ENGINES):
            raise SDKError(
                'INVALID_PARAMS',
                'expected prove, select or evaluate and a known engine',
            )
        s = self.expression
        if not isinstance(s, str) or not s.strip() or s.splitlines() != [s] or '#' in s:
            raise SDKError(
                'INVALID_PARAMS',
                'expected one nonempty expression without comments',
            )
        if self.world is not None and (
            not isinstance(self.world, str) or not re.fullmatch(ID, self.world)
        ):
            raise SDKError('INVALID_PARAMS', 'expected a world identifier')
        if self.operation == 'select':
            engines = ['logic']
        else:
            calls = re.findall(rf'\b({FUNCTIONS})\(', s)
            engines = list(dict.fromkeys(_NUMERIC_ENGINES[fn] for fn in calls))
            if is_fuzzy(s):
                if engines:
                    raise SDKError(
                        'ENGINE_MISMATCH',
                        'membership and probability require separate expressions',
                    )
                engines = ['fuzzy']
            if not engines:
                if (
                    self.world
                    or self.engine == 'modal'
                    or (
                        self.engine == 'auto'
                        and re.search(
                            r'\b(?:knows|believes|necessarily|possibly|'
                            r'impossibly|contingently|actually)\b|[□◇@]|\[\]|<>',
                            s,
                        )
                    )
                ):
                    engines = ['modal']
                elif self.operation == 'prove':
                    engines = ['logic']
                else:
                    raise SDKError(
                        'INVALID_PARAMS',
                        'evaluate requires a supported numeric function',
                    )
        if self.world and engines != ['modal']:
            raise SDKError('ENGINE_MISMATCH', 'world applies only to a modal proof')
        if engines == ['modal'] and self.operation != 'prove':
            raise SDKError('ENGINE_MISMATCH', 'modal formulas require prove')
        if self.engine != 'auto' and engines != [self.engine]:
            raise SDKError(
                'ENGINE_MISMATCH',
                f'requested {self.engine}, expression requires ' + ', '.join(engines),
            )
        return engines


# !SECTION
