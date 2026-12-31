"""
:mod:`modellang_core.interactive.repl_help` module.

Use the same command entries for the overview and topic lookup.
"""

# SECTION: CONSTANTS

COMMANDS = """:help [TOPIC]  list commands or explain a topic, e.g. :help retract
:modal OPERATION  inspect agents and evaluate formulas at a world
:infer OPERATION  prove, select, or evaluate with evidence, clearing prior proposals
:information OPERATION  calculate entropy and information in bits
:fuzzy OPERATION  evaluate graded membership and alpha cuts
:causal OPERATION  compare observations, interventions, and adjusted effects
:category OPERATION  check finite categories and compose morphisms
:computer-science OPERATION  inspect search traces and probe bounds
:astronomy OPERATION  inspect orbits and convert distances
:meteorology OPERATION  inspect and compare weather readings
:geology OPERATION  compare ages and inspect strata
:biology OPERATION  explore taxonomic lineage and anatomical parts
:chemistry OPERATION  count atoms, balance equations, and convert quantities
:physics OPERATION  check dimensions and scalar/vector types, e.g. :physics check F = m*a
:si OPERATION  calculate with SI units, e.g. :si convert 1 km to m
:help propositions  check Boolean formulas and compare proof outcomes
:help negation  explain negative facts and proof outcomes
:help english  show examples of controlled English
:help dictionaries  distinguish terms from different dictionaries
:dictionary TEXT  search standard names and labels
:define NAME  show a standard declaration and its location
:term NAME  look up a term without asserting a fact
:context  show subjects and aliases
:alias PHRASE = ClassName  add a session synonym, e.g. :alias quadrangle = Quadrilateral
:choose N  resolve a pending question by number
:cancel  discard a clarification or an unfinished block
:why  repeat the explanation for an English yes/no question or :ask
:learn  investigate an UNKNOWN answer from a supported Horn question
:propose FACT_OR_RULE  test a premise without committing it
:approve N  add one tested assumption, e.g. :approve 1
:reject  dismiss proposed assumptions
:assumptions  list approved premises and their numbers
:impact N  preview a retraction without editing, e.g. :impact 1
:retract N  remove an approved assumption and recheck proofs, e.g. :retract 1. Use :undo to restore it.
:changes  show the last committed change in conclusions
:beliefs  show current facts, consequences and tracked claims
:conflicts  inspect the last rejected contradiction and possible repairs
:fact ATOM  add a native fact, e.g. :fact Tile is_a Square
:rule NAME: PREMISES ⇒ CONCLUSION  add a rule
:ask ATOM  check a ground claim, e.g. :ask Tile is_a Square
:select ?x, ?y where BODY  run a temporary query
:begin  append native sections through :end
:replace  replace the entire source through :end
:end  validate and commit a block
:show  print the current source
:undo  reverse the last edit
:check  validate the ontology
:run  run the ontology
:prove  check proof requests
:proof  enter guided proof mode. Use :help there for proof commands.
:back  return from guided proof mode
:graph FILE.html  export an offline graph
:new  start an empty ontology
:load FILE  open an ontology
:reload  reread the current file
:save NEW.model  save to a new file
:quit  exit without automatic saving"""

ENGLISH_HELP = """# Add class and property rules, facts, and explicit denials.
Every square is a rectangle.
Every rectangle has 4 sides.
Tile is a square.
Tile is not a triangle.
No square is a circle.
Tile does not have 3 sides.
# Ask yes/no questions. Use Why? immediately after the answer to explain it.
Is Tile not a circle?
Is Tile a rectangle?
Does Tile have 4 sides?
Why?
Is every square a rectangle?
# Retrieve property values and list matching objects.
How many sides does Tile have?
Which objects are rectangles?"""

