"""B-41 dashboard metrics (openapi: DashboardMetrics). Money stays per currency: AZN and USD are
never summed. A difference without evidence is a data gap, never a saving."""

import datetime as dt

from pydantic import BaseModel

from payproof.schemas import packages as s
from payproof.schemas.auth import UserRef


class OwnerCount(BaseModel):
    owner: UserRef
    package_count: int
    amounts: list[s.CurrencyTotal]


class DayCount(BaseModel):
    date: dt.date  # creation day in the company time zone; days without packages are absent
    package_count: int
    amounts: list[s.CurrencyTotal]


class MismatchTotal(BaseModel):
    amount: s.Money
    package_count: int


class BlockedValue(BaseModel):
    package_count: int  # distinct packages: two problems still count once
    invoice_value: list[s.CurrencyTotal]  # full invoice totals, not a loss
    measurable_mismatch: list[MismatchTotal]  # |R-005 line difference|, evidence-backed only
    unmeasured_package_count: int
    data_gap: bool


class Duration(BaseModel):
    average_hours: str  # "12.5"
    sample_count: int


class Timings(BaseModel):
    processing: Duration | None  # creation -> first approval
    first_resolution: Duration | None  # first task created -> first task resolved
    last_resolution: Duration | None  # first task created -> last task resolved


class OverdueTasks(BaseModel):
    task_count: int
    package_count: int


class ProblemCustomer(BaseModel):
    customer: s.CustomerRef
    blocked_package_count: int
    overdue_task_count: int
    blocked_value: list[s.CurrencyTotal]


class DashboardMetrics(BaseModel):
    time_zone: str
    currency_totals: list[s.CurrencyTotal]
    owners: list[OwnerCount]
    daily: list[DayCount]
    blocked: BlockedValue
    timings: Timings
    overdue_tasks: OverdueTasks
    problem_customers: list[ProblemCustomer]


class Dashboard(s.Dashboard):
    """`Dashboard` with the B-41 metrics of the same filtered packages."""

    metrics: DashboardMetrics
