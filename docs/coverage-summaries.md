# Reading Coverage

Run `make coverage` after `make setup`.  The PR workflow uses this command on Python 3.13 and 3.14.
Coverage measures branches as well as statements in `modellang_core`.  The report omits empty and
fully covered modules and lists missed lines and branch destinations.

For a changed parser, exercise both successful input and a malformed boundary case.  For a changed
proof rule, inspect the negative and inconclusive paths too.  Compare reports from the same
interpreter and optional toolchain.  No numerical threshold is enforced.  The
[compatibility fixtures](../spec/compatibility-0.50.json) track behavior separately.
