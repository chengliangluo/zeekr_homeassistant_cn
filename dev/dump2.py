import json

d = json.load(open('flows.json', encoding='utf-8'))
targets = ['027bb781935be751', '7cd77f7ad87f2985']
for n in d:
    if n.get('id') in targets:
        print(f'##### id={n["id"]} name={n.get("name")} #####')
        print(n.get('func'))
        print('##### END #####')
        print()
