---
title: AdversarialEval SECURITY_REVIEW adapter
emoji: 🛡️
colorFrom: gray
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
license: mit
---

The runnable endpoint for AdversarialEval's `SECURITY_REVIEW` evaluator adapter on Telegraph:
the official kit's `adapterexec` (telegraph-wasm-baseline @ 702b82c, unmodified) serving one
`lora-v2` package on the reference-aware MiniCheck foundation (`ec915083…`).
`POST /runnable` scores token batches for validators. Source, rule and results:
https://github.com/Ritapossible/AdversarialEval

Note (7 Dec 2026): Hugging Face now requires a PRO subscription to run Docker Spaces on
`cpu-basic`; creating this Space from a free account returns 402. With PRO it builds as is.
