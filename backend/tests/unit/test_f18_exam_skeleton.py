"""F18: the CLF-C02 exam outline is stored as data, matching the official exam guide."""

from vb.agents.checks import check_task_statement
from vb.courses import skeletons


def clf_c02() -> dict:  # type: ignore[type-arg]
    [data] = [s for s in skeletons.load_all() if s["code"] == "CLF-C02"]
    return data


def test_f18_clf_c02_has_the_four_official_domains_and_weights() -> None:
    domains = {d["code"]: (d["name"], d["weight"]) for d in clf_c02()["domains"]}
    assert domains == {
        "1": ("Cloud Concepts", 0.24),
        "2": ("Security and Compliance", 0.30),
        "3": ("Cloud Technology and Services", 0.34),
        "4": ("Billing, Pricing, and Support", 0.12),
    }


def test_f18_domain_weights_add_up_to_the_whole_exam() -> None:
    assert round(sum(d["weight"] for d in clf_c02()["domains"]), 6) == 1.0


def test_f18_task_statements_are_numbered_within_their_domain() -> None:
    for domain in clf_c02()["domains"]:
        codes = [t["code"] for t in domain["task_statements"]]
        assert codes == [f"{domain['code']}.{n}" for n in range(1, len(codes) + 1)]


def test_f18_all_nineteen_official_task_statements_are_present() -> None:
    statements = [t for d in clf_c02()["domains"] for t in d["task_statements"]]
    assert len(statements) == 19  # 4 + 4 + 8 + 3, as in the official guide
    assert {"code": "2.1", "text": "Understand the AWS shared responsibility model."} in statements


# ---------------------------------------------------------------- mapping a concept to the outline (no invented ones)

ALLOWED = {"1.1", "2.1", "2.3"}


def test_f18_a_concept_may_map_to_a_task_statement_in_the_outline() -> None:
    assert check_task_statement("2.1", ALLOWED) == []


def test_f18_a_concept_may_be_outside_the_exam() -> None:
    assert check_task_statement(None, ALLOWED) == []


def test_f18_an_invented_task_statement_is_rejected() -> None:
    assert check_task_statement("2.9", ALLOWED) == ["task statement 2.9 is not in the exam outline"]


def test_f18_a_course_without_an_outline_accepts_no_task_statement() -> None:
    assert check_task_statement("2.1", set()) == ["task statement 2.1 is not in the exam outline"]
