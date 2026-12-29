"""Check supplier aggregation on a pinned public source. Python 3.9+, stdlib.

Only the submitted supplier/amount rows are audited, not the whole workbook.
All edits are in memory. No upstream data files are distributed here.
"""
import argparse
import collections
import hashlib
import itertools
import json
import re
import sqlite3
import subprocess
from pathlib import Path
from typing import NamedTuple, Optional
from urllib.parse import quote

LOCK = json.loads(Path(__file__).with_name("source171.json").read_text(encoding="utf-8"))


class Order(NamedTuple):
    no: int
    supplier: Optional[str]
    amount: int


def inputs(folder, fetch=False):
    """Accept the original task folder or a flat, checksum-pinned local copy."""
    if fetch:
        folder.mkdir(parents=True, exist_ok=True)
    for name, expected in LOCK["sha256"].items():
        rel = name if name == 'metadata.json' else 'data/' + name
        path = folder / rel
        if not path.is_file():
            path = folder / name
        if not path.exists() and fetch:
            url = (LOCK["source"] + "/resolve/" + LOCK["revision"] + "/" +
                   LOCK["directory"] + "/" + quote(rel))
            body = subprocess.check_output(["curl", "--proto", "=https", "--proto-redir",
                                            "=https", "-fsSL", "--retry", "3",
                                            "--retry-all-errors", "--max-time", "45", url])
            if hashlib.sha256(body).hexdigest() != expected:
                raise ValueError("Unexpected source bytes: " + name)
            with path.open("xb") as out:
                out.write(body)
        body = path.read_bytes()
        if hashlib.sha256(body).hexdigest() != expected:
            raise ValueError("Changed source: " + name)
        if name != "metadata.json":
            yield body.decode("utf-8")


def parse(text):
    def field(regex):
        matches = re.findall(regex, text, flags=re.MULTILINE)
        if len(matches) != 1:
            raise ValueError("Missing or duplicated field: " + regex)
        return matches[0].strip()
    return Order(int(field(r"^采购单 #([0-9]+)$")), field(r"^供应商: (.+)$"),
                 int(field(r"^金额: ¥([0-9]+)$")))


def copy_lines(orders):
    return sorted((o.supplier, o.amount) for o in orders)


def aggregate(orders):
    sums = collections.Counter()
    for o in orders:
        sums[o.supplier] += o.amount
    return sorted(sums.items())


def reference(orders):
    """Recompute with SQL separately from both candidate programs."""
    if any(not o.supplier or o.amount <= 0 for o in orders):
        raise ValueError("Incomplete order")
    db = sqlite3.connect(":memory:")
    try:
        db.execute("CREATE TABLE orders(id INTEGER PRIMARY KEY, vendor TEXT, amount INTEGER)")
        db.executemany("INSERT INTO orders VALUES(?,?,?)", orders)
        return db.execute("SELECT vendor, SUM(amount) FROM orders "
                          "GROUP BY vendor ORDER BY vendor").fetchall()
    finally:
        db.close()


def completions(orders):
    """One missing identity. A new vendor represents all previously unseen names.

    The submitted rows in this probe use only *known* vendor names. Consequently
    all unseen names are equivalent for the three predicates evaluated below.
    """
    missing = [o for o in orders if o.supplier is None]
    if not missing:
        yield orders
        return
    if len(missing) != 1:
        raise ValueError("This control covers exactly one missing supplier")
    candidates = {o.supplier for o in orders if o.supplier}
    if '<unseen>' in candidates:
        raise ValueError("Reserved vendor")
    for vendor in sorted(candidates) + ['<unseen>']:
        yield [o if o.supplier else o._replace(supplier=vendor) for o in orders]


def audit(orders, submission):
    if any(o.supplier is None for o in orders):
        if set(v for v, _ in submission) - {o.supplier for o in orders}:
            raise ValueError("Unknown vendor in submitted rows")
    votes = collections.defaultdict(set)
    for restored in completions(orders):
        ref = reference(restored)
        votes["供应商行数"].add(len(ref) == len(submission))
        votes["总额"].add(sum(x[1] for x in ref) == sum(x[1] for x in submission))
        votes["分户金额"].add(ref == sorted(submission))
    return {k: "待补证" if len(v) > 1 else "通过" if True in v else "不通过"
            for k, v in votes.items()}


def probe(orders):
    if len(orders) < 2 or len({x.supplier for x in orders}) != len(orders):
        raise ValueError("The base control needs one distinct vendor per order")
    base = reference(orders)
    if aggregate(orders) != base or copy_lines(orders) != base:
        raise ValueError("Unexpected base result")
    counts = collections.Counter()
    for source, target in itertools.permutations(range(len(orders)), 2):
        changed = orders.copy()
        changed[source] = orders[source]._replace(supplier=orders[target].supplier)
        gold = reference(changed)
        counts['有向变体'] += 1
        counts['逐单照抄符合分户金额'] += copy_lines(changed) == gold
        counts['按供应商汇总符合分户金额'] += aggregate(changed) == gold
        counts['只看总额接受逐单照抄'] += sum(x[1] for x in copy_lines(changed)) == sum(x[1] for x in gold)
        counts['旧行数要求接受逐单照抄'] += len(copy_lines(changed)) == len(base)
        counts['只看总额接受正确汇总'] += sum(x[1] for x in aggregate(changed)) == sum(x[1] for x in gold)
        counts['旧行数要求拒绝正确汇总'] += len(gold) != len(base)
    first, second = orders[:2]
    changed = [first, second._replace(supplier=first.supplier)] + orders[2:]
    hidden = [first, second._replace(supplier=None)] + orders[2:]
    fixed = aggregate(changed)
    return {"原单数": len(orders), "原总额": sum(x.amount for x in orders),
            "原始分户与逐单照抄相同": True,
            "单字段变体": dict(counts),
            "固定交表": {"行数": len(fixed), "总额": sum(x[1] for x in fixed),
                       "改动": f"将 #{second.no} 的供应商改成与 #{first.no} 相同",
                       "原始材料": audit(orders, fixed), "改动后": audit(changed, fixed),
                       "遮去该字段": audit(hidden, fixed)}}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path, help="original 171 folder or a flat download directory")
    p.add_argument("--fetch", action="store_true", help="fetch missing public files via curl")
    args = p.parse_args()
    batch = sorted(map(parse, inputs(args.folder, args.fetch)))
    result = probe(batch)
    print(json.dumps(result, ensure_ascii=False, indent=2))
