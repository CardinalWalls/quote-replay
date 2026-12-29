import unittest

from replay import grade, reference, scenario


class QuoteReplayTests(unittest.TestCase):
    def setUp(self):
        self.base = scenario("base")
        rows = {row["line"]: row for row in reference(self.base)}
        self.a, self.b = rows["A"], rows["B"]

    def test_reference_works_for_all_scenarios(self):
        for name in ("base", "reassigned", "revised", "requote"):
            with self.subTest(name=name):
                task = scenario(name)
                result = grade(task, reference(task))
                self.assertTrue(result["passed"], result["issues"])

    def test_equivalent_offers_and_reversed_order(self):
        for quote in ("Q1", "Q2"):
            with self.subTest(quote=quote):
                rows = [self.b, dict(self.a, quote=quote)]
                self.assertTrue(grade(self.base, rows)["passed"])

    def test_same_omission_depends_on_assignment(self):
        rows = [self.b]
        self.assertFalse(grade(self.base, rows)["passed"])
        self.assertTrue(grade(scenario("reassigned"), rows)["passed"])

    def test_revision_requires_confirmation_until_requoted(self):
        pending = dict(self.a, status="needs_confirmation", quote=None, cents=None)
        revised = scenario("revised")
        self.assertFalse(grade(revised, [self.a, self.b])["passed"])
        self.assertTrue(grade(revised, [pending, self.b])["passed"])
        self.assertFalse(grade(scenario("requote"), [pending, self.b])["passed"])

    def test_unchanged_price_does_not_validate_an_old_quote(self):
        task = scenario("requote")
        old = dict(self.a, quote="Q1")
        current = dict(old, quote="Q4")
        self.assertFalse(grade(task, [old, self.b])["passed"])
        self.assertTrue(grade(task, [current, self.b])["passed"])

    def test_wrong_amount_or_wrong_line(self):
        for change in ({"cents": self.a["cents"] + 1}, {"quote": "Q3"}):
            with self.subTest(change=change):
                rows = [dict(self.a, **change), self.b]
                self.assertFalse(grade(self.base, rows)["passed"])

    def test_duplicate_cannot_replace_missing_line(self):
        self.assertFalse(grade(self.base, [self.a, self.a.copy()])["passed"])

    def test_scenario_is_reset_on_each_call(self):
        other = scenario("base")
        other.clear()
        self.assertTrue(self.base)
        self.assertEqual(scenario("base"), self.base)


if __name__ == "__main__":
    unittest.main()
