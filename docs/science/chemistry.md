<!--
chemistry.md
model/docs/science

Copyright © 2026 Dagitali LLC.  All rights reserved.

Chemical relationships and worked ontology examples.

Maintainer Notes
- Check the example data against the cited sources.
-->

# Chemistry

- [Run the Chemistry Lesson](#run-the-chemistry-lesson)
- [Calculator](#calculator)
- [Store and Prove a Formula](#store-and-prove-a-formula)
- [Syntax and Limits](#syntax-and-limits)
- [Maintenance](#maintenance)

## Run the Chemistry Lesson

The [lesson] connects formulas with the standard ontology.  Run it from the extracted project.

```sh
model run examples/sciences/chemistry.model
model < examples/repl/chemistry.repl
```

The first command checks an equation, evaluates three calculations, proves seven claims, and lists
the elements of water.  The second runs the calculator interactively from a script.  Use
`model chemistry --help` in a shell or `:help chemistry` at the MODEL prompt.

## Calculator

| Shell command | Result |
| --- | --- |
| `model chemistry count 'Ca(OH)2'` | Ca=1, O=2, H=2 |
| `model chemistry molar-mass H2O` | ≈ 18.015 g/mol |
| `model chemistry convert 36.03 g of H2O to mol` | ≈ 2 mol |
| `model chemistry balance 'Fe + O2 -> Fe2O3'` | 4 Fe + 3 O2 -> 2 Fe2O3 |
| `model chemistry check '4 Fe + 3 O2 -> 2 Fe2O3'` | BALANCED · Fe=4, O=6 |
| `model chemistry stoich 4 mol of Fe to mol of Fe2O3 in '4 Fe + 3 O2 -> 2 Fe2O3'` | 2 mol of Fe2O3 |

Quote parentheses and reaction arrows in a shell.  At the MODEL prompt use `:chemistry` in place of
`model chemistry` and omit the quotes.  Calculator commands leave the ontology unchanged.

The conversion grammar is `convert VALUE UNIT of FORMULA to UNIT`.  Use g, kg, mol, or SI-prefixed
grams and moles such as mg and mmol.  Numerical values can be fractions or decimals.  Values must be
nonnegative.  The calculator treats one formula as one entity and uses its molar mass for
conversions between mass and amount.

The reaction grammar is `stoich VALUE UNIT of REACTANT to UNIT of PRODUCT in EQUATION`.  In the
example, the product-to-reactant ratio is 2/4.  Multiplying four moles by that ratio gives two moles
of product.  The calculation assumes complete conversion of the specified reactant, enough of the
other reactants, and no competing reactions.  It reports a theoretical amount.  A balanced equation
alone establishes neither reaction feasibility nor experimental yield.

## Store and Prove a Formula

```model
ontology: WaterLesson
version: 1
imports:
  chem: std.chemistry
chemistry:
  formulas:
    Water: H2O
  equations:
    oxidation: 4 Fe + 3 O2 -> 2 Fe2O3
  calculations:
    amount: convert 36.03 g of H2O to mol
    oxide: stoich 4 mol of Fe to mol of Fe2O3 in oxidation
prove:
  - Water is_a chem.Compound
  - Water chem.containsElement chem.Oxygen
  - Water has_a chem.atomCount 3
  - chem.Oxygen has_a chem.atomicNumber 8
```

Any nonempty combination of the three subsections is valid.  Without an import, MODEL checks and
displays the block.  Import std.chemistry directly to make the formula labels available as logical
individuals.  A formula containing one distinct element denotes an ElementalSubstance, such as O2.
A formula with multiple elements denotes a Compound.  The generated facts include the total atom
count and each contained element.  The element Oxygen and the substance OxygenGas are separate
individuals.  A formula describes composition only and does not identify a unique molecular
structure.

Equation labels can be reused after `in` in a calculation.  Write chemical formulas literally for
species and conversion inputs.  Use `model check` to validate files without proof obligations.  Use
`model prove` for explicit logical claims.  A failed check rejects the entire edit in the REPL.

## Syntax and Limits

- Symbols are case sensitive.  Co is cobalt and CO contains carbon and oxygen.  Use positive integer
  subscripts, nested parentheses, or square brackets, and a middle dot for hydrates such as
  CuSO4·5H2O.  Unicode subscripts are accepted.  Ions, electrons, isotope labels, and phase
  annotations are outside this grammar.
- Use + between species and -> or → between sides.  A check accepts integer coefficients and reports
  differing element totals.  A balance request takes formulas without coefficients and solves the
  element conservation matrix over rational numbers.  It requires a unique strictly positive ratio,
  reduces it to the smallest whole numbers, and checks it again.  Write each species once in a net
  equation.
- The input limits are 256 characters per formula, 12 levels of grouping, six digits per explicit
  count or coefficient, and 32 species and 2,048 characters per equation.
- Molar masses use the nominal values in the [CIAAW abridged standard atomic weights table],
  including its 2024 revisions.  The bundled [data] covers 118 element symbols.  For 34 elements the
  table gives no standard atomic weight.  Their formulas still support counting and balancing.
  Calculations that need missing weights fail explicitly.  The ≈ sign marks mass-based estimates.
  Exact rational arithmetic preserves the tabulated decimals but does not propagate their
  uncertainties or account for isotope enrichment.
- The calculator exits with 0 for success and 1 for a rejected calculation. Invalid CLI usage and invalid ontology files return 2.

## Maintenance

Regenerate the standard ontology with `python tools/build_chemistry.py` after reviewing any change
to the element table.  Run the following command to check the generated file, formula parser, mass
conversions, stoichiometry, and solver behavior.

```sh
python -m pytest tests/integration/science/test_i_chemistry.py
```

[lesson]: ../../examples/sciences/chemistry.model
[data]: ../../modellang_core/elements.csv
[CIAAW abridged standard atomic weights table]: https://ciaaw.org/abridged-atomic-weights.htm
