"""Simulates one lunch service. All times are minutes after 11:00.

Cars stay in one lane: Speaker, payment window, pickup window. The kitchen starts an order after payment.
A car can only drive on when there is room ahead, so a slow kitchen makes the line grow back to the entrance.
"""
from random import Random
from typing import NamedTuple

from .setup import CLOSES, LUNCH_END, LUNCH_START, Setup

ROOM_PAYMENT = 4  # Cars that fit between the speaker and the payment window, including the one paying
ROOM_PICKUP = 5  # Cars that fit between the payment window and the pickup window, including the one there


class Customer(NamedTuple):
    arrive: float
    order: float
    payment: float
    cooking: float
    handover: float


class Car(NamedTuple):
    arrive: float
    order_start: float
    order_left: float
    pay_start: float
    paid: float
    pay_left: float
    cook_start: float
    cooked: float
    leave: float
    cook: int


def make_customers(setup: Setup, seed: int) -> list[Customer]:
    """Decides when everyone arrives and how long they need. Staff play no part, so two setups can serve the same people."""
    rng, now, customers, most = Random(seed), 0.0, [], max(setup.quiet_cars, setup.lunch_cars)

    def service(average):
        # From half to 1.7 times the average, and mostly a little below it.
        return rng.triangular(average * 0.5, average * 1.7, average * 0.8)

    while True:
        now += rng.expovariate(most / 60)
        if now >= CLOSES:
            return customers
        # Cars arrive at random at the busiest rate, and some are left out in quieter hours.
        if rng.random() * most < (setup.lunch_cars if LUNCH_START <= now < LUNCH_END else setup.quiet_cars):
            customers.append(Customer(now, service(setup.order), service(setup.payment), service(setup.cooking), service(setup.handover)))


def simulate(setup: Setup, customers: list[Customer]) -> list[Car]:
    """Follows every car until it has left. The last cars may leave after 14:00."""
    cars: list[Car] = []
    # When each cook is free. Lunch cooks start at 12:00 and take no new orders from 13:00.
    free = [0.0] * setup.staff + [float(LUNCH_START)] * (setup.lunch_staff - setup.staff)

    for customer in customers:
        def ahead(places, moment):
            return getattr(cars[-places], moment) if len(cars) >= places else 0.0

        order_start = max(customer.arrive, ahead(1, "order_left"))
        order_left = max(order_start + customer.order, ahead(ROOM_PAYMENT, "pay_left"))
        pay_start = order_left if not cars else max(order_left, cars[-1].pay_left)
        paid = pay_start + customer.payment
        pay_left = max(paid, ahead(ROOM_PICKUP, "leave"))

        cook_start, cook = min(
            (max(paid, ready), i) for i, ready in enumerate(free) if i < setup.staff or max(paid, ready) < LUNCH_END)
        cooked = free[cook] = cook_start + customer.cooking

        leave = max(pay_left, ahead(1, "leave"), cooked) + customer.handover
        cars.append(Car(customer.arrive, order_start, order_left, pay_start, paid, pay_left, cook_start, cooked, leave, cook))
    return cars
