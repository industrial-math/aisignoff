"""A name of a person or a model that isn't ASCII is refused in a locale that can't read it, and the message says what
to do (0.61.0). It said "bytes in another encoding" before, also where the name was UTF-8 and only the locale wasn't."""
import os
import subprocess
import sys

import pytest

from test_review_018 import no_ci  # noqa: F401
from test_review_060_locale import ASCII, UTF8, project, run

ANNOTATE = ("annotate", "code.txt", "-g", "G1", "-H", "H1")
CASES = [("--assisted-by", "Modèle 1", (*ANNOTATE, "--reviewed-by", "Jane", "--assisted-by", "Modèle 1")),
         ("--reviewed-by", "Jörg", (*ANNOTATE, "--assisted-by", "Model 1", "--reviewed-by", "Jörg")),
         ("--ai-reviewed-by", "Modèle 1", ("attest", "--self", "-a", "A1", "--findings", "none", "--ai-reviewed-by", "Modèle 1"))]


@pytest.mark.parametrize("key,name,args", CASES, ids=[key for key, *_ in CASES])
def test_the_message_asks_for_a_utf8_locale(tmp_path, key, name, args):
    r = project(tmp_path, reviewed="old")
    code, out, err = run(r.root, ASCII, *args)
    assert code == 2 and key in err and repr(name) in err and "LC_ALL=C.UTF-8" in err, out + err
    assert r.g("status", "--porcelain") == ""
    # and what it asks for works
    code, out, err = run(r.root, UTF8, *args)
    assert code == 0, out + err
    assert name in r.g("diff") + "".join(p.read_text(encoding="utf-8") for p in (r.root / "reviews").glob("*.toml"))


@pytest.mark.parametrize("locale", [UTF8, ASCII], ids=["utf8", "ascii"])
def test_a_name_in_another_encoding_is_told_apart(tmp_path, locale):
    r = project(tmp_path)
    p = subprocess.run([sys.executable, "-m", "aisignoff", *ANNOTATE, "--reviewed-by", b"J\xf6rg"], cwd=r.root,
                       capture_output=True, env={**os.environ, **locale})
    err = p.stderr.decode()
    assert p.returncode == 2 and "bytes in another encoding" in err and "LC_ALL" not in err, err
