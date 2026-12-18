---
title: Volunteer with CommunityOne Navigator
description: Choose a first task reviewing code, checking local records, finding sources or monitoring a meeting crawler.
format: md
---

# Volunteer with CommunityOne Navigator

Know your school board better than you know Python? Start with a meeting you followed. You can check a decision
against the minutes using just a browser.

**Join first on [DemocracyLab](https://www.democracylab.org/projects/1951).** We do not accept unsolicited
pull requests from public forks — see [CONTRIBUTING.md](https://github.com/getcommunityone/open-navigator/blob/main/CONTRIBUTING.md).
Apply for a role there; after you are accepted, pick a first task below with the maintainer.

We're looking for [five volunteers](https://github.com/getcommunityone/open-navigator/issues/3790) who can give
**2 to 4 hours a week for at least 3 months**. Pick one role and one city, county or school district to start.

## Reserve a first task

1. Apply on our [DemocracyLab project](https://www.democracylab.org/projects/1951) if you have not already.
2. Check the comments on [issue #3790](https://github.com/getcommunityone/open-navigator/issues/3790) for other
   volunteers covering your area. Tell the maintainer, @jcbowyer, which role, place and first task you want.
   GitHub comments are public. Leave out personal contact details and home addresses.
3. Search [open issues](https://github.com/getcommunityone/open-navigator/issues) and
   [pull requests](https://github.com/getcommunityone/open-navigator/pulls) for the same work. Check with the
   maintainer if someone has claimed it or it has the `cloud-agent` label. Pick an available task.
4. Follow the [contribution and privacy rules](https://github.com/getcommunityone/open-navigator/blob/main/AGENTS.md).
   Before changing files, start with a work issue and comment there with your branch name. We track tasks on GitHub
   and plan them in Jira's SCRUM project.

## Choose a role

### Review code

Pick a pull request for the data pipeline, API or web app. Read its issue, trace a change through the
[code walkthrough](./development/code-walkthrough.md) and use the [quick start](./quickstart.md) for local setup.
Follow the [review rubric](https://github.com/getcommunityone/open-navigator/blob/main/.claude/review-rubric.md).
Check correctness, tests, data quality and privacy. Leave a review on the pull request explaining what you
verified and any changes needed.

### Check your town

Find a meeting on [CommunityOne](https://www.communityone.com). Compare the date, officials and a decision with
the government's published minutes. An agenda shows what was planned. The minutes tell you what happened.
For a mistake or omission, file or update an issue with both links, the agenda item and the correction.
Avoid quoting private residents or identifying children.

### Find a missing source

Start at the government's official website. Follow its links to a public agenda archive, minutes or video.
Check that the governing body and meeting date match. Use the [source checklist](./development/adding-data-sources.md)
and add the government, platform and URL to the work issue using the
[meeting source format](./development/meeting-source-history.md). Include a meeting link as evidence.
Work with the maintainer to add the source and verify that the meeting appears.

### Monitor a community crawler

Pick a [reported scraper problem](https://github.com/getcommunityone/open-navigator/issues?q=is%3Aopen%20is%3Aissue%20label%3Abug%20scrapers).
Ask the maintainer for the latest run results or arrange a supervised run for your area. Check the configured
source against the official portal. Compare the newest meeting found with the newest one posted. Record the run
date, source URL, result and any missing meetings on the issue.

Use only public sources that permit automated access. Identify the crawler as `open-navigator`, make one slow
request at a time per host and respect crawl delays. Stop at a login, paywall, CAPTCHA, 403 or 429 and report
the obstacle. Never share credentials or raw logs containing personal data.

## Record the result

Return to [issue #3790](https://github.com/getcommunityone/open-navigator/issues/3790) with your role, place and a
link to your review, issue, source addition or run check. If the town review found no errors, link to the records
you compared and say what matched. This helps the next volunteer choose a different task.
