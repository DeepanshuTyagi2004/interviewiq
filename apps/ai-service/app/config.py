"""Service configuration. Everything comes from the environment.

Required vars have NO default — if any is unset the service fails fast at startup
(pydantic raises listing exactly which are missing). Infrastructure connections and
API keys must never silently fall back to a guessed default.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Absolute path to the vendored seed data directory, resolved relative to this file.
# app/config.py lives at <repo>/app/config.py → parent is <repo>/app → data is <repo>/app/questions/data.
_DEFAULT_QUESTIONS_DATA_DIR = str(Path(__file__).resolve().parent / "questions" / "data")


def _env_file() -> str | None:
    """The `.env` to read, or None when dotenvx has encrypted it: that file holds ciphertext, and
    `dotenvx run -- <command>` (what the package.json scripts do) puts the real values in the environment."""
    try:
        return None if "DOTENV_PUBLIC_KEY" in Path(".env").read_text(encoding="utf-8") else ".env"
    except OSError:
        return ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_env_file(), extra="ignore", case_sensitive=False, hide_input_in_errors=True)

    # --- Exa AI Search (brief generation source collection) ---
    # Replaced Perplexity 2026-06-21. Required key; never hardcoded.
    exa_api_key: str = Field(..., alias="EXA_API_KEY")
    # Vendor endpoint. Fixed by Exa; overridable via env but not required.
    exa_base_url: str = Field("https://api.exa.ai", alias="EXA_BASE_URL")
    exa_timeout_seconds: float = Field(30.0, alias="EXA_TIMEOUT_SECONDS")
    exa_num_results: int = Field(10, alias="EXA_NUM_RESULTS")     # results per query variant
    exa_type: str = Field("auto", alias="EXA_TYPE")              # neural | auto | fast | deep
    exa_user_location: str = Field("IN", alias="EXA_USER_LOCATION")  # two-letter country code
    # Per-source text cap sent to Exa as contents.text.maxCharacters. Uncapped text dumps the whole
    # rendered page (post + comment tree + chrome) — a long LinkedIn/Reddit/Glassdoor thread balloons
    # to 20k+ chars and times out the extract LLM. Rendered text leads with the main content, so the
    # cap drops the comment tail first. Matches Exa's own default ballpark; tune via env.
    exa_max_characters: int = Field(10000, alias="EXA_MAX_CHARACTERS")

    # Allow-list ([] = open web): process descriptions live anywhere, and the LLM extractor's
    # describes_process gate filters out non-process pages downstream. Narrow only if precision
    # or cost demands it. Sent to Exa as `includeDomains`.
    exa_include_domains: Annotated[list[str], NoDecode] = Field(
        default_factory=list,
        alias="EXA_INCLUDE_DOMAINS",
    )
    # Hosts that never carry first-hand experiences — content farms, "top-N questions" listicles,
    # job boards. Sent to Exa as `excludeDomains` AND re-applied post-collect before the extract
    # LLM runs (host-suffix match catches subdomains Exa's exact match won't). Override via env.
    exa_exclude_domains: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: [
            "prepfully.com", "interviewquery.com", "himalayas.app", "scribd.com",
            "djobbuzz.com", "huntingcube.ai", "sughara.in", "spacecomplexity.ai",
            # Evidence-based additions (razorpay collect): job boards, coaching/tool marketing,
            # news, and video/image social — none carry extractable first-hand interview text.
            "fresherstech.com", "freshers.jobs", "theinternship.in", "jointaro.com",
            "interviewforgeai.com", "hindustantimes.com", "youtube.com", "instagram.com",
        ],
        alias="EXA_EXCLUDE_DOMAINS",
    )

    @field_validator("exa_include_domains", "exa_exclude_domains", mode="before")
    @classmethod
    def _split_domains(cls, v):
        # NoDecode means env values arrive as raw strings; accept comma-separated or JSON-array.
        if isinstance(v, str):
            s = v.strip()
            if s.startswith("["):
                import json
                return json.loads(s)
            return [d.strip() for d in s.split(",") if d.strip()]
        return v

    # --- LLM (extract + aggregate). Every call goes to OpenRouter; see the OpenRouter block below. ---

    # Debug: store the model's <thought> reasoning (extract per-source + aggregate) in the brief doc
    # so the admin UI can show it. Off by default — keeps prod docs lean. Only models that emit one have anything to store.
    llm_capture_thoughts: bool = Field(False, alias="LLM_CAPTURE_THOUGHTS")
    extract_max_sources: int = Field(40, alias="EXTRACT_MAX_SOURCES")   # cap sources sent to extractor
    # Keep this low. The 429 handler paces bursts, so a brief overage self-heals (slower) rather than
    # failing the combo.
    extract_concurrency: int = Field(2, alias="EXTRACT_CONCURRENCY")    # simultaneous LLM extract calls

    # --- MongoDB ---
    mongodb_url: str = Field(..., alias="MONGODB_URL")
    mongodb_db: str = Field("interviewiq_intelligence", alias="MONGODB_DB")

    # --- Internal service-to-service auth (shared secret with interviewiq-api) ---
    internal_api_key: str = Field(..., alias="INTERNAL_API_KEY")

    # --- interviewiq-api: source of the JD targets to generate briefs for ---
    api_base_url: str = Field("http://interviewiq-api:8080", alias="API_BASE_URL")

    # --- Live interviewer (Module 03; docs/superpowers/specs/2026-10-08-live-interviewer-design.md §3) ---
    # Optional for the HTTP service; the interviewer worker checks them at start (app/interviewer/worker.py).
    livekit_url: str = Field("", alias="LIVEKIT_URL")
    livekit_api_key: str = Field("", alias="LIVEKIT_API_KEY")
    livekit_api_secret: str = Field("", alias="LIVEKIT_API_SECRET")
    deepgram_api_key: str = Field("", alias="DEEPGRAM_API_KEY")
    openrouter_api_key: str = Field("", alias="OPENROUTER_API_KEY")
    openrouter_base_url: str = Field("https://openrouter.ai/api/v1", alias="OPENROUTER_BASE_URL")
    # OpenRouter for every non-live LLM call (decided 2026-12-02): with OPENROUTER_API_KEY set, resume and LinkedIn
    # parsing, research, briefs, question content, profile scoring and blueprints go to OpenRouter, by tier.
    # Fast = cheap, high-volume extraction; smart = reasoning-heavy work (blueprints, answer keys, scoring, content).
    # OpenRouter tries LLM_FALLBACK_MODELS in order when the tier model errors or is down.
    llm_fast_model: str = Field("deepseek/deepseek-v4.1-flash-1017", alias="LLM_FAST_MODEL", min_length=1)
    llm_smart_model: str = Field("deepseek/deepseek-v4.1-flash-1017", alias="LLM_SMART_MODEL", min_length=1)
    llm_fallback_models: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["anthropic/claude-haiku-5.5"], alias="LLM_FALLBACK_MODELS",
    )
    openrouter_timeout_seconds: float = Field(90.0, alias="OPENROUTER_TIMEOUT_SECONDS", gt=0, allow_inf_nan=False)

    @field_validator("llm_fallback_models", mode="before")
    @classmethod
    def _split_fallback_models(cls, v):
        values = v.split(",") if isinstance(v, str) else (v or [])
        return list(dict.fromkeys(value.strip() for value in values if value.strip()))
    # OpenRouter Decisions API (TypeSafe Jev classifier) behind the decision gates. Mode: off | shadow (log only) | on (may skip the LLM).
    decisions_model: str = Field("typesafe/jev-1.14", alias="DECISIONS_MODEL")
    decisions_url: str = Field("https://openrouter.ai/api/alpha/decisions", alias="DECISIONS_URL")
    decisions_timeout_seconds: float = Field(8.0, alias="DECISIONS_TIMEOUT_SECONDS")
    # *_GATE_AUDIT_RATE: in `on` mode, the share of would-be skips that still run the LLM (and get labelled).
    research_window_gate_mode: Literal["off", "shadow", "on"] = Field("shadow", alias="RESEARCH_WINDOW_GATE_MODE")
    research_window_gate_skip_below: float = Field(0.05, ge=0.0, le=0.5, alias="RESEARCH_WINDOW_GATE_SKIP_BELOW")
    research_window_gate_audit_rate: float = Field(0.05, ge=0.0, le=1.0, alias="RESEARCH_WINDOW_GATE_AUDIT_RATE")
    brief_source_gate_mode: Literal["off", "shadow", "on"] = Field("shadow", alias="BRIEF_SOURCE_GATE_MODE")
    brief_source_gate_skip_below: float = Field(0.05, ge=0.0, le=0.5, alias="BRIEF_SOURCE_GATE_SKIP_BELOW")
    brief_source_gate_audit_rate: float = Field(0.05, ge=0.0, le=1.0, alias="BRIEF_SOURCE_GATE_AUDIT_RATE")
    key_review_gate_mode: Literal["off", "shadow", "on"] = Field("shadow", alias="KEY_REVIEW_GATE_MODE")
    key_review_gate_skip_below: float = Field(0.05, ge=0.0, le=0.5, alias="KEY_REVIEW_GATE_SKIP_BELOW")
    key_review_gate_audit_rate: float = Field(0.05, ge=0.0, le=1.0, alias="KEY_REVIEW_GATE_AUDIT_RATE")
    decision_gate_log_ttl_days: int = Field(60, ge=1, alias="DECISION_GATE_LOG_TTL_DAYS")
    # Post-interview report grading (spec 2026-10-18): the graders and the synthesis go through the interviewer's OpenRouter client.
    evaluation_model: str = Field("deepseek/deepseek-v4.1-flash-1017", alias="EVALUATION_MODEL")
    evaluation_model_b: str | None = Field("minimax/minimax-m3.1-flash", alias="EVALUATION_MODEL_B")
    evaluation_tiebreak_model: str | None = Field("anthropic/claude-haiku-5.5", alias="EVALUATION_TIEBREAK_MODEL")
    # Reasoning effort of the graders and the synthesis (split from INTERVIEWER_DIRECTOR_REASONING on 2026-12-10, default = what they effectively
    # used before: "medium"), so changing the director's setting never changes grading.
    evaluation_reasoning: str = Field("medium", alias="EVALUATION_REASONING")
    evaluation_timeout_s: float = Field(90.0, alias="EVALUATION_TIMEOUT_S")
    evaluation_max_parallel_runs: int = Field(2, alias="EVALUATION_MAX_PARALLEL_RUNS")
    evaluation_run_timeout_seconds: float = Field(1200.0, alias="EVALUATION_RUN_TIMEOUT_SECONDS")
    evaluation_run_retention_days: int = Field(30, alias="EVALUATION_RUN_RETENTION_DAYS")
    interviewer_agent_name: str = Field("interviewer", alias="INTERVIEWER_AGENT_NAME")
    # Comma-separated host:port or URLs; the worker stops itself when one stays unreachable ("" = never). Dev only: `pnpm dev` sets it.
    interviewer_stop_when_down: str = Field("", alias="INTERVIEWER_STOP_WHEN_DOWN")
    # Worker sizing for small hosts (the dev Render container): unset = the LiveKit defaults (idle processes by CPU count, load 0.7).
    interviewer_idle_processes: int | None = Field(None, alias="INTERVIEWER_IDLE_PROCESSES", ge=0)
    interviewer_load_threshold: float | None = Field(None, alias="INTERVIEWER_LOAD_THRESHOLD", gt=0)
    interviewer_talker_model: str = Field("deepseek/deepseek-v4.1-flash-1017", alias="INTERVIEWER_TALKER_MODEL")
    # "none" turns reasoning off on the speaking path; anything else is sent as OpenRouter's reasoning effort.
    interviewer_talker_reasoning: str = Field("none", alias="INTERVIEWER_TALKER_REASONING")
    interviewer_director_model: str = Field("deepseek/deepseek-v4.1-flash-1017", alias="INTERVIEWER_DIRECTOR_MODEL")
    # CHANGED 2026-12-10: the default was "medium" and is now "low" (03bc5a6f: 44 % of the director's completion tokens were reasoning, ~2.4 s per
    # brief, over 55 briefs). Set INTERVIEWER_DIRECTOR_REASONING=medium to restore the old behaviour. The post-interview graders no longer read
    # this setting: they use EVALUATION_REASONING below.
    interviewer_director_reasoning: str = Field("low", alias="INTERVIEWER_DIRECTOR_REASONING")
    # Sampling temperature (decided 2026-10-18): moderate for the speaking path so two interviewers do not say the same words, low for the director.
    interviewer_talker_temperature: float = Field(0.7, alias="INTERVIEWER_TALKER_TEMPERATURE", ge=0.0, le=2.0)
    interviewer_director_temperature: float = Field(0.2, alias="INTERVIEWER_DIRECTOR_TEMPERATURE", ge=0.0, le=2.0)
    # The model raced against a slow talker model and used by the director when its own fails; "" turns it off.
    # GLM 5.3 flash cannot turn reasoning off, so it is kept to the lightest effort.
    interviewer_fallback_model: str = Field("z-ai/glm-5.3-flash", alias="INTERVIEWER_FALLBACK_MODEL")
    interviewer_fallback_reasoning: str = Field("minimal", alias="INTERVIEWER_FALLBACK_REASONING")
    # Deepgram Aura-2 voices (English-only; none has an Indian accent): "aura-2-orpheus-en" (male, professional, clear) and
    # "aura-2-athena-en" (female, calm, professional). A woman interviewer gets the female voice. The Indian-accented
    # Flux voices ("flux-naveen-en", "flux-priya-en", "flux-meena-en") still work if named here.
    interviewer_tts_voice: str = Field("aura-2-orpheus-en", alias="INTERVIEWER_TTS_VOICE")
    # Candidates' speech is personal data: Deepgram's model-improvement programme is opted out of (speech-to-text and voice).
    deepgram_mip_opt_out: bool = Field(True, alias="DEEPGRAM_MIP_OPT_OUT")
    interviewer_female_tts_voice: str = Field("aura-2-athena-en", alias="INTERVIEWER_FEMALE_TTS_VOICE")
    # Voice provider: "sarvam" (Bulbul v4 Flash, Indian-English voices) or "deepgram" (the voices above). With "sarvam" the two
    # voices below are Sarvam speaker names, and a missing SARVAM_API_KEY keeps the worker from starting.
    interviewer_tts_provider: str = Field("sarvam", alias="INTERVIEWER_TTS_PROVIDER")
    sarvam_api_key: str = Field("", alias="SARVAM_API_KEY")
    sarvam_tts_model: str = Field("bulbul:v4-flash", alias="SARVAM_TTS_MODEL")
    sarvam_tts_voice: str = Field("shubh_enhi_ads", alias="SARVAM_TTS_VOICE")
    sarvam_female_tts_voice: str = Field("roopa_en_conversational", alias="SARVAM_FEMALE_TTS_VOICE")
    # How long the talker model gets to start answering before the fallback is raced against it, and how long
    # the interviewer keeps trying (saying short fillers meanwhile) before giving up on a reply.
    interviewer_talker_timeout_seconds: float = Field(3.0, alias="INTERVIEWER_TALKER_TIMEOUT_SECONDS", gt=0)
    interviewer_talker_deadline_seconds: float = Field(32.0, alias="INTERVIEWER_TALKER_DEADLINE_SECONDS", gt=0)
    # When the fallback model is raced against a slow talker model (audit 2026-12-12, C9). Unset = INTERVIEWER_TALKER_TIMEOUT_SECONDS, as before.
    # Set it to move only the race: the filler lines and the deadline keep following the talker timeout. A later race costs fewer second requests
    # (each race sends the whole prompt to a second model) and makes a slow reply that much slower.
    interviewer_fallback_race_after_seconds: float | None = Field(None, alias="INTERVIEWER_FALLBACK_RACE_AFTER_SECONDS", gt=0)
    # One director call (was 45 s, then the fallback another 45 s: a brief could be 90 s late and was billed twice; 03bc5a6f used a 27.9 s brief).
    # The fallback model only runs while INTERVIEWER_DIRECTOR_TOTAL_BUDGET_SECONDS (both calls together) has time left.
    interviewer_director_timeout_seconds: float = Field(15.0, alias="INTERVIEWER_DIRECTOR_TIMEOUT_SECONDS", gt=0)
    interviewer_director_total_budget_seconds: float = Field(25.0, alias="INTERVIEWER_DIRECTOR_TOTAL_BUDGET_SECONDS", gt=0)
    # The director's output cap, reasoning included (audit 2026-12-12, C2; it was the client's default 3000). Measured on the stored rounds: a brief
    # is 60-330 tokens of JSON in 03bc5a6f (55 briefs) and 154-550 in the rehearsal fixtures, whose replies were 424-1210 tokens with reasoning
    # (11 briefs, reasoning "low"). A reply cut by the cap is not JSON and is lost, so raise this if INTERVIEWER_DIRECTOR_REASONING goes up.
    interviewer_director_max_tokens: int = Field(2000, alias="INTERVIEWER_DIRECTOR_MAX_TOKENS", ge=600)
    # The brief's schema travels in the request's response_format. The system prompt used to repeat the whole JSON schema (2,946 characters on every
    # request); "compact" names every field, type and allowed value in about a third of that, "full" restores the old text.
    interviewer_director_schema_in_prompt: Literal["compact", "full"] = Field("compact", alias="INTERVIEWER_DIRECTOR_SCHEMA_IN_PROMPT")
    # Reply latency. OpenRouter's `session_id` is its sticky-routing key: every turn of a round then goes to the same upstream provider, so
    # its prompt cache (the 5-9k token prefix) is hit instead of rebuilt (docs: "Sticky sessions expire after 10 minutes of inactivity").
    interviewer_sticky_routing: bool = Field(True, alias="INTERVIEWER_STICKY_ROUTING")
    # Optional hard pin: comma-separated OpenRouter provider names tried in this order for the talker ("" = latency-sorted routing).
    # OpenRouter disables sticky routing when `order` is set, so the first healthy name is the sticky choice; fallbacks stay allowed.
    interviewer_talker_provider_order: str = Field("", alias="INTERVIEWER_TALKER_PROVIDER_ORDER")
    # The same pin for the director ("" = latency-sorted routing, then the first provider that answers is kept for the round). A cache hit needs the
    # same upstream provider every time: 03bc5a6f's director cached 53 % of its 13k-token prompts.
    interviewer_director_provider_order: str = Field("", alias="INTERVIEWER_DIRECTOR_PROVIDER_ORDER")
    # A max_tokens=1 request sent when the interviewer joins and when the candidate enters the room, so the greeting does not pay
    # the cold first call (a round measured 4.4 s with no cached tokens).
    interviewer_warm_up: bool = Field(True, alias="INTERVIEWER_WARM_UP")
    # How long a dispatched interviewer waits in an empty room for the candidate (audit 2026-12-12, C3; it was a fixed 15 minutes of agent room time
    # and an open voice session per abandoned lobby). The API dispatches again at go-live when no interviewer is in the room, so a candidate who
    # reads the instructions for longer still gets one; a candidate who is in the room, or whose session is already live, always gets a grace period.
    interviewer_wait_for_candidate_seconds: float = Field(180.0, alias="INTERVIEWER_WAIT_FOR_CANDIDATE_SECONDS", ge=30)
    # Is the candidate talking to the interviewer? off = today's behaviour; shadow = classify and record only; on = act on it (decided 2026-10-19).
    addressed_check: Literal["off", "shadow", "on"] = Field("on", alias="ADDRESSED_CHECK")
    # The addressed check's judgement calls (audit 2026-12-12, section 2; app/interviewer/addressed.py). Words count as the answer to the interviewer's
    # question only within the window of it (or of their first answer to it), or as the first thing said after it within the longer bound, or when they
    # share content words with it; outside that the other rules and the model decide.
    addressed_answer_window_seconds: float = Field(20.0, alias="ADDRESSED_ANSWER_WINDOW_SECONDS", ge=0)
    addressed_answer_first_turn_seconds: float = Field(60.0, alias="ADDRESSED_ANSWER_FIRST_TURN_SECONDS", ge=0)
    # The one model check's budget (it was 0.8 s at the end of the turn and 1.2 s for the early check). On a timeout the interviewer stays silent while
    # the candidate's code is changing and replies otherwise.
    addressed_timeout_seconds: float = Field(1.2, alias="ADDRESSED_TIMEOUT_SECONDS", gt=0)
    # "Is that one for me?" may be asked again on the same problem after this long (it was once per problem). 0 = once per problem.
    addressed_checkin_every_seconds: float = Field(180.0, alias="ADDRESSED_CHECKIN_EVERY_SECONDS", ge=0)
    # A question-shaped turn that was met with silence is answered after this much quiet (no speech, no typing). 0 = only when they repeat it.
    addressed_silenced_ask_quiet_seconds: float = Field(6.0, alias="ADDRESSED_SILENCED_ASK_QUIET_SECONDS", ge=0)
    # The early model check waits this long for another final transcript segment before it is sent (cost: a turn in several segments pays for one
    # call, not one per segment). The end of the turn sends it at once. 0 = send on every segment, as before.
    addressed_early_debounce_seconds: float = Field(0.3, alias="ADDRESSED_EARLY_DEBOUNCE_SECONDS", ge=0)
    # How the talker's request is laid out (audit C5, 2026-12-12). "split": a problem's notes are one pinned message, identical on every turn on that problem, and
    # the candidate's code is sent only while it changes, so a provider's prompt cache covers them. "legacy": both ride in the per-turn state, as before.
    talker_prompt_layout: Literal["legacy", "split"] = Field("split", alias="TALKER_PROMPT_LAYOUT")
    interviewer_stt_keyterms: bool = Field(True, alias="INTERVIEWER_STT_KEYTERMS")      # nova-3 keyterm prompting from the resume, company and names
    # Speech-to-text provider (decided 2026-10-18): "sarvam" (saaras:v3-realtime over the realtime WebSocket) or "deepgram" (nova-3). Sarvam's realtime
    # model takes the keyterms as a plain-text `prompt` hint; its latency profile is fast, balanced or simulated; the silence that ends a turn on its
    # server-side VAD is Sarvam's own default unless set (in ms, 0 or more). Deepgram stays available as the way back.
    interviewer_stt_provider: str = Field("sarvam", alias="INTERVIEWER_STT_PROVIDER")
    sarvam_stt_stream_type: str = Field("balanced", alias="SARVAM_STT_STREAM_TYPE")
    sarvam_stt_min_silence_ms: int | None = Field(None, alias="SARVAM_STT_MIN_SILENCE_MS", ge=0)
    # Sarvam realtime output mode (livekit-plugins-sarvam STTRealtime: transcribe | translate | verbatim | translit | codemix; it was left at the plugin's
    # "transcribe"). The candidate speaks Hinglish: codemix keeps English words in English inside Hindi speech. `language` is the BCP-47 code the stream
    # starts with, or "auto" for Sarvam's own language identification (the plugin's list; the turn detector then looks its threshold up by the language Sarvam reports).
    sarvam_stt_mode: str = Field("codemix", alias="SARVAM_STT_MODE")
    sarvam_stt_language: str = Field("en-IN", alias="SARVAM_STT_LANGUAGE")
    # Turn-taking (decided 2026-10-18). LiveKit's built-in turn detector (local model, no download) scores from the candidate's audio whether they
    # have finished. A turn it judges finished is committed after this many seconds of silence (it was a flat 1.0 s); one it judges unfinished
    # waits the 3 s ceiling (`agent.ENDPOINTING_MAX_DELAY_S`). Off = no detector and a flat 1.0 s wait. See the comment above TURN_HANDLING in app/interviewer/agent.py.
    interviewer_turn_detector: bool = Field(True, alias="INTERVIEWER_TURN_DETECTOR")
    interviewer_endpointing_min_delay_seconds: float = Field(0.5, alias="INTERVIEWER_ENDPOINTING_MIN_DELAY_SECONDS", gt=0)
    # While a problem is current (coding, thinking aloud, design) the short wait is longer: a candidate who thinks aloud pauses mid-sentence and a
    # reply started on that pause was cut by their next word ten times in live round 03bc5a6f. The conversation parts (greeting, small talk, intro,
    # questions) keep the setting above. 0 = no phase switch (the setting above applies throughout). The run changes it live (agent.LiveKitSpeaker).
    interviewer_endpointing_problem_delay_seconds: float = Field(1.5, alias="INTERVIEWER_ENDPOINTING_PROBLEM_DELAY_SECONDS", ge=0)
    # Long spoken answers (a behavioural question, the deep dive, the candidate's introduction, a side thread) get a wait between the two: the problem
    # wait made every follow-up there a beat late, and the short one answers a pause in the middle of a story. The problem wait above is then only
    # for a coding, LLD or system design problem. 0 = no middle value (the two settings above only, as before 2026-12-12).
    interviewer_endpointing_talk_delay_seconds: float = Field(1.0, alias="INTERVIEWER_ENDPOINTING_TALK_DELAY_SECONDS", ge=0)
    # How many of the candidate's earlier answers (question and answer pairs older than the talker's history) its prompt carries, built by code with
    # no model call (interviewer/digest.py, the answers digest). 0 = none: older answers reach the talker only through the director's summary.
    interviewer_answers_digest_max: int = Field(10, alias="INTERVIEWER_ANSWERS_DIGEST_MAX", ge=0, le=40)
    # How the voice treats the candidate speaking over it: "adaptive" (an ML check that lets "hmm"/"okay" pass as backchannel), "vad" (plain voice
    # activity) or "auto" (the library's environment default, which is plain voice activity in a production worker). See agent.interruption_options.
    interviewer_interruption_mode: Literal["adaptive", "vad", "auto"] = Field("adaptive", alias="INTERVIEWER_INTERRUPTION_MODE")
    # The turn detector's version: "" lets the library choose (the local v1-mini in a production worker, the cloud v1 on LiveKit Cloud or in dev mode), or v1 / v1-mini.
    interviewer_turn_detector_version: str = Field("", alias="INTERVIEWER_TURN_DETECTOR_VERSION")
    # The detector's "this turn is unfinished" line: a score under it waits the long ceiling. The server's calibrated default
    # (0.56 seen live) read short finished replies ("Yes, Ashwin." 0.28, "I don't know." 0.31) as unfinished: each waited 3 s
    # (decided 2026-10-18). 0 = keep the server's default.
    interviewer_eot_unlikely_threshold: float = Field(0.3, alias="INTERVIEWER_EOT_UNLIKELY_THRESHOLD", ge=0, lt=1)
    # Sarvam holds text until this many characters have arrived (or the reply ends) before it starts speaking; its lowest is 30 (default 50).
    sarvam_tts_min_buffer_size: int = Field(30, alias="SARVAM_TTS_MIN_BUFFER_SIZE", ge=30, le=200)
    # Candidate preferences (the live context's `preferences`: language, voice, pace; audit 2026-12-12). A missing or unknown value keeps the
    # settings above. The voice names are a first choice from each provider's catalogue, picked by name and not by ear: listen before relying on them.
    # "" for a voice means "use the configured voice". The pace is the voice's speed multiplier (Sarvam `pace`, Deepgram `speed`).
    sarvam_tts_voice_warm: str = Field("shubh_enhi_companion", alias="SARVAM_TTS_VOICE_WARM")
    sarvam_tts_voice_crisp: str = Field("shubh_enhi_banking", alias="SARVAM_TTS_VOICE_CRISP")
    interviewer_tts_voice_warm: str = Field("aura-2-arcas-en", alias="INTERVIEWER_TTS_VOICE_WARM")
    interviewer_tts_voice_crisp: str = Field("aura-2-apollo-en", alias="INTERVIEWER_TTS_VOICE_CRISP")
    interviewer_tts_pace_slower: float = Field(0.9, alias="INTERVIEWER_TTS_PACE_SLOWER", ge=0.7, le=1.0)
    interviewer_tts_pace_faster: float = Field(1.1, alias="INTERVIEWER_TTS_PACE_FASTER", ge=1.0, le=1.5)
    # The speech-to-text language for a candidate who chose Hinglish or Hindi (Sarvam's code; the mode stays SARVAM_STT_MODE). English keeps SARVAM_STT_LANGUAGE.
    sarvam_stt_language_hindi: str = Field("hi-IN", alias="SARVAM_STT_LANGUAGE_HINDI")
    # Fixed wordings (filler lines, "mm-hm", the ending lines) synthesised once per voice and replayed from a cache on disk (audit 2026-12-12, C4).
    # Off by default: playback from a cache has not been heard in a live round. A miss or any error falls back to normal synthesis.
    interviewer_voice_cache: bool = Field(False, alias="INTERVIEWER_VOICE_CACHE")
    interviewer_voice_cache_dir: str = Field("", alias="INTERVIEWER_VOICE_CACHE_DIR")      # "" = a folder under the system temp directory
    # Cost per round (app/interviewer/cost.py): the price table behind the estimate stored on each run. LIST prices read on 2026-12-12; set your
    # own contract prices here. Sarvam is priced in rupees, the rest in dollars. A cost record, never a score.
    cost_sarvam_stt_inr_per_minute: float = Field(0.49, alias="COST_SARVAM_STT_INR_PER_MINUTE", ge=0)
    cost_sarvam_tts_inr_per_10k_chars: float = Field(20.0, alias="COST_SARVAM_TTS_INR_PER_10K_CHARS", ge=0)
    cost_deepgram_stt_usd_per_minute: float = Field(0.0048, alias="COST_DEEPGRAM_STT_USD_PER_MINUTE", ge=0)
    cost_deepgram_tts_usd_per_1k_chars: float = Field(0.030, alias="COST_DEEPGRAM_TTS_USD_PER_1K_CHARS", ge=0)
    cost_livekit_agent_usd_per_minute: float = Field(0.01, alias="COST_LIVEKIT_AGENT_USD_PER_MINUTE", ge=0)      # 0 when the worker runs on your own server
    cost_inr_per_usd: float = Field(92.0, alias="COST_INR_PER_USD", gt=0)
    # Used only for a model call whose answer carried no cost and for streams closed before their end: the routing price cap, so an upper bound.
    cost_llm_usd_per_m_prompt: float = Field(0.3, alias="COST_LLM_USD_PER_M_PROMPT", ge=0)
    cost_llm_usd_per_m_completion: float = Field(1.2, alias="COST_LLM_USD_PER_M_COMPLETION", ge=0)

    # --- Brief generation schedule ---
    scheduler_enabled: bool = Field(True, alias="SCHEDULER_ENABLED")
    brief_refresh_interval_days: int = Field(7, alias="BRIEF_REFRESH_INTERVAL_DAYS")
    # A brief is regenerated when older than this many days (matches the refresh cadence).
    brief_stale_after_days: int = Field(7, alias="BRIEF_STALE_AFTER_DAYS")
    # Delay between sequential search/LLM calls per combo (rate-limit hygiene).
    brief_inter_call_delay_seconds: float = Field(2.0, alias="BRIEF_INTER_CALL_DELAY_SECONDS")

    # --- Company research pipeline (app/research; spec 2026-10-02) ---
    research_enabled: bool = Field(True, alias="RESEARCH_ENABLED")
    # Weekly run, APScheduler crontab syntax, Asia/Kolkata. Use day NAMES ("mon"): APScheduler numbers
    # weekdays from Monday=0, unlike cron, so digits are a trap.
    research_cron: str = Field("0 2 * * mon", alias="RESEARCH_CRON")
    # Background review of stored pending answer keys; 0 disables the sweep.
    key_review_sweep_minutes: int = Field(30, alias="KEY_REVIEW_SWEEP_MINUTES")
    key_review_sweep_batch: int = Field(10, ge=1, alias="KEY_REVIEW_SWEEP_BATCH")
    # live = real Exa/LLM; record = live + save every response to RESEARCH_FIXTURES_DIR;
    # replay = serve ONLY from saved fixtures (free, deterministic, offline).
    research_mode: Literal["live", "record", "replay"] = Field("live", alias="RESEARCH_MODE")
    research_fixtures_dir: str = Field(".research-fixtures", alias="RESEARCH_FIXTURES_DIR")
    research_concurrency: int = Field(2, alias="RESEARCH_CONCURRENCY", ge=1)
    research_results_per_query: int = Field(5, alias="RESEARCH_RESULTS_PER_QUERY", ge=1)
    research_stale_after_days: int = Field(7, alias="RESEARCH_STALE_AFTER_DAYS", ge=0)
    research_max_roles: int = Field(8, alias="RESEARCH_MAX_ROLES", ge=1)
    # Per-run caps; reaching one auto-pauses the run (raise the cap in the UI, then resume).
    research_max_exa_calls: int = Field(400, alias="RESEARCH_MAX_EXA_CALLS", ge=0)
    research_max_llm_calls: int = Field(2000, alias="RESEARCH_MAX_LLM_CALLS", ge=0)
    # Crash-loop guard: a company found mid-run after this many restarts is failed, not retried.
    research_max_attempts: int = Field(2, alias="RESEARCH_MAX_ATTEMPTS", ge=1)
    research_trace_ttl_days: int = Field(14, alias="RESEARCH_TRACE_TTL_DAYS", ge=1)
    # Run-wide caps on concurrent external calls (cache hits and replay reads are not counted).
    research_exa_concurrency: int = Field(2, alias="RESEARCH_EXA_CONCURRENCY", ge=1)
    research_llm_concurrency: int = Field(4, alias="RESEARCH_LLM_CONCURRENCY", ge=1)
    research_llm_deadline_seconds: float = Field(75.0, alias="RESEARCH_LLM_DEADLINE_SECONDS", gt=0, allow_inf_nan=False)
    research_operation_timeout_seconds: float = Field(90.0, alias="RESEARCH_OPERATION_TIMEOUT_SECONDS", gt=0, allow_inf_nan=False)
    research_max_output_tokens: int = Field(2048, alias="RESEARCH_MAX_OUTPUT_TOKENS", ge=128, le=8192)
    # Profile scoring (item assessment + company context) runs on OpenRouter with its own limits. One call (plus one repair) must finish well inside the API's 120s wait.
    profile_scoring_llm_deadline_seconds: float = Field(90.0, alias="PROFILE_SCORING_LLM_DEADLINE_SECONDS", gt=0, allow_inf_nan=False)
    profile_scoring_max_output_tokens: int = Field(4096, alias="PROFILE_SCORING_MAX_OUTPUT_TOKENS", ge=256, le=8192)
    # Resume parsing: one OpenRouter call chain that must finish inside the API's 120 s wait.
    resume_max_output_tokens: int = Field(8192, alias="RESUME_MAX_OUTPUT_TOKENS", ge=256, le=8192)
    resume_deadline_seconds: float = Field(110.0, alias="RESUME_DEADLINE_SECONDS", gt=0, allow_inf_nan=False)
    # OpenRouter `reasoning` for resume parsing: "none"/"off" disables it, blank sends nothing, else an effort level. 2026-12-11: at
    # default reasoning DeepSeek spent the whole 8,192-token cap thinking and returned no content, so deployed onboarding hung.
    resume_reasoning: str = Field("none", alias="RESUME_REASONING")
    research_chunk_chars: int = Field(4500, alias="RESEARCH_CHUNK_CHARS", ge=1000, le=12000)
    research_max_chunks: int = Field(4, alias="RESEARCH_MAX_CHUNKS", ge=1, le=12)
    # Targeted follow-up searches per company for fields still empty after the main pass (0 = off).
    research_followup_max_queries: int = Field(6, alias="RESEARCH_FOLLOWUP_MAX_QUERIES", ge=0)

    # --- Question set collection ---
    # Bump to force re-collection of the question bank (mirrors PIPELINE_VERSION).
    collection_version: str = Field("v1", alias="COLLECTION_VERSION")
    # GitHub repo tarball host — one request pulls a whole repo (no per-file rate limit).
    github_codeload_base: str = Field("https://codeload.github.com", alias="GITHUB_CODELOAD_BASE")
    github_timeout_seconds: float = Field(60.0, alias="GITHUB_TIMEOUT_SECONDS")
    # Concurrent LLM enrich calls for SD/LLD. Same RPM discipline as EXTRACT_CONCURRENCY.
    question_enrich_concurrency: int = Field(2, alias="QUESTION_ENRICH_CONCURRENCY")
    # Content generation (docs/question-bank.md): parallel generations, output budget per problem,
    # per-call deadline, and the sandbox wall-clock for verifying a DSA reference solution.
    question_content_concurrency: int = Field(6, alias="QUESTION_CONTENT_CONCURRENCY", ge=1, le=32)
    question_content_max_output_tokens: int = Field(5500, alias="QUESTION_CONTENT_MAX_OUTPUT_TOKENS", ge=1024, le=16000)
    # Grounded DSA problems return only prose (the examples are supplied): a small budget fits more calls per minute.
    question_content_grounded_max_output_tokens: int = Field(2600, alias="QUESTION_CONTENT_GROUNDED_MAX_OUTPUT_TOKENS", ge=512, le=8000)
    question_content_deadline_seconds: float = Field(150.0, alias="QUESTION_CONTENT_DEADLINE_SECONDS", gt=0, allow_inf_nan=False)
    question_content_sandbox_timeout_seconds: float = Field(10.0, alias="QUESTION_CONTENT_SANDBOX_TIMEOUT_SECONDS", gt=0, allow_inf_nan=False)
    # A rate-limited call is waited on and retried this many times before an item fails.
    question_content_quota_retries: int = Field(30, alias="QUESTION_CONTENT_QUOTA_RETRIES", ge=0, le=60)
    # DSA problems must prove correct: failed checks go back to the model with the exact failures, this many times.
    question_content_repair_rounds: int = Field(3, alias="QUESTION_CONTENT_REPAIR_ROUNDS", ge=0, le=6)
    # DSA problems are generated only when a validated source statement (with two readable examples) exists:
    # the source's examples are the ground truth the solutions must reproduce. Set true to also generate
    # the rest from the index alone (two solutions must still agree on every test).
    question_content_allow_ungrounded: bool = Field(False, alias="QUESTION_CONTENT_ALLOW_UNGROUNDED")
    # Where the vendored seed data lives (NeetCode list, Kaggle CSV, SD/LLD seed JSON).
    questions_data_dir: str = Field(_DEFAULT_QUESTIONS_DATA_DIR, alias="QUESTIONS_DATA_DIR")
    # --- Question bank: live sources ---
    kaggle_username: str = Field("", alias="KAGGLE_USERNAME")
    kaggle_key: str = Field("", alias="KAGGLE_KEY")
    kaggle_leetcode_dataset: str = Field("gzipchrist/leetcode-problem-dataset", alias="KAGGLE_LEETCODE_DATASET")
    neetcode_repo: str = Field("dipjul/NeetCode-150", alias="NEETCODE_REPO")
    neetcode_ref: str = Field("main", alias="NEETCODE_REF")
    machine_coding_repo: str = Field("lavakumarThatisetti/Machine-Coding-Round", alias="MACHINE_CODING_REPO")
    machine_coding_ref: str = Field("master", alias="MACHINE_CODING_REF")
    # Behavioural/HR scrape sources (Amazon LP + Googleyness are vendored JSON under <data_dir>/behavioural/).
    tih_repo: str = Field("yangshun/tech-interview-handbook", alias="TIH_REPO")
    tih_ref: str = Field("main", alias="TIH_REF")
    rohan_behavioural_repo: str = Field("rohan-paul/Awesome-JavaScript-Interviews", alias="ROHAN_BEHAVIOURAL_REPO")
    rohan_behavioural_ref: str = Field("master", alias="ROHAN_BEHAVIOURAL_REF")

    # --- Interview blueprint (prep phase; docs/superpowers/specs/2026-10-07-interview-blueprint-design.md) ---
    # Output cap for the blueprint's LLM stages (persona, personalization, playbooks, answer keys). Truncated
    # replies get a repair round plus BLUEPRINT_TRANSIENT_RETRIES fresh attempts instead of a bigger budget.
    # A playbook from claude-haiku-5.5 runs ~6-8k completion tokens, so the cap stays well above that: a
    # shorter one cuts every reply off, no JSON can be salvaged and prep fails (2026-12-10, session 03bc5a6f).
    blueprint_openrouter_max_output_tokens: int = Field(12000, alias="BLUEPRINT_OPENROUTER_MAX_OUTPUT_TOKENS",
                                                        ge=1024, le=32000)
    # Deadline of one LLM call, including its fallback models.
    blueprint_deadline_seconds: float = Field(300.0, alias="BLUEPRINT_DEADLINE_SECONDS", ge=10)
    # OpenRouter `reasoning` for blueprint calls: "" = provider default (field not sent), "none"/"off" = disabled,
    # otherwise an effort level (e.g. "low").
    blueprint_reasoning: str = Field("", alias="BLUEPRINT_REASONING")
    # Review calls only. 2026-12-11: at default reasoning DeepSeek spent the whole output cap on reasoning and returned empty review replies (spec Findings, Task 7).
    blueprint_review_reasoning: str = Field("none", alias="BLUEPRINT_REVIEW_REASONING")
    # Deadline of one review call (fails once, no retry of a bad reply).
    blueprint_review_deadline_seconds: float = Field(60.0, alias="BLUEPRINT_REVIEW_DEADLINE_SECONDS", ge=5)
    # Concurrent LLM calls inside one run (playbooks fan out one call per slot).
    blueprint_concurrency: int = Field(4, alias="BLUEPRINT_CONCURRENCY", ge=1, le=16)
    @property
    def blueprint_parallel(self) -> int:
        """Parallel LLM calls in a run."""
        return self.blueprint_concurrency

    # Persona and personalization run beside the answer keys; false restores the strictly sequential order (kill switch).
    blueprint_overlap_stages: bool = Field(True, alias="BLUEPRINT_OVERLAP_STAGES")
    # Whole-run ceiling; the API times a run out a little later (BLUEPRINT_RUN_TIMEOUT_MINUTES).
    blueprint_run_timeout_seconds: float = Field(900.0, alias="BLUEPRINT_RUN_TIMEOUT_SECONDS", ge=30)
    # Waits for a rate-limited call, as in question-content generation.
    blueprint_quota_retries: int = Field(20, alias="BLUEPRINT_QUOTA_RETRIES", ge=0, le=60)
    # Retries of one LLM call on a transient failure (a malformed or truncated reply, a dropped connection).
    blueprint_transient_retries: int = Field(2, alias="BLUEPRINT_TRANSIENT_RETRIES", ge=0, le=10)
    # Runs executing at once; the rest queue.
    blueprint_max_parallel_runs: int = Field(3, alias="BLUEPRINT_MAX_PARALLEL_RUNS", ge=1, le=32)
    # Run traces are kept this long, except the run behind a session's current blueprint.
    blueprint_run_retention_days: int = Field(30, alias="BLUEPRINT_RUN_RETENTION_DAYS", ge=1)
    # Selection weights (§7.4) as JSON overrides of the defaults in app/blueprint/selection.py.
    blueprint_selection_weights: str = Field("", alias="BLUEPRINT_SELECTION_WEIGHTS")

    # --- Langfuse tracing (OPTIONAL) ---
    # New runtime dependency, kept OPTIONAL: the service starts and runs without the `langfuse`
    # package installed. Tracing is a NO-OP unless enabled AND both keys are set (see app/obs).
    langfuse_enabled: bool = Field(False, alias="LANGFUSE_ENABLED")
    langfuse_public_key: str = Field("", alias="LANGFUSE_PUBLIC_KEY")
    langfuse_secret_key: str = Field("", alias="LANGFUSE_SECRET_KEY")
    langfuse_host: str = Field("https://cloud.langfuse.com", alias="LANGFUSE_HOST")

    # --- Logging --- set to DEBUG for the most verbose output.
    log_level: str = Field("INFO", alias="LOG_LEVEL")


@lru_cache
def get_settings() -> Settings:
    return Settings()
