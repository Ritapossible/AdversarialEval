"""CI Check Verifier: did a commit, pull request or CI run pass, according to GitHub itself?

Intent:
  /patch  CODE_PATCH_VERIFY_GENERAL  conclusion, passed, commit, pipeline

Accepted forms of `patch` (also inside a sentence):
  https://github.com/o/r/commit/<sha>   https://github.com/o/r/pull/<n>
  https://github.com/o/r/actions/runs/<id>   https://github.com/o/r/tree/<branch>
  o/r@<sha or branch>   o/r#<n>   "o/r <sha>"   "PR 123 in o/r"

How the verdict is formed, every step from GitHub's REST API:
  - a run   : that run's status and conclusion
  - a PR    : the checks on the PR's head commit
  - a commit: every check run (only the latest run of each check counts, so a passing re-run
              replaces the failure it re-ran) plus legacy commit statuses (an empty status list,
              which GitHub reports as "pending", is ignored)
  - no checks and no statuses: the commit's GitHub Actions workflow runs, latest of each
              workflow (GitHub returns no check runs for some older commits)
  - combined: failure > timed_out > cancelled > pending > success > neutral > skipped
passed is true only for success and false for failure, timed_out and cancelled. For pending,
neutral or skipped, and when a commit has no CI at all, passed is null: nothing has passed or
failed yet, so nothing is guessed.
"""
from __future__ import annotations

import os
import re
import urllib.parse

from ..kit import params as P
from ..kit.answer import Answer, Evidence, unverified
from ..kit.http import Fetcher, SourceError
from ..kit.service import Endpoint, MissingParam, Param, Service, Source

API = "https://api.github.com"
NAME = r"[A-Za-z0-9](?:[A-Za-z0-9._-]{0,99})"
REPO = rf"(?P<owner>{NAME})/(?P<repo>{NAME})"
SHA = r"[0-9a-f]{7,40}"
FORMS = [
    ("run", re.compile(rf"github\.com/{REPO}/actions/runs/(?P<id>\d+)", re.I)),
    ("pr", re.compile(rf"github\.com/{REPO}/pull/(?P<n>\d+)", re.I)),
    ("ref", re.compile(rf"github\.com/{REPO}/commit/(?P<ref>{SHA})", re.I)),
    ("ref", re.compile(rf"github\.com/{REPO}/tree/(?P<ref>[\w./-]+?)/?(?:$|[\s?#])", re.I)),
    ("pr", re.compile(rf"(?<![\w/.]){REPO}#(?P<n>\d+)\b")),
    ("ref", re.compile(rf"(?<![\w/.]){REPO}@(?P<ref>[\w./-]+)")),
    ("pr", re.compile(rf"(?:PR|pull request)\s*#?(?P<n>\d+)\s+(?:in|on|of)\s+{REPO}\b", re.I)),
    ("ref", re.compile(rf"(?<![\w/.]){REPO}(?:\s+|\s*:\s*|\s+(?:at|commit)\s+)(?P<ref>{SHA})\b", re.I)),
]
RANK = ["failure", "timed_out", "cancelled", "pending", "success", "neutral", "skipped"]
PASSED = {"success": True, "failure": False, "timed_out": False, "cancelled": False}


def parse_patch(text: str) -> dict | None:
    t = text.strip()
    # Sentence punctuation is never part of a repository, ref or URL: "owner/repo@sha." or "(o/r#12)".
    t = re.sub(r"[.,;:!?)\]}'\"]+(?=\s|$)", "", t)
    for kind, rx in FORMS:
        m = rx.search(t)
        if m:
            d = {"kind": kind, "owner": m.group("owner"), "repo": m.group("repo").removesuffix(".git")}
            d.update({k: v for k, v in m.groupdict().items() if k in ("id", "n", "ref") and v})
            return d
    return None


def check_state(c: dict) -> str:
    if c.get("status") != "completed":
        return "pending"
    concl = c.get("conclusion") or "neutral"
    # action_required: the run waits for someone to approve it (e.g. a fork PR), so nothing has
    # passed or failed yet. startup_failure: the workflow file itself is broken, a real failure.
    return {"action_required": "pending", "startup_failure": "failure", "stale": "neutral"}.get(concl, concl)


def status_state(s: dict) -> str:
    return {"error": "failure", "failure": "failure", "pending": "pending", "success": "success"}.get(s.get("state"), "neutral")


