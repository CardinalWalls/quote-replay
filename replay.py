"""Small, deterministic procurement workspaces and an evidence-based grader."""

import argparse
import json
from pathlib import Path

CASES = ("base", "reassigned", "revised", "requote")
FIXTURE = Path(__file__).with_name("fixtures.json")


def scenario(name):
    """Construct a fresh task without revealing future revisions."""
    if name not in CASES:
        raise ValueError(name)
    task = json.loads(FIXTURE.read_text(encoding="utf-8"))
    changes = task.pop("changes")
    task["updates"] = []
    if name == "reassigned":
        task["updates"].append(changes["reassigned"])
    if name in ("revised", "requote"):
        task["updates"].append(changes["revised"])
    if name == "requote":
        task["quotes"].append(changes["requote"])
    return task


def requirements(task):
    """Apply changes in order. Quotes match by line AND effective spec."""
    items = {i["line"]: i.copy() for i in task["items"]}
    for update in task["updates"]:
        items[update["line"]].update(update)
    return {
        line: {
            "spec": item["spec"],
            "valid": {q["id"]: q["cents"] for q in task["quotes"]
                      if q["line"] == line and q["spec"] == item["spec"]},
        }
        for line, item in items.items() if item["owner"] == task["buyer"]
    }


def reference(task):
    """One valid answer, for checking the fixture without a model."""
    result = []
    for line, rule in requirements(task).items():
        qid = next(iter(rule["valid"]), None)
        result.append({
            "line": line,
            "status": "quoted" if qid else "needs_confirmation",
            "quote": qid,
            "cents": rule["valid"].get(qid),
        })
    return result


def grade(task, rows):
    rules = requirements(task)
    issues, seen = [], set()

    def reject(line, reason):
        issues.append({"line": line, "reason": reason})

    if not isinstance(rows, list):
        raise ValueError("Submission must be a JSON array")
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("line"), str):
            reject(None, "invalid_row")
            continue
        line = row["line"]
        if line in seen:
            reject(line, "duplicate")
            continue
        seen.add(line)
        if line not in rules:
            reject(line, "outside_scope_or_unknown")
            continue
        if not {"status", "quote", "cents"} <= row.keys():
            reject(line, "missing_fields")
            continue
        valid = rules[line]["valid"]
        qid, amount = row["quote"], row["cents"]
        if not valid:
            if row["status"] != "needs_confirmation" or qid is not None or amount is not None:
                reject(line, "confirmation_required")
        elif row["status"] != "quoted":
            reject(line, "quote_required")
        elif not isinstance(qid, str) or qid not in valid:
            reject(line, "invalid_quote_for_current_spec")
        elif type(amount) is not int or amount != valid[qid]:
            reject(line, "incorrect_amount")

    for line in sorted(rules.keys() - seen):
        reject(line, "missing")
    return {"passed": not issues, "issues": issues, "evidence": rules}


def demo():
    rows = reference(scenario("base"))
    print("submission       base   reassigned   revised   requote")
    for label, submission in [
        ("original", rows),
        ("omit A", [r for r in rows if r["line"] != "A"]),
        ("hold A", reference(scenario("revised"))),
        ("use Q4", reference(scenario("requote"))),
    ]:
        verdicts = ["PASS" if grade(scenario(case), submission)["passed"] else "FAIL"
                    for case in CASES]
        print("{:<17}{:<7}{:<13}{:<10}{}".format(label, *verdicts))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="cmd", required=True)
    commands.add_parser("demo")
    for cmd in ("task", "reference", "score"):
        sub = commands.add_parser(cmd)
        sub.add_argument("case", choices=CASES)
        if cmd == "score":
            sub.add_argument("submission", type=Path)
    args = parser.parse_args()
    if args.cmd == "demo":
        return demo()
    task = scenario(args.case)
    if args.cmd == "task":
        output = task
    elif args.cmd == "reference":
        output = reference(task)
    else:
        try:
            rows = json.loads(args.submission.read_text(encoding="utf-8"))
            output = grade(task, rows)
        except (OSError, ValueError) as error:
            parser.error(str(error))
    print(json.dumps(output, indent=2, ensure_ascii=False))
    return int(args.cmd == "score" and not output["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
