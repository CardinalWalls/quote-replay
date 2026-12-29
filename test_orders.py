import unittest

from audit_orders import Order, aggregate, audit, parse, probe, reference


class TestOrders(unittest.TestCase):
    def setUp(self):
        self.x = [Order(1, "A", 8), Order(2, "B", 2), Order(3, "C", 4)]

    def test_counterfactuals(self):
        report = probe(self.x)["单字段变体"]
        self.assertEqual(report["有向变体"], 6)
        self.assertEqual(report["逐单照抄符合分户金额"], 0)
        self.assertEqual(report["按供应商汇总符合分户金额"], 6)
        self.assertEqual(report["旧行数要求拒绝正确汇总"], 6)
        self.assertEqual(report["旧行数要求接受逐单照抄"], 6)
        self.assertEqual(report["只看总额接受正确汇总"], 6)
        self.assertEqual(report["只看总额接受逐单照抄"], 6)

    def test_fixed_submission(self):
        ref = [("C", 4), ("A", 10)]
        self.assertEqual(audit(self.x, ref)["分户金额"], "不通过")
        self.x[1] = Order(2, "A", 2)
        self.assertEqual(audit(self.x, ref)["分户金额"], "通过")
        self.x[1] = Order(2, None, 2)
        self.assertEqual(audit(self.x, ref), {
            "供应商行数": "待补证", "总额": "通过", "分户金额": "待补证"})

    def test_insufficient_evidence_does_not_excuse_known_errors(self):
        self.x[1] = Order(2, None, 2)
        self.assertEqual(audit(self.x, [("A", 11), ("C", 3)])["分户金额"], "不通过")
        self.assertEqual(audit(self.x, [("A", 10)])["总额"], "不通过")

    def test_same_total_and_count_are_not_enough(self):
        self.assertEqual(audit(self.x, [("A", 7), ("B", 3), ("C", 4)])["分户金额"], "不通过")

    def test_reordered_and_repeated_suppliers(self):
        self.x.append(Order(4, 'A', 1))
        self.assertEqual(aggregate(self.x[::-1]), reference(self.x))
        with self.assertRaises(ValueError):
            probe(self.x)

    def test_parse_and_refuse_duplicates(self):
        data = "采购单 #1\n供应商: A\n金额: ¥8"
        self.assertEqual(parse(data), self.x[0])
        with self.assertRaises(ValueError):
            parse(data + "\n金额: ¥9")


if __name__ == "__main__":
    unittest.main()
