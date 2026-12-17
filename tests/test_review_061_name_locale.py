"""A name of a person or a model is written alike in every locale (0.63.0), as a report's path is. A C locale refused
one that isn't ASCII before: up to 0.61 as "bytes in another encoding", then with the advice to set a UTF-8 locale."""
import os
import subprocess
import sys

import pytest

from test_review_018 import no_ci  # noqa: F401
from test_review_060_locale import ASCII, UTF8, project, run

ANNOTATE = ("annotate", "code.txt", "-g", "G1", "-H", "H1")
CASES = [("Assisted-by", "Modèle 1", (*ANNOTATE, "--reviewed-by", "Jane", "--assisted-by", "Modèle 1")),
         ("Reviewed-by", "Jörg", (*ANNOTATE, "--assisted-by", "Model 1", "--reviewed-by", "Jörg")),
         ("AI-Reviewed-by", "Modèle 1", ("attest", "--self", "-a", "A1", "--findings", "none", "--ai-reviewed-by", "Modèle 1"))]


@pytest.mark.parametrize("key,name,args", CASES, ids=[key for key, *_ in CASES])
def test_both_locales_write_one_name(tmp_path, key, name, args):
    r = project(tmp_path, reviewed="old")
    written = []
    for locale in (UTF8, ASCII):
        code, out, err = run(r.root, locale, *args)
        assert code == 0, out + err
        r.g("add", "-A")
        written.append(r.g("diff", "--cached"))
        r.g("reset", "-q", "--hard")
    assert written[0] == written[1] and f'{key} = ["{name}"]' in written[0], written[1]


@pytest.mark.parametrize("locale", [UTF8, ASCII], ids=["utf8", "ascii"])
def test_a_name_in_another_encoding_is_refused(tmp_path, locale):
    r = project(tmp_path)
    p = subprocess.run([sys.executable, "-m", "aisignoff", *ANNOTATE, "--reviewed-by", b"J\xf6rg"], cwd=r.root,
                       capture_output=True, env={**os.environ, **locale})
    err = p.stderr.decode()
    assert p.returncode == 2 and "bytes in another encoding" in err, err
    assert r.g("status", "--porcelain") == ""
