import json

d = json.load(open('flows.json', encoding='utf-8'))
with open('dump.txt', 'w', encoding='utf-8') as f:
    for i, n in enumerate(d):
        f.write(f'===== NODE {i} type={n.get("type")} name={n.get("name")} =====\n')
        f.write(json.dumps(n, ensure_ascii=False, indent=2))
        f.write('\n')
print('done')
