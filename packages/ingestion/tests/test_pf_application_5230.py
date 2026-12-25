"""Form 990-PF Part XIV line 2: how to apply to a foundation (#5230)."""
from ingestion.givingtuesday.pf_application import parse_application_info


def _filing(section: str, form: str = "IRS990PF") -> bytes:
    return (f'<Return xmlns="http://www.irs.gov/efile"><ReturnData><{form}><SupplementaryInformationGrp>{section}'
            f"</SupplementaryInformationGrp></{form}></ReturnData></Return>").encode()


def test_ticked_box():
    assert parse_application_info(_filing("<OnlyContriToPreselectedInd>X</OnlyContriToPreselectedInd>")) == (True, [])


def test_every_program_is_kept_as_filed():
    group = "<ApplicationSubmissionInfoGrp><SubmissionDeadlinesTxt>{}</SubmissionDeadlinesTxt></ApplicationSubmissionInfoGrp>"
    ticked, entries = parse_application_info(_filing(group.format("MARCH 1") + group.format("NONE")))
    assert ticked is False
    assert entries == [{"SubmissionDeadlinesTxt": "MARCH 1"}, {"SubmissionDeadlinesTxt": "NONE"}]


def test_nothing_filled_in_and_another_form():
    assert parse_application_info(_filing("")) == (False, [])
    assert parse_application_info(_filing("", form="IRS990")) is None
