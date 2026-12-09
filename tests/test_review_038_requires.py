"""0.38.0, the review of 0.37.0 for 1.0 (contract 10): the value of requires-aisignoff has a grammar (contract
4.2.3): MAJOR.MINOR or MAJOR.MINOR.PATCH, numbers without leading zeros, nothing around them."""
import pytest


@pytest.mark.parametrize("value", ["01.2", "1.02", "1.2.03", " 1.2", "1.2 ", "1", "1.2.3.4", "1.2.0rc1", "v1.2",
                                   "\u0661.\u0662"])
def test_requires_aisignoff_refuses_what_isnt_its_grammar(tmp_path, value):
    from aisignoff.cli import main
    (tmp_path / "SIGNOFF.toml").write_text(f'version = 4\nrequires-aisignoff = "{value}"\n')
    assert main(["--root", str(tmp_path), "lint"]) == 2


@pytest.mark.parametrize("value", ["0.22", "0.0", "0.10.0", "0.22.10"])
def test_requires_aisignoff_takes_major_minor_and_patch(tmp_path, value):
    from aisignoff.config import _check_required_version
    _check_required_version(value, "SIGNOFF.toml")
