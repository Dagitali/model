<!--
README.md
model/docs/analogy

Copyright © 2026 Dagitali LLC.  All rights reserved.

Cross-domain mappings and verification of analogous arguments.

Maintainer Notes
- Check both vocabularies when changing a mapping.
-->

# Cross-Domain Analogy

What does “Every tree is an organism” have in common with “Every graduate is a person”?  In these
examples, each conclusion follows from two subclass steps.  A mapping lets MODEL check whether the
same reasoning works across the two vocabularies.

- [Try the Example](#try-the-example)
- [What MODEL Checks](#what-model-checks)
- [Files and Diagnostics](#files-and-diagnostics)
- [Python](#python)

## Try the Example

Run these commands once from the project root after `uv sync`.  Output files must be new.

```sh
d=examples/analogy
uv run model analogy suggest "$d/ecology.model" "$d/education.model" --limit 3
uv run model analogy suggest "$d/ecology.model" "$d/education.model" --pin Plant=Student -o "$d/my-plan.model"
uv run model analogy verify "$d/my-plan.model" --json
uv run model analogy transfer "$d/my-plan.model" -o "$d/my-claims.model"
uv run model prove "$d/my-claims.model"
```

The shipped `transfer.model` selects both named theorems explicitly.  Omitting the list selects all
named first-order lemmas and theorems.

```model
ontology: EcologyEducation
version: 1
analogy:
  source: ecology.model
  target: education.model
  map:
    Organism: Person
    Plant: Student
    Tree: Graduate
    Habitat: School
    grows_in: studies_at
    Oak: Ada
    Meadow: Academy
  theorems:
    - living_tree
    - rooted
```

| Source claim | Translated claim |
| --- | --- |
| Every tree is an organism. | Every graduate is a person. |
| Everything that grows in a habitat is an organism. | Everyone who studies at a school is a person. |

The second proof uses the domain of studies_at to derive Student, then uses Student ⊆ Person.  Try
`uv run model analogy verify examples/analogy/partial.model`.  Its target omits Student ⊆ Person.
Both translated claims are UNKNOWN, so the command exits with code 1.  A missing proof leaves the
claim open.  An explicit disproof gives REFUTED.

Follow the solid arrows from a specific class to a more general one.  The dotted arrows show the
proposed mapping in `transfer.model`.  Following the solid arrows in Education gives the translated
`living_tree` claim that every graduate is a person.  MODEL must prove this claim from Education's
own premises.

```mermaid
flowchart TD
    subgraph Ecology
        T["Tree"] -->|is_a| P["Plant"]
        P -->|is_a| O["Organism"]
    end
    subgraph Education
        G["Graduate"] -->|is_a| S["Student"]
        S -->|is_a| H["Person"]
    end
    T -.->|maps to| G
    P -.->|maps to| S
    O -.->|maps to| H
```

## What MODEL Checks

1. **Suggest** searches for a one-way mapping of every source symbol to a distinct target symbol of
   the same kind.  Attributes must share a scalar type.  Extra target symbols are allowed.  Each
   candidate earns one point per matching explicit feature, including directed facts, subclass
   edges, signatures, rules, and premise formulas.  Variable names are normalized.  Overlap in the
   local structure of unpinned symbols breaks score ties.  Theorems contribute no points.
2. **Review** the JSON and edit the plan.  The search keeps up to 64 partial mappings at each step
   and accepts up to 32 source and 64 target symbols.  When `pruned` is true, the search may have
   discarded a better mapping.  The `--limit` option accepts an integer from 1 through 20 and
   defaults to 5.  It limits the displayed candidates.  The `best_ties` count includes all surviving
   leaders, so even `--limit 1` can report a tie.  To save a plan when leaders tie, refine the
   mapping with repeated `--pin` options or use `--rank` with `--output` to select a displayed
   candidate.  Ranks start at 1.
3. **Verify** checks both inputs independently.  Signatures must match mapped domains, ranges, and
   cardinalities.  The target must entail every translated fact, rule, axiom, and definition.
   Indirect proofs count even if the structural score was low.  A VERIFIED mapping establishes
   preservation in this direction only.  It says nothing about real-world identity or the converse.
4. **Transfer** requires a verified mapping and proofs of each selected claim in the source and its
   translation in the target.  For implications under zero or more leading universal quantifiers,
   each side must also admit a satisfying assignment for its antecedent.  This check covers the
   outer implication only.  A possible witness need not have a name.  The overlay imports only the
   target.  Before writing, MODEL requires a `PROVED` result for every selected theorem in that
   target-only check.  An empty or incomplete result, an inconclusive check, or a refutation
   blocks export.  Plans without claims can verify a mapping but cannot export.

## Files and Diagnostics

A plan contains only ontology, version, and analogy.  Use local symbol names.  Both `.model` paths
must resolve inside the plan directory or its descendants.  Save the overlay in the target’s
directory or an ancestor of that directory.  Use two distinct standalone first-order object
ontologies.  Typed attributes can map to attributes with the same scalar range (`Boolean`,
`Natural`, or `PositiveInteger`).  For example, `active: enrolled` can map two Boolean attributes.
Verification also checks the mapped domain, cardinality bounds, and property facts.

First-order claims can use exclusive disjunction (`⊕`) and the constants `true` and `false`.  To try
this, add the following entry under `theorems` in a copy of `ecology.model` and generate a new plan
against `education.model`.

```yaml
  flip: ∀ ?x. (Tree(?x) ⊕ true) ⇔ (¬Tree(?x) ∨ false)
```

With `Tree` mapped to `Graduate`, the exported claim uses `domain.Graduate` on both sides and
preserves both constants.  The comparison excludes imported theories, specialized mathematical and
modal sections, and structured proof scripts.  Unnamed `prove` commands do not transfer.

Use `model analogy verify PLAN --json` for the mapping status, individual obligations, selected
premises, input text hashes, and reasons for blocked transfers.  Exit codes are 0 for success, 1 for
blocked verification, and 2 for invalid input or file errors.  A blocked export exits with code 2.
Verification reads the current inputs.  Database reports capture the comparison at import time.

```sh
db=examples/analogy/examples.modeldb
uv run model db analogy "$db" EcologyEducation --at 1
uv run model db analogy "$db" EcologyEducation
```

The first revision records the incomplete target.  The latest marks both claims as `TRANSFERRED`.
These are verification results stored at import time.  Run `model analogy transfer` to generate
and recheck an overlay from the current files.

## Python

```python
from pathlib import Path
from modellang_core import suggest_analogies, verify_analogy, transfer_analogy

d = Path("examples/analogy")
a, b = d / "ecology.model", d / "education.model"
result = suggest_analogies(a, b, pins={"Plant": "Student"})
assert result["best_ties"] == 1
mapping = result["candidates"][0]["map"]
report = verify_analogy(a, b, mapping, theorems=["rooted"])
assert report["status"] == "VERIFIED"
# The shipped plan selects both claims. The function returns MODEL text.
text = transfer_analogy(d / "transfer.model")
```
