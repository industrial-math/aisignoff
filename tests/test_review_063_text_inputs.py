"""A name from the command line is refused in every command where the locale can't decode it, and a record that can't
name its file isn't written (0.63.0). --author and --model took the escaped bytes for the name before."""
import json
import os
import subprocess
import sys

import pytest

from test_review_018 import no_ci  # noqa: F401
from test_review_060_locale import ASCII, UTF8, project, run

BOXES = "- [x] **G0** x\n- [ ] **G3** x\n- [ ] **Modèle 1** (Étoile) [effort=]\n- [x] **H1** x\n"
NAMES = ["-g", "G1", "-H", "H1", "--assisted-by", "Model 1", "--reviewed-by"]


def author(r, name):
    return [name if a == "Dev" else a for a in r.args]


@pytest.mark.parametrize("option,name,args", [
    ("--model", "Modèle 1", ["pr-body", "--offline", "--effort", "high", "--model", "Modèle 1"]),
    ("--effort", "élevé", ["pr-body", "--offline", "--model", "Modele 1", "--effort", "élevé"]),
    ("--responsible", "zoë", ["pr-body", "--offline", "--responsible", "zoë"]),
    ("--author", "Renée", ["diff", "main", "--declare-from", "../description", "--author", "Renée"]),
    ("--title", "Prüfung", ["report", "--html", "../r.html", "--title", "Prüfung"]),
    ("--reviewed-by", "Jörg", ["annotate", "code.txt", *NAMES, "Jörg"]),
    ("--reviewed-by", "Jörg", ["correct", "main", *NAMES, "Jörg"]),
    ("--reviewed-by", "Jörg", ["attest", "code.txt", "--commit", "main", "-H", "H2", "--reviewed-by", "Jörg"]),
    ("--ai-reviewed-by", "Étoile 1", ["attest", "code.txt", "--self", "-a", "A1", "--findings", "none",
                                      "--ai-reviewed-by", "Nova 1", "--ai-reviewed-by", "Étoile 1"]),
], ids=lambda v: f"{v[0]}" if isinstance(v, list) else v.lstrip("-") if v.startswith("--") else "")
def test_every_command_asks_for_a_utf8_locale(tmp_path, option, name, args):
    r = project(tmp_path)
    code, out, err = run(r.root, ASCII, *args)
    assert code == 2 and out == "" and f"{option}: {name!r} isn't ASCII" in err and "LC_ALL=C.UTF-8" in err, out + err
    assert r.g("status", "--porcelain") == "" and not (tmp_path / "r.html").exists()
    _, out, err = run(r.root, UTF8, *args)
    assert "isn't ASCII" not in err and "Traceback" not in err, out + err


def test_check_pr_says_it_in_both_results(tmp_path):
    r = project(tmp_path)
    (tmp_path / "description").write_text(BOXES, encoding="utf-8")
    code, out, err = run(r.root, ASCII, *author(r, "Renée"))
    result = json.loads(out)
    assert code == 2 and err == "" and result["candidate"] == result["protection"] and result["protection"]["status"] == 2
    assert "--author: 'Renée' isn't ASCII" in result["candidate"]["output"], out
    code, out, err = run(r.root, UTF8, *author(r, "Renée"))
    assert code == 0, out + err
    assert json.loads(out)["candidate"]["report"]["pull_request"]["Reviewed-by"] == ["Renée"]


@pytest.mark.parametrize("locale", [UTF8, ASCII], ids=["utf8", "ascii"])
def test_a_name_in_another_encoding_is_refused_in_both(tmp_path, locale):
    r = project(tmp_path)
    p = subprocess.run([sys.executable, "-m", "aisignoff", *author(r, b"J\xf6rg")], cwd=r.root, capture_output=True,
                       env={**os.environ, **locale})
    output = json.loads(p.stdout)["protection"]["output"]
    assert p.returncode == 2 and "--author must be UTF-8 text" in output and "LC_ALL" not in output, output


def test_a_model_finds_its_box(tmp_path):
    r = project(tmp_path)
    (r.root / "pull_request_template.md").write_text(BOXES, encoding="utf-8")
    code, out, err = run(r.root, UTF8, "pr-body", "--offline", "--model", "Modèle 1", "--effort", "high")
    assert code == 0 and "- [x] **Modèle 1** (Étoile) [effort=high]" in out, out + err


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
