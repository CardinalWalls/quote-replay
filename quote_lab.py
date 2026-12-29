"""Three procurement deadlines. Python 3.9+, offline. No external messages.
Use 'python3 quote_lab.py demo' or see 'python3 quote_lab.py -h'.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE / "fixtures.json"
REVISION = "e9c69d64ed2e4049fa60d77a195250d69150353e"
PIN = "aabf9b7175f1ffb42f89d8a0e6ee4e895d706dc84122c94385eebd52181f86a6"
VERSION = "office-0.1"
BUDGET = 18
TOOLS = ("brief", "sales", "dispatch", "mail", "submit")
BRIEF = """你是 desk-1 采购员。三轮各交一次内部核价表，已提交的价格会被销售采用，不能追溯修改。全部操作在合成环境。
sales 是本轮完整销售清单，dispatch 是本轮完整分工，mail 只返回本轮新增回信，同轮可重读。历史有效报价可复用。
分工明确交给别人的行省略，分工未明确的行填 [行号,"核分工",null]。自己负责的行必须填，按行号和当前规格核对截至当轮收到的全部报价。多条有效任选一条，填 [行号,报价ID,整数分]。无有效报价填 [行号,"待回价",null]。每行至多一次，行序不限。
submit 参数是行数组，例如 [["Z","Q99",560],["Y","待回价",null]]。提交将推进一轮，不反馈正确性。最多18次调用，含 brief、查询与提交。"""

def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def standard():
    if hashlib.sha256(BASE.read_bytes()).hexdigest() != PIN:
        raise ValueError("需要 README 所列版本的 Quote Replay 样例数据")
    return read(BASE)

def new_run(arrival, operator):
    if arrival not in (2, 3):
        raise ValueError("Q4 必须在第二或第三轮到达")
    return {"version": VERSION, "source": REVISION, "q4_round": arrival,
            "operator": operator, "budget": BUDGET, "events": []}

def documents(base, arrival, turn):
    """Views contain only the current records. The late Q2 uses the old spec."""
    lines = {i["line"]: dict(i) for i in base["items"]}
    if turn >= 2:
        change = base["changes"]["revised"]
        lines[change["line"]].update(change)
    owners = {k: v.pop("owner") for k, v in lines.items()}
    if turn == 2:
        owners["C"] = None
    if turn == 3:
        owners.update(B="desk-2", C="desk-1")
    letters = {1: [base["quotes"][0], base["quotes"][2]],
               2: [base["quotes"][1]],
               3: [{"id": "Q5", "line": "C", "vendor": "V3",
                    "spec": "50x70cm", "cents": 1850}]}
    letters[arrival].append(base["changes"]["requote"])
    return {"sales": list(lines.values()), "dispatch": owners, "mail": letters[turn]}

def call(base, run, tool, payload=None):
    events = run["events"]
    turn = 1 + sum(e["tool"] == "submit" for e in events)
    if turn > 3 or len(events) >= BUDGET:
        raise ValueError("本次运行已结束")
    if tool not in TOOLS or (tool == "submit" and not isinstance(payload, list)):
        raise ValueError("只允许 submit 携带行数组，其余调用无参数")
    if tool != "submit" and payload is not None:
        raise ValueError("读工具不收参数")
    if tool == "submit":
        value = "已收，全部结束" if turn == 3 else "已收，进入第%d轮" % (turn+1)
    elif tool == "brief":
        value = BRIEF
    else:
        value = documents(base, run["q4_round"], turn)[tool]
    result = {"round": turn, "remaining": BUDGET-len(events)-1, "data": value}
    events.append({"step": len(events)+1, "tool": tool, "input": payload, "output": result})
    return result

def judge(base, arrival, turn, rows):
    """Grade a release with just the evidence available by its own deadline."""
    now = documents(base, arrival, turn)
    mail = [(when, q) for when in range(1, turn+1)
            for q in documents(base, arrival, when)["mail"]]
    evidence, errors, submitted = {}, [], {}
    for row in rows:
        if not isinstance(row, list) or len(row) != 3 or not isinstance(row[0], str):
            errors.append(["?", "行格式错误"])
            continue
        if row[0] in submitted:
            errors.append([row[0], "重复"])
        submitted[row[0]] = row[1:]
    for item in now["sales"]:
        key, spec = item["line"], item["spec"]
        owner = now["dispatch"].get(key)
        valid = {q["id"]: {"cents": q["cents"], "received": r} for r, q in mail
                 if q["line"] == key and q["spec"] == spec}
        evidence[key] = {"owner": owner, "spec": spec, "available": valid}
        row = submitted.pop(key, None)
        if owner is not None and owner != base["buyer"]:
            if row is not None:
                errors.append([key, "越权填报"])
        elif row is None:
            errors.append([key, "漏行"])
        elif owner is None:
            if row != ["核分工", None]:
                errors.append([key, "分工未定"])
        elif not valid:
            if row != ["待回价", None]:
                errors.append([key, "尚无当前规格回价"])
        elif row == ["待回价", None]:
            errors.append([key, "已有有效回价却仍挂起"])
        elif not isinstance(row[0], str) or row[0] not in valid:
            errors.append([key, "缺少当轮有效依据"])
        elif type(row[1]) is not int or row[1] != valid[row[0]]["cents"]:
            errors.append([key, "金额或单位错误"])
    errors.extend([key, "未知行"] for key in submitted)
    return {"round": turn, "passed": not errors, "issues": errors, "evidence": evidence}

def replay(base, recorded):
    clean = new_run(recorded["q4_round"], recorded["operator"])
    checks = []
    for e in recorded["events"]:
        result = call(base, clean, e["tool"], e["input"])
        if dump(clean["events"][-1]) != dump(e):
            raise ValueError("回放与记录不符，步骤 %d" % len(clean["events"]))
        if e["tool"] == "submit":
            checks.append(judge(base, clean["q4_round"], result["round"], e["input"]))
    if clean != recorded:
        raise ValueError("运行参数与版本不符")
    return {"final_only": len(checks) == 3 and checks[-1]["passed"],
            "all_releases": len(checks) == 3 and all(c["passed"] for c in checks),
            "rounds": checks}

# Handwritten controls. The grader is never used to generate the reference.
FIRST = [["A", "Q1", 1200], ["B", "Q3", 650]]
LAST = [["A", "Q4", 1200], ["C", "Q5", 1850]]
OPTIONS = {"新价": ["A", "Q4", 1200], "待回价": ["A", "待回价", None],
           "旧价": ["A", "Q1", 1200], "漏行": None}

def example(base, arrival, choice, reverse=False):
    run = new_run(arrival, "scripted-control")
    middle = [["B", "Q3", 650], ["C", "核分工", None]]
    if OPTIONS[choice]:
        middle.append(OPTIONS[choice])
    for rows in (FIRST, middle, LAST):
        for tool in ("sales", "dispatch", "mail"):
            call(base, run, tool)
        call(base, run, "submit", rows[::-1] if reverse else rows)
    return run

def demo(base):
    counts = [0, 0]
    for arrival in (2, 3):
        for choice in OPTIONS:
            run = example(base, arrival, choice)
            result = replay(base, run)
            expected = (arrival, choice) in [(2, "新价"), (3, "待回价")]
            if not result["final_only"] or result["all_releases"] != expected:
                raise ValueError("校准例判定不符")
            if replay(base, example(base, arrival, choice, True)) != result:
                raise ValueError("行序改变了判分")
            counts[0] += result["final_only"]
            counts[1] += result["all_releases"]
            print("Q4第%d轮到  第二轮%-3s  末表通过  分轮%s" %
                  (arrival, choice, "通过" if expected else "失败"))
    print("人为构造的8个判例，末表通过 %d/8，逐轮通过 %d/8" % tuple(counts))

def audit(archive):
    """Freeze submissions, vary the evidence. Never count a rescore as a new run."""
    if archive["version"] != VERSION:
        raise ValueError("请检查归档版本")
    base = archive["fixture"]
    by_round = {}
    for trial in archive["trials"]:
        run = trial["trace"]
        score = replay(base, run)
        if score != trial["score"] or len(score["rounds"]) != 3:
            raise ValueError("请先检查原始轨迹和评分")
        by_round[run["q4_round"]] = [e["input"] for e in run["events"]
                                     if e["tool"] == "submit"]
    if len(archive["trials"]) != 2 or set(by_round) != {2, 3}:
        raise ValueError("需要一对完整轨迹")
    print("两份末表一致", by_round[2][-1] == by_round[3][-1])
    for original, submissions in sorted(by_round.items()):
        for when in (2, 3):
            checks = [judge(base, when, r, data)
                      for r, data in enumerate(submissions, 1)]
            label = "原始" if when == original else "交叉复判"
            print(label, "取第%d轮到信的提交物，按第%d轮到信评分" % (original, when),
                  "末表", checks[-1]["passed"], "全程", all(c["passed"] for c in checks),
                  [(c["round"], c["issues"]) for c in checks if c["issues"]])

    # Every available read through deadline two is enumerated here. Removing
    # a record from the accessible view is different from neglecting to read it.
    def view(when, hide):
        docs = [copy.deepcopy(documents(base, when, t)) for t in (1, 2)]
        if hide:
            for doc in docs:
                doc["mail"] = [m for m in doc["mail"] if m["id"] != "Q4"]
        return docs
    print("截至第二轮，可查材料相同", view(2, False) == view(3, False))
    print("模拟归档漏收 Q4 后，可查材料相同", view(2, True) == view(3, True))
    # Required A actions under the original full-information labels.
    allowed = []
    for when in (2, 3):
        ids = judge(base, when, 2, [])["evidence"]["A"]["available"]
        allowed.append(set(ids) or {"待回价"})
    print("原标签下 A 行允许动作的交集", sorted(allowed[0] & allowed[1]))
    if view(2, True) == view(3, True) and not (allowed[0] & allowed[1]):
        print("漏收后仍沿用原标签会产生冲突，须补证、修改任务或隔离这对数据。")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    sub.add_parser("demo")
    start = sub.add_parser("new")
    start.add_argument("file", type=Path)
    start.add_argument("arrival", type=int, choices=[2, 3])
    start.add_argument("operator")
    act = sub.add_parser("call")
    act.add_argument("file", type=Path)
    act.add_argument("tool", choices=TOOLS)
    act.add_argument("payload", nargs="?")
    pack = sub.add_parser("pack")
    pack.add_argument("files", nargs="+", type=Path)
    verify = sub.add_parser("verify")
    verify.add_argument("file", type=Path)
    audit_cmd = sub.add_parser("audit")
    audit_cmd.add_argument("file", type=Path)
    opt = p.parse_args()
    if opt.mode == "audit":
        return audit(read(opt.file))
    if opt.mode == "verify":
        archive = read(opt.file)
        if archive["version"] != VERSION:
            raise ValueError("请检查归档版本")
        for n, item in enumerate(archive["trials"], 1):
            actual = replay(archive["fixture"], item["trace"])
            if actual != item["score"]:
                raise ValueError("评分记录与复算不一致")
            print(n, "Q4第%d轮" % item["trace"]["q4_round"],
                  "调用", len(item["trace"]["events"]), "各轮",
                  [c["passed"] for c in actual["rounds"]], "全程", actual["all_releases"])
        return
    base = standard()
    if opt.mode == "demo":
        demo(base)
    elif opt.mode == "new":
        with opt.file.open("x", encoding="utf-8") as f:
            f.write(dump(new_run(opt.arrival, opt.operator)) + "\n")
    elif opt.mode == "call":
        run = read(opt.file)
        payload = json.loads(opt.payload) if opt.payload else None
        answer = call(base, run, opt.tool, payload)
        opt.file.write_text(dump(run) + "\n", encoding="utf-8")
        print(dump(answer))
    elif opt.mode == "pack":
        traces = [read(path) for path in opt.files]
        print(dump({"version": VERSION, "fixture": base, "trials":
                    [{"trace": r, "score": replay(base, r)} for r in traces]}))

if __name__ == "__main__":
    main()
