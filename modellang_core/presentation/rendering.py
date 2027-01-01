"""
:mod:`modellang_core.presentation.rendering` module.

Describe signed atoms without loading inference or domain compilers.
"""

# SECTION: CONSTANTS

ADJECTIVES = frozenset(
    'big small large tiny tall short young old fast slow happy hungry curious '
    'famous mortal alive dead smart kind brave strong weak quiet loud'.split(),
)
RELATIONAL_VERBS = {
    verb + 's': verb
    for verb in 'admire chase follow help know like love own see visit'.split()
} | {'teaches': 'teach', 'watches': 'watch'}

BIOLOGY_PREFIX = 'StdBiology.'
BIOLOGY_PHRASES = {
    'parent_taxon': 'has parent taxon',
    'subtaxon_of': 'is a subtaxon of',
    'classified_as': 'is classified as',
    'in_taxon': 'is in',
    'direct_part_of': 'is a direct part of',
    'has_component': 'has as a direct component',
    'part_of': 'is part of',
    'has_part': 'has as a part',
}


DOMAIN_PREFIXES = (
    BIOLOGY_PREFIX,
    'StdGeology.',
    'StdMeteorology.',
    'StdAstronomy.',
    'StdComputerScience.',
    'StdCategory.',
    'StdChemistry.containsElement',
)

SCIENCE_VERBS = {
    'StdCategory.object_of': ('is an object of', 'is not an object of'),
    'StdCategory.morphism_of': ('is a morphism of', 'is not a morphism of'),
    'StdCategory.source': ('has source', 'does not have source'),
    'StdCategory.target': ('has target', 'does not have target'),
    'StdCategory.identity': ('has identity', 'does not have identity'),
    'StdCategory.inverse_of': ('is inverse to', 'is not inverse to'),
    'StdCategory.first': ('starts with', 'does not start with'),
    'StdCategory.second': ('continues with', 'does not continue with'),
    'StdCategory.result': ('yields', 'does not yield'),
    'StdCategory.satisfies': ('satisfies', 'does not satisfy'),
    'StdComputerScience.uses': ('uses', 'does not use'),
    'StdComputerScience.input': ('has input', 'does not have input'),
    'StdComputerScience.satisfies': ('satisfies', 'does not satisfy'),
    'StdComputerScience.requires': ('requires', 'does not require'),
    'StdComputerScience.worst_case': (
        'has worst-case complexity',
        'does not have worst-case complexity',
    ),
    'StdComputerScience.probe_complexity': (
        'has worst-case probe complexity',
        'does not have worst-case probe complexity',
    ),
    'StdComputerScience.result_index': ('returns index', 'does not return index'),
    'StdComputerScience.probes': ('has probe count', 'does not have probe count'),
    'StdComputerScience.probe_limit': ('has probe limit', 'does not have probe limit'),
    'StdComputerScience.length': ('has length', 'does not have length'),
    'StdAstronomy.orbits': ('orbits', 'does not orbit'),
    'StdAstronomy.in_system_of': (
        'belongs to the system of',
        'does not belong to the system of',
    ),
    'StdAstronomy.has_satellite': (
        'has the natural satellite',
        'does not have the natural satellite',
    ),
    'StdAstronomy.mean_distance': ('has mean distance', 'does not have mean distance'),
    'StdAstronomy.orbital_period': (
        'has orbital period',
        'does not have orbital period',
    ),
    'StdAstronomy.closer_on_average_than': (
        'is closer to the shared primary on average than',
        'is no closer to the shared primary on average than',
    ),
    'StdAstronomy.shorter_period_than': (
        'has a shorter orbital period than',
        'does not have a shorter orbital period than',
    ),
    'StdMeteorology.agrees_with': ('agrees with', 'does not agree with'),
    'StdMeteorology.differs_from': ('differs from', 'does not differ from'),
    'StdMeteorology.provided_by': ('was provided by', 'was not provided by'),
    'StdMeteorology.observed_at': ('was observed at', 'was not observed at'),
    'StdMeteorology.observed_on': ('was observed at', 'was not observed at'),
    'StdMeteorology.reported_in': ('was reported in', 'was not reported in'),
    'StdMeteorology.normalized_unit': ('is expressed in', 'is not expressed in'),
    'StdMeteorology.source': ('is from', 'is not from'),
    'StdMeteorology.station': ('is for station', 'is not for station'),
    'StdMeteorology.time': ('records the instant', 'does not record the instant'),
    'StdGeology.older_than': ('is older than', 'is not older than'),
    'StdGeology.below': ('is below', 'is not below'),
    'StdGeology.cuts': ('cuts', 'does not cut'),
    'StdGeology.formed_during': ('formed during', 'did not form during'),
    'StdGeology.contains': ('contains', 'does not contain'),
    'StdGeology.contains_element': (
        'contains the element',
        'does not contain the element',
    ),
    'StdGeology.has_thickness': ('has thickness', 'does not have thickness'),
    'StdGeology.within': ('falls within', 'does not fall within'),
    'StdChemistry.containsElement': (
        'contains the element',
        'does not contain the element',
    ),
}


# !SECTION


# SECTION: FUNCTIONS


def biology_sentence(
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
    role = predicate.removeprefix(BIOLOGY_PREFIX)
    phrase = BIOLOGY_PHRASES[role]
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


def complement(
    label: str,
) -> str:
    """
    Render a class label after a form of "to be".

    Parameters
    ----------
    label : str
        Class label without an article.

    Returns
    -------
    str
        Bare adjective or noun phrase with an indefinite article.
    """
    if label.casefold() in ADJECTIVES:
        return label.lower()
    return ('an ' if label[0].lower() in 'aeiou' else 'a ') + label


def render(
    atom: tuple[str, str, str],
) -> str:
    """
    Describe a literal using its domain vocabulary.

    Parameters
    ----------
    atom : tuple of str
        Predicate, subject, and object tokens.

    Returns
    -------
    str
        Human-readable statement.
    """
    signed, subject, obj = atom
    predicate = signed.removeprefix('¬')
    negative = signed != predicate
    if verbs := SCIENCE_VERBS.get(predicate):
        return f'{subject} {verbs[negative]} {obj}'
    if (
        predicate.startswith(BIOLOGY_PREFIX)
        and predicate.removeprefix(BIOLOGY_PREFIX) in BIOLOGY_PHRASES
    ):
        return biology_sentence(predicate, subject, obj, negative)
    verb = predicate.rsplit('.', 1)[-1]
    if verb in RELATIONAL_VERBS:
        phrase = 'does not ' + RELATIONAL_VERBS[verb] if negative else verb
        return f'{subject} {phrase} {obj}'
    adjective = obj.rsplit('.', 1)[-1].lower()
    if predicate == 'isa' and adjective in ADJECTIVES:
        return f'{subject} is {'not ' if negative else ''}{adjective}'
    if negative:
        return '¬' + render((predicate, subject, obj))
    if predicate == 'isa':
        return f'{subject} is a {obj}'
    return f'{subject} has {predicate} {obj}'


# !SECTION
