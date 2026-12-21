"""Offline protocol fixture. This is a scripted response for review.txt only."""

import json
import sys

request = json.load(sys.stdin)
if request['language'] != 'en' or request['sentences'] != [
    'Ada works as an instructor.',
    'Bea might be a pupil.',
]:
    sys.exit('Expected the English review.txt example')
print(json.dumps({'sentences': ['Ada is a teacher.', 'Bea might be a student.']}))
