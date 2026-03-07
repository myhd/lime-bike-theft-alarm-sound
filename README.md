# lime-bike-theft-alarm-sound

A synthesized clone of the Lime e-bike anti-theft alarm, reverse-engineered from spectral analysis. Not a recording.

## Download

Pre-rendered files in [`assets/`](assets/), ready to use:

| File                                    | Format           | Duration | Use              |
| --------------------------------------- | ---------------- | -------- | ---------------- |
| [lime_alarm.wav](assets/lime_alarm.wav) | WAV 48kHz/24-bit | 60s      | Master           |
| [lime_alarm.mp3](assets/lime_alarm.mp3) | MP3 320k         | 15s      | Preview          |
| [lime_alarm.m4r](assets/lime_alarm.m4r) | AAC 256k         | 29s      | iPhone ringtone  |
| [lime_alarm.ogg](assets/lime_alarm.ogg) | Opus 128k        | 30s      | Android ringtone |

<details>
<summary>Ringtone install</summary>

**iPhone:** drag `lime_alarm.m4r` onto your device in Finder/iTunes, then set it in Settings > Sounds & Haptics > Ringtone.

**Android:** copy `lime_alarm.ogg` to `Internal Storage/Ringtones/`, then select it in Settings > Sound > Phone ringtone.

Steps vary by OS version. Search online if the above doesn't match your device.

</details>

## Background

[Lime](https://www.li.me/) operates a large fleet of e-bikes across Berlin. In mid-2025, a workaround began circulating on TikTok: after a rental ends, the motor locks and the alarm arms — but the bike can still be ridden under pedal power. Moving a locked bike triggers the alarm, which keeps sounding for the entire ride. As the workaround spread, the beeping became a recognizable sound across the city, drawing coverage from [tip Berlin](https://www.tip-berlin.de/stadtleben/lime-fahrraeder-bike-hack-nervendes-piepsen/) (June 2025) and [taz](https://taz.de/Konkurrenz-unter-Leihfahrraedern/!6099241/) (July 2025).

This project reconstructs that alarm mathematically from a spectral analysis of a real recording.

## Generate it yourself

Requires Python 3.9+ and ffmpeg (for non-WAV formats).

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

python generate.py                                                    # 60s WAV, timestamped
python generate.py --format all --duration 60 --out assets/lime_alarm # all formats
```

| Flag           | Default          | Description                           |
| -------------- | ---------------- | ------------------------------------- |
| `--duration S` | 60               | Output length in seconds              |
| `--format`     | `wav`            | `wav` / `mp3` / `m4r` / `ogg` / `all` |
| `--out PATH`   | auto-timestamped | Output base name                      |
| `--timestamp`  | off              | Append timestamp when `--out` is set  |
| `--gain G`     | 0.50             | Output gain 0–1                       |
| `--fade S`     | 0                | Fade-out in seconds                   |

`mp3` caps at 15s, `m4r` at 29s, `ogg` at 30s.

**Synthesis parameters** — defaults are derived from spectral analysis; tweaking may produce unrealistic output

| Flag            | Default | Description               |
| --------------- | ------- | ------------------------- |
| `--period-ms`   | 443     | Alarm cycle in ms         |
| `--f-high`      | 2726    | High arpeggio note (Hz)   |
| `--f-low`       | 2631    | Low arpeggio note (Hz)    |
| `--echo-wet`    | 0.08    | Echo wet mix 0–1          |
| `--lp-hz`       | 3500    | Low-pass cutoff (Hz)      |

<details>
<summary><strong>How it works</strong></summary>

The recording shows multiple closely-spaced spectral peaks with gaussian amplitude rolloff. The synthesizer models 8 of these modes, alternating between two detected pitch clusters (2726 Hz and 2631 Hz) with an irregular 4-step swing rhythm. Each pulse uses an exponential attack/decay envelope, followed by normalisation, tanh soft-clipping, a 4th-order Butterworth lowpass at 3500 Hz, and a 3-delay echo chamber for subtle spatial bloom.

See [RECIPE.md](RECIPE.md) for the full synthesis recipe.

</details>

## License

MIT — code and generated audio (synthesized work, not a recording).
