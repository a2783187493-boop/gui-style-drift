#!/usr/bin/env python3
"""Paired analyses for 2026-12-21 07:10 CST heartbeat:
- Qwen4-only action clean test on SS-Pro full (orig-style orig vs action)
- PointerBench: action on pro; keep_terse on pro/sheets/text; keep_st on sheets/text
- 5070a PointerBench orig vs 5090 orig agreement
- UI-Venus-1.5-2B PB single vs Solfan PB single/gated
- instruction stats: Qwen4 action vs HF action vs orig
"""
import json, os, random, re, statistics

ROOT = '/Users/<user>/claude-code/scratch'
rng = random.Random(20261221)

def load(p):
    out = []
    with open(p) as f:
        for l in f:
            l = l.strip()
            if l:
                out.append(json.loads(l))
    return out

def r4(x):
    return round(x, 4)

def paired(orig_rows, var_rows, key=('bench', 'id'), metric='ok'):
    """item-level paired bootstrap: average slots per item; orig should have 1 row/item."""
    o = {}
    for r in orig_rows:
        o.setdefault(tuple(r[k] for k in key), []).append(1.0 if r[metric] else 0.0)
    v = {}
    for r in var_rows:
        v.setdefault(tuple(r[k] for k in key), []).append(1.0 if r[metric] else 0.0)
    keys = [k for k in o if k in v]
    pairs = [(sum(o[k]) / len(o[k]), sum(v[k]) / len(v[k])) for k in keys]
    if not pairs:
        return None
    ob = sum(a for a, _ in pairs) / len(pairs)
    vb = sum(b for _, b in pairs) / len(pairs)
    d = vb - ob
    boots = []
    n = len(pairs)
    for _ in range(4000):
        s = [pairs[rng.randrange(n)] for _ in range(n)]
        boots.append(sum(b for _, b in s) / n - sum(a for a, _ in s) / n)
    boots.sort()
    lo = boots[int(0.025 * len(boots))]
    hi = boots[int(0.975 * len(boots)) - 1]
    # slot-level mean (unpaired across slots)
    return {'n_items': n, 'orig': r4(ob), 'var': r4(vb), 'delta': r4(d),
            'ci': [r4(lo), r4(hi)]}

def instr_stats(texts):
    n = len(texts)
    if not n:
        return {}
    wl = [len(t.split()) for t in texts]
    q = sum(1 for t in texts if re.search(r'["“\'‘].+?["”\'’]', t))
    cue = sum(1 for t in texts if re.search(r'\b(top|bottom|left|right|upper|lower|middle|center|centre|corner|red|blue|green|yellow|orange|purple|pink|grey|gray|black|white|brown|near|next to|beside|inside|above|below|under|between|first|second|third|last)\b', t, re.I))
    return {'n': n, 'mean_words': round(statistics.mean(wl), 2), 'quote_pct': round(100 * q / n, 1),
            'cue_pct': round(100 * cue / n, 1)}