TOPICS = {
    'dictionaries': """:dictionary square
:define StdGeometry.Square
:load examples/language/cells/workspace.model
:term Cell
:choose 2
Sample is a Biology.Cell.
Is Sample a Spreadsheet.Cell?""",
    'propositions': """:load examples/logic/propositions.model
:infer prove Q
:infer prove P xor Q
:load examples/logic/affirming-the-consequent.model
:infer prove P""",
    'negation': """Tile is not a circle.
# PROVED establishes the claim. Use Why? for evidence.
:ask not Tile is_a Circle
Why?
# DISPROVED establishes its opposite.
:ask Tile is_a Circle
# UNKNOWN means neither side follows.
:ask Tile is_a Square
# INCONCLUSIVE means a solver could not decide, for example after a timeout.""",
    'modal': """:load examples/modal/agents.model
:modal agents
:modal ask Actual Alice knows Raining
:modal ask Actual Bob believes not Raining
:modal ask Actual Alice knows (Bob believes not Raining)""",
    'infer': """:load examples/reasoning.model
:infer prove Sunny --world Clear
:infer evaluate entropy(Sunny) --engine information
:infer prove entropy(Sunny) = 2 * probability(Sunny)
:infer evaluate degree(Warm, 24) --json
:load examples/negation.model
:infer select ?x where ?x is_a Square""",
    'information': """:load examples/probability/information.model
:information report
:information entropy X
:information joint-entropy X and Y
:information conditional-entropy X given Y
:information mutual-information X and Y
:information information-gain X from Y""",
    'fuzzy': """:load examples/math/fuzzy.model
:fuzzy report
:fuzzy degree Warm at 24
:fuzzy degree Warm and not Hot at 24
:fuzzy cut Warm at 1/2""",
    'causal': """:load examples/probability/causal.model
:causal report
:causal query Shop Sale given Promotion
:causal query Shop Sale given do(Promotion)
:causal adjusted Shop Sale given Promotion
:causal effect Shop Promotion on Sale""",
    'category': """:load examples/math/category.model
:category report
:category table Chain
:category compose f then g
:ask Chain is_a cat.VerifiedCategory""",
    'computer-science': """:load examples/sciences/computer_science.model
:computer-science report
:computer-science trace Lookup
:ask Lookup is_a cs.VerifiedRun""",
    'astronomy': """:load examples/sciences/astronomy.model
:astronomy report
:astronomy orbit Moon
:astronomy convert 1 au to km
:astronomy light-time 1 au
:ask Moon astro.in_system_of Sun""",
    'meteorology': """:load examples/sciences/meteorology.model
:meteorology report
:meteorology compare Local with Reference
:ask Local met.provided_by Sensor""",
    'geology': """:load examples/sciences/geology.model
:geology report
:geology time Base
:geology compare Base with Cap
:geology date 1/4 remaining with half-life 50 Ma
:geology scale
:ask Base geo.contains_element chem.Silicon""",
    'biology': """:load examples/sciences/biology.model
:biology lineage Luna
:biology parts Luna
:biology containers MuscleCell
Is MuscleCell part of LunaHeart?
Is Luna in Felidae?
:ask MuscleCell bio.part_of LunaHeart
:ask Luna has_a bio.has_part MuscleCell""",
    'chemistry': """:chemistry count Ca(OH)2
:chemistry molar-mass H2O
:chemistry convert 36.03 g of H2O to mol
:chemistry balance Fe + O2 -> Fe2O3
:chemistry check 4 Fe + 3 O2 -> 2 Fe2O3
:chemistry stoich 4 mol of Fe to mol of Fe2O3 in 4 Fe + 3 O2 -> 2 Fe2O3""",
    'physics': """:physics symbols
:physics laws
:physics check F = m*a
:physics check W = dot(F,r)
# MATCH checks dimensions and shape only.""",
    'si': """:si list
:si convert 1 km to m
:si dimension Pa
:si check N against kg*m/s^2
:si add 25 cm to 1 m
:si subtract 25 cm from 1 m
:si convert 5 °C to K --interval
# Use * for products and ^ for powers. Symbols are case-sensitive.""",
    'english': ENGLISH_HELP,
}

HELP = (
    COMMANDS
    + '\n\n'
    + ENGLISH_HELP
    + '\n# Set a class subject and continue with it.\nA square is a rectangle.\nIt has four equal sides.'
)


# !SECTION


# SECTION: FUNCTIONS


def lookup(
    topic: str,
    commands: str = COMMANDS,
) -> str:
    """
    Look up a command topic or the general help text.

    Parameters
    ----------
    topic : str
        Help topic selected by the user.
    commands : str, optional
        Project commands available for help lookup.

    Returns
    -------
    str
        Help text for the matching command or topic.

    Raises
    ------
    ValueError
        If the command or topic is unknown.
    """
    key = topic.strip().removeprefix(':')
    if commands == COMMANDS and key in TOPICS:
        return TOPICS[key]
    for row in commands.splitlines():
        if key and row.strip() and row.split()[0].removeprefix(':') == key:
            return row
    raise ValueError('Unknown help topic. Use :help to list commands.')


# !SECTION
