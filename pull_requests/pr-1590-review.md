---
pr: 1590
branch: fix/1589-story-tile-flight
title: "fix(stories): keep tile flights below the story divider"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: Codex and read-only reviewer
verdict: approve
---

# PR Review: Story tile flight boundaries

## Summary

A straight-line flight begins once both ends supply five visible tiles below the story divider. The canvas clips above the divider and around the active story copy. The waiting phase leaves the display clear.

## Scope of Change

Story flight provider, outgoing snapshot hook, tile capture and matching tests, and the data stories guide.

## Findings

Review flagged opacity inherited from a hidden panel and old viewport snapshots. Capture checks computed visibility, including ancestor opacity. The hook keeps only a recent snapshot of the actual outgoing panel and invalidates it on inner scrolling and resizing.

## Scans

Clean for secrets, fabricated served data, private personal data, and destructive data changes.

## Test Coverage and CI

The focused tile tests passed. A Chromium harness confirmed that four-to-five and five-to-four draw no pixels, and that a five-to-five flight draws below the divider and outside the heading region. Required CI must pass on the final head before merging.

## Verdict

Approve after required checks pass.
