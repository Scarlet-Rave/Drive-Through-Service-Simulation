"""Tests the simulation, the analysis and the backend. Run: python -m unittest"""
import unittest
import warnings

from pydantic import ValidationError

from drive_through import simulation
from drive_through.analysis import compare, measure, staff_hours, staffing_plans
from drive_through.setup import LUNCH_END, LUNCH_START, Setup
from drive_through.simulation import ROOM_PAYMENT, ROOM_PICKUP, Customer, make_customers, simulate

warnings.filterwarnings("ignore", module="fastapi|starlette")
from fastapi.testclient import TestClient  # noqa: E402

from main import app  # noqa: E402

PLANS = [Setup(staff=1, lunch_staff=1), Setup(staff=1, lunch_staff=4), Setup(staff=3, lunch_staff=3), Setup(staff=2, lunch_staff=3, quiet_cars=60, lunch_cars=60)]
SERVICES = [(p, make_customers(p, seed)) for p in PLANS for seed in range(1, 26)]


class Customers(unittest.TestCase):
    def test_same_number_gives_the_same_customers_for_any_staff(self):
        self.assertEqual(make_customers(PLANS[0], 7), make_customers(PLANS[2], 7))
        self.assertNotEqual(make_customers(PLANS[0], 7), make_customers(PLANS[0], 8))

    def test_average_numbers_match_the_settings(self):
        setup = Setup(quiet_cars=20, lunch_cars=40, cooking=5)
        days = [make_customers(setup, s) for s in range(400)]
        lunch = [sum(LUNCH_START <= c.arrive < LUNCH_END for c in d) for d in days]
        self.assertAlmostEqual(sum(lunch) / 400, 40, delta=1.2)
        self.assertAlmostEqual(sum(map(len, days)) / 400, 80, delta=1.8)
        cooking = [c.cooking for d in days for c in d]
        self.assertAlmostEqual(sum(cooking) / len(cooking), 5, delta=0.05)
        self.assertTrue(all(2.5 <= c <= 8.5 for c in cooking))


class Simulation(unittest.TestCase):
    def test_one_car_by_hand(self):
        car = simulate(Setup(), [Customer(10, 1, 0.5, 4, 0.25)])[0]
        self.assertEqual(car, (10, 10, 11, 11, 11.5, 11.5, 11.5, 15.5, 15.75, 0))

    def test_second_car_waits_for_the_only_cook(self):
        both = [Customer(10, 1, 0.5, 4, 0.25), Customer(10, 1, 0.5, 4, 0.25)]
        self.assertEqual(simulate(Setup(), both)[1].leave, 19.75)
        self.assertEqual(simulate(Setup(staff=2, lunch_staff=2), both)[1].leave, 16.75)

    def test_every_car_does_things_in_order_and_none_overtakes(self):
        for setup, customers in SERVICES:
            cars = simulate(setup, customers)
            self.assertEqual(len(cars), len(customers))
            for c in cars:
                self.assertTrue(c.arrive <= c.order_start < c.order_left <= c.pay_start < c.paid <= c.pay_left <= c.leave)
                self.assertTrue(c.paid <= c.cook_start < c.cooked < c.leave)
            for a, b in zip(cars, cars[1:]):
                self.assertTrue(a.order_left <= b.order_start and a.pay_left <= b.pay_start and a.leave < b.leave and a.cook_start <= b.cook_start)

    def test_there_is_always_room_for_the_cars(self):
        for setup, customers in SERVICES:
            cars = simulate(setup, customers)
            for c in cars:
                for t in (c.order_left, c.pay_left):
                    self.assertLessEqual(sum(o.order_left <= t < o.pay_left for o in cars), ROOM_PAYMENT)
                    self.assertLessEqual(sum(o.pay_left <= t < o.leave for o in cars), ROOM_PICKUP)

    def test_each_cook_makes_one_order_at_a_time_during_the_shift(self):
        for setup, customers in SERVICES:
            by_cook = {}
            for c in simulate(setup, customers):
                by_cook.setdefault(c.cook, []).append(c)
            for cook, orders in by_cook.items():
                self.assertTrue(all(a.cooked <= b.cook_start for a, b in zip(orders, orders[1:])))
                if cook >= setup.staff:
                    self.assertTrue(all(LUNCH_START <= o.cook_start < LUNCH_END for o in orders))
            self.assertLessEqual(len(by_cook), setup.lunch_staff)

    def test_more_staff_never_makes_a_visit_slower(self):
        for seed in range(1, 40):
            customers = make_customers(Setup(), seed)
            visits = [measure(s, simulate(s, customers))["visit"] for s in (Setup(staff=n, lunch_staff=n) for n in range(1, 7))]
            self.assertEqual(visits, sorted(visits, reverse=True))

    def test_agrees_with_the_known_formula_for_one_queue(self):
        """With no kitchen delay and one steady stream, the wait at the speaker follows the Pollaczek-Khinchine formula."""
        setup = Setup(staff=6, lunch_staff=6, quiet_cars=30, lunch_cars=30, order=1.2, payment=0.2, cooking=0.5, handover=0.2)
        old, simulation.CLOSES = simulation.CLOSES, 60000
        try:
            cars = simulate(setup, make_customers(setup, 3))
        finally:
            simulation.CLOSES = old
        low, high, usual = 0.6, 2.04, 0.96
        average = (low + high + usual) / 3
        spread = (low**2 + high**2 + usual**2 - low * high - low * usual - high * usual) / 18
        rate = 0.5
        expected = rate * (spread + average**2) / 2 / (1 - rate * average)
        self.assertAlmostEqual(sum(c.order_start - c.arrive for c in cars) / len(cars), expected, delta=0.06)


