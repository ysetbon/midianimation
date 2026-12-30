"""Set the level of a render: python master.py in.f32 out.wav (--peak 0.87 | --gain G | --lufs -14.4)
       [--limit 0.87] [--delay MS] [--end SECONDS] [--fade SECONDS]
A look-ahead limiter (5 ms, 80 ms release) holds the peaks at --limit. --delay moves the sound later
(negative: earlier). --lufs needs ffmpeg. Prints the gain used."""
import argparse, re, subprocess
import numpy as np
from scipy.io import wavfile
from scipy.ndimage import minimum_filter1d, uniform_filter1d

R = 48000
a = argparse.ArgumentParser(); a.add_argument('src'); a.add_argument('out')
for k, d in (('peak', None), ('gain', None), ('lufs', None), ('limit', .87), ('delay', 0), ('end', None), ('fade', 0)): a.add_argument('--' + k, type=float, default=d)
a = a.parse_args(); x = np.fromfile(a.src, '<f4').reshape(-1, 2).astype(np.float64)


def limit(y):
    need = np.minimum(1, a.limit / np.maximum(1e-9, np.abs(y).max(1))); n = int(.005 * R)
    g = minimum_filter1d(need, 2 * n + 1); k = np.exp(-1 / (.08 * R)); out = np.empty_like(g); v = 1.
    for i, q in enumerate(g): v = q if q < v else 1 - (1 - v) * k if 1 - (1 - v) * k < q else q; out[i] = v
    return y * uniform_filter1d(out, n)[:, None], 20 * np.log10(out.min()), (out < .99).mean()


def save(y): wavfile.write(a.out, R, y.astype(np.float32))
def lufs():
    e = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', a.out, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True).stderr
    return float(re.findall(r'I:\s+(-?[\d.]+) LUFS', e)[-1])


d = int(round(a.delay * R / 1000)); x = np.pad(x, ((d, 0), (0, 0))) if d > 0 else x[-d:]
if a.end: n = int(round(a.end * R)); x = np.pad(x, ((0, max(0, n - len(x))), (0, 0)))[:n]
if a.fade: n = int(a.fade * R); x[-n:] *= (np.cos(np.linspace(0, np.pi, n)) / 2 + .5)[:, None]
g = a.gain or (a.peak or .87) / np.abs(x).max()
for _ in range(4 if a.lufs is not None else 1):
    y, most, part = limit(x * g); save(y)
    if a.lufs is None: break
    g *= 10 ** ((a.lufs - lufs()) / 20)
print(f'gain {g:.4f}  loudness {lufs():.1f} LUFS  peak {np.abs(y).max():.3f}  limiter at most {most:.1f} dB, working {part * 100:.1f}% of the time')
