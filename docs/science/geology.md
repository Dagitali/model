<!--
geology.md
model/docs/science

Copyright © 2026 Dagitali LLC.  All rights reserved.

Geological relationships in the scientific ontology examples.

Maintainer Notes
- Check claims against the example data and references.
-->

# Geology

- [Compare the Ages of Two Beds](#compare-the-ages-of-two-beds)
- [Reading the Evidence](#reading-the-evidence)
- [Time and Uncertainty](#time-and-uncertainty)
- [References](#references)

## Compare the Ages of Two Beds

Which bed formed first?  In this fictional exposure the two estimates overlap between 152 and 153
million years ago.  The orientation of the beds supplies independent evidence.

```model
ontology: Exposure
version: 1
imports:
  geo: std.geology
geology:
  rocks:
    Base: Sandstone containing Quartz, Calcite
    Cap: Shale
  ages:
    Base: 155 ± 3 Ma
    Cap: 151 ± 2 Ma
  thicknesses:
    Base: 250 ± 5 cm
  sections:
    Bluff: upright [Base, Cap]
prove:
  - Base geo.older_than Cap
  - Base geo.formed_during geo.Jurassic
```

Run the [complete example] from the project root.

```sh
model geology report examples/sciences/geology.model
model prove examples/sciences/geology.model
model repl examples/sciences/geology.model < examples/repl/geology.repl
```

Type `model` to open the shell.  Use `:help geology` for examples or `model geology --help` at the
terminal.

| REPL input after `:load examples/sciences/geology.model` | Result |
| --- | --- |
| `:geology compare 155 ± 3 Ma with 151 ± 2 Ma` | UNKNOWN |
| `:geology compare Base with Cap` | OLDER |
| `:geology time Base` | [152, 158] Ma — Phanerozoic, Mesozoic, Jurassic |
| `:ask Base geo.contains_element chem.Silicon` | PROVED through quartz and its chemical formula |
| `:geology report` | Local ages and thicknesses, including [2.45, 2.55] m |

## Reading the Evidence

- Describe specimens as `Rock` or use one of the three classes and their subtypes in the table
  below.  Composition records observations.  Quartz alone cannot identify a rock.  Mineral names
  denote ideal compositions in the [standard module].  The chemistry parser derives element
  membership from each formula.
- Sections list beds from physical bottom to top.  Use `upright` or `overturned` only for a sequence
  whose depositional order is understood.  Use `unknown` to record only `below`.  A section name
  labels a local list.  Reusing a bed across sections connects their ordering constraints.
- `Intrusion geo.cuts Cap` means the intrusion postdates the cap.  Both `older_than` and `below` are
  transitive and irreflexive.  Cycles and age bounds that preclude a required order fail validation.
  MODEL does not reconstruct folding or fault displacement.
- Assign a formation age only when the dated event corresponds to formation of the unit.  A grain
  may predate the bed containing it.  The compiler compares ages within each block.  Named REPL
  comparisons also consult derived relations.
- Thicknesses accept SI lengths.  MODEL reserves `NAME_thickness` for the associated
  `geo.Thickness`, a `ph.Distance` measured in `si.Meter`.  Reports give numerical bounds.  Proofs
  expose the quantity and its unit.

| Rock class | Subtypes |
| --- | --- |
| IgneousRock | Granite, Basalt, Gabbro, Rhyolite |
| SedimentaryRock | Sandstone, Limestone, Shale, Conglomerate |
| MetamorphicRock | Marble, Gneiss, Quartzite, Slate |

The supplied minerals are Quartz, Calcite, Halite, Hematite, Gypsum, and Magnetite.  Use ordinary
typed facts for additional mineral individuals.

## Time and Uncertainty

```sh
model geology scale
model geology time 143.1 Ma
model geology compare 1000 ka with 1 Ma
model geology date 1/4 remaining with half-life 50 Ma
```

Ages increase into the past.  Units `a`, `ka`, `Ma`, and `Ga` represent years, thousands, millions,
and billions of years.  A value with `±` or `+/-` denotes a closed interval with a nonnegative
half-width.  MODEL uses exact rational endpoints.  Equal point ages compare EQUAL.  Touching or
overlapping intervals compare UNKNOWN unless separate evidence determines the order.  These bounds
carry no probability distribution.

The scale lists older boundaries for four eons, ten eras, and twelve Phanerozoic periods.  At 143.1
Ma both Cretaceous and Jurassic carry a question mark.  Only the enclosing Mesozoic and Phanerozoic
are certain.  MODEL treats published boundary errors as conservative margins for this lookup.  An
unquoted error is represented by zero.  Numerical estimates support approximate placement and cannot
establish formal stratigraphic boundaries.  Ages outside the chart are flagged.

The decay calculator assumes a closed system with a known fraction of the original parent remaining.
It multiplies the half-life by −log₂(fraction).  One quarter remaining implies two half-lives, or
100 Ma in this example.  Fractions must be positive and at most one.  A half-life interval must be
strictly positive.  Nonintegral cycle counts yield rounded estimates marked ≈.  The calculator does
not insert dates into an ontology.

## References

- [International Commission on Stratigraphy, International Chronostratigraphic Chart, December 2024][International Commission on Stratigraphy]
- [USGS, The Relative Time Scale]
- [USGS, Using Radioactive Decay to Determine Geologic Age]
- [Smith College, mineral formulas]
- [Arizona State University, rock classification]

[complete example]: ../../examples/sciences/geology.model
[standard module]: ../../modellang_core/stdlib/geology.model
[USGS, The Relative Time Scale]: https://pubs.usgs.gov/gip/fossils/scale.html
[Arizona State University, rock classification]: https://ratw.asu.edu/aboutrocks_howcategorize.html
[International Commission on Stratigraphy]: https://stratigraphy.org/ICSchart/ChronostratChart2024-12.pdf
[Smith College, mineral formulas]: https://www.science.smith.edu/geosciences/petrology/Minerals_for_WebPage.pdf
[USGS, Using Radioactive Decay to Determine Geologic Age]: https://www.usgs.gov/educational-resources/geologic-age-using-radioactive-decay-determine-geologic-age
