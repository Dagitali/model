<!--
legacy.md
model/docs/language

Copyright © 2026 Dagitali LLC.  All rights reserved.

Period-terminated statements and reader behavior.

Maintainer Notes
- Check examples with the statement reader before revising syntax.
-->

# MODEL Language Reference · Period-Terminated Statements

- [Storage and Syntax](#storage-and-syntax)
- [Controlled English Interface](#controlled-english-interface)

## Storage and Syntax

The canonical ontology source is a UTF-8 .model file without a byte order mark.  The first
significant line declares a name.  Its scope is this file.  No imports or external lookups occur.
Store source facts and rules, optional proof obligations, and queries together.  Derived facts are
recomputed.  A .txt file is optional controlled English input.

Remove text from # through the end of each line.  Discard blank lines and collapse whitespace runs
to a space, trimming both ends.  The following context-free grammar describes normalized lines.
Quoted spaces are significant.  EOL denotes the end of a logical line including the last line at
EOF.

```ebnf
file        = "ontology ", id, ".", EOL, "version: 1", EOL, { statement, ".", EOL } ;
statement   = atom | "prove ", atom | inference | query ;
inference   = ("rule " | "theorem "), id, ": if ", body, " then ", atom ;
query       = "select ", var, { ", ", var }, " where ", body ;
body        = atom, { " and ", atom } ;
atom        = term, " is a ", id | term, " has ", role, " ", term ;
term        = id | numeral | var ;
role        = id - "isa" ;
var         = "?", id ;
id          = letter, { letter | digit } ;
letter      = "A" … "Z" | "a" … "z" | "_" ;
numeral     = "0" | ("1" … "9"), { digit } ;
digit       = "0" … "9" ;
```

Identifiers are case sensitive.  Numerals are opaque identifiers for nonnegative integers, with no
arithmetic interpretation.  Class, individual, and role positions have separate meanings.  Class and
role positions are fixed names.  The implementation represents unary C(x) as (isa,x,C) and binary
p(x,y) as (p,x,y).

Static checks apply after parsing.  Facts and prove goals contain no variables.  Each conclusion
variable occurs in the body.  Each projected variable occurs in the query body and appears once in
the projection.  Rule and theorem names share one unique label space.  Identical facts collapse to
the first occurrence.

## Controlled English Interface

Use one sentence per line.  The letters X and Y below denote ground terms, C and D denote class
names, and P denotes a role.  Use a or an for the article.

| Accepted template | Output form |
| --- | --- |
| X is a C. | X is a C. |
| All mice are small. | rule english_N: if ?x is a mouse then ?x is a small. |
| Jerry is small. | Jerry is a small. |
| Is Jerry small? | prove Jerry is a small. |
| Tom chases Jerry. | Tom has chases Jerry. |
| Does Tom chase Jerry? | prove Tom has chases Jerry. |
| X has P Y. | X has P Y. |
| Every C is a D. | rule english_N: if ?x is a C then ?x is a D. |
| Every C has P Y. | rule english_N: if ?x is a C then ?x has P Y. |
| Is X a C? | prove X is a C. |
| Does X have P Y? | prove X has P Y. |

N is the input line number.  The ontology name comes from --name and defaults to Example.  In a
universal property sentence Y is the same named value for every member of C.  Use underscores inside
multiword symbols.  Keep class spelling consistent across sentences.

Decoding preserves the logical content of this subset.  It groups facts, rules, and questions, drops
labels, comments, and the header, and omits the article for recognized adjectives.  It rejects
unsupported structures including SELECT and theorem.  Encoding rejects unsupported sentence forms.
A syntactically valid symbol carries only the meaning assigned by the ontology.  No pronoun
resolution, synonym inference, unit conversion, or word sense disambiguation is performed.
