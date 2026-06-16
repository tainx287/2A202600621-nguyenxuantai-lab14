import json, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

with open('data/golden_set.jsonl', encoding='utf-8') as f:
    cases = [json.loads(l) for l in f]

print(f'Total cases: {len(cases)}')

required_fields = ['id', 'question', 'expected_answer', 'context', 'expected_retrieval_ids', 'metadata']
missing = []
for c in cases:
    for field in required_fields:
        if field not in c:
            missing.append((c.get('id'), field))

if missing:
    print('MISSING FIELDS:', missing)
else:
    print('[OK] Tat ca', len(cases), 'cases co day du', len(required_fields), 'truong bat buoc.')

diff_counts, type_counts = {}, {}
for c in cases:
    d = c['metadata']['difficulty']
    t = c['metadata']['type']
    diff_counts[d] = diff_counts.get(d, 0) + 1
    type_counts[t] = type_counts.get(t, 0) + 1

print('\nDifficulty:')
for k, v in sorted(diff_counts.items()):
    print('  ' + k.ljust(15) + ':', v)

print('\nType:')
for k, v in sorted(type_counts.items()):
    print('  ' + k.ljust(20) + ':', v)

with_ids = sum(1 for c in cases if c['expected_retrieval_ids'])
without_ids = len(cases) - with_ids
print('\nCases co expected_retrieval_ids :', with_ids)
print('Cases out-of-context (no ids)   :', without_ids)

sample = cases[0]
print('\n--- SAMPLE CASE ---')
print('  id      :', sample['id'])
print('  question:', sample['question'])
print('  exp_ids :', sample['expected_retrieval_ids'])
print('  diff    :', sample['metadata']['difficulty'])
print('  type    :', sample['metadata']['type'])
