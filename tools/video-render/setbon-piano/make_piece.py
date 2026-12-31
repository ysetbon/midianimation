"""Turn an etude MIDI + its hands file into a piece for Setbon's Piano, version 3.

    python make_piece.py midi/17_ethude1_27.mid hands/17_ethude1_27.json out_dir/etude1

Writes <out>.json       {notes, pedal, soft, release} for the picture (keys, hammers, hands)
       <out>-play.json  the event list the piano engine plays (see render.js)

A note is [on, key up, damped, pitch, force, hand(1=R), finger 1-5, touch 0-7, press time, release].
Times are the video's seconds (AUDIO_SYNC 1.142857:-0.001 at 120 BPM), so the sound fits the final
video from 0:00. Force, timing, pedal and hands are the user's; finger, touch, press time and
release are worked out here with the rules measured from the pieces already on the piano.
"""
import collections, itertools, json, math, sys

SCALE, SHIFT = .5 * 1.142857, -.001
STRUCK = [.08, .4, .85, .5, .9, .3, .65, .4]
PRESS = [.0132, .0110, .0092, .01064, .0088, .0117, .0098, .0111]   # press time at full force, per touch
FEEL = [0, .519, 1.107, .643, 1.170, .390, .845, .519]              # finger noise at full force
RELEASE = [50, 62, 92, 74, 80, 66, 84, 84]
BLACK = {1, 3, 6, 8, 10}


def read_midi(path):
    import mido
    m = mido.MidiFile(path); notes, ped, seq = [], [], 0
    sec = lambda t: t / m.ticks_per_beat * SCALE + SHIFT
    for tr in m.tracks:
        t, op = 0, collections.defaultdict(list)
        for e in tr:
            t += e.time
            if e.type == 'control_change' and e.control == 64: ped.append((sec(t), e.value / 127))
            elif e.type == 'note_on' and e.velocity: op[e.note].append((t, e.velocity))
            elif e.type in ('note_on', 'note_off') and op[e.note]:
                a, v = op[e.note].pop(0); notes.append((a, sec(a), sec(t), e.note, v))
    out = []
    for t, v in ped:                      # several values on one tick: the last one counts
        if out and abs(out[-1][0] - t) < 1e-6: out[-1] = (t, v)
        else: out.append((t, v))
    ped = [p for i, p in enumerate(out) if i == 0 or abs(p[1] - out[i - 1][1]) > .004]
    return sorted(notes), ped


# ---- fingers: the cheapest way through one hand's part (dynamic programming over chords)
REST = [0, 2.2, 4, 5.8, 7.8]              # where the five fingers rest, in semitones from the thumb
WIDE = {(0, 1): (-3, 10), (0, 2): (-2, 12), (0, 3): (-1, 14), (0, 4): (4, 16), (1, 2): (1, 5), (1, 3): (2, 8), (1, 4): (3, 11), (2, 3): (1, 5), (2, 4): (2, 8), (3, 4): (1, 6)}


def groups(L, win=.035):
    out = []
    for n in L:
        if out and n[0] - out[-1][0][0] < win and len(out[-1]) < 5: out[-1].append(n)
        else: out.append([n])
    return [sorted(g, key=lambda n: n[3]) for g in out]


def hand_cost(pitches, fs):
    """pitches and fingers from the thumb side outwards"""
    c = 0
    for i, (p, f) in enumerate(zip(pitches, fs)):
        blk = abs(p) % 12
        if f == 0 and blk in BLACK: c += 1.2
        if f == 4 and blk in BLACK: c += .5
        c += (0, 0, 0, .35, .25)[f]
        if i:
            lo, hi = WIDE[(fs[i - 1], f)]; d = abs(p - pitches[i - 1]); r = REST[f] - REST[fs[i - 1]]
            lo = max(lo, 1); c += .25 * abs(d - r) + (6 * (d - hi) if d > hi else 0) + (4 * (lo - d) if d < lo else 0)
    return c


