"""Email and text jobs (#3577, #3578, #3783): Our Town Weekly (the weekly town newsletter) and topic alerts.

``python -m core_lib.notify.weekly_email --week YYYY-MM-DD [--send] [--only-user N]``: the Monday email, with "Your
topics this week" for readers who keep alerts weekly. ``python -m core_lib.notify.alerts [--send] [--day YYYY-MM-DD]
[--only-user N]``: records topic alert matches and sends the daily alert email. Dry run by default.
``python -m core_lib.notify.text_alerts [--send] [--only-user N]``: texts readers with a confirmed number one confirmed
item a day (#3783), through ``core_lib.sms``.
Design: ``web_docs/docs/development/weekly-email-and-alerts-design.md``. Sending goes through ``core_lib.email``; these
jobs read the API database (readers, follows, sends) and the serving database (editions) with plain SQL and know
nothing about the API's models. Logs hold counts only: never an address, a token, a user id or a connection string.
"""
