"""Direct mode tests for RoundRule.

One contract per file, deterministic helpers exercised separately from the model reading,
and every verdict reachable with a mocked `exec_prompt`.
"""

import json

import pytest

from contracts.round_rule import RoundRule

PROMPT = r"(?s).*the sentence that states the precision its figures are given to.*"

# The clean pack: a thousands note and two figures that obey it.
CLEAN = (
    "All amounts in this report are in thousands. "
    "Revenue for the quarter was 12,000. "
    "Costs for the quarter were 4,000. "
    "The board reviewed the numbers in March."
)

# The same pack with one figure pasted from a unit-level sheet.
BROKEN = (
    "All amounts in this report are in thousands. "
    "Revenue for the quarter was 12,000. "
    "Costs for the quarter were 11,500. "
    "The board reviewed the numbers in March."
)

NO_NOTE = (
    "Revenue for the quarter was 11,500. "
    "Costs for the quarter were 9,300. "
    "The board reviewed the numbers in March."
)


def _say(convention, figures):
    """The model reading: which sentence states the convention, which report figures."""
    return json.dumps({"convention": convention, "figures": figures})


def _run(direct_deploy):
    return direct_deploy("contracts/round_rule.py", "pack")


# ------------------------------------------------------------------ helpers only
def test_sentences_split_and_are_folded():
    from contracts.round_rule import _units

    text = "Amounts in thousands. Revenue was 12,000.5 done. Costs: 4,000!"
    units = _units(text)
    assert len(units) == 3
    assert units[0] == "amounts in thousands"
    assert units[1] == "revenue was 12,000.5 done"
    assert units[2] == "costs: 4,000"


def test_figures_are_read_whole_and_canonicalised():
    from contracts.round_rule import _figure_tokens

    assert _figure_tokens("revenue for the quarter was 12,000") == [12000]
    assert _figure_tokens("costs were 4,000 and headcount 120") == [4000, 120]
    # A decimal figure cannot be a multiple of a whole unit, so it is not checked.
    assert _figure_tokens("margin was 12.5 percent") == []
    assert _figure_tokens("no numbers here") == []


def test_the_unit_is_read_from_the_convention_sentence():
    from contracts.round_rule import _unit

    assert _unit("all amounts in this report are in thousands") == ("thousand", 1000)
    assert _unit("figures are rounded to the nearest hundred") == ("hundred", 100)
    assert _unit("rounded to nearest million") == ("million", 1000000)
    assert _unit("amounts in thousands") == ("thousand", 1000)
    assert _unit("the board reviewed the numbers in march") == ("", 0)
    assert _unit("rounded to the nearest euro") == ("", 0)


def test_years_are_recognised_but_small_amounts_are_not():
    from contracts.round_rule import _is_year

    assert _is_year(2026) is True
    assert _is_year(1900) is True
    assert _is_year(1200) is False
    assert _is_year(999) is False
    assert _is_year(2100) is True
    assert _is_year(2101) is False


# ------------------------------------------------------------------- the check
def test_figures_that_obey_the_note_are_on_precision(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, [2, 3]))

    assert gate.check("p1", CLEAN) == "ON_PRECISION"
    assert gate.is_on_precision("p1") is True
    assert gate.convention_of("p1") == "s1|thousand|1000"
    assert gate.word_of("p1") == "thousand"
    assert gate.unit_of("p1") == 1000
    assert gate.figures_of("p1") == "s2:12000|s3:4000"
    assert gate.off_of("p1") == ""
    assert gate.counts_of("p1") == "2,0"
    assert gate.unit_count_of("p1") == 4


def test_one_stray_figure_breaks_the_note(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, [2, 3]))

    assert gate.check("p2", BROKEN) == "OFF_PRECISION"
    assert gate.is_on_precision("p2") is False
    assert gate.off_of("p2") == "s3:11500"
    assert gate.figures_of("p2") == "s2:12000|s3:11500"
    assert gate.counts_of("p2") == "2,1"


def test_a_report_without_a_note_is_no_convention(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(0, [1, 2]))

    assert gate.check("p3", NO_NOTE) == "NO_CONVENTION"
    assert gate.is_on_precision("p3") is False
    assert gate.convention_of("p3") == ""
    assert gate.word_of("p3") == ""
    assert gate.unit_of("p3") == 0
    assert gate.counts_of("p3") == "0,0"