def fingers(L, right):
    G = groups(L); s = 1 if right else -1; states = []
    for g in G:
        k = len(g); ps = [n[3] for n in g] if right else [n[3] for n in g][::-1]
        opts = []
        for fs in itertools.combinations(range(5), k):
            pos = sum(s * p - REST[f] for p, f in zip(ps, fs)) / k          # where the thumb would rest
            opts.append((fs, ps, pos, hand_cost(ps, fs)))
        states.append(opts)
    best = [(o[3], -1) for o in states[0]]; back = [best]
    for i in range(1, len(G)):
        gap = max(.03, G[i][0][0] - G[i - 1][0][0]); cur = []
        held = [(n[3], n[1]) for n in G[i - 1]]
        for fs, ps, pos, own in states[i]:
            m = (1e9, 0)
            for j, (fs0, ps0, pos0, _) in enumerate(states[i - 1]):
                move = abs(pos - pos0); c = own + .55 * move / (1 + 1.4 * max(0, gap - .12))
                for f, p in zip(fs, ps):
                    for f0, p0 in zip(fs0, ps0):
                        d = s * (p - p0)
                        if f == f0 and p != p0: c += 3.5 if gap < .5 else 1.2             # one finger, two keys
                        if p == p0 and f != f0: c += .6 if gap > .14 else -.2             # change on fast repeats
                        if f != f0 and d and (d > 0) != (f > f0):                          # crossing
                            c += 1.0 if (f == 0 or f0 == 0) and abs(d) <= 4 else 5
                            if f == 0 and abs(p) % 12 in BLACK: c += 1.5
                c += back[-1][j][0]
                if c < m[0]: m = (c, j)
            cur.append(m)
        back.append(cur)
    j = min(range(len(back[-1])), key=lambda k: back[-1][k][0]); res = {}
    for i in range(len(G) - 1, -1, -1):
        fs, ps = states[i][j][:2]; left = list(G[i]) if right else list(G[i])[::-1]
        for n, f in zip(left, fs): res[id(n)] = f + 1
        j = back[i][j][1]
    return res


def touches(L, pedal_at):
    """what the finger does, from the notes around it in the same hand"""
    G = groups(L); where = {id(n): i for i, g in enumerate(G) for n in g}; last, out = {}, {}
    for n in L:
        i = where[id(n)]; g = G[i]; nxt = G[i + 1][0][0] if i + 1 < len(G) else 1e9; prev = G[i - 1] if i else None
        dur, gap = n[1] - n[0], nxt - n[0]; since = n[0] - prev[0][0] if prev else 9; again = n[0] - last.get(n[3], -9)
        leap = min(abs(n[3] - q[3]) for q in prev) if prev else 0
        if again < .22 and any(q[3] == n[3] for q in prev or []) and gap > .13: k = 6
        elif leap > 10 and since < .42: k = 4
        elif len(g) >= 3: k = 5
        elif gap <= .13 or (since <= .13 and n[1] < nxt): k = 3
        elif n[1] >= nxt - .01: k = 0
        elif pedal_at(n[1] + .01) > .31: k = 7 if dur <= .12 else 1
        else: k = 2 if dur < .16 else 1
        out[id(n)] = k; last[n[3]] = n[0]
    return out


def damped(t, ped):
    v = 0; ts = [p for p in ped]
    for a, b in ts:
        if a <= t: v = b
        elif v <= .4: return t
        elif b <= .4: return a
    return t if v <= .4 else t + 6


def build(notes, ped):
    """notes: [on, off, None, pitch, force, hand]"""
    def pedal_at(t):
        v = 0
        for a, b in ped:
            if a > t: break
            v = b
        return v
    seen = {}
    for n in sorted(notes, key=lambda n: -n[0]):            # a key must come up before it is played again
        if n[3] in seen: n[1] = min(n[1], seen[n[3]] - .03)
        n[1] = max(n[1], n[0] + .03); seen[n[3]] = n[0]
    F, K = {}, {}
    for h in (0, 1):
        L = [n for n in notes if n[5] == h]
        if L: F.update(fingers(L, h == 1)); K.update(touches(L, pedal_at))
    pic, ev = [], []
    for n in notes:
        on, off, _, p, v, h = n; k, f = K[id(n)], F[id(n)]; u = (v / 127) ** 1.6
        tt = min(.041 if k == 5 else .32, PRESS[k] / u)
        pic.append([round(on, 3), round(off, 3), round(max(off, damped(off, ped)), 3), p, v, h, f, k, round(tt, 3), RELEASE[k]])
        if FEEL[k]: ev.append([round(on - tt, 4), 1, p, round(FEEL[k] * u, 3)])
        ev += [[round(on, 4), 4, p, v], [round(off, 4), 0, p, RELEASE[k]]]
    ev += [[round(t, 4), 2, 0, round(v, 3)] for t, v in ped]
    ev.sort(key=lambda e: (e[0], {0: 0, 2: 1, 1: 2, 4: 3}[e[1]]))
    return {'notes': pic, 'pedal': [[round(t, 3), round(v, 3)] for t, v in ped], 'soft': [], 'release': False}, ev


if __name__ == '__main__':
    midi, hands, out = sys.argv[1:4]
    raw, ped = read_midi(midi); ped = [p for p in ped if p[0] < raw[-1][2] + 4]; H = json.load(open(hands))['hands']
    notes = [[on, off, None, p, v, 1 if H[f'{t}:{p}'] == 'R' else 0] for t, on, off, p, v in raw]
    pic, ev = build(notes, ped)
    json.dump(pic, open(out + '.json', 'w'), separators=(',', ':')); json.dump(ev, open(out + '-play.json', 'w'), separators=(',', ':'))
    print(len(notes), 'notes', len(ped), 'pedal moves; touches', dict(sorted(collections.Counter(n[7] for n in pic['notes']).items())), 'last key up', max(n[1] for n in pic['notes']))
