#!/usr/bin/env python3
"""
generate.py — Lime bike theft alarm synthesizer

Unified CLI generator for all output formats.
All synthesis parameters are baked in as defaults.

Usage:
    python generate.py                              # 60s WAV with timestamp
    python generate.py --format all --duration 60 --out assets/lime_alarm
    python generate.py --format mp3 --fade 1.2
"""

import argparse
import subprocess
from datetime import datetime
from pathlib import Path

import numpy as np
import scipy.signal
import soundfile as sf

# ---------------------------------------------------------------------------
# Default synthesis parameters (I8 model)
# ---------------------------------------------------------------------------

DEFAULTS = dict(
    sr         = 48000,
    gain       = 0.50,
    period_ms  = 443.0,
    f_high     = 2726.0,
    f_low      = 2631.0,
    echo_wet   = 0.08,
    lp_hz      = 3500.0,
    duration   = 60.0,
    fade       = 0.0,
)

# Fixed structural parameters (not CLI-exposed; part of the model definition)
T1          = 0.035        # pulse 1 onset within cycle (s)
T2          = 0.290        # pulse 2 onset within cycle (s)
ARP_STEP    = [0.040, 0.025, 0.035, 0.020]   # irregular swing steps (s)
XFADE_MS    = 4.0          # crossfade at step boundaries (ms)
MODES       = [-16, -11, -6, -1, 7, 12, 19, 28]  # spectral mode offsets (Hz)

# Precompute gaussian amplitude rolloff for the 8 modes
_k    = np.arange(len(MODES))
_AMPS = np.exp(-0.5 * (_k / (len(MODES) / 3)) ** 2)
_AMPS /= _AMPS.max()


# ---------------------------------------------------------------------------
# Synthesis engine
# ---------------------------------------------------------------------------

