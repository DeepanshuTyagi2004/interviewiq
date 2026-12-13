# Tuning

Every setting that shapes live interviewer behaviour, from `app/config.py` (`Settings`). Defaults are the code defaults; `.env.example` shows the recommended local values. For what a change can break, read [footguns.md](footguns.md) first.

## Where values live

| Process | Reads | Change it with |
| --- | --- | --- |
| Local worker (`pnpm dev`, turbo task `dev:interviewer`) | `apps/ai-service/.env`, which overrides the code defaults | edit `.env`, restart the worker (it does not reload) |
| Deployed worker (LiveKit Cloud, agent `interviewer`, id in `apps/ai-service/livekit.toml`) | LiveKit Cloud agent secrets | `lk agent update --secrets-file <file>` (see `scripts/deploy-worker.sh`; never set `LIVEKIT_*`, LiveKit injects them) |
| Deployed HTTP service (Render, `render.yaml`) | Render environment | not read by the worker: a worker setting changed here does nothing to live rounds |

Ask the owner for the deployed secrets before you reason about live behaviour: they may differ from the defaults below. The API's live switches (`LIVE_INTERVIEWER_AVAILABLE`, roles) are in `apps/api`, not here; the web has its own `NEXT_PUBLIC_ADDRESSED_CHECK`.

## Turn-taking and interruptions

| Setting | Default | What it does | When to change | Risk |
| --- | --- | --- | --- | --- |
| `INTERVIEWER_TURN_DETECTOR` | `true` | LiveKit's turn detector scores whether the candidate has finished. Off: no detector, a flat 1.0 s wait. | Only if the detector cannot load on a host. | Off makes every reply wait 1.0 s and cuts thinking-aloud speech more. |
| `INTERVIEWER_TURN_DETECTOR_VERSION` | `""` (library: v1-mini locally in a production worker, cloud v1 on LiveKit Cloud or in dev mode) | Picks the detector model. | To pin one model across environments. | v1 needs LiveKit inference. |
| `INTERVIEWER_EOT_UNLIKELY_THRESHOLD` | `0.3` | A detector score under it reads the turn as unfinished and waits the long ceiling (`agent.ENDPOINTING_MAX_DELAY_S`, 3 s, a code constant). 0 = the server default (0.56 seen). | Short finished replies wait 3 s (raise less) or mid-thought pauses get answered (raise). | One number for every language. |
| `INTERVIEWER_ENDPOINTING_MIN_DELAY_SECONDS` | `0.5` | The short wait after a "finished" turn, in the quick conversation parts (greeting, small talk, framing, their questions, the wrap-up). | Replies feel slow in conversation, or cut-ins return in conversation. | Lower cuts the candidate off; higher feels sluggish. |
| `INTERVIEWER_ENDPOINTING_PROBLEM_DELAY_SECONDS` | `1.5` | The same wait while they work on a coding, LLD or system design problem; switched live by `InterviewRun._sync_endpointing`. `0` = no switch (the setting above throughout). | Cut-ins while thinking aloud on a problem (raise), or replies to direct questions on a problem feel slow (lower). | Unconfirmed live as of 2026-12-10. |
| `INTERVIEWER_ENDPOINTING_TALK_DELAY_SECONDS` | `1.0` | The same wait for long spoken answers: a behavioural or hiring-manager question, the deep dive, their introduction, a side thread, a filler question (`run.TALK_WAIT_PHASES`, `TALK_WAIT_KINDS`). `0` = no middle value: every problem or question slot gets the problem wait and every other part the short one (the rule before 2026-12-12). | The interviewer answers a pause in the middle of a story (raise), or follow-ups in a behavioural round feel a beat late (lower). | Unconfirmed live as of 2026-12-12. Which parts count as long answers is a code constant. |
| `INTERVIEWER_ANSWERS_DIGEST_MAX` | `10` | How many of the candidate's earlier answers (question and answer pairs that have left the talker's history) its prompt carries, built by code with no model call (`digest.answer_pairs`, `render_answers`; 40 kept on the run and in the checkpoint, block capped at 2,400 characters). `0` = none. | The interviewer asks again something answered long ago (raise), or the prompt is too long (lower). | New 2026-12-12, unconfirmed live. |
| `INTERVIEWER_INTERRUPTION_MODE` | `adaptive` | How the voice treats the candidate speaking over it: `adaptive` lets "hmm"/"okay" pass; `vad` stops on any voice; `auto` leaves it to the library (plain voice activity in a production worker). | Only after a live comparison. | `adaptive` needs LiveKit inference credentials and falls back to voice activity without them (check the worker log). Unconfirmed live. |

