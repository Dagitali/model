<!--
PHYSICS.md
model

Copyright © 2026 Dagitali LLC.  All rights reserved.

Examples of classical mechanics in MODEL.

Maintainer Notes
- Verify units and assumptions when changing worked calculations.
-->

# Classical Mechanics

MODEL 0.37.0 includes the std.physics ontology, a checker for physical equations, and commands for
exploring seven mechanics relationships.

- [Start with a Force](#start-with-a-force)
- [Check a File](#check-a-file)
- [Prove the Assumptions Separately](#prove-the-assumptions-separately)

## Start with a Force

```sh
model physics check 'F = m*a'
model physics check 'F = m*v'
model physics check 'F = m*speed/t'
```

The first equation matches.  Mass times acceleration is a vector with units of kg·m·s⁻², the
dimensions of a newton.  The second equation has momentum dimensions on the right.  The third has
the right dimensions for force, but its right side is a scalar.

A successful check establishes agreement in dimensions and scalar or vector type.  For example,
`F = 2*m*a` also matches.  The checker cannot determine a numerical coefficient, prove a physical
law or establish that the physical assumptions hold.

Use `model physics symbols` to see the built-in symbols, including the distinction between velocity
v and scalar speed.  Use `model physics laws` to see the assumptions for force, momentum, velocity
under constant acceleration, kinetic energy, work, power and torque.  Inside the REPL use
`:help physics`, `:physics laws` and `:physics check F = m*a`.  The shell requires quoting most
equations.  The REPL accepts them directly.

## Check a File

Save the following as force.model and run `model check force.model`.

```yaml
ontology: Mechanics
version: 0.27
physics:
  quantities:
    force: vector N
    mass: scalar kg
    acceleration: vector m/s^2
  equations:
    net_force: force = mass*acceleration
```

The physics block is available in native 0.27 files starting with this implementation.  A nonempty
equations mapping is required.  The optional quantities mapping replaces the built-in symbol table
for this file and its REPL session.  Each symbol has a shape and an [SI unit expression].  Without
that mapping the built-in symbols apply.  The checker uses dimension exponents and ignores scale.
Convert numerical values to a common unit before performing arithmetic.

Use case-sensitive identifiers, decimal constants, parentheses, unary signs, +, -, *, / and integer
powers written with ^.  Use explicit multiplication.  Addition and subtraction require matching
dimensions and shapes.  Scalar factors may multiply vectors.  Divisors must be scalars.  Exponents
from −12 to 12 apply to scalars.  Use dot(v,v) for a scalar product and cross(r,F) for a
three-dimensional vector product.  Each equation has one equals sign.

`model physics check` returns 0 for a match and 1 for a rejected equation.  A malformed or
incompatible equation in a file is a validation error with status 2.  Checking runs when loading,
editing or validating the ontology.  Failed edits leave the active REPL source intact.  Equations
are checks, so they do not create logical facts or portable proof obligations.

## Prove the Assumptions Separately

Run `model run examples/sciences/physics.model`.  The [cart example] imports std.physics and std.si.
It checks three equations and proves five claims.  The rule for the constant-mass form of Newton’s
second law requires a Newtonian system, constant mass, and observation in the specified inertial
frame.  Try removing the constant-mass fact.  The equation still matches dimensionally, but the rule
no longer establishes applicability.

The ontology distinguishes scalar and vector quantities, relates a measurement to an SI unit, and
records the reference frame in which a system is observed.  The measuredIn relation has a general
Unit range.  Equation checks use declared symbols independently of these facts.  Use the si alias
directly for named units such as si.Newton.

For background see [OpenStax, Newton’s Second Law] and [NIST, SI units and dimensions].

[SI unit expression]: SI.md
[cart example]: examples/sciences/physics.model
[OpenStax, Newton’s Second Law]: https://openstax.org/books/university-physics-volume-1/pages/5-3-newtons-second-law
[NIST, SI units and dimensions]: https://www.nist.gov/pml/special-publication-330/sp-330-section-2
