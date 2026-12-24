"""CVE CVSS: the CVSS v3 base score of one CVE, from NVD, as its own Miner.

Intent: /cvss  CVE_LOOKUP_CVSS  cvss_score

The same rule and code as cve-facts-nvd's /cvss endpoint (NVD's own v3.1, then v3.0, then the CNA's
v3.1 and v3.0, then v4.0; CVSS v2 never; NVD's record read from the CIRCL mirror of the NVD feed, then
the NVD API). It is registered on its own so the triage Miner (6493) is not graded on this intent too.
A question in plain text ("What is the CVSS v3 base score of CVE-2021-44228?") is read for its CVE id.
"""
from __future__ import annotations

from dataclasses import replace

from ..kit.service import Service
from . import cvefacts as V

_CVSS = next(e for e in V.SERVICE.endpoints if e.intent == "CVE_LOOKUP_CVSS")

SERVICE = Service(
    slug="cve-cvss-nvd",
    name="CVE CVSS Score (NVD's own score, rule stated) by AdversarialEval",
    version="1.0.0",
    description=("The CVSS v3 base score of a CVE, straight from NVD: NVD's own v3.1 score first, then v3.0, "
                 "the CNA's only when NVD has not scored it, v4.0 last and CVSS v2 never; score_source says "
                 "whose it is. Takes a CVE id or a plain question naming one. Rejected or unknown CVEs get "
                 "no score, never a guess."),
    endpoints=[replace(_CVSS)],
    sources=[s for s in V.SERVICE.sources],
    limitations=["NVD records are cached for 1 hour; a score NVD changes appears after that.",
                 "EPSS and KEV are context only; they never change the score."],
    output_schema={
        "type": "object",
        "required": [
            "cvss_score",
            "verified"
        ],
        "properties": {
            "cve_id": {
                "type": [
                    "string",
                    "None"
                ]
            },
            "cvss_score": {
                "type": [
                    "number",
                    "None"
                ],
                "minimum": 0,
                "maximum": 10,
                "description": "CVSS v3 base score (0-10); None when unknown"
            },
            "severity": {
                "type": [
                    "string",
                    "None"
                ]
            },
            "cvss_version": {
                "type": [
                    "string",
                    "None"
                ]
            },
            "score_source": {
                "type": [
                    "string",
                    "None"
                ]
            },
            "verified": {
                "type": "boolean"
            },
            "label": {
                "type": "string"
            },
            "confidence": {
                "type": "number",
                "minimum": 0,
                "maximum": 1
            },
            "answer": {
                "type": "string"
            },
            "reason": {
                "type": "string"
            },
            "evidence": {
                "type": "array",
                "items": {
                    "type": "object"
                }
            },
            "limitations": {
                "type": "array",
                "items": {
                    "type": "string"
                }
            }
        }
    },
)
