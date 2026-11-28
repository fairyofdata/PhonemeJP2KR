# 0012. Admin text input: scripted audio, a given transcript, forced alignment

- Status: accepted · recorded 2026-09-22 (git, the decision date itself is not recorded)

**Context.** The README and the portfolio site need a demo take that
shows the Japanese-L1 patterns cleanly. A single real recording carries
whatever errors that reading happened to have, and a transcript typed in
without audio has no waveform, no error markers and no Whisper channel.

**Decision.** A third input method, 「テキスト」, labelled
機能点検のための管理者機能です. It synthesises audio from a script
(Japanese voices read kana, so the audio has a Japanese speaker's mora
timing and voicing), runs Whisper on that audio as usual, and optionally
takes the acoustic transcript as given: Wav2Vec2 still runs, and a CTC
Viterbi pass (`src/ctc.py`) places the given characters on its frames,
so the markers sit on the sounds. Everything downstream — scoring, tags,
word view, katakana, coaching, history — is the ordinary path, and the
take is stored with its script and voice (`admin_input`).

**Why.** Real ASR on synthetic audio does not reproduce a designed
reading (tried: Japanese voices reading kana, a Korean voice reading the
Hangul spelling — the acoustic output drifted and the tags turned
generic), while Whisper on a Japanese voice gave exactly the channel the
dual-ASR argument needs: context restores 화려한 and 찾아왔네, but
도시르르, 추부고도 and 홈한 survive. Pure-Python alignment keeps torchaudio
out of the dependencies and runs in CI.

**Consequence.** The README demo (record 9, later 10) is a scripted take; its
script and voice are in `demo_take.json` (`source.input`). A transcript
character outside the Wav2Vec2 vocabulary is refused with a message
(왓 is missing; 왔 has the same surface form).

The coaching model is no longer pinned. gemini-2.5-flash is being
retired, and its successor (gemini-3.8-flash) answered 503 on every try
the day it was chosen. `config.GEMINI_MODELS` lists free-tier-accessible
Flash models newest first; each call takes the first that answers,
moving on after 403/404/429/503, and the answering model is stored with
the coaching (`llm.model`) and shown under it. The demo coaching came
from gemini-3.5-flash.
