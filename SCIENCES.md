<!--
SCIENCES.md
model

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

SI, physics, chemistry, geology, meteorology and astronomy
use the bundled [std.si] module.  See the [release sequence].  The chemistry example includes a
mass-to-amount conversion and checks an equation before calculating its product amount.

| Example | Library scope |
| --- | --- |
| [SI] | Available in 0.36.0 through std.si and model si |
| [Physics] | Available in 0.37.0 through [std.physics and model physics] |
| [Chemistry] | Available in 0.38.0 through [std.chemistry and model chemistry] |
| [Biology] | Available in 0.39.0 through [std.biology and model biology] |
| [Geology] | Available in 0.40.0 through [std.geology and model geology] |
| [Meteorology] | Available in 0.41.0 through [std.meteorology and model meteorology] |
| [Astronomy] | Available in 0.42.0 through [std.astronomy and model astronomy] |
| [Computer science] | Available in 0.43.0 through [std.computer_science and model computer-science] |

## Standard Module Guidelines

Keep example individuals outside future standard modules so imports do not introduce observations.
Each module should include sources, positive and negative cases, unknown cases, contradictions and
cross-module proofs.

[std.astronomy and model astronomy]: ASTRONOMY.md
[std.biology and model biology]: BIOLOGY.md
[std.chemistry and model chemistry]: CHEMISTRY.md
[std.computer_science and model computer-science]: COMPUTER_SCIENCE.md
[std.geology and model geology]: GEOLOGY.md
[std.meteorology and model meteorology]: METEOROLOGY.md
[std.physics and model physics]: PHYSICS.md
[release sequence]: ROADMAP.md
[std.si]: SI.md
[Astronomy]: examples/sciences/astronomy.model
[Biology]: examples/sciences/biology.model
[Chemistry]: examples/sciences/chemistry.model
[Computer science]: examples/sciences/computer_science.model
[Geology]: examples/sciences/geology.model
[Meteorology]: examples/sciences/meteorology.model
[Physics]: examples/sciences/physics.model
[SI]: examples/sciences/si.model
