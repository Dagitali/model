<!--
README.md
model/docs/science

Copyright © 2026 Dagitali LLC.  All rights reserved.

Navigation for scientific and technical ontology examples.

Maintainer Notes
- Keep example paths and subject guides synchronized.
-->

# Scientific and Technical Ontology Previews

Each preview includes example individuals and proof requests.

- [Quickstart](#quickstart)
- [Examples by Subject](#examples-by-subject)
- [Standard Module Guidelines](#standard-module-guidelines)

## Quickstart

Run `model prove examples/sciences/si.model` from the extracted project.  Look for six
`PROVED` results, including the proof that a newton is a unit of force.

## Examples by Subject

SI, physics, chemistry, geology, meteorology, and astronomy use the bundled [std.si] module.  See
the [release sequence].  The chemistry example includes a mass-to-amount conversion and checks an
equation before calculating its product amount.

| Example | Library scope |
| --- | --- |
| [SI] | std.si and model si |
| [Physics] | [std.physics and model physics] |
| [Chemistry] | [std.chemistry and model chemistry] |
| [Biology] | [std.biology and model biology] |
| [Geology] | [std.geology and model geology] |
| [Meteorology] | [std.meteorology and model meteorology] |
| [Astronomy] | [std.astronomy and model astronomy] |
| [Computer science] | [std.computer_science and model computer-science] |

## Standard Module Guidelines

Keep example individuals outside future standard modules so imports do not introduce observations.
Each module should include sources, positive and negative cases, unknown cases, contradictions, and
cross-module proofs.

[release sequence]: ../../ROADMAP.md
[Astronomy]: ../../examples/sciences/astronomy.model
[Biology]: ../../examples/sciences/biology.model
[Chemistry]: ../../examples/sciences/chemistry.model
[Computer science]: ../../examples/sciences/computer_science.model
[Geology]: ../../examples/sciences/geology.model
[Meteorology]: ../../examples/sciences/meteorology.model
[Physics]: ../../examples/sciences/physics.model
[SI]: ../../examples/sciences/si.model
[std.computer_science and model computer-science]: ../tech/computer-science.md
[std.astronomy and model astronomy]: astronomy.md
[std.biology and model biology]: biology.md
[std.chemistry and model chemistry]: chemistry.md
[std.geology and model geology]: geology.md
[std.meteorology and model meteorology]: meteorology.md
[std.physics and model physics]: physics.md
[std.si]: si.md
