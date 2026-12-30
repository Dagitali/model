<!--
astronomy.md
model/docs/science

Copyright © 2026 Dagitali LLC.  All rights reserved.

Astronomy examples and their ontology declarations.

Maintainer Notes
- Check example claims against the cited astronomical data.
-->

# Astronomy

- [Trace the Orbit of the Moon](#trace-the-orbit-of-the-moon)
- [Run the Example](#run-the-example)
- [Model a System](#model-a-system)
- [Distances and Time](#distances-and-time)
- [Data Sources](#data-sources)

## Trace the Orbit of the Moon

The Moon orbits Earth.  Earth orbits the Sun.  What follows about the Moon?

```model
ontology: Orbits
version: 1
imports:
  astro: std.astronomy
astronomy:
  bodies:
    Sun: Star
    Earth: TerrestrialPlanet orbiting Sun
    Moon: NaturalSatellite orbiting Earth
    Mars: TerrestrialPlanet orbiting Sun
  mean_distances:
    Earth: 1 au
    Moon: 384400 km
    Mars: 228000000 km
  periods:
    Earth: 365.25 d
    Mars: 687 d
prove:
  - Earth astro.has_satellite Moon
  - Moon astro.in_system_of Sun
  - Earth astro.shorter_period_than Mars
```

The first claim follows from the Moon's type and direct orbit.  The second follows by tracing both
links.  MODEL reserves `orbits` for the single recorded primary.  The third compares periods around
the same primary.  The complete [Solar System example] adds proofs about physics quantities and SI
units.

## Run the Example

```sh
model astronomy --help
model astronomy report examples/sciences/astronomy.model
model astronomy orbit examples/sciences/astronomy.model Moon
model prove examples/sciences/astronomy.model
model astronomy convert 1 au to km
model astronomy light-time 1 au
```

Start `model` and enter `:help astronomy`.  Try this [session] after
loading the example.

| Input | Result |
| --- | --- |
| `:load examples/sciences/astronomy.model` | Load the teaching example |
| `:astronomy orbit Moon` | Moon orbits Earth, which orbits Sun |
| `:ask Moon astro.in_system_of Sun` | PROVED with the two orbital links |
| `:astronomy convert 1 au to km` | 149597870.7 km |
| `:astronomy light-time 1 au` | ≈ 499.004783836 s |

## Model a System

Declare bodies using `CelestialBody`, `Star`, `Planet`, `TerrestrialPlanet`, `GiantPlanet`,
`GasGiant`, `IceGiant`, `DwarfPlanet`, `NaturalSatellite`, `Asteroid`, or `Comet`.  A primary can be
declared later in the same mapping.  Cycles, self-orbits, and multiple direct primaries are invalid.
Omit the primary if it is unknown.  This simplified hierarchy does not compute barycenters,
positions, trajectories, or gravitational interactions.

Use `mean_distances` for the supplied average separation from each direct primary.  Use `periods`
for orbital periods measured on a consistent basis.  Both mappings are optional.  Their values are
positive, with a space before the unit.  For a body named `Earth`, the corresponding quantity
individuals are `Earth_mean_distance` and `Earth_orbital_period`.  These are instances of
`astro.MeanDistance` and `astro.OrbitalPeriod`, which specialize `ph.Distance` and `ph.Time` from
[physics].

Comparisons compile to `closer_on_average_than` and `shorter_period_than`.  Ties, missing values,
and different primaries yield no strict ordering.  Earth and Mars are comparable in the example.
The Moon's distance is measured from Earth, so MODEL leaves its ordering relative to Mars open.

## Distances and Time

Distances accept SI lengths, `au`, and `ly`.  Periods accept `s`, `min`, `h`, `d`, and `a`.  A day
is 86,400 seconds and a Julian year is 365.25 days.  One astronomical unit is exactly
149,597,870,700 m.  One light-year is the distance light travels in vacuum during a Julian year.
Conversions use rational arithmetic.  One-way light time divides the specified distance by
299,792,458 m/s and displays up to 12 significant digits.  The ≈ sign flags rounding.

The example uses rounded teaching values.  An astronomical unit is a fixed length.  The Earth–Sun
distance changes during the orbit.  The example cannot predict the signal delay at a particular
date.

## Data Sources

- [NASA JPL, Astrodynamic Parameters] gives the
  astronomical unit and speed of light.
- [NASA, Earth Facts], [Moon Facts], and [Mars Facts] supply the rounded distances and periods.

[Standard ontology] · [SI conversions] ·
[Roadmap]

[Roadmap]: ../../ROADMAP.md
[session]: ../../examples/repl/astronomy.repl
[Solar System example]: ../../examples/sciences/astronomy.model
[Standard ontology]: ../../modellang_core/stdlib/astronomy.model
[NASA, Earth Facts]: https://science.nasa.gov/earth/facts/
[Mars Facts]: https://science.nasa.gov/mars/facts/
[Moon Facts]: https://science.nasa.gov/moon/facts/
[NASA JPL, Astrodynamic Parameters]: https://ssd.jpl.nasa.gov/astro_par.html
[physics]: physics.md
[SI conversions]: si.md
