#!/usr/bin/env python3
"""Remove recruiter email fields from listings before storing runtime state privately."""
import json
import os

PII_FIELDS = {'recruiter_email'}
TARGETS = ['crawled_jobs.json', 'linkedin_jobs.json']


def scrub(path):
    if not os.path.exists(path):
        print(f'{path}: skip (missing)')
        return 0
    with open(path, encoding='utf-8') as f:
        try:
            data = json.load(f)
        except Exception as exc:
            print(f'{path}: parse error: {exc}')
            return 0
    if not isinstance(data, list):
        print(f'{path}: skip (not a list)')
        return 0
    removed_values = 0
    removed_keys = 0
    for row in data:
        if not isinstance(row, dict):
            continue
        for field in PII_FIELDS:
            if field in row:
                val = row.pop(field)
                removed_keys += 1
                if val is not None:
                    removed_values += 1
    if removed_keys:
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=True, indent=2)
        print(f'{path}: dropped {removed_keys} field keys ({removed_values} with real values)')
    else:
        print(f'{path}: clean')
    return removed_values


if __name__ == '__main__':
    print(f'Total PII fields removed: {sum(scrub(t) for t in TARGETS)}')
