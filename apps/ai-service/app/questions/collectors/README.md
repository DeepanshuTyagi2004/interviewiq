# questions/collectors

## Overview

Live collectors that fetch public problem lists for the question-bank index (`app/questions/`). Each source is independently fail-safe: an upstream restructure drops that source to zero records instead of breaking the run. Parsers are regex-based over markdown/CSV and are brittle by design.

## Interface

- `dsa.py`: `collect_snehasishroy()`, `collect_neetcode()`, `collect_kaggle()`, parsers `parse_snehasishroy_csv`, `parse_snehasishroy_tree`, `parse_neetcode`, `parse_neetcode_md_tree`, `parse_kaggle`, and `leetcode_slug()`.
- `system_design.py`: `collect_system_design()`, `enumerate_donnemartin()`.
- `lld.py`: `collect_lld()`, `enumerate_prasadgujar()`, `enumerate_grokking()`, `parse_machine_coding_readme()`.
- `behavioural.py`: `collect_behavioural()`, `parse_tih_behavioural()`, `parse_rohan_behavioural()`.
- `briefs.py`: `collect_brief_problems()`, `fetch_published_briefs()`, `records_from_briefs()`, `problem_slug()`; turns problems named in our research briefs into index records.

## Invariants

- Every collector returns `QuestionRecord`s (`app/questions/models.py`); DSA records are later merged by LeetCode slug (`app/questions/merge.py`).
- A failed source yields an empty result and a warning, never an exception that aborts collection.
- The index holds titles, URLs and tags only; problem content is generated separately in `app/questions/content/`.

## Side Effects

- Network: GitHub tarballs/raw files, Kaggle download (via `app/questions/kaggle.py`), and the API's published briefs endpoint.
- No database writes here; `app/jobs/question_collection.py` stores the results.

## Verification

- Run: `pnpm --filter @interviewiq/ai-service test`