def combine(states: list[str]) -> str | None:
    present = [s for s in RANK if s in states]
    return present[0] if present else None


class GitHub:
    def __init__(self, f: Fetcher):
        self.f = f
        tok = os.environ.get("GITHUB_TOKEN")
        self.h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
                  **({"Authorization": f"Bearer {tok}"} if tok else {})}

    def get(self, path: str, ttl: float = 60) -> dict | None:
        r = self.f.get(API + path, headers=self.h, ttl=ttl)
        if r.status in (404, 422):
            return None
        if r.status in (401, 403, 429):
            raise SourceError(f"GitHub refused the request (HTTP {r.status}; rate limit or access)")
        if r.status != 200:
            raise SourceError(f"GitHub answered HTTP {r.status}")
        return r.json()


def _ref_verdict(gh: GitHub, o: str, r: str, ref: str) -> tuple[str | None, str, list[Evidence], dict]:
    base = f"/repos/{o}/{r}"
    commit = gh.get(f"{base}/commits/{urllib.parse.quote(ref, safe='')}", ttl=300)
    if commit is None:
        return None, ref, [Evidence("GitHub commit", f"https://github.com/{o}/{r}/commit/{ref}", "not found")], {}
    sha = commit["sha"]
    runs: list[dict] = []
    for page in (1, 2, 3):
        d = gh.get(f"{base}/commits/{sha}/check-runs?per_page=100&page={page}", ttl=30) or {}
        runs += d.get("check_runs") or []
        if len(runs) >= int(d.get("total_count") or 0):
            break
    latest: dict[tuple, dict] = {}
    for c in runs:  # a re-run supersedes the earlier run of the same check
        key = (c.get("name"), (c.get("app") or {}).get("slug"))
        if key not in latest or int(c.get("id", 0)) > int(latest[key].get("id", 0)):
            latest[key] = c
    st = gh.get(f"{base}/commits/{sha}/status", ttl=30) or {}
    statuses = st.get("statuses") or []  # empty list = no statuses; GitHub still says "pending"
    states = [check_state(c) for c in latest.values()] + [status_state(s) for s in statuses]
    detail = ", ".join([f"{k[0]}: {check_state(c)}" for k, c in latest.items()] +
                       [f"{s.get('context')}: {status_state(s)}" for s in statuses]) or "no checks or statuses"
    ev = [Evidence("GitHub check runs and statuses", f"https://github.com/{o}/{r}/commit/{sha}", detail)]
    pipes = sorted({c.get("name") for c in latest.values() if c.get("name")} | {s.get("context") for s in statuses if s.get("context")})
    more = {"checks": len(latest), "statuses": len(statuses), "pipelines": pipes}
    if not states:  # no check runs or statuses come back for some older commits: ask Actions directly
        d = gh.get(f"{base}/actions/runs?head_sha={sha}&per_page=100", ttl=60) or {}
        wf: dict = {}
        for run in d.get("workflow_runs") or []:  # latest attempt of each workflow counts
            k = run.get("workflow_id") or run.get("name")
            if k not in wf or int(run.get("id", 0)) > int(wf[k].get("id", 0)):
                wf[k] = run
        if wf:
            states = [check_state(w) for w in wf.values()]
            ev.append(Evidence("GitHub Actions runs for the commit", f"https://github.com/{o}/{r}/actions?query=sha%3A{sha}",
                               ", ".join(f"{w.get('name')}: {check_state(w)}" for w in wf.values())))
            more.update({"workflow_runs": len(wf), "pipelines": sorted({w.get("name") for w in wf.values() if w.get("name")}),
                         "source": "actions runs"})
    return combine(states), sha, ev, more


