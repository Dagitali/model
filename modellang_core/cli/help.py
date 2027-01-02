"""
:mod:`modellang_core.cli.help` module.

Describe file commands and render overview and topic help.
"""

# SECTION: CONSTANTS

INSPECTION = {
    'operators': 'model operators [NAME]    List Boolean signatures and aliases',
    'capabilities': 'model capabilities        List inference engines and the default row limit',
    'grammar': 'model grammar [--header VERSION]   Export the source EBNF',
    'map': 'model map [FILE]          List standard modules or direct imports',
    'show': 'model show [FILE] NAME    Locate a definition',
    'find': 'model find [FILE] TEXT    Search declarations and labels',
    'type': 'model type [FILE] EXPR    Inspect an expression or SI unit dimension',
    'signature': 'model signature [FILE] NAME   Inspect a predicate, finite function, or Boolean operator',
    'dependencies': 'model dependencies FILE [CLAIM]   Inspect proof inputs',
    'references': 'model references FILE NAME   Locate uses in the direct import scope',
}

FILE_HELP = {
    'describe': ('FILE [--json]', 'Show checked declarations and definitions as JSON.'),
    'trace': (
        'FILE [--json] [--max-rows N]',
        'Show proof steps or propositional evidence as JSON.',
    ),
    'counterexample': (
        'FILE [--json] [--max-rows N]',
        'Search propositional arguments for falsifying assignments as JSON.',
    ),
    'encode': (
        'FILE [--lang en|es] [--name NAME] [--table] [--vocab FILE] [--legacy | --semantic | --concepts | --advanced]',
        'Compile controlled text into MODEL.',
    ),
    'decode': (
        'FILE [--lang en|es] [--concepts | --advanced]',
        'Render an ontology as controlled text.',
    ),
    'format': ('FILE [--table]', 'Print canonical MODEL source.'),
    'ir': ('FILE', 'Inspect the intermediate representation.'),
    'translate': (
        'FILE --to en|es [--lang en|es] [--vocab FILE] [--semantic]',
        'Translate controlled sentences.',
    ),
    'suggest': (
        'FILE --adapter PATH [--lang en|es] [--vocab FILE] [--semantic]',
        'Review proposals from a trusted local adapter.',
    ),
    'import': (
        'FILE [--format FORMAT] [--mapping FILE | --project]',
        'Read RDF or map csv, json, sql, or sparql results with --mapping. Use --project to omit unsupported RDF annotations.',
    ),
    'export': (
        'FILE [--format FORMAT] [--project]',
        'Export a graph or Lean source. For a partial RDF graph, use --project.',
    ),
    'diff': ('FILE OTHER', 'Compare two ontologies within the RDF graph profile.'),
    'graph': (
        'FILE [--project]',
        'Print an HTML view of the RDF graph. Use --project to allow omissions.',
    ),
    'compile': ('FILE', 'Write an intermediate representation and module lock.'),
    'roundtrip': ('FILE', 'Check a language round trip.'),
    'reason': ('FILE', 'Explain class membership consequences.'),
    'normalize': ('FILE [--lang en|es] [--vocab FILE]', 'Normalize controlled text.'),
    'compare': (
        'FILE OTHER [--lang en|es] [--to en|es] [--vocab FILE]',
        'Compare controlled texts.',
    ),
    'review': (
        'FILE --accept 1,2 [--claim N] [--vocab FILE]',
        'Approve translations and optionally test one as a claim.',
    ),
}
HELP_TOPICS = {
    'lsp': 'usage: model lsp\nStart the MODEL language server on standard input and output.',
    'prove': 'usage: model prove FILE [--certificate]\nCheck proof obligations. Add --certificate for signed Horn proofs or supported formula deductions.',
    'run': "usage: model run FILE\nExecute the ontology's queries, evaluations, and proofs.",
    'check': 'usage: model check FILE [--json]\nValidate syntax and premises without requiring every goal to hold.',
    'diagnose': 'usage: model diagnose FILE [--json]\nValidate and suggest repairs.',
    'explain-error': 'usage: model explain-error CODE [--json]\nExplain a diagnostic code.',
    'fix': 'usage: model fix FILE [--dry-run] [--safe | --choice NAME] [--format] [--operators] [--revision SHA256] [--json]\nPreview or apply checked edits.',
    'lint': 'usage: model lint FILE [--json | --toon]\nReport problems and warnings in a source file.',
    'verify': (
        'usage: model verify PROOF [--against SOURCE] [--json]\n'
        '       model verify LOCK --against SOURCE\n'
        'Replay a Horn or deduction certificate or compare a module lock with its source.\n'
        'For proofs, --against requires the regenerated payload, including the proof steps.\n'
        'Use model construct SOURCE --check PROOF to check an alternative Horn derivation.'
    ),
    'explain': (
        'usage: model explain FILE [--json] [--level beginner|formal] [--format text|latex] [--max-rows N]\n'
        'Show Horn proof steps or explain propositional arguments and counterexamples.\n'
        'LaTeX is available only for Horn proofs. --max-rows applies only to propositional arguments.\n'
        'A completed explanation exits with status 0, even for an INVALID argument.'
    ),
}
ACTIONS = [name for name in HELP_TOPICS if name != 'lsp'] + list(FILE_HELP)
HELP_TOPICS.update(
    {
        name: f'usage: model {name} {args}\n{detail}'
        for name, (args, detail) in FILE_HELP.items()
    },
)

