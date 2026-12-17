"""Text from the command line gives one result in every locale, and a record that can't name its file isn't written
(0.63.0)."""
import json
import os

import pytest

from test_review_018 import no_ci  # noqa: F401
from test_review_060_locale import ASCII, UTF8, project, run

BOXES = "- [x] **G0** x\n- [ ] **G3** x\n- [ ] **Modèle 1** (Étoile) [effort=]\n- [x] **H1** x\n"


def test_the_author_is_the_same_in_both(tmp_path):
    r = project(tmp_path)
    (tmp_path / "description").write_text(BOXES, encoding="utf-8")
    results = []
    for locale in (UTF8, ASCII):
        code, out, err = run(r.root, locale, *("Renée" if a == "Dev" else a for a in r.args))
        assert code == 0, out + err
        results.append(json.loads(out))
    assert results[0] == results[1]
    assert results[0]["candidate"]["report"]["pull_request"]["Reviewed-by"] == ["Renée"]


def test_the_responsible_person_of_a_bot_is_compared_alike(tmp_path):
    r = project(tmp_path)
    (tmp_path / "description").write_text("AI-Generation: G0\nHuman-Review: H1\nReviewed-by: Zoë\n", encoding="utf-8")
    results = [run(r.root, locale, *("zoë[bot]" if a == "Dev" else a for a in r.args)) for locale in (UTF8, ASCII)]
    assert results[0] == results[1] and results[0][0] == 1 and "zo\\u00eb[bot]" in results[0][1], results


def test_a_model_finds_its_box_in_both(tmp_path):
    r = project(tmp_path)
    (r.root / "pull_request_template.md").write_text(BOXES, encoding="utf-8")
    results = [run(r.root, locale, "pr-body", "--offline", "--model", "Modèle 1", "--effort", "high")
               for locale in (UTF8, ASCII)]
    assert results[0] == results[1] and "- [x] **Modèle 1** (Étoile) [effort=high]" in results[0][1], results


@pytest.mark.parametrize("locale", [UTF8, ASCII], ids=["utf8", "ascii"])
@pytest.mark.parametrize("args", [("--self", "-a", "A1", "--ai-reviewed-by", "Nova", "--findings", "none"),
                                  ("-a", "A1", "--ai-reviewed-by", "Nova", "--findings", "none"),
                                  ("-H", "H2", "--reviewed-by", "Dev")], ids=["self", "content", "human"])
def test_a_file_that_toml_cannot_name(tmp_path, locale, args):
    r = project(tmp_path)
    r.g("rm", "-q", "-r", "reviews")
    name = os.fsdecode(b"f\xff")
    (r.d / name).write_text("text\n")
    r.commit("a name in another encoding")
    code, out, err = run(r.root, locale, "attest", name, *args)
    assert code == 2 and "isn't valid UTF-8" in err and "Traceback" not in err, out + err
    assert r.g("status", "--porcelain") == "" and not (r.d / "reviews").exists()
