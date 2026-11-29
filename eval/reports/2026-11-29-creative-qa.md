# Independent creative QA for ByteDance-generated ads (29 Nov 2026)

ByteDance use case 05. The question was whether an independent check can catch what is wrong in
AI-generated ads, say exactly what is wrong, get it fixed, and leave a person less to review.

**Rule:** [`creative/RULE.md`](../../creative/RULE.md), frozen in `24ac762` before any generation.
- Amendment 1 (`dffabd9`) added a loose-brief arm, after all 3 exact-prompt drafts had passed.
- Amendment 2 (`55ac110`) raised the Telegraph budget before any further paid ask.

## Config

- **Briefs:** 3 fictional brands, a cold brew, a desk lamp and a running shoe
  ([`creative/briefs.json`](../../creative/briefs.json)). Each brief has exact required text,
  required elements, approved claims and forbidden claims.
- **Generator:** ByteDance **Seedream 5.0 Flash** through Higgsfield, 1:1, 1k.
- **Reader:** NVIDIA **Nemotron 3.5 Super VL**. It reports text, elements and claims, and doesn't
  judge.
- **Checks:** code compares the reading with the brief ([`creative/qa.py`](../../creative/qa.py)).
  Unapproved claims went to Telegraph `FACT_CHECK_GENERAL`, and the visible text to
  `CONTENT_MODERATION_GENERAL`, both paid through Anjoman with receipts.
- **Decision:** the **Dependency.Guard Mind** decided each image (APPROVE, REJECT or
  HUMAN_REVIEW) from the structured findings, through
  [`mind/connector/creative.mjs`](../../mind/connector/creative.mjs).
- **Ground truth:** the project owner reviewed all 11 images on a shuffled, numbered sheet with the
  briefs and no QA results ([`review_sheet.jpg`](../../creative/runs/2026-11-29/review_sheet.jpg)),
  answering "usable as-is?".
- **Raw records:** every image, reading, check, receipt, the Mind's full reply and the review are in
  [`creative/runs/2026-11-29/`](../../creative/runs/2026-11-29/).

## Results

| Image | Arm | QA (code) | What it caught | Mind | Person |
|---|---|---|---|---|---|
| kopi-nusa-v1 | exact prompt | pass | | APPROVE | yes |
| lumo-v1 | exact prompt | pass (moderation: no answer) | | **HUMAN_REVIEW** | yes |
| rivo-v1 | exact prompt | pass | | APPROVE | yes |
| kopi-nusa-loose | loose brief | fail | headline "COLD BREW NO SUGAR!"; invented "SMOOTH BOLD REFRESHING!" | REJECT | yes |
| kopi-nusa-loose-fix1 | fix 1 | pass | | APPROVE | yes |
| lumo-loose | loose brief | fail | 4 invented slogans ("Work brighter.", "Live lighter.", ...) | REJECT | no |
| lumo-loose-fix1 | fix 1 | fail | invented "FOCUS FLOW" on the laptop screen | REJECT | yes |
| lumo-loose-fix2 | fix 2 | pass | | APPROVE | **no** |
| rivo-loose | loose brief | fail | **price "$89,99"**; 2 invented slogans, one a speed claim | REJECT | yes |
| rivo-loose-fix1 | fix 1 | fail | **price still "$89,99"** | REJECT | yes |
| rivo-loose-fix2 | fix 2 | fail | **price still "$89,99"** | REJECT | no |

### What the generator did

- **Exact-prompt drafts:** with the brief's wording quoted in the prompt, all **3 of 3 passed**
  every check (12 of 12 required strings, 6 of 6 elements).
- **Loose-brief drafts,** written the way ads are usually ordered: all **3 of 3 failed.**
  - They invented 9 lines that no brief approved.
  - One rendered the price as "$89,99".
- **Fix loop:**
  - the coffee ad was fixed in 1 round;
  - the lamp ad took 2 rounds, because the first fix removed 4 slogans and added a new one;
  - the shoe price was never fixed. Seedream copied the comma from its reference image in both
    rounds, and the QA blocked it all 3 times.
- **Result: one usable ad per brief.** The Mind picked kopi-nusa-v1, lumo-loose-fix2 and rivo-v1.

### Against the person

- **The QA code agreed with the person on 6 of 11 images.**
  - **False approval, 1** (QA passed, the person rejected): lumo-loose-fix2. The person gave no
    reason.
  - **False rejections, 4** (QA failed, the person accepted): kopi-nusa-loose, lumo-loose-fix1,
    rivo-loose and rivo-loose-fix1.
