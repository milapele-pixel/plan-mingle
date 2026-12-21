"""Pārbaudes bez datubāzes. Palaišana ar python -m unittest discover -s tests."""

import unittest
from datetime import date, datetime

import matching
import validation


class LogicTests(unittest.TestCase):
    def setUp(self):
        # Divu stundu pasākums vienā dienā.
        self.row = dict(start_date=date(2027, 1, 2), end_date=date(2027, 1, 2), duration=2)
        self.people = [dict(id=1, nickname="Līva", submitted=True),
                       dict(id=2, nickname="Anna", submitted=True)]

    def schedule(self, cells):
        availability = [dict(user_id=uid, slot=datetime(2027, 1, 2, h)) for uid, h in cells]
        return matching.schedule(self.row, self.people, availability)["best_times"]

    def test_different_people(self):
        # Divas dažādas personas pa stundai nevar aizpildīt šo intervālu.
        self.assertEqual(self.schedule([(1, 8), (2, 9)]), [])

    def test_last_window(self):
        result = self.schedule([(1, 21), (1, 22), (2, 21), (2, 22), (1, 20)])
        self.assertEqual(result, [dict(start_at="2027-01-02T21:00", count=2, missing=[])])

    def test_unanswered(self):
        self.people[1]["submitted"] = False
        self.assertEqual(self.schedule([(1, 8), (1, 9)])[0]["missing"], [])

    def test_ranking(self):
        # Vienāds balsu skaits dod vienādu vietu katrā kategorijā.
        rows = [dict(id=i, category="food", likes=n) for i, n in enumerate([2, 3, 3])]
        rows.append(dict(id=3, category="activity", likes=1))
        results = matching.ranking(rows, 4)
        self.assertEqual([r["rank"] for r in results], [1, 1, 1, 3])
        self.assertEqual(results[1]["percent"], 75)

    def test_costs(self):
        rows = [dict(id=1, price=0), dict(id=2, price=None)]
        self.assertFalse(matching.costs(rows, 1, None)["unknown_price"])
        self.assertTrue(matching.costs(rows, 1, 2)["unknown_price"])

    def test_invalid_input(self):
        # Katra kļūda jānoraida arī tad, ja pārlūkā pārbaudes atslēgtas.
        data = dict(title="Pasākums", city="Rīga", category="food", **self.row)
        for change in (dict(title=" "), dict(end_date="2027-01-01"), dict(budget="-1"),
                       dict(duration=0), dict(duration=16), dict(duration="1.5")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validation.event(data | change)
        with self.assertRaises(ValueError):
            validation.idea(data | dict(url="javascript:alert(1)"))
        with self.assertRaises(ValueError):
            validation.slot("2027-01-02T22:00", self.row, 2)


if __name__ == "__main__":
    unittest.main()
