# db

## Overview

Motor (async MongoDB) connection and data access for the intelligence database (`MONGODB_DB`, default `interviewiq_intelligence`). Other packages keep their own collection modules (blueprint, evaluation, interviewer, research stores).

## Interface

- `mongo.py`: `connect()`, `ensure_indexes()`, `ping()`, `get_db()`, `close()`; collection names `EXPERIENCES` (`experiences`), `INTERVIEW_BRIEFS` (`interview_briefs`), `INTERVIEW_QUESTIONS` (`interview_questions`).
- `repositories.py`: experiences (`upsert_experiences`, `paginate_experiences`), briefs (`upsert_brief`, `get_brief`, `list_brief_summaries`, `clear_briefs`, `prune_briefs`, `brief_rounds`, `stored_states`), questions (`upsert_question`, `query_questions`, `count_questions_matching`, `question_stats`, `questions_needing_content`, `update_question_content`, `clear_questions`), and `UnverifiedContentError`.

## Invariants

- `connect()` fails fast: an unreachable MongoDB stops startup.
- `update_question_content` refuses unverified content: DSA and online-assessment content must have status `verified` (`_PROVEN_ONLY`), others `verified` or `generated`.
- Callers get the database through `get_db()`; nothing else opens its own client.

## Side Effects

- Opens a Mongo connection pool and creates indexes at startup.
- Reads and writes the three collections above.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