class Analysis(unittest.TestCase):
    def test_staff_hours(self):
        self.assertEqual([staff_hours(p) for p in PLANS], [3, 6, 9, 7])

    def test_kitchen_is_never_busier_than_possible(self):
        for setup, customers in SERVICES:
            result = measure(setup, simulate(setup, customers))
            self.assertTrue(0 < result["busy"] <= 1.05, result)
        self.assertEqual(measure(PLANS[0], []), {"visit": 0, "served": 0, "busy": 0})

    def test_comparing_a_setup_with_itself_and_both_ways(self):
        same = compare(PLANS[0], PLANS[0], 10)
        self.assertEqual((same["difference"], same["low"], same["high"]), (0, 0, 0))
        there, back = compare(PLANS[0], PLANS[2], 20), compare(PLANS[2], PLANS[0], 20)
        self.assertAlmostEqual(there["difference"], -back["difference"])
        self.assertLess(there["low"], there["difference"])

    def test_plans_match_a_single_comparison(self):
        plans = staffing_plans(Setup(), 20)
        self.assertEqual(len(plans), 21)
        two_three = next(p for p in plans if (p["staff"], p["lunch_staff"]) == (2, 3))
        self.assertAlmostEqual(two_three["visit"], compare(Setup(), Setup(staff=2, lunch_staff=3), 20)["b"]["visit"])


class Backend(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def post(self, what, body):
        return self.client.post(f"/api/{what}", json=body)

    def test_run_returns_every_car(self):
        answer = self.post("run", {"setup": {"staff": 2, "lunch_staff": 3}, "seed": 5}).json()
        expected = simulate(Setup(staff=2, lunch_staff=3), make_customers(Setup(), 5))
        self.assertEqual(len(answer["cars"]), len(expected))
        self.assertEqual(answer["cars"][3], [round(v, 3) for v in expected[3]])

    def test_wrong_input_is_refused(self):
        for what, body in (("run", {"setup": {"staff": 0}}), ("run", {"setup": {"staff": 3, "lunch_staff": 2}}), ("run", {"setup": {"cooking": 1e9}}), ("run", {"seed": "x"}),
                           ("run", {"setup": {"other": 1}}), ("compare", {"services": 100000}), ("staffing", {"services": 100000}), ("staffing", {"setup": {"quiet_cars": 9999}})):
            self.assertEqual(self.post(what, body).status_code, 422, body)

    def test_busiest_restaurant_still_gets_an_answer(self):
        worst = {"quiet_cars": 60, "lunch_cars": 60, "cooking": 15, "order": 5, "payment": 5, "handover": 5}
        answer = self.post("run", {"setup": worst}).json()
        self.assertGreater(len(answer["cars"]), 120)

    def test_pages_are_served(self):
        self.assertIn("Drive-Through", self.client.get("/").text)
        self.assertEqual(self.client.get("/js/app.js").status_code, 200)
        self.assertEqual(self.client.get("/main.py").status_code, 404)


if __name__ == "__main__":
    unittest.main()
