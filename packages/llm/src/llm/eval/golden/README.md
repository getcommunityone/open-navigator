# Golden meetings (#446)

One JSON file per hand-checked meeting, named `<meeting_id>.json`, read by `python -m llm.eval.score_golden`.
The format, the scores and how to add a meeting: `web_docs/docs/development/golden-meetings.md`.

Only real meetings, checked by a person against the recording or transcript, go here. Never a made-up example: the scorer's
tests build their own synthetic meetings (`packages/llm/tests/test_score_golden_446.py`).
