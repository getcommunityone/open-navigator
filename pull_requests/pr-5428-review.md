---
pr: 5428
branch: fix/5419-redact-place-decisions
title: "fix(privacy): redact private applicants and home addresses in decided items"
author: owner
reviewed_at: 2026-12-26
reviewer: antigravity
verdict: approve-with-nits
---

# PR Review: fix(privacy): redact private applicants and home addresses in decided items

## Summary
Passes `GET /api/places/{jurisdiction_id}/decisions` responses through serve-time privacy redaction (`api/privacy_redaction.py`), so private applicants appear as `"First L."` and home addresses (plus their coordinates) are omitted while public officials and business/public-place addresses stay unchanged (`#5419`). Response field names are unchanged (`jurisdiction_name` is fetched only in SQL for place-scoped official lookup and omitted from the response).

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. `api/privacy_redaction.py` has 26 pre-existing `UP045` lint items (`Optional[X]` vs `X | None`) on untouched lines; left untouched to keep this privacy fix minimal.
2. When a title redacts a private person alongside a business address in the same sentence, the conservative check drops the address from `location_text` (never under-redacts).

## Verification
- `pytest -q tests/test_api_place_decisions.py tests/test_privacy_redaction_api.py`: `84 passed`.
- `ruff check api/routes/place_decisions.py tests/test_api_place_decisions.py`: `All checks passed!`.
- GitHub Actions checks pending at review commit time.

## Scans
- Secrets: clean.
- Privacy / personal data: fixes serve-time redaction for private applicants, home addresses, and paired coordinates in decided items; unit tests cover both private redaction and keeping public officials / business addresses intact.
- Fabricated data / nonprofit neutrality: clean.

## Verdict
approve-with-nits.
