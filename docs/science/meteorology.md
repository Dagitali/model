<!--
meteorology.md
model/docs/science

Copyright © 2026 Dagitali LLC.  All rights reserved.

Comparison of weather observations.

Maintainer Notes
- Preserve observation units and measurement context.
-->

# Comparing Weather Observations

- [Compare Pressure Readings](#compare-pressure-readings)
- [Try the Complete Example](#try-the-complete-example)
- [Record Conventions](#record-conventions)
- [Scope and Assumptions](#scope-and-assumptions)

## Compare Pressure Readings

Two fictional instruments report the pressure at Ridge.  The first records local time and
hectopascals.  The archive uses UTC and pascals.  MODEL keeps each reading and its source so you can
inspect the agreement.

```model
ontology: PressureCheck
version: 1
imports:
  met: std.meteorology
meteorology:
  Field:
    at: Ridge
    time: 2026-12-21T09:00-05:00
    from: Sensor
    readings:
      Local: pressure 1013.25 hPa
  Network:
    at: Ridge
    time: 2026-12-21T14:00Z
    from: Archive
    readings:
      Reference: pressure 101325 Pa
prove:
  - Local met.agrees_with Reference
  - Local met.provided_by Sensor
  - Reference met.observed_at Ridge
  - Local met.observed_on UTC_20261221140000
```

## Try the Complete Example

From the extracted project directory, run these commands.

```sh
model meteorology --help
model meteorology report examples/sciences/meteorology.model
model meteorology compare examples/sciences/meteorology.model Local with Reference
model prove examples/sciences/meteorology.model
model repl examples/sciences/meteorology.model < examples/repl/meteorology.repl
```

Or type `model`, then `:load examples/sciences/meteorology.model`, and `:help meteorology`.

| REPL comparison | Result | Evidence |
| --- | --- | --- |
| `:meteorology compare Local with Reference` | MATCH | 1013.25 hPa and 101325 Pa at the same UTC instant |
| `:meteorology compare Local with Check` | DIFFERENT | The backup instrument reports 101300 Pa |
| `:meteorology compare Local with SeaLevel` | INCOMPARABLE | Station pressure and sea-level pressure use different reference levels |
| `:meteorology compare Speed with HourlySpeed` | INCOMPARABLE | Ten-minute and hourly wind observations cover different periods |

A successful comparison exits with code 0 for all three outcomes.  Invalid inputs return 2.  Use
`:ask Local met.agrees_with Reference` to inspect a proof.  `agrees_with` and `differs_from` are
symmetric and mutually exclusive.  When observations are incomparable, both claims remain open
unless additional premises supply evidence.

## Record Conventions

Each report groups readings under a station identifier, a timestamp, and a source identifier.  Use
separate reports for different sources or times.  The station identifier must refer to the same
measurement site and exposure wherever reused.  The source can identify an instrument, observer, or
dataset.  Use a full calendar date, hours and minutes, optional seconds, and a UTC designator or
numeric offset.  MODEL uses the UTC instant as the observation time or the end of the specified
interval.

| Quantity | Input symbols | Normalization and constraints |
| --- | --- | --- |
| `pressure` | Pa, hPa, kPa | Positive station pressure in Pa |
| `sea_level_pressure` | Pa, hPa, kPa | Positive pressure reduced to sea level in Pa |
| `temperature` | °C, K | Air temperature in K, at least 0 K |
| `humidity` | % | Relative humidity from 0 to 100 in this version |
| `precipitation` | mm, cm, m | Nonnegative accumulated depth in m, duration required |
| `wind_speed` | m/s, km/h | Nonnegative speed in m/s |
| `wind_direction` | ° | Direction from which wind blows, clockwise from north. 360 and 0 both denote north. Omit when undefined. |

Separate numbers and units with spaces.  Append `over 10 min` or another positive duration using
`s`, `min`, or `h`.  For example, `Rain: precipitation 5 mm over 1 h` and
`OtherRain: precipitation 0.5 cm over 60 min` give the same depth and duration.  An omitted duration
matches only another omitted duration.

## Scope and Assumptions

Comparisons use exact rational values and ignore source identity when deciding equality.  They
neither average readings nor infer which sensor is accurate.  There is no rounding tolerance,
calibration model, interpolation, or forecast.  The report command displays the original quantity
expression and its canonical value.  The logical model records classes, report links, location, UTC
instant, source, and comparison results.  The `normalized_unit` relation exposes Pascal, Kelvin, and
Meter for the corresponding SI quantities.  Comparison commands operate on the entry file's local
readings.

[Standard ontology] · [Example] · [SI conversions] · [Roadmap]

[Roadmap]: ../../ROADMAP.md
[Example]: ../../examples/sciences/meteorology.model
[Standard ontology]: ../../modellang_core/stdlib/meteorology.model
[SI conversions]: si.md
