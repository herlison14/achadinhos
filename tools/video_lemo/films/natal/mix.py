"""Score + foley for the Reel, driven by out/events.json (the same timeline as the picture).
Everything is synthesised (numpy): no sample library, no voice. 120 BPM, A major, beat 0 at 1.5 s."""
import sys, os, json
import numpy as np, soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.environ.get('LIB') or os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(LIB, 'core', 'audio'))
import sfx
from sfx import SR, add, t_, env_exp, lp, hp, bp, noise, norm, limit, compress

E = json.load(open(os.path.join(HERE, 'events.json')))
DUR, EV = E['dur'], E['ev']
N = int((DUR + 1.5) * SR)
MUS = np.zeros((N, 2)); FX = np.zeros((N, 2))
BEAT, T0 = .5, 2.5
SIL_B = DUR - 3.0; SIL_A = SIL_B - .5     # the silence before the end card (EV 'silence' in index.html: END - .5 .. END)
rng = np.random.default_rng(11)

# ---------- voices ----------
def bell(f, d=1.4, v=1.0):
    tt = t_(d)
    x = sum(a * np.sin(2 * np.pi * f * m * tt) * np.exp(-tt / (tau)) for m, a, tau in [(1, 1, .5), (2.76, .35, .25), (5.4, .15, .12), (.5, .3, .7)])
    return norm(x) * v
def kick():
    d = .30; tt = t_(d); f = 48 + 100 * np.exp(-tt / .035)
    return norm(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / .11) + hp(noise(d), 2500) * np.exp(-tt / .003) * .25)
def snare():
    d = .2; tt = t_(d)
    return norm(bp(noise(d), 1800, 7500) * np.exp(-tt / .06) + np.sin(2 * np.pi * 190 * tt) * np.exp(-tt / .05) * .5)
def hat(v=1.0):
    d = .06; return norm(hp(noise(d), 7000) * np.exp(-t_(d) / .012)) * v
def pluck(f, d=.45):
    tt = t_(d); x = sum(np.sin(2 * np.pi * k * f * tt) / k * np.exp(-tt / (.22 / k ** .55)) for k in range(1, 8))
    x += np.sin(2 * np.pi * f * tt) * np.exp(-tt / .25) * .8   # strong fundamental so it speaks on a phone
    return norm(lp(x, 2400)) * np.minimum(1, tt / .004)
def violin(f, d=.16):
    tt = t_(d); x = sum(np.sin(2 * np.pi * k * f * tt) / k for k in range(1, 14))
    return norm(bp(x, 500, 5200)) * np.minimum(1, tt / .012) * np.exp(-tt / .09)
def sleigh(v=1.0, d=.20):
    tt = t_(d); x = sum(np.sin(2 * np.pi * f * tt + i * 1.3) for i, f in enumerate([3150., 4020., 5110., 6320., 7400.])) * .3
    x = x + hp(noise(d), 4500) * .8
    return norm(x) * np.exp(-tt / .055) * np.minimum(1, tt / .002) * v
def pad(fs, d=1.8):
    tt = t_(d); x = sum(np.sin(2 * np.pi * f * tt) + .4 * np.sin(2 * np.pi * 2 * f * tt) for f in fs)
    return norm(lp(x, 1800)) * np.minimum(1, tt / .05) * np.exp(-tt / (d * .6))

# ---------- score ----------
PROG = [0, 0, 1, 0]                                   # A  A  E  A (one chord per bar)
ROOT = [110., 164.81]
FIFTH = [164.81, 246.94]
ARP = [(220., 329.63, 440.), (329.63, 493.88, 659.25)]
# melody (public-domain tune of 1857), in A major: offsets in beats, note, length in beats
C5s, E5, A4, B4 = 554.37, 659.25, 440., 493.88
MEL = [[(0, C5s), (1, C5s), (2, C5s)], [(0, C5s), (1, C5s), (2, C5s)], [(0, C5s), (1, E5), (2, A4), (3.5, B4)], [(0, C5s)]]
nb = int((DUR - T0) / BEAT) + 1
for b in range(nb):
    t = T0 + b * BEAT
    if SIL_A - 1e-6 <= t < SIL_B - 1e-6 or t >= DUR: continue
    bar, k = divmod(b, 4); ch = PROG[bar % 4]
    recap = False
    # drums: kick on 1 and 3, snare on 2 and 4, eighth hats
    if k in (0, 2): add(MUS, kick(), t, .72)
    if k in (1, 3): add(MUS, snare(), t, .55 if recap else .7)
    add(MUS, hat(.35), t, .35); add(MUS, hat(.2), t + BEAT / 2, .35)
    # sleigh bells: shaken on every eighth with a ghost sixteenth
    add(MUS, sleigh(1.0), t, .30, -.15); add(MUS, sleigh(.55), t + BEAT / 2, .30, .15)
    if k in (0, 2): add(MUS, sleigh(.4), t + BEAT * .75, .30, 0)
    # the tune on a glockenspiel-like bell, one phrase every four bars
    if k == 0:
        for off, f in MEL[bar % 4]: add(MUS, bell(f, 1.2), t + off * BEAT, .42, 0)
    # pizzicato bass: root on the beat, root (or the fifth on beats 2 and 4) on the off-beat
    add(MUS, pluck(ROOT[ch], .4), t, .55)
    add(MUS, pluck(FIFTH[ch] if k % 2 == 1 else ROOT[ch], .35), t + BEAT / 2, .42)
    # spiccato violins: root-fifth-octave eighths, from bar 2 on, thinned in the recap
    if t >= T0 + 4 * BEAT and not recap:
        a = ARP[ch]; add(MUS, violin(a[0]), t, .32, -.2); add(MUS, violin(a[1]), t + BEAT / 2, .32, .2)
        if k in (1, 3): add(MUS, violin(a[2]), t + BEAT / 4, .25, 0)
    # quiet 16th saw pulse, low-passed
    for q in range(4):
        d = .07; tt = t_(d); f = ROOT[ch] * 2
        add(MUS, lp(np.sign(np.sin(2 * np.pi * f * tt)) * np.exp(-tt / .04), 900) * .35, t + q * BEAT / 4, .35)
