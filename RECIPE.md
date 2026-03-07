# Lime Bike Alarm — Synthesis Recipe

One cycle = **443 ms**. The full alarm is this cycle tiled repeatedly.

---

## Cycle structure

```
0 ms                    443 ms
├─── silence (35 ms)
│
├─── PULSE 1 ──────────────────────── (255 ms)
│
│                       290 ms
│                       ├─── PULSE 2 ──── (153 ms)
│
└────────────────────────────────────┘
```

Two pulses per cycle. Pulse 1 is full amplitude. Pulse 2 is 45% amplitude (an echo/shadow of the first).

---

## The tone — multi-mode resonance model

The recording shows multiple closely-spaced spectral peaks with gaussian amplitude rolloff. The source of this structure is unknown — it could be a physical transducer resonating, or a pre-recorded sample played back by the device's audio system. We model 8 of these spectral modes simultaneously, whatever their origin.

**Base frequencies** (from spectral analysis of the original recording):

| Mode | Offset from base note | Relative amplitude |
|------|-----------------------|--------------------|
| 1    | −16 Hz                | 1.000              |
| 2    | −11 Hz                | 0.754              |
| 3    |  −6 Hz                | 0.325              |
| 4    |  −1 Hz                | 0.080              |
| 5    |  +7 Hz                | 0.011              |
| 6    | +12 Hz                | 0.001              |
| 7    | +19 Hz                | 0.000              |
| 8    | +28 Hz                | 0.000              |

Amplitudes follow a **gaussian rolloff** — the first mode is loudest, the rest fall off naturally. All 8 modes play simultaneously and sum together, producing the characteristic dense, slightly "shimmering" quality.

---

## Arpeggio — the two pitches

The tone does not sit on a single frequency. It **alternates between two detected spectral clusters**:

- **High note**: 2726 Hz
- **Low note**: 2631 Hz
- Separation: ~95 Hz (~60 cents, just under a semitone)

This alternation is what gives the alarm its restless, arpeggiated character.

---

## Swing — irregular step timing

The alternation between high and low is **not metronomic**. Steps follow an irregular 4-step cycle:

```
40 ms → 25 ms → 35 ms → 20 ms → repeat
```

This gives the rhythm a slight organic lilt — each "note" of the arpeggio lasts a different amount of time, loosely resembling a dotted/swung feel.

At each step boundary, a **4 ms cosine crossfade** smooths the transition so steps blend rather than click.

---

## Amplitude envelope (per pulse)

Each pulse has the same envelope shape:

1. **Attack**: 5 ms exponential ramp — fast rise that rounds off naturally at the top (not a linear ramp, not a symmetric S-curve)
2. **Decay**: exponential fall with a half-life of ~42% of the pulse duration — starts loud, decays continuously, never flat

The result: the pulse hits quickly but not percussively, then rings down like a struck plate.

---

## Post-processing (applied to the full cycle)

1. **Normalise** to peak = 1.0
2. **Soft clip** via `tanh` — gently rounds any transient peaks; prevents hard clipping and speaker pops
3. **5 ms fade-out** at the end of the cycle — ensures a clean silence→silence seam when the cycle loops
4. **Low-pass filter** at 3500 Hz (4th-order Butterworth) — rolls off upper harmonics, gives the tone a slightly "sanded", rounded character matching the original recording

---

## Echo chamber (applied after tiling)

Three parallel delay lines mixed in at 8% wet:

| Delay | Decay coefficient |
|-------|-------------------|
| 23 ms | 0.55              |
| 37 ms | 0.38              |
| 53 ms | 0.25              |

Prime-number delays avoid metallic comb-filter resonances. Each reflection decays independently. The result is a subtle spatial bloom — not a distinct echo, just a slight sense of room.

---

## Output

- Sample rate: **48 000 Hz**
- Bit depth: **24-bit PCM**
- Level: **−6 dBFS** (gain = 0.50)
- For the 60-second render: **135 cycles** (59.805 s), with a **5-second equal-power fade-out** (`cos²` curve) beginning at 54.8 s
