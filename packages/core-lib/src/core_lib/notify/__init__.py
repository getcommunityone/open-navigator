"""Email jobs (#3577, #3578): the weekly place paper email, and later topic alerts.

``python -m core_lib.notify.weekly_email --week YYYY-MM-DD [--send] [--only-user N]``. Dry run by default.
Design: ``web_docs/docs/development/weekly-email-and-alerts-design.md``. Sending goes through ``core_lib.email``; these
jobs read the API database (readers, follows, sends) and the serving database (editions) with plain SQL and know
nothing about the API's models. Logs hold counts only: never an address, a token, a user id or a connection string.
"""