Code constants beside these: `agent.ENDPOINTING_MAX_DELAY_S` (3.0 s, the long wait); endpointing mode is `fixed` on purpose (see [footguns.md](footguns.md#dynamic-endpointing-learns-thinking-pauses)).

## Speech-to-text

| Setting | Default | What it does | When to change | Risk |
| --- | --- | --- | --- | --- |
| `INTERVIEWER_STT_PROVIDER` | `sarvam` | `sarvam` (saaras realtime) or `deepgram` (nova-3). | Deepgram is the way back if Sarvam fails. | Each provider needs its key (`missing_live_settings`). |
| `SARVAM_STT_MODE` | `codemix` | Sarvam's output mode: `transcribe`, `translate`, `verbatim`, `translit`, `codemix`. `codemix` keeps English words in English inside Hindi speech. | The transcript script is wrong for candidates. | Unconfirmed live: check which script the transcript comes out in. |
| `SARVAM_STT_LANGUAGE` | `en-IN` | The stream's language (BCP-47), or `auto` for Sarvam's identification. | Candidates mostly speak another language. | `auto` changes the language the turn detector looks its threshold up by. `auto` is untested; every round so far ran `en-IN`. |
| `SARVAM_STT_STREAM_TYPE` | `balanced` | Sarvam latency profile: `fast`, `balanced`, `simulated`. | Latency against accuracy. | `fast` ends turns sooner and may split speech. |
| `SARVAM_STT_MIN_SILENCE_MS` | unset (Sarvam's default) | The silence that ends a turn on Sarvam's server-side voice detection. | Turns end mid-thought at the provider before our endpointing sees them. | Adds to the endpointing wait. |
| `INTERVIEWER_STT_KEYTERMS` | `true` | Names and terms from the resume, company and names sent as recognition hints (`keyterms.stt_keyterms`). | A provider rejects them. | Off: names are misheard more. |

## Voice

| Setting | Default | What it does | When to change | Risk |
| --- | --- | --- | --- | --- |
| `INTERVIEWER_TTS_PROVIDER` | `sarvam` | `sarvam` (Bulbul) or `deepgram` (Aura). | Provider outage or a voice decision. | A missing `SARVAM_API_KEY` keeps the worker from starting. |
| `SARVAM_TTS_MODEL` | `bulbul:v4-flash` | Sarvam voice model. | Owner's voice decision. | Latency. |
| `SARVAM_TTS_VOICE` / `SARVAM_FEMALE_TTS_VOICE` | `shubh_enhi_ads` / `roopa_en_conversational` | Male and female interviewer voices on Sarvam. | Owner's voice decision. | None beyond taste. |
| `SARVAM_TTS_MIN_BUFFER_SIZE` | `30` (Sarvam's lowest) | Characters Sarvam waits for before it starts speaking. | First audio too slow (it is already the lowest). | Higher delays first audio. |
| `SARVAM_TTS_VOICE_WARM` / `SARVAM_TTS_VOICE_CRISP`, `INTERVIEWER_TTS_VOICE_WARM` / `INTERVIEWER_TTS_VOICE_CRISP` | `shubh_enhi_companion` / `shubh_enhi_banking`, `aura-2-arcas-en` / `aura-2-apollo-en` | The male voice for a candidate whose preference is a warm or a crisp voice (the live context's `preferences.voice`; `neutral` or none keeps the configured voice). `""` = the configured voice. | Owner's voice decision: the names are in each plugin's catalogue but were picked by name, not by ear. | A voice the provider refuses at start falls back to the configured one; a refusal later is a voice error like any other. |
| `INTERVIEWER_TTS_PACE_SLOWER` / `INTERVIEWER_TTS_PACE_FASTER` | `0.9` / `1.1` | The voice's speed multiplier for `preferences.pace` (Sarvam `pace`, Deepgram `speed`); `normal` sends none. | By ear. | Unconfirmed live. |
| `SARVAM_STT_LANGUAGE_HINDI` | `hi-IN` | The speech-to-text language for a candidate who chose Hinglish or Hindi (mode stays `SARVAM_STT_MODE`; Deepgram uses nova-3 `multi`, without keyterms). The talker's prefix then gets one DRAFT line lifting the English-only rule (`prompts.REPLY_LANGUAGE_NOTES`). | Hinglish is heard badly. | Unconfirmed live; English candidates are unaffected. |
| `INTERVIEWER_VOICE_CACHE` / `INTERVIEWER_VOICE_CACHE_DIR` | `false` / `""` (a folder under the system temp directory) | Fixed wordings (fillers, acknowledgements, the fixed lines) are synthesised once per provider, model, voice, pace and sample rate and replayed from disk (`voice_cache.py`). Nothing the model wrote and nothing about the candidate is cached. A miss or any error is normal synthesis. | Turn on after listening to one round with it: the audit puts the saving at Rs 1.5 to 2.5 per 13 minutes. | Off by default: cached playback has not been heard live. The first use of each line costs one extra synthesis. |
| `INTERVIEWER_TTS_VOICE` / `INTERVIEWER_FEMALE_TTS_VOICE` | `aura-2-orpheus-en` / `aura-2-athena-en` | Deepgram voices. | Only with `deepgram`. | None. |
| `DEEPGRAM_MIP_OPT_OUT` | `true` | Opts candidates' speech out of Deepgram's model-improvement programme. | Never without the owner (personal data). | Privacy. |

## Models and timeouts

| Setting | Default | What it does | When to change | Risk |
| --- | --- | --- | --- | --- |
| `INTERVIEWER_TALKER_MODEL` | `deepseek/deepseek-v4.1-flash-1017` | The speaking model (OpenRouter). | Only after a measured comparison ([change-checklist.md](change-checklist.md#changing-a-model-talker-director-fallback-checks)). | Tool use, narration and latency change with the model. |
| `INTERVIEWER_TALKER_REASONING` | `none` | Reasoning effort on the speaking path; `none` turns it off. | Rarely: reasoning adds latency. | Some models refuse to run with reasoning off. |
| `INTERVIEWER_TALKER_TEMPERATURE` | `0.7` | Sampling for the talker. | Two interviewers sound the same (raise) or it rambles (lower). | Guard hit rate changes. |
| `INTERVIEWER_DIRECTOR_MODEL` | `deepseek/deepseek-v4.1-flash-1017` | The director model. | Brief quality or latency. | Latency over ~20 s makes briefs stale (`director_overrun`). |
| `INTERVIEWER_DIRECTOR_REASONING` | `low` (**changed 2026-12-10**; was `medium`) | Director reasoning effort. Read by the director only. | Brief quality drops: set `medium` to restore the old behaviour. | In 03bc5a6f 44 % of the director's completion tokens were reasoning (~2.4 s per brief). `low` is unmeasured live. |
| `INTERVIEWER_DIRECTOR_MAX_TOKENS` | `2000` (was the client default 3000) | The director's output cap, reasoning included. Stored replies are 424-1210 tokens at reasoning `low`. | Raise it together with the reasoning effort. | A reply cut by the cap is not JSON and the brief is lost (the log names the cap). |
| `INTERVIEWER_DIRECTOR_SCHEMA_IN_PROMPT` | `compact` | How the brief's schema is written in the director's system prompt: `compact` is a one-line outline of every field, type and allowed value (817 characters); `full` is the whole JSON schema again (2,946 characters, the text before 2026-12-12). The request's `response_format` carries the full schema either way. | Briefs come back with missing or misnamed fields (set `full`). | One value per process: it is part of the cached prefix. Unconfirmed live. |
| `EVALUATION_REASONING` | `medium` | Reasoning effort of the post-round graders and synthesis (`app/evaluation/graders.py`), split off on 2026-12-10 so a director change never changes grading. | Owner's grading decision. | Changes scores: never move it with the director's setting. |
| `INTERVIEWER_DIRECTOR_TEMPERATURE` | `0.2` | Sampling for the director. | Rarely. | Unstable plans. |
| `INTERVIEWER_FALLBACK_MODEL` | `z-ai/glm-5.3-flash` | Raced against a slow talker and used by the director when its own fails; `""` turns it off. | Fallback outage. | GLM cannot turn reasoning off. |
| `INTERVIEWER_FALLBACK_REASONING` | `minimal` | Fallback reasoning effort. | Rarely. | Latency. |
| `INTERVIEWER_TALKER_TIMEOUT_SECONDS` | `3.0` | Time to the talker's first token before the fallback is raced. | Provider latency changes. | Lower races more often (cost). |
| `INTERVIEWER_FALLBACK_RACE_AFTER_SECONDS` | unset (= the talker timeout) | When the fallback model joins the race against a slow talker, apart from the timeout the filler lines and the deadline scale from. Every race sends the whole prompt to a second model; each turn records the requests that lost (`raced_out`) and the cost record prices them. | The cost record shows many `fallback` calls or closed streams (raise it). | A slow first model leaves that much more silence before the second starts. New 2026-12-12, unset = no change. |
| `INTERVIEWER_TALKER_DEADLINE_SECONDS` | `32.0` | How long a reply keeps trying, with fillers, before giving up. | Rarely. | Long dead air or early failure. |
| `INTERVIEWER_DIRECTOR_TIMEOUT_SECONDS` | `15.0` (was 45) | One director call's timeout. | Director latency. | Too low fails good briefs over to the fallback. |
| `INTERVIEWER_DIRECTOR_TOTAL_BUDGET_SECONDS` | `25.0` | Both director calls together: the fallback model runs only with at least 3 s of this left (`FailoverChat`). | Director latency. | Higher makes briefs later (stale after 2 candidate turns) and can bill the prompt twice. |
| `INTERVIEWER_STICKY_ROUTING` | `true` | Sends OpenRouter's `session_id` (one key per role) and keeps the first upstream provider that answers for the rest of the round (`OpenRouterChat._routing_now`: `order: [it]`, fallbacks allowed), so the prompt cache is hit. | Never off without a reason. | Off loses the cache (cost, latency). Unverified live: whether OpenRouter accepts the provider name the response reports as an `order` entry. |
| `INTERVIEWER_TALKER_PROVIDER_ORDER` | `""` | Hard pin of OpenRouter providers for the talker. | A provider is slow or broken. | Setting it disables OpenRouter's sticky routing and the learned provider. |
| `INTERVIEWER_DIRECTOR_PROVIDER_ORDER` | `""` | The same pin for the director. | The director's cache rate stays low because briefs move between providers. | As above. |
| `INTERVIEWER_WARM_UP` | `true` | A 1-token request when the interviewer joins and when the candidate enters, so the greeting skips the cold call; also one director warm-up of its stable prefix (`InterviewRun.warm_director`, about 13k prompt tokens). | Never, unless cost forbids. | Off: a slow first greeting and a cold first brief (03bc5a6f: 27.9 s). |

Cost of the director, for comparison after a change: in round 03bc5a6f (audit reading of the live record; the fixture has no usage) the director was about $0.125 of about $0.145 of LLM spend, over 55 briefs with 53 % of prompt tokens cached. The 2026-12-10 changes (stable prefix, sticky provider, `low` reasoning, fewer runs, windowed code) are estimated at about $0.04 for a comparable round: an estimate, not measured live. After the next live round read each brief's `usage` in `live_briefs`: the target is 80 %+ cached prompt tokens per brief and one constant `usage.provider`.

## Behaviour switches

| Setting | Default | What it does | When to change | Risk |
| --- | --- | --- | --- | --- |
| `ADDRESSED_CHECK` | `on` | Whether the candidate was talking to the interviewer: `off` (no check), `shadow` (record only), `on` (act: silence for thinking aloud, a check-in when unclear). | To debug a check-in or silence problem (`shadow`). | `off` answers every mutter. |
| `ADDRESSED_ANSWER_WINDOW_SECONDS` | `20` | How long after the interviewer's question (or after the candidate's first answer to it) any speech counts as its answer by rule. Later speech is an answer only as the first thing said (next row) or when it shares the question's content words; otherwise the model decides. | Answers to a question are being checked in on or silenced (raise); narration after a question is answered as if it were for the interviewer (lower). | High: old questions turn self-talk into interruptions again (the pre-2026-12-12 rule had no limit). |
| `ADDRESSED_ANSWER_FIRST_TURN_SECONDS` | `60` | The first thing said after an unanswered question (fillers aside) still counts as its answer up to this long after it, unless their code is changing by then. | Candidates who think for a long time before answering get a check-in instead of a reply (raise). | High: a mutter a minute after a question is answered. |
| `ADDRESSED_TIMEOUT_SECONDS` | `1.2` | Budget of the one model check per turn (it starts on the final transcript, so most of it runs inside the endpointing wait). On a timeout: silence while their code is changing, a normal reply otherwise. | The trace shows many `source: fallback` results (raise); replies feel late after unclear words (lower). | Low: more fallbacks, so more replies to self-talk away from the editor. High: slower replies to unclear words. |
| `ADDRESSED_CHECKIN_EVERY_SECONDS` | `180` | A check-in ("is that one for me?") may be asked again on the same problem after this long. `0`: once per problem (the pre-2026-12-12 rule). Never after they answered "just thinking". | Check-ins feel repeated (raise or `0`); unclear words late in a long problem get replies they did not want (lower). | Low: nagging. |
| `ADDRESSED_SILENCED_ASK_QUIET_SECONDS` | `6` | A question-shaped turn that was met with silence is answered once after this much quiet (no speech, no typing), within `SILENCED_ASK_MAX_S` (45 s). `0`: only when they say it again. | Muttered questions get answered when the candidate did not want it (raise or `0`). | Low: self-talk questions are answered almost at once. |
| `ADDRESSED_EARLY_DEBOUNCE_SECONDS` | `0.3` | The early model check is sent only when no further final transcript segment arrives within this long (the end of the turn sends it at once). `0`: sent on every segment, the earlier one cancelled after it was paid for. | Speech-to-text delivers segments further apart than this and the trace shows several addressed calls per turn (raise). | High: the check starts later, so less of it fits inside the endpointing wait. |
| `TALKER_PROMPT_LAYOUT` | `split` | How the talker's request carries a problem's notes and the candidate's code: `split` pins the notes once and sends code only while it changes (invariant 46); `legacy` puts both in the per-turn state, as before 2026-12-12. | A live round behaves worse on a problem (hints, playbook or code misread): set `legacy` and compare. | `legacy` re-sends the notes and the code uncached every turn. `split` is unverified live: the cache rate and whether the model follows notes placed earlier in the conversation as well as notes in the state. |

## Worker host

| Setting | Default | What it does | When to change | Risk |
| --- | --- | --- | --- | --- |
| `INTERVIEWER_AGENT_NAME` | `interviewer` | The name the worker registers under. The API dispatches to its own setting `LIVEKIT_AGENT_NAME` (`apps/api/src/config.ts`, default `interviewer`); the two must match. | A local stack: set `interviewer-dev` here and `LIVEKIT_AGENT_NAME=interviewer-dev` in `apps/api/.env` (owner action, not yet done). | Local and deployed workers with the same name share jobs ([footguns.md](footguns.md#two-workers-named-interviewer)). A mismatch: no worker takes the round. |
| `INTERVIEWER_STOP_WHEN_DOWN` | `""` (`pnpm dev` sets local ports) | The worker stops when these servers stay unreachable, but never while a round is active (`lifecycle.round_active`); it stops once the round ends. | Dev only. | Set in production, the worker stops itself. |
| `INTERVIEWER_IDLE_PROCESSES` / `INTERVIEWER_LOAD_THRESHOLD` | unset (LiveKit defaults) | Worker sizing for small hosts. | Memory pressure on a small host. | Too few idle processes slow the first join. |

## Cost per round

Every run stores a `cost` block (`cost.py`, written with each checkpoint and at the end): model usage per role (talker, fallback, director,
checks, warm_up), streams closed before their end, speech-to-text seconds, spoken characters, agent room seconds, and an estimate from the price
table below. `python -m app.interviewer.trace SESSION --cost` (or `--file RECORD.json --cost`) prints it; a round stored before 2026-12-12 gets
an estimate derived from its turns and briefs. It is a cost record, never a score, and the provider invoices are the truth.

| Setting | Default | What it does | When to change | Risk |
|---|---|---|---|---|
| `COST_SARVAM_STT_INR_PER_MINUTE` / `COST_SARVAM_TTS_INR_PER_10K_CHARS` | `0.49` / `20` | Sarvam list prices read 2026-12-12 (Saaras realtime, Bulbul v4 Flash). | Your contract price differs. | Only the estimate changes. |
| `COST_DEEPGRAM_STT_USD_PER_MINUTE` / `COST_DEEPGRAM_TTS_USD_PER_1K_CHARS` | `0.0048` / `0.030` | Deepgram list prices (nova-3 streaming, Aura-2). | As above. | As above. |
| `COST_LIVEKIT_AGENT_USD_PER_MINUTE` | `0.01` | LiveKit Cloud agent session minutes. `0` when the worker runs on your own server. | As above. | As above. |
| `COST_INR_PER_USD` | `92` | The conversion used for the rupee total. | The rate moves. | As above. |
| `COST_LLM_USD_PER_M_PROMPT` / `COST_LLM_USD_PER_M_COMPLETION` | `0.3` / `1.2` | Used only for a model call whose answer carried no cost and for streams closed before their end (an upper bound: the routing price cap). | The routing cap changes. | As above. |
| `INTERVIEWER_WAIT_FOR_CANDIDATE_SECONDS` | `180` (was a fixed 15 minutes) | How long a dispatched interviewer waits in an empty room. A candidate in the room, or a round the API already has as live, gets 60 s more; go-live and the instructions page dispatch again when no interviewer is in the room. | Candidates often start later than 3 minutes after the instructions page and the first line feels slow (raise; `900` restores the old wait). | Unconfirmed live: it relies on the API dispatching again after the interviewer left. |

## Code constants (not settings)

Changing these is a code change with tests. Those marked *product* are owner decisions.

| Constant | Value | File |
| --- | --- | --- |
| `MIN_THINK_S`, `MIN_THINK_FRACTION` (*product*) | 480 s, 0.6 | `conductor.py` |
| `MIN_SECOND_PROBLEM_S`, `CHANGE_CAP`, `REFUSAL_CEILING` (*product*) | 480 s, 1, 3 | `conductor.py` |
| `REPEAT_LIMIT_PROBLEM`, `REPEAT_LIMIT_TALK` | 2, 3 | `conductor.py` |
| `LOOP_SHARED`, `LOOP_SHARED_OPEN` (content words two unanswered questions share to be one question; the second in design, LLD, behavioural and hiring-manager rounds: `OPEN_ROUNDS`), `LOOP_AT`, `REPEAT_RECENT_TURNS` (an answered question in the same words is a repeat only within this many interviewer turns) | 2, 3, 2, 3 turns | `said.py` |
| `LINE_READING_S`, `LINE_OWED_MAX_S` | 15 s, 30 s | `conductor.py` |
| `PROCESS_AGAIN_WINDOW_S` | 300 s | `conductor.py` |
| `WAIT_ORDER` threshold `WORKING_S`, `EVIDENCE_MIN_WORDS` (words that are evidence with no question open; a reply to an open question has no floor), `GIVE_UP_WORDS` | 6 s, 6 words, 8 words | `conductor.py` |
| `HINT_OFFER_QUIET_S`, `HINT_OFFER_OPEN_S`, `HINT_OFFER_SILENCE_S` | 8 s, 90 s, 20 s (from when the offer was spoken) | `conductor.py` |
| `ANSWER_GRACE_S` | 10 s | `conductor.py` |
| `Rules.silence_coding_s` (first check-in while coding) | 60 s (since commit 9647a8a; was 120) | `conductor.py` |
| `MIN_GAP_S`, `WORKSPACE_GAP_S`, `STALE_RUN_S` | 12 s, 25 s, 60 s | `director.py` |
| `CODE_CHANGE_LINES`, `CODE_CHANGE_CHARS` | 3, 120 | `director.py` |
| `BACKOFF_AFTER`, `BACKOFF_BASE_S`, `BACKOFF_CAP_S` | 2, 30 s, 240 s | `director.py` |
| `TRANSCRIPT_CAP`, `TRANSCRIPT_CHUNK` | 120, 40 turns | `prompts.py` |
| `STALE_BRIEF_TURNS` | 2 | `run.py` |
| `ASK_ARMED_S`, `NUDGE_AFTER_S`, `SILENCED_ASK_MAX_S` | 15 s, 10 s, 45 s | `addressed.py` |
| `VOICE_TROUBLE_DEBOUNCE_S`, `STT_DEAD_AFTER_S`, `PLAYOUT_WAIT_S`, `APPEND_RETRY_S` | 10 s, 45 s, 8 s, 0.5 s | `run.py` |
| `SMALL_CHECK_FAILURES`, `SMALL_CHECK_BACKOFF_S` | 2, 45 s | `run.py` |
| `OWED_SILENT_RETRIES` | 2 | `run.py` |
| `CODE_MAX_LINES`, `CODE_MAX_CHARS` | 300, 12 000 | `run.py` |
| `HISTORY_TRIM_AT`, `HISTORY_DROP` | 30, 10 messages | `run.py` |
| `FailoverChat.MIN_FALLBACK_S` | 3 s | `llm.py` |
| `ENDPOINTING_MAX_DELAY_S` | 3.0 s | `agent.py` |
| Check thresholds (`CUT_INS_MAX`, `BRIEFS_PER_MINUTE_MAX`, `BRIEF_LATENCY_MAX_MS`, `SAME_QUESTION_ASKS`, `CANDIDATE_ASK_GRACE`) | 4, 8, 20 000 ms, 3, 2 | `tracecheck.py` |
