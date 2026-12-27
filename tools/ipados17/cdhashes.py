"""Print every code hash found in the given build reports, once each."""
import json, sys

found = []


def collect(value):
    if isinstance(value, (dict, list)):
        for item in value.values() if isinstance(value, dict) else value:
            collect(item)
    elif isinstance(value, str) and len(value) == 40 and set(value) <= set('0123456789abcdef') and value not in found:
        found.append(value)


def search(value):
    for key, item in value.items():
        if 'cdhash' in key.lower():
            collect(item)
        elif isinstance(item, dict):
            search(item)


for path in sys.argv[1:]:
    search(json.load(open(path)))
print(*found)