def make_env(n, sr, attack_ms=5.0, half_life_frac=0.42):
    atk = max(int(attack_ms / 1000 * sr), 2)
    atk = min(atk, n // 4)
    t_atk = np.arange(atk) / atk
    ramp = (1 - np.exp(-5.0 * t_atk)) / (1 - np.exp(-5.0))
    tau = -np.log(0.5) / (half_life_frac * n)
    decay = np.exp(-tau * np.arange(n))
    env = decay.copy()
    env[:atk] *= ramp
    env /= max(env.max(), 1e-9)
    return env


def arp_signal(dur_s, sr, f_high, f_low):
    n_total = int(dur_s * sr)
    sig = np.zeros(n_total)
    cf = int(XFADE_MS / 1000 * sr)
    notes = [f_high, f_low]
    step_idx = note_idx = i = 0
    while i < n_total:
        step_s = ARP_STEP[step_idx % len(ARP_STEP)]
        step_n = int(step_s * sr)
        chunk_len = min(step_n, n_total - i)
        t = np.arange(chunk_len) / sr
        f_base = notes[note_idx % 2]
        chunk = sum(
            amp * np.sin(2 * np.pi * (f_base + off) * t)
            for off, amp in zip(MODES, _AMPS)
        )
        if cf > 0 and chunk_len > 2 * cf:
            chunk[:cf]  *= 0.5 * (1 - np.cos(np.pi * np.arange(cf) / cf))
            chunk[-cf:] *= 0.5 * (1 + np.cos(np.pi * np.arange(cf) / cf))
        sig[i:i + chunk_len] += chunk
        i += step_n
        step_idx += 1
        note_idx += 1
    sig /= max(np.abs(sig).max(), 1e-9)
    return sig


def pulse(dur_s, sr, f_high, f_low, amplitude=1.0):
    env = make_env(int(dur_s * sr), sr)
    raw = arp_signal(dur_s, sr, f_high, f_low)
    return raw * env * amplitude


def build_cycle(sr, period_s, f_high, f_low, lp_hz):
    p1 = T2 - T1
    p2 = period_s - T2
    cycle_n = int(period_s * sr)
    cycle = np.zeros(cycle_n)

    def place(buf, audio, offset_s):
        i = int(offset_s * sr)
        end = min(i + len(audio), len(buf))
        buf[i:end] += audio[:end - i]

    place(cycle, pulse(p1, sr, f_high, f_low, 1.00), T1)
    place(cycle, pulse(p2, sr, f_high, f_low, 0.45), T2)

    # Normalise + soft-clip + boundary fade
    peak = np.max(np.abs(cycle))
    if peak > 0:
        cycle /= peak
    cycle = np.tanh(cycle * 1.5) / np.tanh(1.5)
    fade_n = int(0.005 * sr)
    cycle[-fade_n:] *= np.linspace(1, 0, fade_n)

    # Low-pass filter
    sos = scipy.signal.butter(4, lp_hz / (sr / 2), btype="low", output="sos")
    cycle = scipy.signal.sosfiltfilt(sos, cycle)
    return cycle


def echo_chamber(signal, sr, echo_wet):
    out = signal.copy().astype(np.float64)
    for d_ms, decay in [(23, 0.55), (37, 0.38), (53, 0.25)]:
        d = int(d_ms * sr / 1000)
        echo = np.zeros(len(signal))
        echo[d:] = signal[:len(signal) - d] * decay
        out += echo_wet * echo
    return out


def synthesize(duration_s, sr, period_ms, f_high, f_low, echo_wet, lp_hz, gain, fade_s=0.0):
    period_s = period_ms / 1000.0
    cycle = build_cycle(sr, period_s, f_high, f_low, lp_hz)

    n_cycles = round(duration_s / period_s)
    actual_s = n_cycles * period_s
    print(f"  Cycles: {n_cycles} x {period_ms:.0f} ms = {actual_s:.3f}s")

    audio = np.tile(cycle, n_cycles)
    audio = echo_chamber(audio, sr, echo_wet)

    if fade_s > 0:
        fade_n = int(fade_s * sr)
        x = np.linspace(0, 1, fade_n)
        audio[-fade_n:] *= np.cos(x * np.pi / 2) ** 2
        print(f"  Fade-out: {fade_s}s equal-power")

    audio *= gain
    return audio


# ---------------------------------------------------------------------------
# Format renderers
# ---------------------------------------------------------------------------

def render_wav(audio, sr, path):
    sf.write(str(path), audio, sr, subtype="PCM_24")
    print(f"  WAV: {path}")


def render_mp3(audio, sr, path, duration_s, fade_s, gain, period_ms, f_high, f_low, echo_wet, lp_hz):
    target = min(15.0, duration_s)
    a = synthesize(target, sr, period_ms, f_high, f_low, echo_wet, lp_hz, gain, fade_s if fade_s > 0 else 1.2)
    wav_tmp = path.with_suffix(".tmp.wav")
    sf.write(str(wav_tmp), a, sr, subtype="PCM_24")
    cmd = [
        "ffmpeg", "-y", "-i", str(wav_tmp),
        "-c:a", "libmp3lame", "-b:a", "320k",
        "-id3v2_version", "3",
        "-metadata", "title=Lime Bike Theft Alarm",
        "-metadata", "artist=Synthetic",
        str(path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    wav_tmp.unlink(missing_ok=True)
    if result.returncode == 0:
        print(f"  MP3: {path}")
    else:
        print("  ffmpeg MP3 conversion failed:")
        print(result.stderr[-600:])


def render_m4r(audio, sr, path, duration_s, fade_s, gain, period_ms, f_high, f_low, echo_wet, lp_hz):
    target = min(29.0, duration_s)
    a = synthesize(target, sr, period_ms, f_high, f_low, echo_wet, lp_hz, gain, fade_s if fade_s > 0 else 2.5)
    wav_tmp = path.with_suffix(".tmp.wav")
    sf.write(str(wav_tmp), a, sr, subtype="PCM_24")
    cmd = [
        "ffmpeg", "-y", "-i", str(wav_tmp),
        "-c:a", "aac", "-b:a", "256k",
        "-f", "mp4",
        str(path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    wav_tmp.unlink(missing_ok=True)
    if result.returncode == 0:
        print(f"  M4R: {path}")
    else:
        print("  ffmpeg M4R conversion failed:")
        print(result.stderr[-600:])


def render_ogg(audio, sr, path, duration_s, fade_s, gain, period_ms, f_high, f_low, echo_wet, lp_hz):
    target = min(30.0, duration_s)
    a = synthesize(target, sr, period_ms, f_high, f_low, echo_wet, lp_hz, gain, fade_s if fade_s > 0 else 2.5)
    wav_tmp = path.with_suffix(".tmp.wav")
    sf.write(str(wav_tmp), a, sr, subtype="PCM_24")
    cmd = [
        "ffmpeg", "-y", "-i", str(wav_tmp),
        "-c:a", "libopus", "-b:a", "128k",
        str(path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    wav_tmp.unlink(missing_ok=True)
    if result.returncode == 0:
        print(f"  OGG: {path}")
    else:
        print("  ffmpeg OGG conversion failed:")
        print(result.stderr[-600:])


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args():
    p = argparse.ArgumentParser(
        description="Lime bike theft alarm synthesizer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python generate.py
  python generate.py --format all --duration 60 --out assets/lime_alarm
  python generate.py --format mp3 --fade 1.2
  python generate.py --f-high 2750 --f-low 2650 --out custom
        """,
    )
    p.add_argument("--duration",   type=float, default=DEFAULTS["duration"],   metavar="S",   help="Output length in seconds (default: 60)")
    p.add_argument("--format",     choices=["wav", "mp3", "m4r", "ogg", "all"], default="wav",  help="Output format (default: wav)")
    p.add_argument("--out",        default=None,   metavar="PATH", help="Output file base name (default: auto-timestamped)")
    p.add_argument("--timestamp",    action="store_true",                       help="Append timestamp suffix to output filename when --out is set")
    p.add_argument("--gain",       type=float, default=DEFAULTS["gain"],        metavar="G",   help="Output gain 0-1 (default: 0.50)")
    p.add_argument("--fade",       type=float, default=DEFAULTS["fade"],        metavar="S",   help="Fade-out length in seconds, 0=none (default: 0)")
    p.add_argument("--period-ms",  type=float, default=DEFAULTS["period_ms"],  metavar="MS",  help="Full cycle length in ms (default: 443)")
    p.add_argument("--f-high",     type=float, default=DEFAULTS["f_high"],     metavar="HZ",  help="High arpeggio note in Hz (default: 2726)")
    p.add_argument("--f-low",      type=float, default=DEFAULTS["f_low"],      metavar="HZ",  help="Low arpeggio note in Hz (default: 2631)")
    p.add_argument("--echo-wet",   type=float, default=DEFAULTS["echo_wet"],   metavar="W",   help="Echo chamber wet mix 0-1 (default: 0.08)")
    p.add_argument("--lp-hz",      type=float, default=DEFAULTS["lp_hz"],      metavar="HZ",  help="Low-pass cutoff in Hz (default: 3500)")
    return p.parse_args()


def main():
    args = parse_args()

    sr = DEFAULTS["sr"]

    # Build output base path
    if args.out:
        base = Path(args.out)
        if args.timestamp:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            base = base.parent / f"{base.name}_{ts}"
    else:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        base = Path(f"lime_alarm_{ts}")

    # Synthesize the WAV master (used directly for wav format)
    print(f"\nSynthesizing ({args.duration}s, {args.format})...")
    audio = synthesize(
        args.duration, sr, args.period_ms,
        args.f_high, args.f_low,
        args.echo_wet, args.lp_hz,
        args.gain, args.fade,
    )

    formats = ["wav", "mp3", "m4r", "ogg"] if args.format == "all" else [args.format]

    for fmt in formats:
        path = base.with_suffix(f".{fmt}")
        if fmt == "wav":
            render_wav(audio, sr, path)
        elif fmt == "mp3":
            render_mp3(audio, sr, path, args.duration, args.fade, args.gain,
                       args.period_ms, args.f_high, args.f_low, args.echo_wet, args.lp_hz)
        elif fmt == "m4r":
            render_m4r(audio, sr, path, args.duration, args.fade, args.gain,
                       args.period_ms, args.f_high, args.f_low, args.echo_wet, args.lp_hz)
        elif fmt == "ogg":
            render_ogg(audio, sr, path, args.duration, args.fade, args.gain,
                       args.period_ms, args.f_high, args.f_low, args.echo_wet, args.lp_hz)

    print("Done.")


if __name__ == "__main__":
    main()