def handle(body: dict, f: Fetcher) -> Answer:
    texts = P.candidates(body, ("patch", "url", "commit", "pr", "run", "repository", "repo"))
    target = next((p for p in (parse_patch(t) for t in texts) if p), None)
    if target is None:
        flat = P.flatten(body)  # separate fields: {"repo": "o/r", "commit": "<sha>"}
        repo, ref = flat.get("repo") or flat.get("repository"), flat.get("commit") or flat.get("sha") or flat.get("ref")
        if isinstance(repo, str) and isinstance(ref, str):
            target = parse_patch(f"{repo.strip()}@{ref.strip()}")
    if target is None:
        raise MissingParam("no GitHub repository with a commit, pull request or run in `patch` "
                           "(e.g. owner/repo@<sha>, owner/repo#123 or a github.com link)")
    gh, o, r = GitHub(f), target["owner"], target["repo"]
    empty = {"conclusion": None, "passed": None, "commit": None, "pipeline": None}
    extra: dict = {"repository": f"{o}/{r}", "target": target["kind"]}
    if target["kind"] == "run":
        run = gh.get(f"/repos/{o}/{r}/actions/runs/{target['id']}", ttl=30)
        url = f"https://github.com/{o}/{r}/actions/runs/{target['id']}"
        if run is None:
            return unverified(empty, f"No CI run {target['id']} in {o}/{r} (or the repository is private).",
                              evidence=[Evidence("GitHub Actions run", url, "not found")])
        concl, sha, pipeline = check_state(run), run.get("head_sha"), run.get("name") or url
        ev = [Evidence("GitHub Actions run", url, f"{run.get('name')}: {run.get('status')} / {run.get('conclusion')}")]
    else:
        ref = target.get("ref")
        if target["kind"] == "pr":
            pr = gh.get(f"/repos/{o}/{r}/pulls/{target['n']}", ttl=60)
            if pr is None:
                return unverified(empty, f"No pull request #{target['n']} in {o}/{r} (or it is private).",
                                  evidence=[Evidence("GitHub pull request", f"https://github.com/{o}/{r}/pull/{target['n']}", "not found")])
            ref = pr["head"]["sha"]
            extra.update({"pull_request": int(target["n"]), "pr_state": pr.get("state"), "merged": bool(pr.get("merged_at"))})
        concl, sha, ev, more = _ref_verdict(gh, o, r, ref)
        extra.update(more)
        pipeline = ", ".join(more.get("pipelines") or []) or None
        if not more:
            return unverified(empty, f"No commit {ref} in {o}/{r} (or the repository is private).", evidence=ev)
        if concl is None:
            ans = unverified({**empty, "commit": sha}, f"Commit {sha[:12]} in {o}/{r} has no CI checks or statuses, "
                             "so nothing passed or failed.", evidence=ev)
            ans.extra = extra
            return ans
    passed = PASSED.get(concl)
    decided = passed is not None
    ans = Answer(fields={"conclusion": concl, "passed": passed, "commit": sha, "pipeline": pipeline},
                 verified=decided, label=concl, confidence=1.0 if decided else 0.0,
                 reason=(f"{o}/{r} {sha[:12] if sha else ''}: CI {concl}"
                         + ("" if decided else f"; {concl} is not a pass or a fail yet, so passed is null") + "."),
                 evidence=ev, extra=extra)
    if not decided:
        ans.limitations.append(f"Conclusion {concl}: ask again when the checks finish.")
    return ans


SERVICE = Service(
    slug="ci-check-verifier",
    name="CI Check Verifier (GitHub checks) by AdversarialEval",
    version="1.0.0",
    description=("Whether a patch's CI passed, read from GitHub itself for a commit, pull request or "
                 "Actions run. Every check run on the commit counts, only the latest run of each check "
                 "(a passing re-run replaces its failure), plus legacy commit statuses; any failure "
                 "wins. passed is true only on success, false on failure, timed_out or cancelled, and "
                 "null while checks are pending or when a commit has no CI at all."),
    endpoints=[
        Endpoint(path="/patch", intent="CODE_PATCH_VERIFY_GENERAL",
                 description=("CI result of one patch on GitHub: give the repository with a commit, pull "
                              "request or Actions run (owner/repo@sha, owner/repo#123 or a github.com link). "
                              "Returns conclusion, passed, the commit checked and the checks counted."),
                 params=[Param("patch", "string", "Repository and commit, pull request or CI run, e.g. owner/repo@<sha>, owner/repo#123 or a github.com URL")],
                 handler=handle,
                 output={"conclusion": "conclusion", "passed": "passed", "commit": "commit", "pipeline": "pipeline"},
                 empty={"conclusion": None, "passed": None, "commit": None, "pipeline": None}),
    ],
    sources=[Source("GitHub REST API (checks, statuses, pulls, Actions runs)", "https://docs.github.com/en/rest",
                    "public repository metadata under GitHub's terms")],
    limitations=["Public GitHub repositories only.",
                 "Results are cached for up to 60 s, so a check that just finished may show as pending briefly."],
)