def test_a_note_the_contract_cannot_read_is_no_convention(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "Amounts are rounded to one decimal place. Revenue was 11,500."
    direct_vm.mock_llm(PROMPT, _say(1, [2]))

    assert gate.check("p4", text) == "NO_CONVENTION"
    assert gate.is_on_precision("p4") is False


def test_a_stated_note_with_no_figures_is_no_figures(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "All amounts in this report are in thousands. The board will meet again in spring."
    direct_vm.mock_llm(PROMPT, _say(1, []))

    assert gate.check("p5", text) == "NO_FIGURES"
    assert gate.is_on_precision("p5") is False
    assert gate.counts_of("p5") == "0,0"
    assert gate.figures_of("p5") == ""


def test_a_sentence_number_that_does_not_exist_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, [2, 9]))

    assert gate.check("p6", CLEAN) == "UNUSABLE"
    assert gate.is_on_precision("p6") is False
    assert gate.counts_of("p6") == "0,0"


def test_a_year_in_a_sentence_is_not_a_figure(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = (
        "All amounts in this report are in thousands. "
        "In 2026 revenue was 12,000. "
        "The board reviewed it in 2027."
    )
    direct_vm.mock_llm(PROMPT, _say(1, [2, 3]))

    assert gate.check("p7", text) == "ON_PRECISION"
    assert gate.figures_of("p7") == "s2:12000"
    assert gate.counts_of("p7") == "1,0"


def test_a_coordinate_inside_a_year_range_is_skipped(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "All amounts in the table are in thousands. The plan runs to 2030 with 12,000."
    direct_vm.mock_llm(PROMPT, _say(1, [2]))

    assert gate.check("p8", text) == "ON_PRECISION"
    assert gate.figures_of("p8") == "s2:12000"
    assert gate.counts_of("p8") == "1,0"


def test_a_hundred_note_accepts_fifties_but_not_fives(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "Figures are rounded to the nearest hundred. Segment profit was 4,550."
    direct_vm.mock_llm(PROMPT, _say(1, [2]))

    assert gate.check("p9", text) == "OFF_PRECISION"
    assert gate.off_of("p9") == "s2:4550"
    assert gate.unit_of("p9") == 100


def test_a_million_note_is_read(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "All figures are rounded to the nearest million. Group revenue reached 1,200."
    direct_vm.mock_llm(PROMPT, _say(1, [2]))

    assert gate.check("p10", text) == "OFF_PRECISION"
    assert gate.counts_of("p10") == "1,1"
    assert gate.unit_of("p10") == 1000000
    assert gate.off_of("p10") == "s2:1200"


def test_the_same_figure_under_a_range_note_is_judged_against_the_range(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = (
        "All amounts in this report are in thousands. "
        "Revenue for the quarter was 11,500. "
        "Costs for the quarter were 4,000."
    )
    direct_vm.mock_llm(PROMPT, _say(0, [2, 3]))

    assert gate.check("p11", text) == "NO_CONVENTION"
    assert gate.is_on_precision("p11") is False


def test_two_figures_off_are_both_named(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "All amounts in this report are in thousands. Revenue 12,500. Costs 4,250."
    direct_vm.mock_llm(PROMPT, _say(1, [2, 3]))

    assert gate.check("p12", text) == "OFF_PRECISION"
    assert gate.off_of("p12") == "s2:12500|s3:4250"
    assert gate.counts_of("p12") == "2,2"


def test_the_sentence_behind_a_finding_can_be_read_back(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, [2, 3]))

    assert gate.check("p13", BROKEN) == "OFF_PRECISION"
    assert gate.unit_text("p13", 3) == "costs for the quarter were 11,500"
    assert gate.text_of("p13") == BROKEN
    assert gate.unit_text("p13", 9) == ""
    assert gate.unit_text("p13", 0) == ""


def test_an_unknown_case_is_not_certified(direct_vm, direct_deploy):
    gate = _run(direct_deploy)

    assert gate.is_on_precision("nope") is False
    assert gate.verdict_of("nope") == ""
    assert gate.figures_of("nope") == ""
    assert gate.off_of("nope") == ""
    assert gate.counts_of("nope") == ""
    assert gate.unit_of("nope") == 0
    assert gate.unit_count_of("nope") == 0
    assert gate.unit_text("nope", 1) == ""


def test_a_case_is_read_once(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, [2, 3]))
    gate.check("p14", CLEAN)

    with pytest.raises(Exception) as caught:
        gate.check("p14", BROKEN)
    assert "CASE_EXISTS" in str(caught.value)
    assert gate.case_count() == 1


def test_the_case_count_and_config_move_together(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, [2, 3]))

    assert gate.case_count() == 0
    assert gate.config() == "pack|0 cases"
    gate.check("p15", CLEAN)
    assert gate.case_count() == 1
    assert gate.config() == "pack|1 cases"


def test_a_short_site_label_is_refused(direct_deploy):
    with pytest.raises(Exception) as caught:
        direct_deploy("contracts/round_rule.py", "pa")
    assert "BAD_SITE_LABEL" in str(caught.value)


def test_a_short_text_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, [1]))

    with pytest.raises(Exception) as caught:
        gate.check("p16", "too short")
    assert "BAD_TEXT" in str(caught.value)


def test_a_long_text_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, [1]))

    with pytest.raises(Exception) as caught:
        gate.check("p17", "x " * 2500)
    assert "BAD_TEXT" in str(caught.value)


