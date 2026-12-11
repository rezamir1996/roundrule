"""Direct-mode tests for RoundRule. No network, no Studio: the GenVM runs in memory.

ASCII only.
"""

import pytest

PROMPT = r"(?s).*the sentence that states the precision its figures are given to.*"

# s1 states the convention / s2 12,000 / s3 4,000 / s4 no figure
CLEAN = (
    "All amounts in this report are in thousands. "
    "Revenue for the quarter was 12,000. "
    "Costs for the quarter were 4,000. "
    "The board reviewed the numbers in March."
)

# s3 holds 11,500, which is not a multiple of a thousand
BROKEN = (
    "All amounts in this report are in thousands. "
    "Revenue for the quarter was 12,000. "
    "Costs for the quarter were 11,500."
)

# the note uses the other phrasing
NEAREST = (
    "Figures are rounded to the nearest hundred in this pack. "
    "Revenue for the quarter was 12,300."
)


def _run(direct_deploy, label="pack"):
    return direct_deploy("contracts/round_rule.py", label)


def _say(convention, *figures):
    return (
        '{"convention": '
        + str(convention)
        + ', "figures": ['
        + ", ".join(str(item) for item in figures)
        + "]}"
    )


# ------------------------------------------------------------- the clean report
def test_figures_that_obey_the_note_are_on_precision(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("p1", CLEAN) == "ON_PRECISION"
    assert gate.convention_of("p1") == "s1|thousand|1000"
    assert gate.word_of("p1") == "thousand"
    assert gate.unit_of("p1") == 1000
    assert gate.figures_of("p1") == "s2:12000|s3:4000"
    assert gate.off_of("p1") == ""
    assert gate.counts_of("p1") == "2,0"
    assert gate.is_on_precision("p1") is True


def test_the_other_phrasing_of_the_same_note_is_read(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2))

    assert gate.check("p2", NEAREST) == "ON_PRECISION"
    assert gate.word_of("p2") == "hundred"
    assert gate.unit_of("p2") == 100


def test_a_million_note_is_read(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = (
        "Amounts are rounded to the nearest million in the summary. "
        "Revenue for the year was 1,200."
    )
    direct_vm.mock_llm(PROMPT, _say(1, 2))

    assert gate.check("p3", text) == "OFF_PRECISION"
    assert gate.unit_of("p3") == 1000000
    assert gate.off_of("p3") == "s2:1200"


# ------------------------------------------------------------- the broken report
def test_a_figure_that_ignores_the_note_is_named(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("p4", BROKEN) == "OFF_PRECISION"
    assert gate.off_of("p4") == "s3:11500"
    assert gate.figures_of("p4") == "s2:12000|s3:11500"
    assert gate.counts_of("p4") == "2,1"
    assert gate.is_on_precision("p4") is False


def test_two_bad_figures_are_both_named(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = (
        "All figures below are stated in thousands. "
        "Revenue was 12,500 and costs were 4,450."
    )
    direct_vm.mock_llm(PROMPT, _say(1, 2))

    assert gate.check("p5", text) == "OFF_PRECISION"
    assert gate.off_of("p5") == "s2:12500|s2:4450"
    assert gate.counts_of("p5") == "2,2"


def test_a_clean_figure_in_a_sentence_with_a_bad_one_still_counts(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = (
        "All figures below are stated in thousands. "
        "Revenue was 12,000 and costs were 4,450."
    )
    direct_vm.mock_llm(PROMPT, _say(1, 2))

    assert gate.check("p6", text) == "OFF_PRECISION"
    assert gate.off_of("p6") == "s2:4450"
    assert gate.counts_of("p6") == "2,1"


def test_a_year_is_not_an_amount(direct_vm, direct_deploy):
    """`in 2026 revenue was 12,000` must not fail a thousands report on the year."""
    gate = _run(direct_deploy)
    text = "All figures are in thousands. In 2026 revenue reached 12,000 for the year."
    direct_vm.mock_llm(PROMPT, _say(1, 2))

    assert gate.check("p7", text) == "ON_PRECISION"
    assert gate.figures_of("p7") == "s2:12000"
    assert gate.counts_of("p7") == "1,0"


def test_a_coordinate_inside_a_year_range_is_skipped(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "All amounts in the table are in thousands. The plan runs to 2030 with 12,000."
    direct_vm.mock_llm(PROMPT, _say(1, 2))

    assert gate.check("p8", text) == "ON_PRECISION"
    assert gate.counts_of("p8") == "1,0"


def test_a_decimal_figure_is_not_checked(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "All amounts in the table are in thousands. Revenue was 12.5 in the quarter."
    direct_vm.mock_llm(PROMPT, _say(1, 2))

    assert gate.check("p9", text) == "NO_FIGURES"
    assert gate.figures_of("p9") == ""


# ---------------------------------------------------------------- the silence
def test_a_report_with_no_note_is_not_certified(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(0, 2))

    assert gate.check("n1", CLEAN) == "NO_CONVENTION"
    assert gate.convention_of("n1") == ""
    assert gate.word_of("n1") == ""
    assert gate.unit_of("n1") == 0
    assert gate.off_of("n1") == ""
    assert gate.is_on_precision("n1") is False


def test_a_note_with_no_unit_the_contract_knows_is_not_guessed_at(
    direct_vm, direct_deploy
):
    gate = _run(direct_deploy)
    text = "All amounts are shown in euro according to the group policy. Revenue was 12,000."
    direct_vm.mock_llm(PROMPT, _say(1, 2))

    assert gate.check("n2", text) == "NO_CONVENTION"
    assert gate.convention_of("n2") == ""
    assert gate.counts_of("n2") == "0,0"


def test_a_note_with_no_figures_is_no_figures(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "All amounts in this report are in thousands. The board met in March."
    direct_vm.mock_llm(PROMPT, _say(1))

    assert gate.check("n3", text) == "NO_FIGURES"
    assert gate.convention_of("n3") == "s1|thousand|1000"
    assert gate.figures_of("n3") == ""
    assert gate.counts_of("n3") == "0,0"
    assert gate.is_on_precision("n3") is False


def test_a_named_sentence_without_a_figure_is_not_counted(direct_vm, direct_deploy):
    """The model naming a sentence is not enough: the contract has to find a figure."""
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 4))

    assert gate.check("n4", CLEAN) == "ON_PRECISION"
    assert gate.figures_of("n4") == "s2:12000"


def test_an_empty_reading_with_a_convention_is_no_figures(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1))

    assert gate.check("n5", CLEAN) == "NO_FIGURES"
    assert gate.counts_of("n5") == "0,0"


# ---------------------------------------------------------------- unusable reads
def test_prose_instead_of_findings_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, "The first sentence sets the unit and the rest are figures.")

    assert gate.check("u1", CLEAN) == "UNUSABLE"
    assert gate.is_on_precision("u1") is False
    assert gate.counts_of("u1") == "0,0"


def test_a_payload_without_figures_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"convention": 1}')

    assert gate.check("u2", CLEAN) == "UNUSABLE"


def test_a_convention_given_as_text_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"convention": "1", "figures": [2]}')

    assert gate.check("u3", CLEAN) == "UNUSABLE"


def test_a_convention_outside_the_document_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(9, 2))

    assert gate.check("u4", CLEAN) == "UNUSABLE"


