from typing import FrozenSet

NON_SUPPLIERS = ("import (hq1)",)
IN_HOUSE_SUPPLIERS = ("blueforge engineering pvt ltd",)
EXCLUDED_BRANCHES = ("HQ1", "NBL")


OUT_OF_SCOPE_BRANCH_CODES = EXCLUDED_BRANCHES


def _literals(values) -> str:
    return ", ".join("'" + v.replace("'", "''") + "'" for v in values)


def population_sql(alias: str, branch_named: bool) -> str:

    key = f"COALESCE(lower(trim({alias}.supplier)), '')"
    conditions = [
        f"({alias}.branch IS NULL OR {alias}.branch NOT IN ({_literals(EXCLUDED_BRANCHES)}))",
        f"{key} NOT IN ({_literals(NON_SUPPLIERS)})",
    ]
    if not branch_named:
        conditions.append(f"{key} NOT IN ({_literals(IN_HOUSE_SUPPLIERS)})")
    return "\n  AND ".join(conditions)


def branch_named(present: FrozenSet[str]) -> bool:
    return "branch" in present


IN_HOUSE_EXCLUDED_NOTE = (
    "Purchases from in-house suppliers (Blueforge Engineering Pvt Ltd) are left out: "
    "group-wide they are money the group paid itself. Name a branch to include them.")
IN_HOUSE_INCLUDED_NOTE = (
    "A branch is named, so purchases from in-house suppliers (Blueforge Engineering "
    "Pvt Ltd) are included.")
SCOPE_NOTE = ("'Import (HQ1)' is not a supplier and is never counted; the branches "
              "HQ1 and NBL are outside the purchases scope (business decision "
              "2026-12-04).")


def out_of_scope_question(branch: str) -> dict:

    return {
        "question": (f"{branch} is outside the purchases scope: purchase figures cover "
                     "the group's factories and leave out the branches HQ1 and NBL. "
                     "Ask again for another company, or for the whole group."),
        "options": [],
    }