def test_a_document_with_too_many_sentences_is_refused_not_trimmed(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, [1]))
    text = "All amounts in this report are in thousands. " + "Costs were 4,000. " * 70

    with pytest.raises(Exception) as caught:
        gate.check("p18", text)
    assert "TOO_MANY_UNITS" in str(caught.value)


def test_a_bad_case_id_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, [1]))

    with pytest.raises(Exception) as caught:
        gate.check("a b", CLEAN)
    assert "BAD_CASE_ID" in str(caught.value)


def test_a_disagreeing_validator_rejects_the_reading(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    # The model names a sentence that exists but a different set of figures on the second
    # read, so the contract's own signal differs and the vote must fail.
    direct_vm.mock_llm(PROMPT, _say(1, [2]))
    direct_vm.mock_llm(PROMPT, _say(1, [2, 3]))

    with pytest.raises(Exception):
        gate.check("p19", CLEAN)


def test_a_bare_string_reading_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, "not json at all")

    assert gate.check("p20", CLEAN) == "UNUSABLE"
    assert gate.is_on_precision("p20") is False


def test_a_convention_outside_the_document_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(7, [2]))

    assert gate.check("p21", CLEAN) == "UNUSABLE"


def test_a_figure_row_that_is_not_a_number_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, ["2"]))

    assert gate.check("p22", CLEAN) == "UNUSABLE"


def test_a_negative_convention_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(-1, [2]))

    assert gate.check("p23", CLEAN) == "UNUSABLE"


def test_duplicate_figure_rows_are_folded(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, [3, 2, 3, 2]))

    assert gate.check("p24", BROKEN) == "OFF_PRECISION"
    assert gate.figures_of("p24") == "s2:12000|s3:11500"
    assert gate.counts_of("p24") == "2,1"


def test_a_semicolon_separated_document_is_numbered(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "All amounts in this report are in thousands; revenue was 12,000; costs were 4,000."
    direct_vm.mock_llm(PROMPT, _say(1, [2, 3]))

    assert gate.check("p25", text) == "ON_PRECISION"
    assert gate.unit_count_of("p25") == 3
    assert gate.figures_of("p25") == "s2:12000|s3:4000"


def test_an_empty_reading_is_no_figures(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, json.dumps({"figures": [2]}))

    assert gate.check("p26", CLEAN) == "NO_CONVENTION"
    assert gate.is_on_precision("p26") is False


def test_a_null_convention_is_treated_as_none(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, json.dumps({"convention": None, "figures": [2]}))

    assert gate.check("p27", CLEAN) == "NO_CONVENTION"


def test_the_site_name_is_the_deployed_label(direct_vm, direct_deploy):
    gate = direct_deploy("contracts/round_rule.py", "diligence")

    assert gate.site_name() == "diligence"
    assert gate.config() == "diligence|0 cases"


def test_two_cases_are_independent(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, [2, 3]))
    gate.check("p28", CLEAN)
    gate.check("p29", BROKEN)

    assert gate.is_on_precision("p28") is True
    assert gate.is_on_precision("p29") is False
    assert gate.verdict_of("p28") == "ON_PRECISION"
    assert gate.verdict_of("p29") == "OFF_PRECISION"
    assert gate.case_count() == 2
    assert gate.config() == "pack|2 cases"