def test_a_negative_convention_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(-1, 2))

    assert gate.check("u5", CLEAN) == "UNUSABLE"


def test_a_figure_sentence_as_text_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"convention": 1, "figures": ["2"]}')

    assert gate.check("u6", CLEAN) == "UNUSABLE"


def test_a_figure_sentence_outside_the_document_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 99))

    assert gate.check("u7", CLEAN) == "UNUSABLE"


# -------------------------------------------------------------------- validator
def test_validator_agrees_on_the_derived_signal(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))
    gate.check("v1", CLEAN)

    assert direct_vm.run_validator() is True


def test_validator_rejects_a_sentence_the_leader_invented(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2))
    gate.check("v2", CLEAN)

    assert direct_vm.run_validator(leader_result={"signal": "OK:c=1|f=s2+s4"}) is False


def test_validator_rejects_a_convention_the_leader_changed(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2))
    gate.check("v3", CLEAN)

    assert direct_vm.run_validator(leader_result={"signal": "OK:c=2|f=s2"}) is False


def test_validator_rejects_a_reading_reported_as_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2))
    gate.check("v4", CLEAN)

    assert direct_vm.run_validator(leader_result={"signal": "UNUSABLE"}) is False


def test_validator_rejects_a_broken_reading_reported_as_good(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, "One convention and two figures in the pack.")
    gate.check("v5", CLEAN)

    assert direct_vm.run_validator(leader_result={"signal": "OK:c=1|f=s2"}) is False


def test_validator_rejects_a_payload_without_a_signal(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2))
    gate.check("v6", CLEAN)

    assert direct_vm.run_validator(leader_result={"figures": "c=1|f=s2"}) is False


def test_validator_rejects_a_leader_that_errored(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2))
    gate.check("v7", CLEAN)

    assert direct_vm.run_validator(leader_error=RuntimeError("boom")) is False


# --------------------------------------------------------------------- refusals
def test_an_unknown_case_fails_closed(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    assert gate.is_on_precision("never-seen") is False
    assert gate.verdict_of("never-seen") == ""
    assert gate.unit_of("never-seen") == 0
    assert gate.off_of("never-seen") == ""
    assert gate.figures_of("never-seen") == ""


def test_a_case_is_checked_once(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2))
    gate.check("x1", CLEAN)
    with direct_vm.expect_revert("CASE_EXISTS"):
        gate.check("x1", CLEAN)


def test_a_case_id_with_spaces_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_CASE_ID"):
        gate.check("bad id", CLEAN)


def test_a_short_document_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_TEXT"):
        gate.check("x2", "too short")


def test_a_document_with_no_words_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("NO_UNITS"):
        gate.check("x3", "." * 24)


def test_a_document_with_too_many_sentences_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    pieces = []
    for index in range(61):
        pieces.append("Item " + str(index) + " was noted in the review.")
    with direct_vm.expect_revert("TOO_MANY_UNITS"):
        gate.check("x4", " ".join(pieces))


# ----------------------------------------------------------------------- views
def test_the_views_describe_the_deployment(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    assert gate.site_name() == "pack"
    assert gate.case_count() == 0
    assert gate.config() == "pack|0 cases"


def test_the_sentences_are_readable_after_the_check(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))
    gate.check("y1", BROKEN)

    assert gate.unit_count_of("y1") == 3
    assert gate.unit_text("y1", 1) == "all amounts in this report are in thousands"
    assert gate.unit_text("y1", 3) == "costs for the quarter were 11,500"
    assert gate.unit_text("y1", 4) == ""
    assert gate.case_count() == 1
    assert gate.config() == "pack|1 cases"


def test_a_short_site_label_is_refused(direct_vm, direct_deploy):
    with pytest.raises(Exception, match="BAD_SITE_LABEL"):
        direct_deploy("contracts/round_rule.py", "ab")
