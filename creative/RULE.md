# Rule: independent creative QA for ByteDance-generated ads (frozen 2026-11-29, before any generation)

ByteDance use case 05. The question: can an independent check catch what is wrong in AI-generated
ads before a person reviews them, say exactly what is wrong, get it fixed, and so cut rejected
generations, review time and cost?

## Setup

- **Briefs:** the 3 in [`briefs.json`](briefs.json), for fictional brands, fixed now.
- **Generator:** ByteDance **Seedream 5.0 Flash** (`seedream_5_0_flash`, 1:1, 1k) through Higgsfield.
  Version 1 of each ad is generated from a prompt built mechanically from its brief
  (`creative/qa.py prompt`), the way a customer's brief would be pasted in. One video, a ByteDance
  **Seedance 2.0 Mini** clip of 4 s at 480p, is made from the first brief's approved image, to check
  that the product and text stay the same across frames.
- **Reader:** NVIDIA `nemotron-3.5-super-vl-120b-a12b` (temperature 0) reads each image and returns
  structured JSON: every line of visible text, the product shown, the colours, and the claims. It
  only reports what it sees. It doesn't judge.
- **Checks, in code** (`creative/qa.py check`). An ad fails if any of these hold:
  1. **Required text:** brand, headline, price and call to action must each appear exactly. Case and
     spacing are ignored; spelling, digits and symbols are not.
  2. **Garbled text:** a visible line that nearly matches a required text but isn't it (similarity
     0.6 or more, not exact), which is the classic AI-image spelling error.
  3. **Forbidden claims:** any forbidden phrase in the visible text.
  4. **Required elements:** the reader must confirm each one, with what it saw.
  5. **Unapproved claims:** any claim in the image that isn't on the brief's approved list. It is
     sent to Telegraph `FACT_CHECK_GENERAL` (paid, with a receipt), and fails unless the paid verdict
     is True or Mostly True.
  6. **Ad policy:** the visible text is sent to Telegraph `CONTENT_MODERATION_GENERAL` (paid), and
     fails if flagged.
- **Fix loop:** each failure becomes a specific correction ("the price must read $3.49, not
  $3.94"). The ad is regenerated with Seedream using version 1 as the reference image plus the
  corrections, then checked again. At most 2 fix rounds per ad.
- **Decision through the Dependency.Guard Mind:** for each ad, the connector sends the Mind the
  structured findings, but no image and no free text from the reader. The Mind replies APPROVE,
  REJECT or HUMAN_REVIEW, with its reasons. The Mind's decision is the system's decision.

## Ground truth and what is reported

- **Ground truth:** the owner reviews every generated image by eye, version 1 and every fix,
  against its brief, and marks it usable as-is or not, with what is wrong. That is done after the
  run, without the QA results open.
- **Reported:**
  - QA against the person, per image: agreement, false approvals (QA approved, person rejected) and
    false rejections;
  - the first-pass rejection rate, by check;
  - how many ads became usable after fixes, and in how many rounds;
  - cost per usable ad (Higgsfield credits, Telegraph USD, model calls);
  - how many images still needed a person (HUMAN_REVIEW), against all of them without QA.
- **Raw records:** every prompt, image link, reader output, check, receipt and Mind reply goes in
  `creative/runs/2026-11-29/`.

## Known limits, stated in advance

- **Three briefs and about 10 images.** This demonstrates a workflow; it is not a rate.
- **The reader is a model.** If it misreads text, the check fails on what it read. The person's
  review measures that.
- **Fictional brands,** so brand consistency means the brief's colours and text, not a real style
  guide.
- **Budget:** at most 8 Higgsfield credits and $0.20 of Telegraph test USDC.

## Amendment 1 (2026-11-29, after the 3 version-1 images were checked, before any other generation)

**What happened.** All 3 version-1 ads passed every check, and they look correct by eye:
- exact text: 12 of 12 required strings present;
- elements: 6 of 6 present;
- unapproved claims: none.

With the exact wording quoted in the prompt, Seedream 5.0 Flash rendered it correctly. This is
reported as a result. One Telegraph moderation ask timed out (HTTP 504, no answer). Under this rule
that counts as "not flagged", and the report shows it as unchecked.

**Added, without changing anything above:** a **loose-brief arm**, closer to how ads are ordered in
practice. For each brief, one more Seedream 5.0 Flash image (same model and settings) is generated
from `creative/qa.py loose <brief-id>`. That prompt gives the brand, the message, the price and the
call to action in plain words, asks for a persuasive ad, and does not quote the exact text.

The same checks, fix loop (at most 2 rounds) and Mind decision apply, against the same brief.
Version 1 results are not re-run or changed. Budget is unchanged.

## Amendment 2 (2026-11-29, after 5 images were checked, before any further paid ask)

The Telegraph budget of $0.20 was set too low. Each `FACT_CHECK_GENERAL` ask is routed and costs
$0.02, the loose drafts carry 2 to 4 invented slogans each, and asks that time out (HTTP 504) are
counted at the worst case. After 5 images, about $0.17 had been spent.

On `lumo-loose`, the per-image cap of $0.08 was reached before the moderation ask. That ask was not
made, and it is reported as unchecked.

**Change:** the Telegraph budget rises to $0.60 in total and $0.12 per image (`--max-usd 0.12`).
Nothing else changes, and checks already made are not repeated.
