"""The backend. It runs the simulations and sends the results to the pages in public/.

Run: uvicorn main:app --port 4810
"""
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from drive_through.analysis import compare, measure, staffing_plans
from drive_through.setup import Setup
from drive_through.simulation import Car, make_customers, simulate

app = FastAPI(title="Drive-Through Service Simulation", docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")
Seed = Field(1, ge=1, le=1_000_000, description="The same number always gives the same customers")


class RunRequest(BaseModel):
    setup: Setup = Setup()
    seed: int = Seed


class CompareRequest(BaseModel):
    a: Setup = Setup()
    b: Setup = Setup(staff=3, lunch_staff=3)
    services: int = Field(200, ge=2, le=300)


class StaffingRequest(BaseModel):
    setup: Setup = Setup()
    services: int = Field(100, ge=2, le=150)


@app.post("/api/run")
def run(request: RunRequest):
    """Simulates one service and returns the times of every car."""
    cars = simulate(request.setup, make_customers(request.setup, request.seed))
    return {"columns": Car._fields, "cars": [[round(v, 3) for v in car] for car in cars], "result": measure(request.setup, cars)}


@app.post("/api/compare")
def compare_setups(request: CompareRequest):
    """Compares two setups over many services."""
    return compare(request.a, request.b, request.services)


@app.post("/api/staffing")
def staffing(request: StaffingRequest):
    """Tries every staffing plan over many services."""
    return {"plans": staffing_plans(request.setup, request.services), "services": request.services}


# Vercel serves public/ itself, so Python only does it everywhere else.
if not os.environ.get("VERCEL"):
    app.mount("/", StaticFiles(directory=Path(__file__).parent / "public", html=True), name="pages")
