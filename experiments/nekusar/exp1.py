import json, time, multiprocessing as mp
from runner import *
if __name__ == '__main__':
    pool = mp.Pool(2)
    out = {}
    t = time.time()
    N = 4000
    for m in ['goldfish', 'flat', 'archenemy']:
        P = dict(BASE); P['mode'] = m
        out['base_' + m] = summarize(simulate(MAIN, P, N, pool=pool))
    P = dict(BASE); P['mode'] = 'archenemy'; P['p_removal'] *= 2; P['p_counter'] *= 2; P['p_wipe'] *= 2
    out['base_heavy'] = summarize(simulate(MAIN, P, N, pool=pool))
    for m in ['goldfish', 'archenemy']:
        for pol in ['asap', 'protected', 'wheel_in_hand', 'same_turn', 'turn5']:
            P = dict(BASE); P['mode'] = m; P['nek_policy'] = pol
            s = summarize(simulate(MAIN, P, 3000, pool=pool))
            out[f'pol_{m}_{pol}'] = {k: s[k] for k in ('win', 'mean_turn', 'median_turn', 'by', 'reasons', 'nek_first_mean', 'nek_casts', 'removed_per_game')}
        for wm in [3, 6, 9, 15, 25]:
            P = dict(BASE); P['mode'] = m; P['wheel_min'] = wm
            out[f'wm_{m}_{wm}'] = summarize(simulate(MAIN, P, 3000, pool=pool), slim=True)
    for hu in [True, False]:
        P = dict(BASE); P['mode'] = 'archenemy'; P['hold_up'] = hu
        out[f'hold_{hu}'] = summarize(simulate(MAIN, P, 3000, pool=pool), slim=True)
    json.dump(out, open('exp1.json', 'w'), indent=1, default=str)
    print('done', time.time() - t)
