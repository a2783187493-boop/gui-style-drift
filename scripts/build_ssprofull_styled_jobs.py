#!/usr/bin/env python3
"""Build SS-Pro full 1,581 action + description style-drift jobs (Qwen4 constrained-style keys).
No orig rows (baselines from style_drift_ssprofull_mixlong_solfan.json, orig 1,581 .5376/.5933).
"""
import ast, json

ann = json.load(open('style_drift/ssprofull_annotations_5090.json'))
assert len(ann) == 1581

def load_variants(path):
    m = {}
    for ln in open(path):
        if not ln.strip(): continue
        r = json.loads(ln); v = r.get('variants')
        if isinstance(v, str):
            try: v = ast.literal_eval(v)
            except Exception: v = []
        if not isinstance(v, list): v = []
        m[int(r['i'])] = [str(x).strip() for x in v if str(x).strip()]
    return m

out = []
for style in ('action', 'description'):
    vm = load_variants(f'qwen4_synth/ssprofull_{style}_v1.jsonl')
    for i, a in enumerate(ann):
        for v, ins in enumerate(vm.get(i, [])):
            if ins.strip() == a['instruction'].strip(): continue
            out.append({'bench': 'ssprofull', 'i': i, 'id': a['id'], 'style': style, 'v': v,
                        'instruction': ins,
                        'img': '/root/data/sspro/images/' + a['img_filename'],
                        'bbox': [float(x) for x in a['bbox']], 'bbox_kind': 'xyxy', 'item_zoom': 0.4,
                        'platform': a.get('platform'), 'ui_type': a.get('ui_type'), 'group': a.get('group')})
with open('style_drift/ssprofull_styled_jobs_5090.jsonl', 'w') as f:
    for r in out: f.write(json.dumps(r, ensure_ascii=False) + '\n')
from collections import Counter
print('wrote', len(out), Counter(r['style'] for r in out))
