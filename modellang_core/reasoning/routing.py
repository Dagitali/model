"""
:mod:`modellang_core.reasoning.routing` module.

Validate inference requests and select engines without invoking them.
"""

import re
from dataclasses import dataclass

from ..client_requests import valid_expression
from ..contracts import Operation, SDKError
from ..lexical import ID
from ..numeric_syntax import (
    CAUSAL_FUNCTIONS,
    MEASURES,
    NUMERIC_NAMES,
    PROBABILISTIC_CALL,
    PROBABILITY_FUNCTIONS,
    is_fuzzy,
)

# SECTION: CONSTANTS


ENGINES = ('logic', 'modal', 'probability', 'causal', 'information', 'fuzzy')
OPERATIONS = ('prove', 'select', 'evaluate')


# !SECTION


# SECTION: PROTECTED CONSTANTS


_MODAL = re.compile(
    r'\b(?:knows|believes|necessarily|possibly|impossibly|contingently|actually)\b'
    r'|[□◇@]|\[\]|<>',
)
_NUMERIC_ENGINES = {
    **dict.fromkeys(PROBABILITY_FUNCTIONS, 'probability'),
    **dict.fromkeys(CAUSAL_FUNCTIONS, 'causal'),
    **dict.fromkeys(MEASURES, 'information'),
}


# !SECTION


# SECTION: PROTECTED FUNCTIONS


def _check_numeric_scope(
    text: str,
) -> None:
    """
    Keep logical connectives inside event or membership arguments.

    Parameters
    ----------
    text : str
        Expression containing at least one numeric function.

    Raises
    ------
    SDKError
        If a numeric call appears inside another call or a logical claim.
    """
    depth = 0
    for match in re.finditer(rf'{ID}\(|{ID}|[()¬∧∨⇒⇔→↔⊕□◇@&|]|\[\]|<>|->|=>', text):
        token = match[0]
        if token.endswith('(') and token[:-1] in NUMERIC_NAMES:
            if depth:
                raise SDKError('ENGINE_MISMATCH', 'numeric calls cannot be nested')
            depth = 1
        elif depth:
            if token.endswith('('):
                depth += 1
            elif token == ')':
                depth -= 1
        elif token not in ('(', ')'):
            raise SDKError(
                'ENGINE_MISMATCH',
                'use separate requests for numeric comparisons and logical claims',
            )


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
        if not valid_expression(s):
            raise SDKError(
                'INVALID_PARAMS',
                'expected one nonempty expression without comments',
            )
        if self.world is not None and (
            not isinstance(self.world, str) or not re.fullmatch(ID, self.world)
        ):
            raise SDKError('INVALID_PARAMS', 'expected a world identifier')
        calls = PROBABILISTIC_CALL.findall(s)
        engines = list(dict.fromkeys(_NUMERIC_ENGINES[fn] for fn in calls))
        if is_fuzzy(s):
            if engines:
                raise SDKError(
                    'ENGINE_MISMATCH',
                    'membership and probability require separate expressions',
                )
            engines = ['fuzzy']
        if engines:
            if self.operation == 'select':
                raise SDKError('ENGINE_MISMATCH', 'select requires a classical query')
            _check_numeric_scope(s)
        elif self.operation == 'select':
            engines = ['logic']
        elif (
            self.world
            or self.engine == 'modal'
            or (self.engine == 'auto' and _MODAL.search(s))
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