# !SECTION


# SECTION: FUNCTIONS


def show_help(
    argv: list[str],
    description: str,
    project_commands: tuple[str, ...],
) -> bool:
    """
    Print global or file-command help before dispatch.

    Parameters
    ----------
    argv : list of str
        Nonempty command line with the original flags.
    description : str
        Versioned program description.
    project_commands : tuple of str
        Project operations in display order.

    Returns
    -------
    bool
        Whether help completed the request.
    """
    if argv in (['-h'], ['--help']):
        print(description)
        print(
            """usage: model [COMMAND [OPTIONS] ...]
  model                     Start the conversational REPL
  model repl [FILE]         Start empty or load an ontology
  model -h, model --help    Show this overview
  model COMMAND --help      Show command usage and options
  model --version           Print the installed version
  model check FILE --json   Validate declarations and premises without proving goals
  model prove FILE          Check the proof obligations in the file
  model guide [TOPIC]       Discover commands and executable language examples offline
  model guide --run         Check all published language examples
"""
            + '\n'.join(f'  {line}' for line in INSPECTION.values())
            + """
  model diagnose FILE       Show diagnostics and candidate edits
  model explain-error CODE  Explain a diagnostic
  model fix FILE --dry-run  Preview repairs before applying them
  model schema              Export the checked ontology JSON Schema

Proofs and exploration
  construct  explore  search  truth-table  discover  conjecture  refute  analogy
Language and data
  si  physics  chemistry  biology  geology  meteorology  astronomy  computer-science
  category  causal  fuzzy  information  infer  sdk  self-test
  dictionary  document  understand  equivalent  probability  modal  db  lean  lsp
File commands
  describe  trace  counterexample
  prove  run  check  lint  verify  explain  compile  format  ir
  encode  decode  translate  suggest  normalize  compare  review
  import  export  diff  graph  roundtrip  reason
Project commands
  """
            + '  '.join(project_commands)
            + '\n\nExamples\n  model repl --help\n  model prove --help\n  model analogy verify --help',
        )
        return True
    if argv[0] in HELP_TOPICS and any(
        x in ('--help', '-h')
        for x in argv[1 : argv.index('--') if '--' in argv else None]
    ):
        print(HELP_TOPICS[argv[0]])
        return True
    return False


# !SECTION
