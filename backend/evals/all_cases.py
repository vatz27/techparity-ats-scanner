"""Every eval case: the original set plus the larger benchmark files."""

from evals import cases_blind2, cases_fresh, cases_general, cases_tech
from evals.cases import CASES as BASE_CASES
from evals.cases import Case

CASES: list[Case] = [*BASE_CASES, *cases_tech.CASES, *cases_general.CASES, *cases_fresh.CASES, *cases_blind2.CASES]
