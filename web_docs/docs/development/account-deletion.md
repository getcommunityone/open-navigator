---
title: Account deletion
description: What happens when a reader deletes their account, why a hidden name stays hidden, and how to delete an account someone asks us to delete by email.
---

# Account deletion

Issue: [#4294](https://github.com/getcommunityone/open-navigator/issues/4294). The reader's version of this page is
[Data Deletion Request](../legal/data-deletion.md).

## How it works

- **Where:** Settings → My account → Profile → Delete account. It asks once more before deleting.
- **API:** `DELETE /api/me`, signed in, answers 204. If any part fails it answers 503 and nothing is deleted.
- **Code:** `delete_account` in `api/account_deletion.py`. Facebook's data deletion callback uses the same function.

| Data | What happens |
| --- | --- |
| Follows, saved places, email settings, alerts, phone number, email and text records, page claims | Deleted with the account (foreign keys) |
| Other readers' follows of this account | Deleted |
| Pending newsletter sign-ups for the same address | Deleted |
| Contact form messages from the same address | The address is cleared; the name, subject and row stay, as its [retention rule](contact-form-privacy.md) does |
| Data center job links an admin added | Stay, without the account |
| Requests to hide a name or remove a quote (`speaker_claim`) | Stay in force, with the account and everything typed cleared |
| Obituaries and obituary removal requests | Not touched, including the sender's address: they aren't tied to an account |

## A hidden name stays hidden

A resident can ask us to hide their name or remove their quote (#1064). That request was a row tied to their account, so
deleting the account used to delete the request, and the name would have come back. Now the row stays, holding only the
quote's id, the action and its status. A moderator can still decide a waiting request, but can't undo an approved one once
the account is gone (409): the person can't ask again.

This needs migration `132_speaker_claim_outlives_account.sql`, which lets `speaker_claim.user_id` be empty for a hide or
remove. On a database without it, deleting an account that has such a request answers 503 and changes nothing. Other
accounts delete normally.

## Deleting an account by hand

When someone asks by email, first check that they own the address. Then run this from the repository root, with the API's
database settings loaded. Don't remove the `user` row with SQL: that would bring hidden names back.

```python
from api.account_deletion import delete_account
from api.database import SessionLocal
from api.models import User

with SessionLocal() as db:
    user = db.query(User).filter(User.email == "THE ADDRESS").one()
    delete_account(db, user)
    db.commit()
```

## Adding a table that names a user

Give its foreign key `ON DELETE CASCADE`, or `SET NULL` when the row should outlive the person.
`tests/test_account_deletion_4294.py` fails otherwise. A table keyed by email has no foreign key, so clear it in
`delete_account`, and add it to the table above.
