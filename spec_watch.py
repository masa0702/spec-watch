"""Spec Watch: deterministic evidence comparison and static demo reports."""
from collections import Counter
from datetime import date, timedelta
from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
import subprocess
from demo_app import search, results_view, retry_search

ROOT = Path(__file__).resolve().parent
STATES = {"pass": "完了", "fail": "不一致", "unverified": "未確認", "unknown": "判定不能"}
ADR_STATES = {"normal": "基準内", "review": "見直し候補", "recovered": "前提回復", "missing": "計測不足", "watch": "観測継続中"}

def read(name):
    return json.loads((ROOT / name).read_text())

def specification_hash(spec):
    blob = json.dumps(spec, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return sha256(blob.encode()).hexdigest()

def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

def target_from_checkout(expected_branch):
    if not expected_branch or git("branch", "--show-current") != expected_branch:
        raise ValueError("指定されたブランチと一致しません")
    if git("status", "--porcelain", "--untracked-files=all"):
        raise ValueError("未コミットの変更があるため、テスト結果をSHAに結び付けられません")
    return {"repository": "masa0702/spec-watch", "branch": expected_branch, "sha": git("rev-parse", "HEAD")}

def collect(spec, target, partial=False):
    def accepts_retry():
        calls = []
        def backend(query):
            calls.append(query)
            if len(calls) == 1:
                raise TimeoutError("simulated")
            return search(query)
        return retry_search(backend, "atlas") == search("atlas") and calls == ["atlas", "atlas"]
    def rejects_blank():
        try:
            search(" ")
        except ValueError:
            return True
        return False
    checks = {
        "SEARCH-01": lambda: bool(search("atlas")) and all("atlas" in v for v in search("atlas")),
        "SEARCH-02": lambda: bool(results_view(search("xyz"), show_empty=not partial)["notice"]),
        "SEARCH-03": rejects_blank,
        "SEARCH-04": lambda: bool(search("atlas", 1)) and not set(search("atlas", 0)) & set(search("atlas", 1)),
        "SEARCH-05": accepts_retry,
        "SEARCH-06": lambda: search("atlas") == ["Amber atlas", "Comet atlas"],
    }
    observations = {"SEARCH-01": "一致する検索結果のみ取得", "SEARCH-02": "0件時の案内を表示" if not partial else "案内なし",
                    "SEARCH-03": "入力エラー", "SEARCH-04": "重複なし", "SEARCH-05": "再試行で結果を取得", "SEARCH-06": "タイトル昇順"}
    tests = {}
    for test_id, check in checks.items():
        if partial and test_id == "SEARCH-05":
            tests[test_id] = {"result": "skipped", "actual": "このシナリオで未実行"}
        else:
            passed = bool(check())
            tests[test_id] = {"result": "pass" if passed else "fail",
                              "actual": observations[test_id] if passed or test_id == "SEARCH-02" else "期待と異なる結果"}
    return {"target": dict(target), "spec_hash": specification_hash(spec), "tests": tests}

def assess(spec, target, evidence):
    version = spec.get("version")
    reqs = spec.get("requirements") or []
    matched = (isinstance(evidence, dict) and evidence.get("target") == target
               and evidence.get("spec_hash") == specification_hash(spec))
    checks = evidence.get("tests") if matched else {}
    ids = Counter(x.get("id") for x in reqs)
    results = []
    for req in reqs:
        test_id = req.get("test")
        observed = checks.get(test_id) if isinstance(checks, dict) else None
        if not version or not req.get("id") or ids[req.get("id")] != 1 or not test_id or not req.get("expect"):
            status, actual = "unknown", "仕様またはテストの対応が未確定"
        elif not matched:
            status, actual = "unverified", "対象SHA・仕様版に一致する証拠なし"
        elif not isinstance(checks, dict) or (test_id in checks and not isinstance(observed, dict)):
            status, actual = "unknown", "証拠の形式が不正"
        elif not observed or observed.get("result") == "skipped":
            status, actual = "unverified", observed.get("actual", "未実行") if observed else "未実行"
        elif observed.get("result") in ("pass", "fail"):
            status, actual = observed["result"], observed.get("actual", "")
        else:
            status, actual = "unknown", "判定結果の形式が不正"
        results.append({**req, "status": status, "actual": actual, "evidence": "evidence.json" if matched and observed else None})
    counts = {k: sum(r["status"] == k for r in results) for k in STATES}
    return {"version": version, "spec_hash": specification_hash(spec), "evidence_matches": matched,
            "counts": counts, "total": len(reqs),
            "percent": round(100 * counts["pass"] / len(reqs), 1) if version and reqs and matched else None, "requirements": results}

def observe(config, observations, end, previous="normal"):
    by_day = {}
    for record in observations:
        by_day.setdefault(record.get("date"), []).append(record)
    window = []
    for n in range(config["consecutive_days"]-1, -1, -1):
        key = (end - timedelta(days=n)).isoformat()
        values = by_day.get(key, [])
        x = values[0] if len(values) == 1 else {}
        ms, samples = x.get("p95_ms"), x.get("samples")
        valid = (type(ms) in (int, float) and 0 <= ms < float("inf") and type(samples) is int
                 and samples >= config["min_samples"] and x.get("cohort") == config["cohort"])
        window.append({"date": key, "p95_ms": ms if valid else None, "samples": samples if valid else None})
    p95 = [x["p95_ms"] for x in window]
    latched = previous in ("review", "review_missing")
    if None in p95:
        status = "missing"
    elif all(x > config["threshold_ms"] for x in p95):
        status = "review"
    elif all(x <= config["threshold_ms"] for x in p95):
        status = "recovered" if latched or previous == "recovered" else "normal"
        latched = False
    else:
        status = "review" if latched else "watch"
    latched = latched or status == "review"
    return {"id": config["id"], "decision": config["decision"], "status": status,
            "review_open": latched, "tracking_state": "review_missing" if latched and status == "missing" else status,
            "threshold_ms": config["threshold_ms"], "observations": window, "evidence": "evidence.json"}

def changes(previous, current):
    if not previous:
        return []
    a, b = previous["spec"], current["spec"]
    old, new = previous["adr"], current["adr"]
    if {k: previous["target"][k] for k in ("repository","branch")} != {k: current["target"][k] for k in ("repository","branch")}:
        return []
    events = []
    if a["spec_hash"] != b["spec_hash"]:
        events.append({"id": "spec", "state": "new_version", "text": "仕様版が変わりました。完了率の増減は比較しません。"})
    elif b["percent"] is not None and a["percent"] is not None:
        old_status = {r["id"]: r["status"] for r in a["requirements"]}
        for r in b["requirements"]:
            if old_status.get(r["id"]) != r["status"]:
                events.append({"id": r["id"], "state": r["status"],
                               "text": f'{r["id"]}：{STATES[r["status"]]}（{r["actual"]}）'})
        if b["percent"] == 100 and a["percent"] != 100:
            events.append({"id": "spec", "state": "complete", "text": "必須仕様が全件合格しました。"})
    if b["percent"] is None and a["percent"] is not None:
        events.append({"id": "spec", "state": "unverified", "text": "最新の完了率を確認できません。"})
    if a["percent"] is None and b["percent"] == 100:
        events.append({"id": "spec", "state": "complete", "text": "最新の必須仕様が全件合格しました。"})
    if old["status"] != new["status"] and new["status"] in ("review", "recovered", "missing"):
        events.append({"id": new["id"], "state": new["status"], "text": f'{new["id"]}：{ADR_STATES[new["status"]]}'})
    return events

def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n")

def page(report, nav=""):
    sp, ad = report["spec"], report["adr"]
    e = lambda x: escape(str(x), quote=True)
    score = "最新は未確認" if sp["percent"] is None else f'{sp["percent"]:.1f}%（{sp["counts"]["pass"]}/{sp["total"]}）'
    rows = "".join(f'<tr><td><code>{e(r["id"])}</code><br>{e(r["title"])}</td><td><b>{STATES[r["status"]]}</b></td>'
                   f'<td>{e(r["expect"])}</td><td>{e(r["actual"])}'
                   + (' <a href="evidence.json">証拠</a>' if r["evidence"] else "") + "</td></tr>"
                   for r in sorted(sp["requirements"], key=lambda x: ("fail","unknown","unverified","pass").index(x["status"])))
    series = " / ".join(f'{x["date"]}: {x["p95_ms"]}ms' if x["p95_ms"] is not None else f'{x["date"]}: 欠測' for x in ad["observations"])
    events = "".join(f'<li>{e(x["text"])}</li>' for x in report["notification_candidates"])
    return f'''<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Spec Watch</title>
<style>
*{{box-sizing:border-box}}body{{margin:auto;max-width:1050px;padding:25px;background:#f3f6fa;color:#14253b;font:16px system-ui;line-height:1.55}} h1{{font-size:clamp(2rem,7vw,3.4rem);margin:5px 0}} .kicker{{color:#486583;letter-spacing:.12em;font-weight:700}} section{{background:white;border:1px solid #d2deeb;border-radius:14px;padding:18px;margin:14px 0}} .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px}} .value{{font-size:1.8rem;color:#0d426d;font-weight:800}}h2{{margin:0 0 8px}}p{{margin:.5em 0}} a{{color:#175a8b}}nav{{margin:18px 0;display:flex;flex-wrap:wrap;gap:10px}}nav a{{background:#e3edf7;border-radius:5px;padding:5px 9px}}table{{width:100%;border-collapse:collapse;text-align:left}}th,td{{padding:9px 6px;border-bottom:1px solid #dfe6ee;vertical-align:top}} .scroll{{overflow:auto}}small{{overflow-wrap:anywhere}}
</style><main><div class="kicker">架空の検索機能 · デモ</div><h1>Spec Watch</h1><small>{e(report["target"]["branch"])} / {e(report["target"]["sha"][:12])} / 仕様 {e(sp["version"])} / {e(report["case"])}</small>
<nav>{nav}</nav><div class="grid"><section><h2>仕様完了率</h2><div class="value">{score}</div><p>不一致 {sp["counts"]["fail"]} / 未確認 {sp["counts"]["unverified"]} / 判定不能 {sp["counts"]["unknown"]}</p></section>
<section><h2>設計判断</h2><div class="value">{ADR_STATES[ad["status"]]}</div><p>{e(ad["decision"])}</p><p>{e(series)}</p><a href="evidence.json">計測の証拠</a></section></div>
<section><h2>仕様と観測結果</h2><div class="scroll"><table><tr><th>仕様</th><th>判定</th><th>期待</th><th>実際</th></tr>{rows}</table></div></section>
<section><h2>通知候補（未送信）</h2>{('<ul>'+events+'</ul>') if events else '<p>通知対象の変化なし</p>'}<a href="report.json">判定結果 JSON</a></section></main></html>'''

def generate(branch, out):
    target = target_from_checkout(branch)
    spec, adr = read("specification.json"), read("decision.json")
    end = date(2026, 12, 10)
    cases = [("partial", "66.7%：仕様との差", [280, 290, 300], True, False),
             ("review", "100%：設計は見直し", [320, 340, 410], False, False),
             ("missing", "100%：計測不足", [320, None, 410], False, False),
             ("stale", "旧コミット：完了率は未確認", [280, 290, 300], False, True)]
    previous = None
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text('<!doctype html><html lang="ja"><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=partial/index.html"><a href="partial/index.html">Spec Watch</a></html>')
    for key, label, timing, partial, stale in cases:
        samples = [{"date": (end-timedelta(days=2-i)).isoformat(), "p95_ms": value,
                    "samples": 125, "cohort": adr["cohort"]} for i, value in enumerate(timing) if value is not None]
        tested = {**target, "sha": git("rev-parse", "HEAD^")} if stale else target
        evidence = collect(spec, target, partial)
        if stale:
            # Synthetic prior evidence: do not claim execution on that commit.
            evidence = {**evidence, "target": tested, "synthetic": True}
        finding = observe(adr, samples, end, previous["adr"]["tracking_state"] if previous else "normal")
        report = {"schema_version": 1, "case": label, "mode": "fictional_demo", "target": target,
                  "as_of_date_jst": end.isoformat(), "spec": assess(spec, target, evidence), "adr": finding}
        report["notification_candidates"] = changes(previous, report)
        path = out / key
        path.mkdir(exist_ok=True)
        nav = " ".join(f'<a href="../{k}/index.html">{escape(lab)}</a>' for k, lab, *_ in cases)
        write_json(path / "report.json", report)
        write_json(path / "evidence.json", {"test_evidence": evidence, "measurements": samples, "measurements_are_fictional": True})
        (path / "index.html").write_text(page(report, nav))
        previous = report

def generate_current(branch, out, metrics, previous=None, as_of=None):
    from datetime import datetime
    from zoneinfo import ZoneInfo
    target = target_from_checkout(branch)
    as_of = as_of or datetime.now(ZoneInfo("Asia/Tokyo")).date()
    spec, config = read("specification.json"), read("decision.json")
    if not isinstance(metrics, list) or any(not isinstance(x, dict) for x in metrics):
        raise ValueError("計測データはJSON配列で指定してください")
    if previous and any(previous.get("target", {}).get(k) != target[k] for k in ("repository", "branch")):
        previous = None
    previous_adr = (previous or {}).get("adr", {})
    tracking = previous_adr.get("tracking_state", "normal") if previous_adr.get("id") == config["id"] else "normal"
    evidence = collect(spec, target)
    report = {"schema_version": 1, "case": "現チェックアウトの検証",
              "mode": "demo_search_current_run", "target": target,
              "as_of_date_jst": as_of.isoformat(), "spec": assess(spec, target, evidence),
              "adr": observe(config, metrics, as_of, tracking)}
    report["notification_candidates"] = changes(previous, report)
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "report.json", report)
    write_json(out / "evidence.json", {"test_evidence": evidence, "measurements": metrics})
    (out / "index.html").write_text(page(report))
    return report

if __name__ == "__main__":
    branch = os.environ.get("SPEC_WATCH_BRANCH")
    if os.environ.get("SPEC_WATCH_CURRENT") == "1":
        out = ROOT / "build" / "current"
        prior = out / "report.json"
        metrics = os.environ.get("SPEC_WATCH_METRICS")
        # Temporary notification test: fictional measurements, not production telemetry.
        from datetime import datetime
        from zoneinfo import ZoneInfo
        fixture_date = datetime.now(ZoneInfo("Asia/Tokyo")).date()
        fictional = [
            {"date": (fixture_date - timedelta(days=offset)).isoformat(),
             "p95_ms": 410, "samples": 125, "cohort": read("decision.json")["cohort"]}
            for offset in (2, 1, 0)
        ]
        generate_current(branch, out, json.loads(Path(metrics).read_text()) if metrics else fictional,
                         json.loads(prior.read_text()) if prior.exists() else None)
    else:
        generate(branch, ROOT / "build")
