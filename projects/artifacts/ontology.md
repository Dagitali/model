# lesson 1.0.0

## Packages

- `base` 1.2.0 · namespace `Foundation` · dependencies none
- `geometry` 0.4.2 · namespace `Geometry` · dependencies base
- `lesson` 1.0.0 · namespace `Lesson` · dependencies base, geometry

## Classes

- `Foundation.Polygon`
- `Geometry.Square`

## Facts

- `Lesson.S is_a Geometry.Square`

## Individuals

- `Lesson.S`

## Rules

- `Geometry.is_a(Square,b.Polygon): if ?x is a Geometry.Square then ?x is a Foundation.Polygon`

## Requests

- `prove Lesson.S is_a Foundation.Polygon`
