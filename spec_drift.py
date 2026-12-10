"""Compare the approved dev checkout's executable spec with its current behavior."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
import re
from pathlib import Path
from subprocess import CalledProcessError

from demo_app import search, results_view, retry_search
from spec_watch import git, read, target_from_checkout, write_json

PROBE_TYPES = {
    "SEARCH-01": bool, "SEARCH-02": bool, "SEARCH-03": bool,
    "SEARCH-04": bool, "SEARCH-05": bool, "SEARCH-06": list,
}


def probe_values():
    def reject_blank():
        try:
            search(" ")
        except ValueError:
            return True
        return False

    def retries():
        requests = []
        def backend(query):
            requests.append(query)
            if len(requests) == 1:
                raise TimeoutError("fixture")
            return search(query)
        return retry_search(backend, "atlas") == search("atlas") and requests == ["atlas", "atlas"]

    checks = {
        "SEARCH-01": lambda: bool(search("atlas")) and all("atlas" in x for x in search("atlas")),
        "SEARCH-02": lambda: bool(results_view(search("xyz"))["notice"]),
        "SEARCH-03": reject_blank,
        "SEARCH-04": lambda: bool(search("atlas", 1)) and not set(search("atlas", 0)) & set(search("atlas", 1)),
        "SEARCH-05": retries,
        "SEARCH-06": lambda: search("atlas"),
    }
    values = {}
    for key, check in checks.items():
        try:
            values[key] = check()
        except Exception:  # The probe could not return evidence; do not certify a mismatch.
            continue
    return values


def change_kind(paths):
    if paths is None:
        return "unverified"
    spec = "specification.json" in paths
    code = any(p == "demo_app.py" or p.startswith("app/") for p in paths)
    return {(False, False): "neither", (True, False): "spec_only",
            (False, True): "code_only", (True, True): "both"}[spec, code]


def description_hash(s):
    return sha256(s.encode("utf-8")).hexdigest()


def correct_type(v, want):
    return type(v) is want and (want is not list or all(type(x) is str for x in v))


def compare(spec, values):
    reqs = spec.get("requirements")
    if not isinstance(reqs, list) or not all(isinstance(r, dict) for r in reqs):
        raise ValueError("Invalid specification requirements")
    ids = Counter(r.get("id") for r in reqs if isinstance(r.get("id"), str))
    rows = []
    for r in reqs:
        key, test = r.get("id"), r.get("test")
        desc = r.get("expect")
        expected = r.get("expected")
        valid_test = isinstance(test, str) and test in PROBE_TYPES
        actual = values.get(test) if valid_test else None
        row = {"id": key, "probe": test, "expect": desc, "expected": expected, "actual": actual}
        if not isinstance(key, str) or not key or ids[key] != 1:
            row.update(status="unverified", reason="missing_or_duplicate_id")
        elif not valid_test or not correct_type(expected, PROBE_TYPES[test]):
            row.update(status="unverified", reason="no_executable_contract")
        elif not isinstance(desc, str) or r.get("expect_digest") != description_hash(desc):
            row.update(status="unverified", reason="description_not_bound_to_contract")
        elif not correct_type(actual, PROBE_TYPES[test]):
            row.update(status="unverified", reason="no_observation")
        elif expected == actual:
            row["status"] = "match"
        else:
            row["status"] = "mismatch"
            identity = [key, test, expected, actual]
            row["fingerprint"] = sha256(json.dumps(identity, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
        rows.append(row)
    return rows


def newly_mismatched(previous_fingerprints, rows):
    """Send only new observed mismatches, never prose diffs or unverified rows."""
    past = set(previous_fingerprints)
    return [r for r in rows if r["status"] == "mismatch" and r["fingerprint"] not in past]


def changed_from(base, head):
    if not base or base == "0" * 40:
        return None
    if not re.fullmatch(r"[0-9a-f]{40}", base):
        raise ValueError("Expected the full pre-push SHA")
    try:
        git("merge-base", "--is-ancestor", base, head)
    except CalledProcessError:
        return None
    return git("diff", "--name-only", base, head, "--").splitlines()


def build_report(branch, base, expected_head=None):
    target = target_from_checkout(branch)
    if expected_head and target["sha"] != expected_head:
        raise ValueError("Checkout differs from the triggering SHA")
    paths = changed_from(base, target["sha"])
    rows = compare(read("specification.json"), probe_values())
    counts = {s: sum(r["status"] == s for r in rows) for s in ("match", "mismatch", "unverified")}
    return {"schema_version": 1, "target": target, "base": base,
            "spec_blob": git("rev-parse", "HEAD:specification.json"),
            "observed_at": datetime.now(timezone.utc).isoformat(),
            "change_kind": change_kind(paths), "changed_paths": paths,
            "counts": counts, "requirements": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--branch", required=True)
    parser.add_argument("--base")
    parser.add_argument("--head")
    parser.add_argument("--output", type=Path, default=Path("build/drift.json"))
    opts = parser.parse_args()
    result = build_report(opts.branch, opts.base, opts.head)
    opts.output.parent.mkdir(parents=True, exist_ok=True)
    write_json(opts.output, result)
    print("SPEC_DRIFT_V1 " + json.dumps(result, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
