"""Verify a branch-bound Spec Watch artifact without extracting the archive."""
import argparse
from datetime import date
import json
from pathlib import Path
import re
from zipfile import ZipFile

from spec_watch import assess, changes, observe, read

REPO = "masa0702/spec-watch"
MAX_BYTES = 64 * 1024


def validate(reader, sha):
    if not re.fullmatch(r"[a-f0-9]{40}", sha):
        raise ValueError("Expected a full Git commit SHA")
    target = {"repository": REPO, "branch": "dev", "sha": sha}
    spec, decision = read("specification.json"), read("decision.json")

    def case(folder, mode, previous=None):
        report = reader(f"{folder}/report.json")
        payload = reader(f"{folder}/evidence.json")
        if report["target"] != target or report["mode"] != mode or report["schema_version"] != 1:
            raise ValueError(f"{folder}: unexpected target, mode or schema")
        evidence = payload["test_evidence"]
        if not isinstance(evidence.get("tests"), dict):
            raise ValueError(f"{folder}: malformed tests")
        expected = assess(spec, target, evidence)
        if not expected["evidence_matches"] or expected["spec_hash"] != report["spec"]["spec_hash"]:
            raise ValueError(f"{folder}: missing commit or specification match")
        if expected != report["spec"]:
            raise ValueError(f"{folder}: inconsistent specification result")
        ad = observe(decision, payload["measurements"], date.fromisoformat(report["as_of_date_jst"]),
                     previous["adr"]["tracking_state"] if previous else "normal")
        if ad != report["adr"]:
            raise ValueError(f"{folder}: inconsistent decision result")
        return report

    current = case("current", "demo_search_current_run")
    baseline = case("partial", "fictional_demo")
    transition = case("review", "fictional_demo", previous=baseline)
    initial = changes(None, baseline)
    events = changes(baseline, transition)
    replay = changes(transition, transition)
    if initial or replay or baseline["spec"]["percent"] != 66.7 or transition["spec"]["percent"] != 100:
        raise ValueError("Demo did not yield the expected silent baseline, transition and silent replay")
    if {e["state"] for e in events} != {"pass", "complete", "review"}:
        raise ValueError("Demo did not show both specification completion and design review")
    return {
        "target": target,
        "current": {"percent": current["spec"]["percent"], "adr": current["adr"]["status"]},
        "fictional_demo": {"baseline": initial, "one_message_candidate": events, "replay": replay},
    }


def read_bytes(data):
    if len(data) > MAX_BYTES:
        raise ValueError("Evidence document exceeds the size limit")
    return json.loads(data)


def validate_zip(path, sha):
    with ZipFile(path) as archive:
        def reader(name):
            matches = [x for x in archive.infolist() if x.filename == name]
            if len(matches) != 1 or matches[0].file_size > MAX_BYTES:
                raise ValueError(f"Missing, duplicate or oversized evidence: {name}")
            with archive.open(matches[0]) as entry:
                return read_bytes(entry.read(MAX_BYTES + 1))
        return validate(reader, sha)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--zip", type=Path)
    source.add_argument("--build", type=Path)
    parser.add_argument("--sha", required=True, help="Independently resolved dev commit SHA")
    args = parser.parse_args()
    result = (validate_zip(args.zip, args.sha) if args.zip else
              validate(lambda name: read_bytes((args.build / name).read_bytes()), args.sha))
    print(json.dumps(result, ensure_ascii=False, indent=2))