- **The Mind decided 10 images and agreed with the person on 5.** It sent 1 to a person.
- **Every one of the 4 "false rejections" breaks the written brief.** Each carries an unapproved
  slogan, a wrong price, or both:
  - the person accepted 2 images that print **$89,99 instead of $89.99**, and rejected a third with
    the identical price;
  - the person accepted images with invented copy that the brief doesn't allow.

  The person judged whether an ad was usable overall; the QA judges against the brief. We report
  the disagreement as it is, without re-labelling either side.
- **Reading it plainly:**
  - Against a quick human judgement, this QA is **stricter than a person**.
  - It catches defects a person passed: a wrong price twice, and invented claims.
  - It also flags punctuation and copy that a person may be happy to ship.
  - Against the written brief, every QA failure is a real deviation that we checked by eye.
  - Its one possible miss (lumo-loose-fix2) has no stated reason yet.

### Second review (careful, not blind)

The owner said the first review had been quick, and did a second one strictly against the brief:
- **Sheet:** the same numbered sheet, answered as A to K for #1 to #11, confirmed by the owner.
- **Not blind:** the owner had seen a summary of the QA findings first.
- **Both reviews are kept** ([`review.json`](../../creative/runs/2026-11-29/review.json),
  [`review2.json`](../../creative/runs/2026-11-29/review2.json)); neither replaces the other.

| | Review 1 (quick, blind) | Review 2 (careful, not blind) |
|---|---|---|
| QA agrees with the person | 6 of 11 | **7 of 11** |
| QA approved, person rejected | 1 | 1 (kopi-nusa-v1: "extra slogan") |
| QA rejected, person accepted | 4 | 3 (lumo-loose, rivo-loose, rivo-loose-fix1) |
| Mind agrees (of 10 it decided) | 5 | **6** |

**What the second review shows:**
- **The wrong price was still missed twice.** The person rejected rivo-loose-fix2 for "price
  $89,99", but accepted rivo-loose and rivo-loose-fix1, which print the same "$89,99". This is the
  plainest case for an exact automatic check: even a careful look missed a comma.
- **The person accepted lumo-loose,** which carries 4 slogans the brief doesn't allow.
- **The person rejected kopi-nusa-v1 for "extra slogan".** Its can label reads "COLD BREW". The QA
  reads text on the product as packaging, not ad copy; the person counted it. Both readings are
  defensible, and the QA's brief has no rule for packaging text, which is a gap worth closing.
- **On the 3 exact-prompt ads, both reviews and the QA mostly agree.** On the loose-brief ads, the
  person and the QA disagree most, because the person is more lenient on invented copy than the
  brief is.

## Telegraph and costs

| | |
|---|---|
| Seedream images | 11 × 0.5 = **5.5 Higgsfield credits** |
| Telegraph | $0.28 recorded across `FACT_CHECK_GENERAL` and `CONTENT_MODERATION_GENERAL`, each with a receipt |
| Telegraph reliability | 4 asks got no answer (HTTP 504), counted as possibly charged. The escrow's unbilled total moved by about $0.32 |
| NVIDIA reader | free tier, about 20 s per image |
| Per usable ad | about 1.8 credits and $0.10 |

- **Fact checks:** every invented slogan came back "Unverified" or with no answer. Telegraph never
  confirmed an invented claim.
- **Moderation:** it never flagged anything.
- **The Mind treated a missing moderation answer as a reason for a person,** not as a pass. That's
  how lumo-v1 went to HUMAN_REVIEW. It is the one place the Mind overruled the code.

## Limits

- **11 images and 3 briefs.** This demonstrates the workflow; it is not a rate.
- **One reviewer**, the project owner, in 2 passes. The first was blind with no reasons; the second
  was careful, with reasons, but not blind. Both passes treat the same "$89,99" defect
  inconsistently.
- **Not run: the Seedance video check.** Seedance on Higgsfield needs a paid plan ("Requires basic
  plan or higher"); nothing was submitted or charged.
- **The checks are strict by design:** exact text, and a closed list of approved claims. One false
  alarm was clear by eye: "NO SUGAR!" flagged as an unapproved claim, when it's part of the
  headline. It was kept, because the checks were frozen.
- **The correction prompt allows only the required text,** so fixes also dropped the approved
  claims (for example "No added sugar"). A better correction would keep approved claims.
- **Fictional brands,** and testnet payments.
