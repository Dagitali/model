<!--
si.md
model/docs/science

Copyright © 2026 Dagitali LLC.  All rights reserved.

SI units and dimensional analysis examples.

Maintainer Notes
- Check conversions and dimensions when updating calculations.
-->

# SI Units and Dimensional Analysis

The SI ontology uses the American English name `Meter` for the unit of length.  Use `m` in
quantity expressions.

Use the standard ontology to prove classifications.  Use the quantity calculator for conversion and
arithmetic.  Both draw from the same unit catalogue.

- [Measurement Grammar](#measurement-grammar)
- [Try It](#try-it)
- [Import the Ontology](#import-the-ontology)
- [Semantics and Scope](#semantics-and-scope)
- [References](#references)

## Measurement Grammar

Use `convert VALUE UNIT to UNIT` or `convert VALUE from UNIT to UNIT`.  Use
`add VALUE UNIT to VALUE UNIT` and `subtract VALUE UNIT from VALUE UNIT`.  The second quantity
determines the output unit.  Use `check UNIT against UNIT` for a dimension comparison.

Use the prepositions shown above.  For addition, put the desired result unit last.  For example, use
`add 25 cm to 1 m`.  Both the CLI and REPL reject adjacent positional operands.  The Python
functions keep their existing signatures.

## Try It

| Command | Result |
| --- | --- |
| `model si convert 1 km to m` | 1000 m |
| `model si convert 1013.25 hPa to Pa` | 101325 Pa |
| `model si add 25 cm to 1 m` | 1.25 m |
| `model si subtract 25 cm from 1 m` | 0.75 m |
| `model si dimension Pa` | m^-1*kg*s^-2 |
| `model si check N against 'kg*m/s^2'` | MATCH m*kg*s^-2 |
| `model si convert 0 °C to K` | 273.15 K |
| `model si convert 5 °C to K --interval` | 5 K |

Use `model si list` to see symbols, ontology names, quantity kinds, and expansions.  Use
`model si --help` or `model si convert --help`.  Inside MODEL use `:help si` and replace `model si`
with `:si`.  Calculations leave the active ontology unchanged.  Run `model < examples/repl/si.repl`
for a demonstration.

## Import the Ontology

```model
ontology: Mechanics
version: 1
imports:
  si: std.si
prove:
  - si.Newton is_a si.ForceUnit
  - ¬si.Newton is_a si.BaseUnit
```

Run `model run examples/sciences/si.model` to check six claims and list the seven base units.  The
module contains all seven base units and 22 named derived units.  The [physics example] shows a
typed relation to si.Unit.  After upgrading MODEL, projects that pin standard modules may need
`model lock DIR`.  Add `--offline` when all dependencies are local.  Review the lock diff because
relocking also resolves the project dependencies.

## Semantics and Scope

- Expressions use case-sensitive symbols, * or ·, /, parentheses, and ^ with integer powers from −12
  through 12.  Quote expressions containing shell metacharacters.  Products and quotients associate
  left to right.  Use parentheses around a compound denominator.
- All 24 decimal SI prefixes are supported.  Prefix grams for mass, as in mg.  Use µ or μ for micro.
  The dimensionless identity is 1.  Non-SI units such as hours are outside this catalogue.
- Input values may be integers, decimals, fractions, or scientific notation.  Arithmetic uses exact
  rational numbers.  Output uses a terminating decimal when possible and a fraction otherwise.
  Significant figures and measurement uncertainty are not tracked.
- Celsius readings use an exact offset of 273.15 K.  Use --interval for differences and for compound
  expressions containing °C.  Addition and subtraction require --interval for temperatures.  The
  calculator does not enforce physical bounds.
- Each dimension is a vector of exponents in the order m, kg, s, A, K, mol, cd.  The check operation
  compares dimensions only.  Conversion and addition also reject distinct known quantity kinds such
  as Hz and Bq.  Compound expressions generally lack kind information.  Matching dimensions cannot
  establish physical equivalence, for example between torque and energy.
- Successful operations exit with 0.  Invalid quantities or incompatible dimensions exit with 1.
  CLI usage errors exit with 2.

Python callers can import `convert`, `add`, `dimension`, and `parse_unit` from
`modellang_core.science.si`.  Pass decimal strings to `convert` and `add`.  Both return
`fractions.Fraction`.  Regenerate the ontology with `python tools/build_si.py` after editing the
catalogue.

## References

- [NIST SP 330, Section 2, SI units and dimensions]
- [NIST metric prefixes]

[physics example]: ../../examples/sciences/physics.model
[NIST metric prefixes]: https://www.nist.gov/pml/owm/metric-si-prefixes
[NIST SP 330, Section 2, SI units and dimensions]: https://www.nist.gov/pml/special-publication-330/sp-330-section-2
