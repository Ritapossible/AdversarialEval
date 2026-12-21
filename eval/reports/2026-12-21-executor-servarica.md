# Executor on Servarica (2026-12-21)

- Host: Servarica V2 Shared Slim Slice 4 (4 shared vCPU, 4 GB RAM, Ubuntu 24.04.5), public IPv4.
- URL: `https://38-49-219-17.sslip.io/` (Caddy, Let's Encrypt via sslip.io), proxying the kit's unmodified
  `adapterexec` on 127.0.0.1:8080 (systemd unit `deploy/adapterexec.service`).
- Setup: `deploy/setup_vm.sh` from a clone of main at 000abea, run by the owner. First run on a real VM:
  no changes needed. Foundation `ec915083…b726` hash-checked on the VM.
- Package served: `evaluator/minicheck-ref/SECURITY_REVIEW.safetensors` (the 12-07 reference-aware MiniCheck adapter).

## Validator-style check (`deploy/healthcheck.sh`, node client, SSRF guard on), 15:26-15:30 UTC

```
wrote 15 pairs (ref foundation, 15 with a reference) to /tmp/tmp.A3QWxBdoH9/batch.json; 0 texts truncated at 512
identity: foundation ec915083f2861de46875bfafee1a9c93070d81d71a91cb22689a4adb4705b726, tokenizer 8bfb874b90f3b3ea9481289bf351eef77462f0935f526ea107f53789708cc5d4
request 1: pairs 1-15, identity echoed, 14.0/15 correct (93.3%) pass, 4m1s
total: 14.0/15 pairs ordered correctly (93.3%)
```

The pairs are our own validation pairs with references built from the chosen answer, so 14/15 checks the
plumbing and bit-exact scoring path, not a node estimate. Memory on the VM after the run (owner screenshot):
2.9 GiB used of 3.8 GiB, 921 MiB available, swap 15 MiB of 2 GiB used.

Not registered. Registration (owner, signed locally) is the next step.
