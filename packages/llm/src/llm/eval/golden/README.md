# Golden meetings (#446, #5606)

One JSON file per hand-checked meeting, named `<meeting_id>.json`, read by `python -m llm.eval.score_golden` and
`python -m llm.eval.suite`. The format, the scores and how to add a meeting:
`web_docs/docs/development/golden-meetings.md` and `web_docs/docs/development/evals.md`.

Only real meetings, checked by a person against the recording or transcript, go here. Never a made-up example: the scorer's
tests build their own synthetic meetings (`packages/llm/tests/test_score_golden_446.py`).

Human-reviewed production corrections in `dbt_project/seeds/reviewed_meeting_summary.csv` are promoted here via:

```bash
python -m llm.eval.promote_reviewed --write
python -m llm.eval.promote_reviewed --check
```
