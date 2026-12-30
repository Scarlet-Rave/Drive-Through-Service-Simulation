"""Turns simulated services into answers. One service can be lucky, so every answer uses many."""
from math import sqrt
from statistics import mean, stdev

from .setup import CLOSES, LUNCH_END, LUNCH_START, MOST_STAFF, Setup
from .simulation import make_customers, simulate


def staff_hours(setup):
    return (setup.staff * (CLOSES - (LUNCH_END - LUNCH_START)) + setup.lunch_staff * (LUNCH_END - LUNCH_START)) / 60


def measure(setup, cars):
    """The results of one service: Minutes per visit, cars served by 14:00 and how busy the kitchen was."""
    busy = sum(max(0, min(c.cooked, CLOSES) - c.cook_start) for c in cars)
    return {
        "visit": mean(c.leave - c.arrive for c in cars) if cars else 0.0,
        "served": sum(c.leave <= CLOSES for c in cars),
        "busy": busy / 60 / staff_hours(setup),
    }


def average(results):
    return {key: mean(r[key] for r in results) for key in results[0]}


def compare(a, b, services, seed=1):
    """Lets both setups serve the same customers many times. Pairing them removes most of the luck."""
    results_a, results_b = [], []
    for number in range(seed, seed + services):
        for setup, results in ((a, results_a), (b, results_b)):
            results.append(measure(setup, simulate(setup, make_customers(setup, number))))
    gaps = [y["visit"] - x["visit"] for x, y in zip(results_a, results_b)]
    margin = 1.96 * stdev(gaps) / sqrt(services)
    return {
        "a": average(results_a) | {"staff_hours": staff_hours(a)},
        "b": average(results_b) | {"staff_hours": staff_hours(b)},
        "difference": mean(gaps), "low": mean(gaps) - margin, "high": mean(gaps) + margin, "services": services,
    }


def staffing_plans(setup, services, seed=1):
    """Tries every number of kitchen staff for the quiet hours and for lunch, with the same customers."""
    days = [make_customers(setup, number) for number in range(seed, seed + services)]
    plans = []
    for staff in range(1, MOST_STAFF + 1):
        for lunch_staff in range(staff, MOST_STAFF + 1):
            plan = setup.model_copy(update={"staff": staff, "lunch_staff": lunch_staff})
            result = average([measure(plan, simulate(plan, day)) for day in days])
            plans.append({"staff": staff, "lunch_staff": lunch_staff, "staff_hours": staff_hours(plan), **result})
    return plans
