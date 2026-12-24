"""
:mod:`examples.semantics.demo_adapter` module.

Provide an offline example of the document adapter protocol.

Notes
-----
The scripted response is specific to ``review.txt``.
"""

import json
import sys

# SECTION: MAIN ENTRY POINT


request = json.load(sys.stdin)
if request['language'] != 'en' or request['sentences'] != [
    'Ada works as an instructor.',
    'Bea might be a pupil.',
]:
    sys.exit('Expected the English review.txt example')
print(json.dumps({'sentences': ['Ada is a teacher.', 'Bea might be a student.']}))


# !SECTION