# the end-card lift: A major chord, tutti
chord = pad([220., 277.18, 329.63, 440.], 2.4)
add(MUS, chord, SIL_B, .6); add(MUS, kick(), SIL_B, 1.0); add(MUS, pluck(55., .8), SIL_B, .8)
# music gain: out for one beat before the end card, with 30 ms ramps
g = np.ones(N); ia, ib = int(SIL_A * SR), int(SIL_B * SR); g[ia:ib] = 0
rmp = int(.03 * SR); g[ia - rmp:ia] = np.linspace(1, 0, rmp)
MUS *= g[:, None]
# duck the music slightly under the foley hits is skipped: there is no voice in this test

# ---------- foley from the events ----------
PENT = [880., 987.77, 1108.73, 1318.51, 1479.98]
for e in EV:
    t, ty, k = e['t'], e['type'], e.get('k', 0)
    if ty == 'slash': add(FX, sfx.whoosh(.14, .6), t, .5)
    elif ty == 'slam': add(FX, sfx.thump(1.0, 52), t, 1.0); add(FX, sfx.crash(.7), t, .45); add(FX, bell(220., 1.2), t, .5)
    elif ty == 'letter': add(FX, sfx.click(1.15 + .06 * k, .5), t, .5, (k - 5) / 12)
    elif ty == 'glint': add(FX, hp(sfx.whoosh(.3, .25), 2500), t, .5)
    elif ty == 'fly': add(FX, sfx.whoosh(.4, .8), t, .5)
    elif ty == 'wipe': add(FX, sfx.whoosh(.35, 1.0), t, .55); add(FX, sfx.thump(.9, 80), t + .15, .55)
    elif ty == 'row': add(FX, bell(PENT[k % 5], 1.0, .8), t, .42, (k - 2) / 6)
    elif ty == 'tab': add(FX, sfx.click(.9, .6), t, .45)
    elif ty == 'flap': add(FX, sfx.click(1.5 + .05 * k + rng.random() * .1, .7), t, .5, (k - 3) / 8)
    elif ty == 'stamp': add(FX, sfx.thump(1.0, 62), t, .9); add(FX, sfx.clack(.9, .9), t, .75)
    elif ty == 'chip': add(FX, sfx.pop(.8), t, .45)
    elif ty == 'tick': add(FX, sfx.click(1.8, .5), t, .45); add(FX, bell([1318.51, 1479.98, 1760., 2217.46, 2637.02][k % 5], .8, .8), t, .35)
    elif ty == 'endhit': add(FX, sfx.crash(.9), t, .7); add(FX, sfx.thump(1.0, 48), t, 1.0); add(FX, bell(440., 2.0), t, .6)
    elif ty == 'cta': add(FX, bell(1760., 1.0), t, .5); add(FX, sfx.pop(.7), t, .35)
    elif ty == 'bounce': add(FX, sfx.click(.8, .6), t, .3)

# ---------- master: pre-limit near -4 dBFS so mux.sh meets the true-peak target ----------
mix = MUS * .62 + FX * 1.0
mix = np.stack([limit(compress(mix[:, c], .5, 2.5), .62) for c in (0, 1)], axis=1)
mix = mix[:int(DUR * SR)]
mix *= .6 / max(1e-9, np.abs(mix).max())
os.makedirs(os.path.join(HERE, 'out'), exist_ok=True)
sf.write(os.path.join(HERE, 'out', 'mix.wav'), mix.astype(np.float32), SR, subtype='FLOAT')
print('mix.wav', round(len(mix) / SR, 2), 's, peak', round(float(np.abs(mix).max()), 3))
