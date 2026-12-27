# Register 3 new Miners and upload 1 truth source (27 Dec)

All four are live and tested on https://adversarialeval.vercel.app (26 of 26 live truth cases pass;
reports in `eval/reports/2026-12-27-selftests/`). Each Miner answers its intent's own published
question keys correctly.

## Miners (Anjoman: Miners, Register a Miner, paste the YAML, Sign)

| Miner | Intents | YAML | sha256 |
|---|---|---|---|
| us-share-price | STOCK_PRICE_US_EQUITY | `miner/us-share-price.yaml` | 0xa23b84bd…cabab |
| gas-price-rpc | GAS_PRICE_GENERAL | `miner/gas-price-rpc.yaml` | 0xb2a14ef0…918f3 |
| threat-intel-feeds | THREAT_INTELLIGENCE_INDICATOR, URL_SCAN_VERDICT, MALWARE_DETECTION_HASH | `miner/threat-intel-feeds.yaml` | 0xb70160ac…1d271 |

Raw YAML links:
- https://raw.githubusercontent.com/Ritapossible/AdversarialEval/main/miner/us-share-price.yaml
- https://raw.githubusercontent.com/Ritapossible/AdversarialEval/main/miner/gas-price-rpc.yaml
- https://raw.githubusercontent.com/Ritapossible/AdversarialEval/main/miner/threat-intel-feeds.yaml

After each registration, send me the Miner id and I'll record it and watch its validation.

## Truth source (Anjoman: Evaluators, Contribute evaluation material)

Tick **WEATHER_CHECK_TEMPERATURE**, upload `truth-sources/temperature/items.txt`, then Sign and upload.
Raw file: https://raw.githubusercontent.com/Ritapossible/AdversarialEval/main/truth-sources/temperature/items.txt
