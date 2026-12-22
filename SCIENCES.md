<!--
SCIENCES.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Navigation for scientific and technical ontology examples.

Maintainer Notes
- Keep example paths and subject guides synchronized.
-->

# Scientific and Technical Ontology Previews

Run `model prove examples/sciences/si.model` from the extracted project.  Each preview includes
example individuals and proof requests.  SI, physics, chemistry, geology, meteorology and astronomy
use the bundled [std.si](SI.md) module.  See the [release sequence](ROADMAP.md).  The chemistry
example includes a mass-to-amount conversion and checks an equation before calculating its product
amount.

| Example | Library scope |
|---|---|
| [SI](examples/sciences/si.model) | Available in 0.36.0 through std.si and model si |
| [Physics](examples/sciences/physics.model) | Available in 0.37.0 through [std.physics and model physics](PHYSICS.md) |
| [Chemistry](examples/sciences/chemistry.model) | Available in 0.38.0 through [std.chemistry and model chemistry](CHEMISTRY.md) |
| [Biology](examples/sciences/biology.model) | Available in 0.39.0 through [std.biology and model biology](BIOLOGY.md) |
| [Geology](examples/sciences/geology.model) | Available in 0.40.0 through [std.geology and model geology](GEOLOGY.md) |
| [Meteorology](examples/sciences/meteorology.model) | Available in 0.41.0 through [std.meteorology and model meteorology](METEOROLOGY.md) |
| [Astronomy](examples/sciences/astronomy.model) | Available in 0.42.0 through [std.astronomy and model astronomy](ASTRONOMY.md) |
| [Computer science](examples/sciences/computer_science.model) | Available in 0.43.0 through [std.computer_science and model computer-science](COMPUTER_SCIENCE.md) |

Keep example individuals outside future standard modules so imports do not introduce observations.
Each module should include sources, positive and negative cases, unknown cases, contradictions and
cross-module proofs.
