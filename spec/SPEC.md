<!--
SPEC.md
model/spec

Copyright © 2026 Dagitali LLC.  All rights reserved.

MODEL syntax, semantics, and compatibility requirements.

Maintainer Notes
- Update conformance fixtures when changing a language contract.
-->

# MODEL Language Reference

- [Normative Contract](#normative-contract)
- [Source and Compatibility](#source-and-compatibility)
  - [Ontology Dictionaries](#ontology-dictionaries)
- [Validation and Execution Order](#validation-and-execution-order)
- [Static Requirements](#static-requirements)
- [Linking and Standard Vocabulary](#linking-and-standard-vocabulary)
- [Execution and Results](#execution-and-results)
- [Explicit Negation and Three Outcomes](#explicit-negation-and-three-outcomes)
- [Physical Equations](#physical-equations)
- [Chemical Formulas and Equations](#chemical-formulas-and-equations)
- [Biological Classification and Anatomy](#biological-classification-and-anatomy)
- [Geological Observations](#geological-observations)
- [Meteorological Observations](#meteorological-observations)
- [Astronomical Systems](#astronomical-systems)
- [Computer Science](#computer-science)
- [Finite Categories](#finite-categories)
- [SDK Interface](#sdk-interface)
- [Causal Inference](#causal-inference)
- [Knowledge and Belief](#knowledge-and-belief)
- [Fuzzy Logic](#fuzzy-logic)
- [Information Theory](#information-theory)
- [Unified Reasoning Requests](#unified-reasoning-requests)

## Normative Contract

Every new `.model` file MUST declare `version: 1` exactly once.  This identifies the file format
independently of the software release.  Native blocks and tables use strict declarations by default.
Use `declarations: implicit` for [basic blocks and tables][Native grammar] that introduce names as
they occur.  Omit that setting for imports, typed declarations, named propositions, and formula
sections.  Readers also accept earlier headers and headerless basic files.  Readers MUST honor the
file header, reject unknown values, and reject unsupported sections.  Readers MUST NOT infer a
header from the installed package.  The words MUST and MUST NOT identify requirements.  SHOULD
identifies a recommended practice.

Use the EBNF for canonical structure after layout processing.  This specification controls context
restrictions, precedence, and outcomes.  Linked domain references supply the unit tables, operators,
and constraints they define.  Examples and the [contract cases] illustrate those requirements.  A
mismatch is a defect to investigate.  An implementation MUST reject a malformed declaration before
reporting a successful result based on it.

[Consolidated EBNF] defines the surface forms.  This document specifies layout, restrictions, and
execution.  The linked feature references below give operator tables, examples, and detailed checks.
The grammar is descriptive EBNF, not an executable parser generator.  Context determines the type of
a map entry, table cell, or predicate argument.

Use `model grammar --header 1` to read the bundled EBNF offline.  The compatible header `0.1.0`
selects the same grammar with a different version literal.  Adding `--json` wraps the EBNF text in a
JSON object.  For the common fields of a checked ontology, use `model schema`.  The [SDK v1]
[JSON Schema] covers request and response envelopes separately.

## Source and Compatibility

Files use UTF-8 and the .model suffix.  Remove comments from # outside angle-bracketed URIs to end
of line, discard empty lines, and normalize line boundaries before parsing.  Core tokens are
unquoted.  Citation fields explicitly marked `citationString` use JSON string syntax.  Escape a
number sign there as `\u0023`.  Use two spaces per indentation level, no tabs, and at most 64 nested
levels.  Close outstanding blocks at end of input.  The native format requires one ontology name.
Keys in each mapping and section names within a file are unique.  A block contains at least one
entry.  Identifiers are case sensitive.  A logical line holds a complete expression.  In a
probability or fuzzy `prove` bullet ending in `=`, a single child line may supply the right operand.
Join it with one space before parsing the comparison.  The native punctuation, indentation, and
table headers are MODEL syntax.

Use the following references for syntax, validation rules, and worked examples.

| Reference | Features |
| --- | --- |
| [Period-terminated statements] | Period-terminated statements use `is a`, `has`, ASCII `and`, and unqualified names. Place `version: 1` after the ontology name. |
| [Native grammar] | Implicit declarations, Horn rules, signed literals, and tables. |
| [Modules] | Explicit classes, data signatures, local imports, and validation. |
| [Logic] | Propositional and first-order entailment. |
| [Mathematics] | Exact finite data, functions, and quantified numeric expressions. |
| [Algebra] | Algebra, integer operations, and proof plans. |
| [Linking and Standard Vocabulary](#linking-and-standard-vocabulary) | Packaged standard imports. |
| [Natural language] | Typed vocabulary, synonyms, and normalized statement translation. |
| [Structured results] | Typed facts from CSV, JSON, SQL, and SPARQL results with source citations. |
| [Graph exchange] | RDFS signatures, SKOS terms, OWL alignments and exclusions, SHACL counts, JSON-LD, and statement evidence. |
| [Proofs] | Explicit proofs, additional strategies, and finite mathematics. |
| [Semantic normalization] | Contextual translation and non-asserted membership records. |
| [Packages] | Locked project imports via pkg.NAME. |
| [Editing] | Project syntax with editor and language server support. |
| [Databases] | Project syntax with separate database queries. |
| [Storage] | Database storage can share verified proof rows across revisions. |
| [Migration] | Database migration with proof replay. |
| [Semantic rules and English] | Class descriptions, sufficient conditions, typed properties, and disjoint classes. |
| [Advanced English] | Typed symbolic constraints and goals, English normalization, and solver-backed comparison. |
| [Time and context] | Civil-day histories, interval proofs, isolated assumptions, spatial relations, and valid-time queries. |
| [Modal semantics] | Finite possible worlds, modal laws, and hypothetical reasoning. |
| [Probability semantics] | Weighted worlds, discrete variables, binary Bayesian inference, probability proofs, and quoted claims. |
| [Discovery] | Scoped conjectures, sequence patterns, formal checks, and revision queries. |
| [Induction] | Recurrence proofs, discovered polynomials, and structural induction over constructor measures. |
| [Proof search] | Automatic proof strategies, premise selection, local lemmas, and solver replay. |
| [Lean interchange] | Unary natural functions, Lean declaration import, export, and kernel verification. |
| [Documents] | Document extraction, sentence review, source citations, and revision tracing. |
| [Analogies] | Structural suggestions, verified one-way ontology mappings, and theorem transfer. |

See [Period-terminated statements] for basic controlled English input.  Encoding without language
options produces indented blocks.

### Ontology Dictionaries

A dictionary is a declaration-only MODEL file.  It can be supplied as `--vocab` or as the entry of a
package with `kind = "dictionary"`, a publisher ID, and no dependencies.  A project MUST resolve and
validate imported dictionaries before inference.  A dictionary MUST contain at least one localized
vocabulary entry.  It MAY declare flat classes, individuals, attributes, relations, and fixed-arity
predicates.  The loader MUST reject imports, class hierarchies, facts, rules, axioms, and other
executable or assertion sections.  An ordinary ontology may combine vocabulary with premises, but
such a file cannot serve as a dictionary.

A locked dictionary MUST retain its publisher, namespace, exact version, source, content digest, and
Git commit when applicable.  A transitive `source = "project"` requirement MUST match a direct
project dependency with the same name and publisher.  All version constraints apply.  A resolver
MUST reject conflicting sources and MUST NOT substitute another repository for a missing source.

With a consumer trust policy, every dictionary MUST have an approved publisher, an allowed
`license`, and nonempty `attribution`.  The consumer MUST verify the dictionary digest against an
independent allowlist or require a valid Ed25519 signature over the raw digest bytes.  A signature
requirement MUST NOT fall back to digest-only approval.  Package contents cannot grant publisher
trust.  Dictionary verification MUST NOT run imported programs.

- **Identity.** The case-sensitive term key is `namespace.symbol`.  The namespace defaults to the
  ontology name.  Keep both identifiers stable across spelling changes.  The default URI for a
  labeled term is `urn:model:namespace:symbol`.  A `base_uri` replaces the prefix.  Append `#`
  before the symbol unless the base ends in `#`, `/`, or `:`.  An explicit `uris` entry overrides
  that URI.  Preserve the URI when renaming a symbol and never reuse it for a different meaning.
- **Vocabulary.** Each key names a local declaration.  A language code has two or three lowercase
  ASCII letters.  A compact entry lists the preferred label followed by aliases separated by
  vertical bars.  A structured entry requires one `label` and permits `aliases` and `inflections`.
  Each inflection maps an identifier such as `plural` to one spelling.  Tags describe supplied forms
  and do not generate additional spellings.  Normalized spellings MUST be distinct within a term and
  language.  A collision across terms of the same kind requires disambiguation at use.
- **Signatures.** The ordered, nonempty type list in `predicates` fixes arity and argument types.
  Attributes and relations retain their domain and range declarations.  A predicate label neither
  asserts an application nor adds a sentence pattern to the controlled grammar.
- **Attribution.** An optional per-term `source` is a single line of citation text shared by all its
  labels.  A reader MUST treat it as metadata.  It supplies no evidence for a logical claim and does
  not initiate a download.

Validate dictionary declarations before indexing their labels.  Every vocabulary key and URI binding
MUST resolve locally.  Signature types MUST resolve to classes or permitted scalar types.  A term
cannot have multiple declarations, even across attribute and relation sections.  Distinct modules
MUST have distinct namespaces.  After applying URI overrides, namespace bases and term URIs MUST be
unique across the import graph.  Reject a reused URI even when signatures match.  For a conflict,
report both source locations and identify incompatible signatures.  Distinct qualified terms may
share a local name or spelling.  A package lock MUST enforce these identity checks across all
selected dictionaries, including those outside the entry module’s import graph.

Universal inclusions and exclusions do not imply existence.  If every X is a Y and no X is a Y, then
X MUST be empty.  An assertion that an X exists makes those premises inconsistent.  Report the
supporting assumptions and their sources.  A missing assertion or an inconclusive solver result MUST
NOT be treated as evidence of emptiness.

The shell resolves `:term` against local names and labels, directly imported dictionaries, and
direct standard imports.  Transitive imports do not add choices.  An ordinary imported ontology with
premises does not contribute implicit dictionary labels.  Repeating an import under another alias
does not create a new meaning.  An interactive reader MUST request a choice before applying an
ambiguous edit.  A choice applies to that turn alone.

Standard library searches with `:dictionary` and `:define` work without imports.  These lookups do
not bind names.  Native references to imported declarations MUST use the direct import alias and
symbol.  A missing local name can produce qualified suggestions without changing name binding.

See [Natural language] for examples, normalization, and translation behavior.

## Validation and Execution Order

1. A reader MUST normalize layout, parse the source, and report invalid declarations.  In typed
   modules it MUST resolve imports, names, and types before using the affected rules.
2. It MUST validate the premises and their derived consequences for consistency.  A contradiction is
   a model error.  A failed goal is a verdict.  A proof request MUST NOT add its conclusion as a
   premise.
3. For ground Horn reasoning, start with the declared signed facts.  Repeatedly add each
   instantiated rule head whose complete body holds until the set stops growing.  Conjunction shares
   one substitution.  For projection, keep satisfying substitutions, remove duplicate projected
   tuples, and return SDK rows in lexical token order.
4. A positive ground claim requires supporting evidence.  Failure to derive it MUST NOT imply its
   negation.  Apply the explicit negative and solver rules below.  A countermodel to a first-order
   or modal claim shows that the premises allow the claim to be false.
5. Use `check` for declaration and consistency checks.  `prove` additionally checks obligations.  An
   implementation MUST preserve a negative or undetermined result through the shared interface.  A
   rounded approximation MUST NOT establish symbolic equality.

## Static Requirements

- Classes contain identifiers.  Nested names assert subclass edges.  An is_a list assigns multiple
  parents.  An instances scalar maps an entity to a class.  For a list, the key is the class and the
  list contains members.  Properties assert ground values and has_a asserts a common value for each
  member.  An undeclared name in a typed file is invalid unless that construct declares it.  In
  typed facts and proofs, `instance_of` aliases `is_a`.  With implicit declarations, `instance_of`
  names a binary relation.  Use `is_a` for membership in either mode.
- Signatures require domain and range once each.  Cardinality is optional, defaults to 0..*, and
  uses inclusive integer bounds.  Relations target classes.  Attribute ranges are `Natural`
  (integers starting at 0), `PositiveInteger` (integers starting at 1), and `Boolean`.  Properties
  with distinct values accumulate.
- Spatial predicates opt into the rules in [Time and context].  When both `intersects` and
  `disjoint_from` are spatial predicates in the same namespace, their closures must not share a
  pair.  An ordinary relation with either name does not participate in this check.
- Facts and proofs are ground.  Head variables and projected variables must occur in the body.  A
  rule uses given/infer or if/then, a structured theorem uses given/prove or if/then, and a query
  uses select/where.  Lists of conditions are conjunctions.  Multiple rule conclusions expand to
  distinct clauses.  Theorems have one conclusion.  Tables have the exact headers in the native
  reference.  Width, optional row counts, and unique columns are checked.  No quoting or escaped
  commas.
- Declare each proposition once as a list item under `propositions`.  A bare name denotes a Boolean
  variable, including a qualified name from a direct import.  Declarations assign no truth value.
  Reject undeclared names, conflicting declarations, and inconsistent premises.  The constants are
  `true` and `false`.  From highest to lowest precedence, the connectives are `¬`, `∧`, `⊕` (exactly
  one operand is true), `∨`, `⇒`, and `⇔`.  Implication associates right.  Other binary connectives
  associate left.  See [Logic] for alternative spellings.
- Each entry in `predicates` declares a first-order predicate with a nonempty, ordered list of
  argument types.  Calls must match the declared count.  Class positions take individuals or bound
  variables.  A true application implies membership in each corresponding class.  Scalar positions
  take literals of type `Boolean`, `Natural` (including zero), or `PositiveInteger`.  Use
  `propositions` for names without arguments.  Horn facts and rules retain their existing forms.
- A formula block uses a closed expression per entry.  A single-line theorem is a formula with
  explicit binders.  Use a structured or tabular theorem for implicit Horn variables.  A definition
  binds its parameter and introduces a fresh class.  Qualified references have one direct import
  prefix.  Rule labels and formula labels must be distinct.
- A class restriction applies to every variable in its binder.  Interpret `∀ ?x: C. F` as
  `∀ ?x. C(?x) ⇒ F` and `∃ ?x: C. F` as `∃ ?x. C(?x) ∧ F`.  The class may be imported.  Unique
  existence (`∃!` or `exists!`) binds one variable.  It requires a witness satisfying the body and
  any restriction, and every such witness must equal it.  These quantifiers range over individuals,
  including unnamed ones.
- The parser tries first-order syntax, then mathematical syntax where supported.  Use one fragment
  per expression.  The usual ASCII aliases are given in the logic and mathematics references.  Use
  parentheses instead of chained comparisons.  Mathematical binders scope to the right.
  Comma-separated terms in parentheses construct tuples.  Other parentheses group expressions.
- Finite functions require a domain, codomain, and exactly one graph or rule.  Binary relations may
  replace both sets by on.  Operations in algebra require an expression, plus the target symbol for
  solve only.  Symbols are local to the module.  A strategy names a local formula obligation.  Each
  optional step is itself a claim requiring verification.

## Linking and Standard Vocabulary

Use file input for imports.  Resolve relative .model paths beneath the entry directory, reject
cycles, and share dependencies by resolved path.  The namespace defaults to the ontology name.  No
two files may declare the same namespace.  No network lookup occurs.

Standard dictionary views derive each local term from its bundled declaration.  They MUST preserve
the namespace, symbol, declaration kind, file, and one-based line.  A class points to its
declaration in the hierarchy.  An individual introduced by membership points to its first membership
statement.  A view excludes imported terms, rules, and proof goals.  Searching a view MUST NOT
import premises into the active ontology.  Direct standard imports expose their own terms to
dictionary lookup.  Generated labels do not change the identifiers required in native MODEL source.

Only the following exact standard names resolve to bundled data.

| Import | Namespace | Exports and semantics |
| --- | --- | --- |
| std.logic | StdLogic | Proposition, TrueStatement, and FalseStatement. Classical bivalence and exclusion apply to these classes. |
| std.sets | StdSets | Set, Element, member_of, and subset_of. Includes reflexivity, transitivity, and membership transfer. No extensionality axiom. |
| std.numbers | StdNumbers | Integer, NaturalNumber, PositiveWhole, Even, Odd, and the finite Digits, EvenDigits, and OddDigits sets. Named classes do not automatically classify numeric literals. |
| std.algebra | StdAlgebra | AlgebraicStructure, Group, AbelianGroup, Ring, CommutativeRing, Field, Inputs, Outputs, and the finite square function over −2 through 2. |
| std.geometry | StdGeometry | Polygon, Quadrilateral, Rectangle, Rhombus, Square, and the sides attribute. A square inherits both parent classes. |
| std.relations | StdRelations | Digit ordering le and parity equivalence |
| std.functions | StdFunctions | `successor` and `predecessor` modulo ten |
| std.number_theory | StdNumberTheory | PrimeDigits, CompositeDigits, and divisor relation |
| std.probability | StdProbability | `Outcomes`, the event `Even`, and the fair probability mass function `die` |
| std.category | StdCategory | Finite categories, objects, morphisms, composition, laws, and isomorphisms. See [Category theory]. |
| std.computer_science | StdComputerScience | Algorithms, data structures, and verified search runs. See [Computer science]. |
| std.astronomy | StdAstronomy | Celestial bodies, primary orbits, system membership, distance, and period. See [Astronomy]. |
| std.meteorology | StdMeteorology | Weather records, provenance, and measurement comparisons. See [Meteorology]. |
| std.geology | StdGeology | Rock types, mineral components, age intervals, and stratigraphy. See [Geology]. |
| std.biology | StdBiology | Organisms, eight taxonomic ranks, cells, tissues, organs, organ systems, and containment. See [Biology]. |
| std.chemistry | StdChemistry | Element identities and atomic numbers, chemical substances, compounds, and formula relationships. See [Chemistry]. |
| std.physics | StdPhysics | Scalar and vector quantities, SI measurements, and conditions for Newton’s second law. See [Physics]. |
| std.si | StdSI | Seven base units, 22 named derived units, and quantity classes. See [SI]. |
| std.statistics | StdStatistics | Sample tuple and exact moments for a die and tuple |

The standard files are small, inspectable ontologies.  Importing a module contributes its premises
even if no alias occurs in the entry body.  Only the entry file supplies commands for the main run.
Linking still validates dependencies and can evaluate domain requests in them.  See
[the integrated example].

## Execution and Results

1. Parse, resolve imports, check names and types, and compile to linked facts, Horn clauses,
   mathematical data, formulas, and commands.  Finite calculations may run during this phase.
2. Compute the finite signed closure and replay each step.  Validate the known snapshot including
   derived properties.  Cardinality restricts this snapshot only.
3. For first-order formulas, use Z3 to check premise consistency.  Open-world quantification permits
   unnamed objects.  There is no unique-name axiom.  A contradiction stops execution.  Z3 receives
   five seconds per satisfiability call.
4. For `run` and `prove`, check lemmas in order and retain proved lemmas for later obligations.
   Check theorems and ground claims against the available premises.  A theorem proved by the
   `automatic` strategy also becomes available to later goals in that run.  Proof-plan assumptions
   remain local.  See [Proof search] for strategy and budget rules.  The logic and algebra
   references distinguish finite enumeration from symbolic quantification.
5. Only run prints named calculations and executes queries.  Projection uses distinct rows.  A
   missing derivation is not a negation.  Solver support identifies contributing premises, not a
   portable proof certificate.

For `prove --certificate`, the [Proofs] guide specifies the signed Horn and formula deduction
fragments.  Each formula claim starts from the embedded axioms and must supply its own derivation.
The verifier checks each inference independently.  A successful solver check alone cannot replace
these steps.  An unsupported or incomplete derivation produces no new certificate and does not
establish a refutation.

For propositional formulas, `truth-table` enumerates assignments independently of the axioms after
checking premise consistency.  The `explain` command tests each conclusion against the axioms.  A
counterexample to an argument satisfies every premise and falsifies the conclusion.  See [Logic] for
enumeration limits and the [command reference] for exit codes and diagnostics.

## Explicit Negation and Three Outcomes

Native atoms accept one prefix, either `¬` or ASCII `not `.  It applies to the immediately following
atom in facts, rule bodies and heads, queries, and proof requests.  The writer emits `¬`.  The
writer preserves the source header.

A signed Horn condition requires a derivation with exactly that sign.  Missing information carries
no sign.  Reject a closure containing both signs of one atom.

For a first-order goal with consistent premises, a single countermodel rules out entailment.  To
establish the opposite, the solver must show that the premises and the goal cannot hold together.
For a universal goal, this means every model of the premises contains a counterexample, which may be
unnamed.  If models exist on both sides, the verdict is `UNKNOWN`.  If a required entailment check
times out, the verdict is `INCONCLUSIVE`.

Ground questions use the following verdicts when the checks complete.

| Evidence | Outcome |
| --- | --- |
| Requested literal established | PROVED |
| Complement established | DISPROVED |
| Neither established | UNKNOWN |

Named first-order theorems and lemmas use `REFUTED` for a proved opposite.  Proof search also uses
`REFUTED` for a proved opposite, but reports `UNKNOWN` when its budget runs out.  Batch proof
requests exit with 0 when proved, 1 for an unmet obligation, and 2 for invalid input.

Signed Horn certificates require a checker that supports explicit negation.  Native provenance can
cite explicit denials.  RDF export rejects negative facts and rules containing negative literals.
See [negation.model].

## Physical Equations

An ontology may include one physics block.  It validates dimensions and scalar or vector types
during linking.  A failed equation rejects the file.  Logical inference does not take equations as
axioms.  The [physics guide] defines quantity declarations, equation syntax, operator typing, and
examples.

## Chemical Formulas and Equations

MODEL supports a chemistry block.  Each subsection may appear once.  Labels are unique within the
block.  Formula entries are neutral chemical formulas.  Equation entries are atom-conservation
checks.  Calculations use the [chemistry command grammar] and can refer to a named equation.
Invalid formulas, inconsistent counts, and unbalanced equations reject the document.  A direct
std.chemistry import enables logical facts from named formulas.  Calculation results are separate
from logical proof obligations.

## Biological Classification and Anatomy

MODEL accepts one biology block in a module that directly imports std.biology.  Each nonempty
subsection may appear once.  Names must be unique across the block.  Declarations compile to
ordinary typed facts.  Ranked subtaxa must have a more specific rank than their ancestors.  The
hierarchy permits skipped ranks.  Direct taxonomic parents and primary classifications each have
maximum cardinality one.  Proper anatomical containment and taxonomic ancestry are separate,
transitive, and irreflexive.  The [biology guide] defines the shorthand, relationships, and
examples.

## Geological Observations

MODEL accepts one `geology` block with a direct import of `std.geology`.  Its nonempty subsections
can occur once each in any order.  Ages, thicknesses, and section members refer to local entries
under `rocks`.  Section lists contain at least two distinct layers in bottom-to-top order.  An
upright section asserts decreasing age, an overturned section increasing age, and an unknown
orientation asserts only position.  Numerical comparisons use strict separation of closed bounds.
The [geology guide] defines the units, supported vocabulary, boundary handling, and proof rules.

## Meteorological Observations

MODEL supports one `meteorology` block with a direct import of `std.meteorology`.  Each report
requires `at`, `time`, `from`, and `readings` once each in any order.  Report and reading names are
unique within the block.  Station and source identifiers can recur in their own roles.  Each instant
becomes a UTC individual named `UTC_YYYYMMDDhhmmss`.  Only distinct readings in the same block that
share quantity, station, UTC instant, and duration are compared automatically.  Exact equality after
normalization implies agreement.  Unequal comparable values imply difference.  Neither relation
follows from a context mismatch.  See the [meteorology guide] for the vocabulary, units, and bounds.

## Astronomical Systems

MODEL supports one `astronomy` block with a direct import of `std.astronomy`.  Each subsection may
occur once, in any order.  The required `bodies` mapping names local bodies.  A primary must be
another body in that mapping.  A body has at most one direct primary and cycles are invalid.
`in_system_of` includes every primary reached by following one or more direct orbits.  The optional
`mean_distances` and `periods` mappings require positive measurements for bodies with a declared
primary.  MODEL compares the supplied values only among bodies sharing a direct primary.  The
[astronomy guide] defines the classes, measurement identifiers, and units.

## Computer Science

MODEL supports one `computer_science` block with a direct import of `std.computer_science`.  The
required `arrays` mapping and optional `searches` mapping may each appear once in either order.
Array and search names are distinct.  Each search has one `find` declaration and at most one `trace`
and `expect` in any order.  Search refers to a local integer array and uses zero-based indices.
Linear search probes left to right.  Binary search requires nondecreasing input and probes the floor
midpoint of a half-open interval.  Both stop at the first equality encountered or an empty interval.
The complete probe sequence must match any supplied trace.  The [computer science guide] defines the
checks and the scope of `VerifiedRun`.

## Finite Categories

MODEL accepts one `categories` block with a direct import of `std.category`.  Each named category
has exactly one `objects` section and at most one each of `morphisms` and `composition`, in any
order.  The object mapping declares one named identity arrow per object.  `objects: []` declares the
empty category.  Each additional arrow must have both endpoints in its own category.  Names for
categories, objects, morphisms, and generated composition individuals must be distinct across the
block.

For `f: A -> B` and `g: B -> C` the entry `f then g: h` specifies the composite from A to C.
Exactly one result must exist for every composable pair and none for incompatible pairs.  MODEL
supplies compositions involving identity arrows, checks explicit entries against both identity laws,
and compares both parenthesizations of every composable triple by arrow name.  Failure rejects the
declaration.  For each composable pair `f_then_g` denotes its composition record.  The
[category guide] defines verification scope, law facts, and inverses.

## SDK Interface

The [SDK v1] [JSON Schema] describes request and response envelopes, and the [shared cases] define
representative results.  The SDK version is independent of the language header and implementation
release.

## Causal Inference

MODEL accepts one `causal` section.  Each named graph requires a nonempty `variables` mapping, with
optional `source` and `hidden` fields.  At most twelve binary variables are supported per graph.
The graph must be acyclic.  A root declares its probability of being true.  A conditional table must
supply exactly one probability of truth per parent bit string in declared parent order.  Graphs are
local to their declaring module.

The probability engine evaluates `causal`, `adjusted`, and `effect` calls as exact rational
expressions in `evaluate` and `prove`.  Observations condition the post-intervention distribution.
Each intervened variable has its incoming factor removed and its value fixed.  Parent adjustment
requires measured parents and positive treatment support in each positive-mass stratum.  `effect`
subtracts the adjusted false-treatment probability from the adjusted true-treatment probability.
The [causal guide] describes the assumptions and rejection cases.

## Knowledge and Belief

The finite modal engine supports an optional `agents` section.  It requires `worlds`.  Each agent
has a distinct identifier and one or both of `knowledge` and `belief`, each at most once.  Agent
names cannot be reserved modal aliases or prefix operators.  The knowledge cells partition the
world's identifiers into nonempty disjoint lists.  A belief list applies uniformly, or a mapping
assigns a nonempty list to every world.  Every target must be declared.  For each belief edge from w
to v, the successor sets at w and v must be equal.

`Alice knows P` and `Alice believes P` universally quantify P over the corresponding alternatives at
the evaluation world.  Bind each prefix to the following unary formula.  Operators nest from right
to left.  Unknown agents and missing relations are errors.  These relations are independent of one
another and of the global accessibility graph.  The [agent guide] defines the law checks, valuation
conventions, and query traces.

## Fuzzy Logic

`fuzzy` binds names to total functions from the reals or a declared finite set of identifiers into
[0,1].  Numeric shapes use strictly increasing breakpoints and linear interpolation.  Rising and
falling shoulders saturate at their endpoints.  Triangles peak at the middle breakpoint and
trapezoids reach one across both inner breakpoints.  Both return zero outside their outer
breakpoints.

In `evaluate`, `degree(E, x)` applies each set in E to x.  Undefined members and incompatible inputs
are errors.  In decreasing precedence, negation takes the complement 1−x, conjunction takes the
minimum and disjunction takes the maximum.  In `prove`, compare a degree with another degree or a
grade in [0,1] using exact rational order.  A false comparison is refuted.  Probability calls cannot
occur within a fuzzy expression.  The inclusive alpha cut of a named set S contains precisely those
x in its domain with S(x) ≥ α for α in [0,1].  See [Fuzzy logic].

## Information Theory

Information measures use base 2.  For a finite distribution, H(X) is the sum of −p log₂(p) over
positive masses.  A `joint_distributions` table declares two distinct fresh numeric variables.  Each
outcome pair occurs once at most.  Omitted pairs have probability zero.  Exact nonnegative masses
sum to one and both marginals are derived by summation.  Two distinct variables in a binary measure
must share a table.  A variable paired with itself uses the diagonal coupling.

An event denotes its Boolean indicator in weighted worlds.  Declared variables take precedence over
bare event names.  Event pairs use the four truth combinations in the same worlds.  For either
representation, H(X given Y) = H(X,Y) − H(Y).  Expected information gain from observing Y about X
equals mutual information H(X) − H(X given Y).  Proofs compare symbolic values and return UNKNOWN if
the sign cannot be determined.  See [Information theory].

## Unified Reasoning Requests

SDK v1 `infer` accepts a single-line expression and one operation from `prove`, `evaluate`, and
`select`.  A request is read-only.  The [routing and evidence contract] and [JSON Schema] define
engine selection, result shapes, and errors.  Requests preserve the file's source header and proof
rules.  Routing never retries a failed proof under another semantics.

Classical entailment uses logical premises.  Modal proofs use a world and its frame, including
accessible worlds of weight zero.  Probability and fuzzy membership establish numeric results within
their respective profiles.  Neither probability one nor full membership asserts a classical fact or
modal necessity.  Numeric calls cannot act as Boolean predicates, and modal operators cannot occur
in probability events.  Unsupported combinations produce diagnostics.

[SDK v1]: ../SDK.md
[Analogies]: ../docs/analogy/README.md
[Discovery]: ../docs/discovery/README.md
[Packages]: ../docs/distribution/README.md
[Documents]: ../docs/documents/README.md
[Editing]: ../docs/editor/README.md
[Graph exchange]: ../docs/interop/README.md
[Structured results]: ../docs/interop/README.md#structured-results
[Lean interchange]: ../docs/interop/lean.md
[Native grammar]: ../docs/language/README.md
[Period-terminated statements]: ../docs/language/legacy.md
[Modules]: ../docs/language/modules.md
[Logic]: ../docs/logic/README.md
[agent guide]: ../docs/logic/agents.md
[Fuzzy logic]: ../docs/logic/fuzzy.md
[Modal semantics]: ../docs/logic/modal.md
[Proofs]: ../docs/logic/proofs.md
[Proof search]: ../docs/logic/search.md
[Time and context]: ../docs/logic/temporal.md
[Mathematics]: ../docs/math/README.md
[Algebra]: ../docs/math/algebra.md
[Category theory]: ../docs/math/category.md
[category guide]: ../docs/math/category.md
[causal guide]: ../docs/math/causal.md
[Induction]: ../docs/math/induction.md
[Information theory]: ../docs/math/information.md
[Probability semantics]: ../docs/math/probability.md
[Natural language]: ../docs/natural-language/README.md
[Advanced English]: ../docs/natural-language/advanced.md
[Semantic normalization]: ../docs/natural-language/semantics.md
[Semantic rules and English]: ../docs/ontology/concepts.md
[routing and evidence contract]: ../docs/reasoning/README.md
[Astronomy]: ../docs/science/astronomy.md
[astronomy guide]: ../docs/science/astronomy.md
[Biology]: ../docs/science/biology.md
[biology guide]: ../docs/science/biology.md
[Chemistry]: ../docs/science/chemistry.md
[chemistry command grammar]: ../docs/science/chemistry.md
[Geology]: ../docs/science/geology.md
[geology guide]: ../docs/science/geology.md
[Meteorology]: ../docs/science/meteorology.md
[meteorology guide]: ../docs/science/meteorology.md
[Physics]: ../docs/science/physics.md
[physics guide]: ../docs/science/physics.md
[SI]: ../docs/science/si.md
[Databases]: ../docs/storage/README.md
[Migration]: ../docs/storage/README.md
[Storage]: ../docs/storage/README.md
[Computer science]: ../docs/tech/computer-science.md
[computer science guide]: ../docs/tech/computer-science.md
[command reference]: ../docs/worked-examples.md#command-reference
[negation.model]: ../examples/negation.model
[the integrated example]: ../examples/standard.model
[contract cases]: conformance.json
[Consolidated EBNF]: model.ebnf
[shared cases]: sdk-v1-cases.json
[JSON Schema]: sdk-v1.json
