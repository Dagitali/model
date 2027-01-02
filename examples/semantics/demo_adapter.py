"""
:mod:`examples.semantics.demo_adapter` module.

Provide an offline example of the document adapter protocol.

Notes
-----
Recognize the review and claim-checking examples without a network service.
"""

import json
import sys

# SECTION: MAIN ENTRY POINT


request = json.load(sys.stdin)
examples = {
    ('Ada works as an instructor.', 'Bea might be a pupil.'): [
        'Ada is a teacher.',
        'Bea might be a student.',
    ],
    ('Squares count as rectangles.', 'S is square.', 'S is rectangular.'): [
        'Every square is a rectangle.',
        'S is a square.',
        'S is a rectangle.',
    ],
}
sentences = examples.get(tuple(request['sentences']))
if request['language'] != 'en' or not sentences:
    sys.exit('Expected the English review.txt or claims.txt example')
print(json.dumps({'sentences': sentences}))


# !SECTION
