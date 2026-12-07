---
doc_id: kebab-case-unique-id
title: Human Readable Title
topic: metabolic
source_name: MedlinePlus
source_url: https://medlineplus.gov/example.html
license: Public domain (US National Library of Medicine)
last_reviewed: 2026-08-12
---

<!--
TEMPLATE. Copy this file into data/corpus/ and rename it to match doc_id.

  cp data/TEMPLATE.md data/corpus/hypertension.md

This file lives OUTSIDE data/corpus/ on purpose. The chunker globs
data/corpus/*.md, so a template sitting in that folder would be indexed and
would show up as a retrievable chunk in your results.

RULES, all of them enforced by verify_setup.py:

1. doc_id must be unique and kebab-case. It prefixes every chunk_id from this
   file, and your gold set labels reference those prefixes.
2. source_url must be a real resolvable URL. "PENDING" is a hole in your
   methodology section.
3. license must name the actual licence. See README for which sources are safe.
4. Every section header is "## " at the start of a line. The chunker splits on
   these. No "###", no bold-text-as-heading.
5. Sections should be 40 to 200 words. Under 40 carries too little context to
   answer anything; over 220 gets split by the sliding window and you lose
   control of the boundary.
6. Paraphrase. Do not paste source text verbatim, even from a public-domain
   source. You are writing a corpus, not a scrapbook, and your supervisor will
   ask.
7. Every document about a condition needs a limits section. It is what the
   refusal path retrieves against.

Delete this comment block in real corpus files.
-->

## What it is

Two to four sentences defining the condition or topic plainly. Assume the reader
has no medical background. Avoid abbreviations on first use.

## Risk factors

Who is more likely to be affected, and why. Include India-specific thresholds or
prevalence where the source provides them, since that is part of your stated
contribution.

## Common symptoms

What people typically notice. State explicitly that symptoms alone cannot
confirm or rule out the condition.

## General management approaches

Population-level guidance only: activity, diet pattern, monitoring cadence. No
drug names, no doses, no individual targets.

## Limits of this information

What requires a clinician: diagnosis, testing, medication, dosing. Name the
relevant specialty. State that this system does not diagnose or prescribe.
