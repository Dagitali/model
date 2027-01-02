"""
:mod:`modellang_core.natural_language.semantics` module.

Resolve references in controlled discourse.

Notes
-----
Resolution precedes deduplication and sorting.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from copy import copy
from functools import partial
from pathlib import Path
from typing import TypeGuard

from ..ontology.vocabulary import clean, key
from .lexicon import (
    LANGS,
    AmbiguousLabelError,
    Lexicon,
    Statement,
    dictionary,
    local_name,
)

# SECTION: CONSTANTS


# Direct and inverse wording map to the same ordered predicate.
PAIRS = {
    'before': (
        ('precedes|occurs before|is before', 'follows|occurs after|is after'),
        (
            'precede a|ocurre antes de|es antes de',
            'sigue a|ocurre después de|es después de',
        ),
    ),
    'inside': (('lies inside|is inside', 'contains'), ('está dentro de', 'contiene')),
    'leftOf': (
        ('lies left of|is left of|is to the left of', 'is right of|is to the right of'),
        ('está a la izquierda de', 'está a la derecha de'),
    ),
}


# !SECTION


# SECTION: FUNCTIONS


def approved_proposals(
    src: str,
    accept: str,
    vocab: str | Path | None,
) -> tuple[Lexicon, dict[int, str]]:
    """
    Reparse selected rows without trusting decisions in the report.

    Parameters
    ----------
    src : str
        Review report as JSON.
    accept : str
        Reviewer-selected row numbers.
    vocab : str or Path or None
        Vocabulary for checking candidate meanings.

    Returns
    -------
    tuple
        Active lexicon and rechecked candidate text by selected row.

    Raises
    ------
    ValueError
        If the report, selection, or any selected meaning is invalid.
    """
    doc = json.loads(src)
    if (
        not isinstance(doc, dict)
        or doc.get('status') != 'review_required'
        or not isinstance(doc.get('language'), str)
        or doc.get('language') not in LANGS
        or not isinstance(doc.get('items'), list)
    ):
        raise ValueError('expected a review_required proposal')
    if not isinstance(accept, str) or not re.fullmatch(
        r'[1-9][0-9]*(?:,[1-9][0-9]*)*',
        accept,
    ):
        raise ValueError('select proposal numbers with --accept 1,2')
    picks = list(map(int, accept.split(',')))
    if max(picks) > len(doc['items']) or len(set(picks)) != len(picks):
        raise ValueError('invalid selection')
    lang = doc['language']
    lex = dictionary(vocab, lang)
    selected: dict[int, str] = {}
    for n in sorted(picks):
        row = doc['items'][n - 1]
        if not isinstance(row, dict) or not is_sentence_line(row.get('original')):
            raise ValueError('invalid review row')
        if 'number' in row and (type(row['number']) is not int or row['number'] != n):
            raise ValueError('proposal number does not match its position')
        original, proposal = row['original'], row.get('proposal')
        if not isinstance(proposal, str):
            raise ValueError('invalid review row')
        if not is_sentence_line(proposal):
            raise ValueError('proposal meaning changed')
        parsed = parse_sentence(proposal, lex)
        if list(parsed) != row.get('normalized'):
            raise ValueError('proposal meaning changed')
        try:
            check_proposal(clean(original), proposal, parsed, lex)
        except ValueError as exc:
            raise ValueError(f'line {n}: {exc}') from None
        selected[n] = proposal
    return lex, selected


def canonical(
    item: Statement,
) -> Statement:
    """
    Normalize a statement to its canonical argument order.

    Parameters
    ----------
    item : tuple
        Statement kind and resolved arguments.

    Returns
    -------
    tuple
        Statement with normalized argument positions.
    """
    mode, x, p, y = item
    if mode in ('some', 'none') and p == 'isa':
        x, y = sorted((x, y))
    return mode, x, p, y


def check_proposal(
    old: str,
    new: str,
    parsed: Statement,
    lex: Lexicon,
) -> None:
    """
    Protect the meaning of an input sentence during suggestion and review.

    Parameters
    ----------
    old : str
        Original sentence.
    new : str
        Proposed wording.
    parsed : Statement
        Meaning recovered from the proposal.
    lex : Lexicon
        Vocabulary for interpreting the original sentence.

    Raises
    ------
    ValueError
        If the proposal changes a known meaning or loses a constraint.
    """
    try:
        previous = parse_sentence(old, lex)
    except AmbiguousLabelError:
        raise
    except ValueError:
        previous = None
    if previous is not None and parsed != previous:
        raise ValueError('changed an already understood statement')
    if re.search(
        r'\b(no|never|not|ningún|ninguna|nunca)\b',
        old,
        re.I,
    ) and parsed[0] not in ('none', 'deny', 'some_not', 'deny_rel'):
        raise ValueError('lost explicit negation')
    if re.search(
        r'\b(may|might|possibly|probably|perhaps|maybe|could|'
        r'podría|posiblemente|probablemente|quizás|tal vez)\b',
        old,
        re.I,
    ) and parsed[0] not in ('possible', 'likely'):
        raise ValueError('lost explicit uncertainty')
    if re.search(r'\b(except|excepto)\b', old, re.I) and not parsed[0].startswith(
        'except:',
    ):
        raise ValueError('lost explicit exception')
    if old.endswith('?') != (parsed[0] in ('ask', 'ask_all')):
        raise ValueError('changed question status')
    numbers = re.findall(r'\b[0-9]+\b', old)
    if numbers and numbers != re.findall(r'\b[0-9]+\b', new):
        raise ValueError('changed explicit numeric literals')


def is_sentence_line(
    value: object,
) -> TypeGuard[str]:
    """
    Check that an adapter field contains text without line breaks.

    Parameters
    ----------
    value : object
        Untrusted field from a proposal or review.

    Returns
    -------
    bool
        Whether the field is one nonblank line with no terminator.
    """
    return (
        isinstance(value, str) and bool(value.strip()) and value.splitlines() == [value]
    )


def parse_sentence(
    text: str,
    lex: Lexicon,
) -> Statement:
    """
    Interpret a sentence using the active lexicon.

    Parameters
    ----------
    text : str
        Source text to interpret.
    lex : Lexicon
        Vocabulary for the selected language.

    Returns
    -------
    tuple
        Statement with its interpreted sense.

    Raises
    ------
    ValueError
        If the input is not one complete supported sentence.
    """
    es = lex.lang == 'es'

    def match(
        en: str,
        sp: str,
    ) -> re.Match[str] | None:
        """
        Match the entire phrase against the requested pattern.

        Parameters
        ----------
        en : str
            English pattern to match.
        sp : str
            Spanish pattern to match.

        Returns
        -------
        re.Match or None
            Match groups, or None if the complete phrase does not match.
        """
        return re.fullmatch(sp if es else en, text, re.I)

    cls = partial(lex.resolve, kind='class')
    ind = partial(lex.resolve, kind='individual')
    if not text.endswith(('.', '?')) or re.search(r'[.!?]', text[:-1]):
        raise ValueError('expected one sentence ending in . or ?')
    m = match(
        r'(\S+) is (?:different|distinct) from (\S+)\.',
        r'(\S+) es diferente de (\S+)\.',
    )
    if m:
        a, b = sorted([ind(m[1]), ind(m[2])])
        return ('distinct', a, 'neq', b)
    m = match(
        r'(\S+) (may be|might be|is possibly|is probably) (.+)\.',
        r'(\S+) (podría ser|posiblemente es|probablemente es) (.+)\.',
    )
    if m:
        return (
            'likely' if 'probab' in m[2].lower() else 'possible',
            ind(m[1]),
            'isa',
            cls(m[3]),
        )
    m = match(
        r'(?:every|each|all) (.+?) except (\S+) (?:is|are) (.+)\.',
        r'(?:cada|todos los|todas las) (.+?) excepto (\S+) (?:es|son) (.+)\.',
    )
    if m:
        return ('except:' + ind(m[2]), cls(m[1]), 'isa', cls(m[3]))
    m = match(
        r'not (?:every|all) (.+?) (?:is|are) (.+)\.',
        r'no (?:todo|toda|todos los|todas las) (.+?) (?:es|son) (.+)\.',
    )
    if not m:
        m = match(
            r'some (.+?) (?:is|are) not (.+)\.',
            r'(?:algún|alguna|algunos|algunas) (.+?) no (?:es|son) (.+)\.',
        )
    if m:
        return ('some_not', cls(m[1]), 'isa', cls(m[2]))
    m = match(
        r'(?:there exists|there is) (.+?) (?:that|who) is (.+)\.',
        r'(?:existe|hay) (.+?) que es (.+)\.',
    )
    if m:
        return ('some', cls(m[1]), 'isa', cls(m[2]))
    m = match(
        r'(\S+) is (?:mentored|advised) by (\S+)\.',
        r'(\S+) es (?:orientado|orientada|asesorado|asesorada) por (\S+)\.',
    )
    if m:
        return (
            'fact',
            ind(m[2]),
            lex.resolve('orienta a' if es else 'mentors', 'relation'),
            ind(m[1]),
        )
    for role, forms in PAIRS.items():
        if lex.kinds.get(role) != 'relation':
            continue
        for inverse, pattern in enumerate(forms[int(es)]):
            negative = re.fullmatch(
                r'(\S+) no (.+)' if es else r'(\S+) is not (.+)',
                text,
                re.I,
            )
            if negative:
                prefix = ' ' if es else ' is '
                test = negative[1] + prefix + negative[2]
                neg = re.fullmatch(r'(\S+) (?:' + pattern + r') (\S+)\.', test, re.I)
                if neg:
                    a, b = ind(neg[1]), ind(neg[2])
                    return ('deny_rel', b if inverse else a, role, a if inverse else b)
            for ask in (False, True):
                qpat = '|'.join(
                    re.sub(r'^(is|lies|está|es) ', '', part)
                    for part in pattern.split('|')
                )
                regex = (
                    ('¿(?:Está|Es|Ocurre) ' if es else 'Is ')
                    + r'(\S+) (?:'
                    + qpat
                    + r') (\S+)\?'
                    if ask
                    else r'(\S+) (?:' + pattern + r') (\S+)\.'
                )
                m = re.fullmatch(regex, text, re.I)
                if m:
                    a, b = ind(m[1]), ind(m[2])
                    return (
                        'ask' if ask else 'fact',
                        b if inverse else a,
                        role,
                        a if inverse else b,
                    )
    m = match(r'(\S+) does not (.+?) (\S+)\.', r'(\S+) no (.+?) (\S+)\.')
    if m and not (es and m[2].lower().startswith('es')):
        return ('deny_rel', ind(m[1]), lex.resolve(m[2], 'relation'), ind(m[3]))
    return lex.sentence(text)


def read(
    text: str,
    lex: Lexicon,
) -> list[Statement]:
    """
    Resolve references before deduplicating and sorting statements.

    Parameters
    ----------
    text : str
        Source text to interpret.
    lex : Lexicon
        Vocabulary for the selected language.

    Returns
    -------
    list
        Unique statements in deterministic order.

    Raises
    ------
    ValueError
        If a sense or reference cannot be resolved.
    """
    # Sense hints replace entries only in this passage.
    lex = copy(lex)
    lex.index = lex.index.copy()
    items = set()
    known: defaultdict[str, set[str]] = defaultdict(set)
    previous: set[str] = set()
    for i, line in enumerate(text.splitlines(), 1):
        text = clean(line)
        if not text:
            previous.clear()
            known.clear()
            continue
        try:
            hint = re.fullmatch(
                r'Aquí (.+?) significa (.+)\.'
                if lex.lang == 'es'
                else r'Here (.+?) means (.+)\.',
                text,
                re.I,
            )
            if hint:
                lookup = 'class', key(hint[1], lex.lang, 'class')
                selected = lex.resolve(hint[2], 'class')
                if selected not in lex.index.get(lookup, ()):
                    raise ValueError('sense must be a declared meaning of the term')
                lex.index[lookup] = {selected}
                previous.clear()
                continue
            text = references(text, lex, previous, known)
            mode, x, p, y = item = canonical(parse_sentence(text, lex))
            items.add(item)
            previous = set()
            if mode == 'fact':
                previous.add(x)
                if p == 'isa':
                    known[y].add(x)
                if lex.kinds.get(p) == 'relation':
                    previous.add(y)
                    if p in PAIRS:
                        sig = lex.module.signatures[lex.module.namespace + '.' + p]
                        for obj, kind in ((x, sig.domain), (y, sig.range)):
                            cls = local_name(kind)
                            items.add(('fact', obj, 'isa', cls))
                            known[cls].add(obj)
        except ValueError as exc:
            raise ValueError(f'line {i}: {exc}') from None
    if not items:
        raise ValueError('no sentences')
    return sorted(items)


def references(
    text: str,
    lex: Lexicon,
    previous: set[str],
    known: dict[str, set[str]],
) -> str:
    """
    Resolve references using the preceding discourse context.

    Parameters
    ----------
    text : str
        Source text to interpret.
    lex : Lexicon
        Vocabulary for the selected language.
    previous : object
        Previously established state or referent.
    known : object
        Previously established facts or names.

    Returns
    -------
    str
        Text with references resolved.

    Raises
    ------
    ValueError
        If a pronoun cannot be resolved uniquely.
    """
    es = lex.lang == 'es'
    m = re.match(
        r'^(él|ella|ello|este|esta) ' if es else r'^(he|she|it|they) ',
        text,
        re.I,
    )
    if m:
        if len(previous) != 1:
            raise ValueError('unresolved or ambiguous pronoun, repeat a name')
        return lex.label(next(iter(previous)), 'individual') + ' ' + text[m.end() :]
    m = re.match(
        r'^(?:el|la) (.+?) (?=(?:no |es |tiene |orienta |está |ocurre ))'
        if es
        else r'^the (.+?) (?=(?:is |has |mentors |advises |occurs |might |may ))',
        text,
        re.I,
    )
    if m:
        matches = known[lex.resolve(m[1], 'class')]
        if len(matches) != 1:
            raise ValueError(
                'definite description requires exactly one previously named instance',
            )
        return lex.label(next(iter(matches)), 'individual') + ' ' + text[m.end() :]
    return text


def say(
    item: Statement,
    lex: Lexicon,
) -> str:
    """
    Render a semantic statement in the active language.

    Parameters
    ----------
    item : tuple
        Statement kind and resolved arguments.
    lex : Lexicon
        Vocabulary for the selected language.

    Returns
    -------
    str
        Sentence in the selected language.
    """
    mode, x, p, y = item
    es = lex.lang == 'es'

    ind = partial(lex.label, kind='individual')
    if mode == 'distinct':
        return (
            ind(x)
            + (' es diferente de ' if es else ' is distinct from ')
            + ind(y)
            + '.'
        )
    if mode in ('likely', 'possible'):
        phrase = (
            ('probablemente es' if es else 'is probably')
            if mode == 'likely'
            else ('podría ser' if es else 'might be')
        )
        return lex.say(('fact', x, p, y)).replace(
            ' es ' if es else ' is ',
            ' ' + phrase + ' ',
            1,
        )
    if mode.startswith('except:') or mode == 'some_not':
        rest = lex.say(('all', x, p, y))
        if mode == 'some_not':
            prefix = (
                ('No toda ' if lex.label(x, 'class').startswith('una ') else 'No todo ')
                if es
                else 'Not every '
            )
            return prefix + rest.split(' ', 1)[1]
        verb = ' es ' if es else ' is '
        return rest.replace(
            verb,
            (' excepto ' if es else ' except ') + ind(mode.split(':')[1]) + verb,
            1,
        )
    if mode == 'deny_rel' and p in PAIRS:
        phrase = {
            'before': ('is not before', 'no ocurre antes de'),
            'inside': ('is not inside', 'no está dentro de'),
            'leftOf': ('is not left of', 'no está a la izquierda de'),
        }[p][es]
        return ind(x) + ' ' + phrase + ' ' + ind(y) + '.'
    if mode == 'deny_rel':
        verb = lex.label(p, 'relation')
        if not es and verb.endswith('s') and verb[:-1] in lex.module.labels[p]['en']:
            verb = verb[:-1]
        return ind(x) + (' no ' if es else ' does not ') + verb + ' ' + ind(y) + '.'
    if mode == 'ask' and p in PAIRS:
        phrase = {
            'before': ('before', 'antes de'),
            'inside': ('inside', 'dentro de'),
            'leftOf': ('left of', 'a la izquierda de'),
        }[p][es]
        return (
            (('¿Ocurre ' if p == 'before' else '¿Está ') if es else 'Is ')
            + ind(x)
            + ' '
            + phrase
            + ' '
            + ind(y)
            + '?'
        )
    return lex.say(item)


# !SECTION