def main():
    out = {}

    # ---------- 1. SS-Pro full action vs orig ----------
    sp_orig = load('/tmp/orig_style_drift_ssprofull_solfan.jsonl')
    sp_act = load(f'{ROOT}/style_drift/ssprofull_action_solfan.jsonl')
    out['ssprofull_action'] = {
        'gated': paired(sp_orig, sp_act, metric='ok'),
        'single': paired(sp_orig, sp_act, metric='ok1'),
    }
    sp_act_json = json.load(open(f'{ROOT}/style_drift/ssprofull_action_solfan.json'))['summary']['per_bench_style']['ssprofull']['action']
    out['ssprofull_action']['summary'] = {k: sp_act_json[k] for k in ['n','acc_single','acc_gated','zoomed_frac','zoom_rescue','zoom_broken']}
    out['ssprofull_orig_summary'] = {'single': 0.5376, 'gated': 0.5933, 'zoomed_frac': 0.434}  # from STYLE_DRIFT_SSPROFULL_SHORT.md

    # ---------- 2. PointerBench orig & variants ----------
    pb_orig = load('/tmp/orig_pointerbench_solfan.jsonl')
    pb_orig_by = {}
    for r in pb_orig:
        pb_orig_by.setdefault(r['bench'], []).append(r)
    pb_act = load(f'{ROOT}/pointerbench/pb_action_solfan.jsonl')
    pb_kt = load(f'{ROOT}/pointerbench/pb_keepterse_solfan.jsonl')
    pb_ks = load(f'{ROOT}/pointerbench/pb_keep_st_solfan.jsonl')

    def bench_rows(rows, b):
        return [r for r in rows if r['bench'] == b]

    res = {}
    res['pro_action'] = {'gated': paired(pb_orig_by['pointerbench-pro'], bench_rows(pb_act, 'pointerbench-pro'), metric='ok'),
                         'single': paired(pb_orig_by['pointerbench-pro'], bench_rows(pb_act, 'pointerbench-pro'), metric='ok1')}
    for b in ['pointerbench-pro', 'pointerbench-sheets', 'pointerbench-text']:
        res[f'{b}_keepterse'] = {
            'gated': paired(pb_orig_by[b], bench_rows(pb_kt, b), metric='ok'),
            'single': paired(pb_orig_by[b], bench_rows(pb_kt, b), metric='ok1'),
        }
    for b in ['pointerbench-sheets', 'pointerbench-text']:
        res[f'{b}_keep_st'] = {
            'gated': paired(pb_orig_by[b], bench_rows(pb_ks, b), metric='ok'),
            'single': paired(pb_orig_by[b], bench_rows(pb_ks, b), metric='ok1'),
        }
    out['pointerbench'] = res

    # ---------- 3. 5070a PB orig vs 5090 PB orig ----------
    d5070 = json.load(open(f'{ROOT}/pointerbench/pointerbench_solfan_5070a.json'))
    out['pb_5070a_origs'] = {}
    for b, bk in [('pro', 'pointerbench-pro'), ('sheets', 'pointerbench-sheets'), ('text', 'pointerbench-text')]:
        rows70 = {r['id']: r for r in d5070['results'][b]}
        rows50 = {r['id']: r for r in pb_orig_by[bk]}
        common = [k for k in rows70 if k in rows50]
        ok1_agree = sum(1 for k in common if bool(rows70[k]['ok1']) == bool(rows50[k]['ok1'])) / len(common)
        ok_agree = sum(1 for k in common if bool(rows70[k]['ok']) == bool(rows50[k]['ok'])) / len(common)
        out['pb_5070a_origs'][b] = {
            'n': len(common),
            '5070a_single': r4(sum(1 for k in common if rows70[k]['ok1']) / len(common)),
            '5090_single': r4(sum(1 for k in common if rows50[k]['ok1']) / len(common)),
            '5070a_gated': r4(sum(1 for k in common if rows70[k]['ok']) / len(common)),
            '5090_gated': r4(sum(1 for k in common if rows50[k]['ok']) / len(common)),
            'ok1_agree': r4(ok1_agree), 'ok_agree': r4(ok_agree),
        }

    # ---------- 4. UI-Venus PB single vs Solfan ----------
    uiv = load(f'{ROOT}/pointerbench/uiv_pb_single.jsonl')
    out['pb_uivenus_single'] = {}
    for bk in ['pointerbench-pro', 'pointerbench-sheets', 'pointerbench-text']:
        ur = [r for r in uiv if r['bench'] == bk]
        sr = pb_orig_by[bk]
        out['pb_uivenus_single'][bk] = {
            'n': len(ur),
            'uiv_single': r4(sum(1 for r in ur if r['ok1']) / len(ur)),
            'solfan_5090_single': r4(sum(1 for r in sr if r['ok1']) / len(sr)),
            'solfan_5070a_single': r4(d5070['summary']['subsets'][bk.split('-')[-1]]['acc_single']),
        }
    out['pb_uivenus_single']['overall'] = {
        'n': len(uiv),
        'uiv_single': r4(sum(1 for r in uiv if r['ok1']) / len(uiv)),
        'solfan_5090_single': r4(sum(1 for r in pb_orig if r['ok1']) / len(pb_orig)),
        'solfan_5070a_single': r4(d5070['summary']['overall']['acc_single']),
    }

    # ---------- 5. instruction stats ----------
    jobs_act = load(f'{ROOT}/style_drift/ssprofull_action_jobs_5090.jsonl')
    # gather generated instruction per variant: last turn user content
    def last_user(j):
        msgs = j.get('messages') or []
        for m in reversed(msgs):
            if m.get('role') == 'user':
                c = m.get('content')
                if isinstance(c, list):
                    c = ' '.join(x.get('text', '') for x in c if isinstance(x, dict))
                return c or ''
        return ''
    q_sspro = [last_user(j) for j in jobs_act if j.get('style') == 'action']
    # for jobs, the generated text isn't in jobs; jobs contain the prompt. Read generated jsonl instead.
    gen_sspro = load(f'{ROOT}/qwen4_synth/ssprofull_action_v1.jsonl')
    act_texts = []
    for r in gen_sspro:
        for v in (r.get('variants') or r.get('paraphrases') or []):
            act_texts.append(v if isinstance(v, str) else v.get('instruction', ''))
    pb_gen = load(f'{ROOT}/qwen4_synth/pbpro_action_v1.jsonl')
    pb_act_texts = []
    for r in pb_gen:
        for v in (r.get('variants') or r.get('paraphrases') or []):
            pb_act_texts.append(v if isinstance(v, str) else v.get('instruction', ''))
    out['instr_stats'] = {
        'ssprofull_action_qwen4': instr_stats(act_texts),
        'pbpro_action_qwen4': instr_stats(pb_act_texts),
        'ssprofull_orig': instr_stats([r['instruction'] for r in sp_orig]),
        'pbpro_orig': instr_stats([r['instruction'] for r in pb_orig_by['pointerbench-pro']]),
    }
    # HF action stats from variant annotations (if fields present)
    hf_texts = []
    for split in ['desktop', 'mobile', 'web']:
        p = f'{ROOT}/style_drift/ssv2_variants/{split}.json'
        if os.path.exists(p):
            d = json.load(open(p))
            rows = d if isinstance(d, list) else d.get('data') or d.get('annotations') or []
            for r in rows:
                if isinstance(r, dict):
                    t = r.get('action') or r.get('action_instruction')
                    if isinstance(t, str):
                        hf_texts.append(t)
    if hf_texts:
        out['instr_stats']['ssv2_hf_action'] = instr_stats(hf_texts)

    print(json.dumps(out, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()