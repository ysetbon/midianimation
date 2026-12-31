# The étude on Setbon's Piano, version 3

Setbon's Piano, version 3 (claude.ai artifact RwHMTNFL1HcMtUXbZvB7iB, project "Physically modeled
piano") is a concert grand whose sound is computed from physics by `engine.wasm`. These scripts
make it play an étude from its MIDI and hands file.

1. `python make_piece.py ../midi/17_ethude1_27.mid ../hands/17_ethude1_27.json out/etude1` writes
   `etude1.json` (keys, hammers and hands for the picture) and `etude1-play.json` (what the engine
   plays). Force, timing, pedal and left/right are ours. Finger and touch are worked out, with the
   rules recovered from the pieces already on the piano (touch agrees on 80-96% of their notes,
   fingers on 54-64%, within one finger on 85-96%).
2. `node render.js engine.wasm out/etude1-play.json out/v3.f32 511 133` computes the sound (float32
   stereo, 48 kHz). 511 is version 3, 63 is version 2. It runs at about a third of real time, so
   the étude takes 3 to 8 minutes; run versions side by side. `engine.wasm` is not kept here: take
   it from the version 3 page's files, and render again when it changes (compare the sha256).
3. `python master.py out/v3.f32 ...` sets the level (see its docstring).

Checked by rendering the page's Revolutionary étude: correlation 0.993 (version 3, both engines
below) and 0.989 (version 2, first engine only) with the page's own recordings, no time offset.

## Étude 1 (2026-12-30)

- Page: "Étude 1 on Setbon's Piano" (artifact ABtJ8WscFaoFxSGYHT2Ekt), a copy of version 3 with the
  étude as its only piece, opening on the hands. The version 3 page itself was not changed.
- Engine: that of the version 3 page as updated 2026-12-30 23:14 UTC (sha256 `fb4b4e3d`...; every key
  set by itself against a real grand). The first try used `9fa71e4a`... Timing is the same with both
  (0 ms apart); the main measured difference is 3 dB less at 60-125 Hz.
- Page levels: version 3 gain 0.0308 (peak 0.87, set by the chord at 1:16.3, -20.2 LUFS), version 2
  gain 0.0415 (same loudness). For the player's seat, version 3 x 1.084 as on the version 3 page.
- Sound for the video: `character/build/audio/ethude1_27_setbon_piano.mp3`, made with
  `python master.py v3.f32 vid.wav --lufs -14.4 --limit .9 --delay 6 --end 130.9 --fade .4`
  (as loud as the recording in final 43, attacks at the same place). To put it under the final:
  `ffmpeg -i etude1_final_43.mp4 -i vid.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k out.mp4`
