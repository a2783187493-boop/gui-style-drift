#!/usr/bin/env python3
"""Build SSv2-full 1,272 Qwen4-only action + description style-drift jobs (clean test, no HF cue confound).
Baselines: style_drift_ssv2full_solfan.json orig (1,272 .9135/.9127)."""
import ast, json
from collections import Counter

sv = json.load(open('train_20261220/screenspot_full_v2.json'))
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

for style in ('action', 'description'):
    vm = load_variants(f'qwen4_synth/ssv2full_{style}_v1.jsonl')
    out = []
    for i, a in enumerate(sv):
        for v, ins in enumerate(vm.get(i, [])):
            if ins.strip() == a['instruction'].strip(): continue
            out.append({'bench': 'ssv2full', 'i': i, 'id': a.get('img_filename'), 'style': style, 'v': v,
                        'instruction': ins,
                        'img': '/root/data/ssv2/images/screenspotv2_image/' + a['img_filename'],
                        'bbox': [float(x) for x in a['bbox']], 'bbox_kind': 'xywh', 'item_zoom': 0.5,
                        'platform': a.get('data_source'), 'ui_type': a.get('data_type'), 'group': a.get('split')})
    fn = f'style_drift/ssv2full_{style}_jobs_5090.jsonl'
    with open(fn, 'w') as f:
        for r in out: f.write(json.dumps(r, ensure_ascii=False) + '\n')
    print(fn, len(out), Counter(r['style'] for r in out))
