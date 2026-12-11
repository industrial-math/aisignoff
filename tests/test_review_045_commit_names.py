"""A file of a commit is named as the commit had it (0.45.0, GPT Astra's fourth finding of the review of 0.44.0). The
paths and --finding paths of attest --commit name a file as that commit had it: a path that names no file the commit
changed is refused, and the name now of a file the commit had under another name is refused with that name. In history,
the path of a commit + path entry is the name in that commit; one that no file of the commit had is read as the name
now of one of its files (as 0.43 and 0.44 wrote it)."""
import json
import tomllib

from test_reviews_0331 import D0, repo  # noqa: F401

AI = ["-a", "A1", "--ai-reviewed-by", "GPT Sol 6 (OpenAI), new session"]


def swapped(repo):
    """Astra's aliases.sh: C adds a (red) and b (blue); then a is renamed to c, and b to a."""
    repo.write("a", ["red"])
    repo.write("b", ["blue"])
    c = repo.commit("initial\n\n" + D0)
    repo.g("mv", "a", "c")
    repo.commit("red to c\n\n" + D0)
    repo.g("mv", "b", "a")
    repo.commit("blue to a\n\n" + D0)
    return c


def levels(repo):
    code, out = repo.cli("report", "--json")
    assert code == 0, out
    return {f["path"]: [(p["AI-Review"], p["Findings"]) for p in f["parts"]] for f in json.loads(out)["files"]
            if f["path"] in ("a", "c")}


def test_a_path_is_the_name_in_the_commit(repo):
    c = swapped(repo)
    code, out = repo.cli("attest", "a", "--commit", c, *AI, "--findings", "major", "--to", "reviews/one.toml")
    assert code == 0 and "a (now c)" in out, out
    repo.commit("review\n\n" + D0)
    # a in C was red, which is c now
    assert levels(repo) == {"a": [("A0", "F-")], "c": [("A1", "F2")]}


def test_a_finding_takes_the_name_in_the_commit(repo):
    c = swapped(repo)
    code, out = repo.cli("attest", "--commit", c, *AI, "--findings", "none", "--finding", "major=a",
                         "--to", "reviews/per.toml")
    assert code == 0, out
    entries = tomllib.loads((repo.d / "reviews" / "per.toml").read_text())["attestations"]
    assert {e["path"]: e["AI-Review-Findings"] for e in entries} == {"a": "major", "b": "none"}
    repo.commit("review\n\n" + D0)
    assert levels(repo) == {"a": [("A1", "F0")], "c": [("A1", "F2")]}


def test_the_name_now_of_a_renamed_file_is_refused_with_its_name_then(repo):
    repo.write("old.txt", ["x"])
    c = repo.commit("add\n\n" + D0)
    repo.g("mv", "old.txt", "new.txt")
    repo.commit("rename\n\n" + D0)
    code, out = repo.cli("attest", "new.txt", "--commit", c, *AI, "--findings", "none", "--to", "reviews/r.toml")
    assert code == 2 and "had as old.txt" in out, out
    code, out = repo.cli("attest", "--commit", c, *AI, "--findings", "none", "--finding", "major=new.txt",
                         "--to", "reviews/r.toml")
    assert code == 2 and "had as old.txt" in out, out
    code, out = repo.cli("attest", "nothing.txt", "--commit", c, *AI, "--findings", "none", "--to", "reviews/r.toml")
    assert code == 2 and "no file" in out, out
    code, out = repo.cli("attest", "old.txt", "--commit", c, *AI, "--findings", "none", "--to", "reviews/r.toml")
    assert code == 0 and "old.txt (now new.txt)" in out, out


def test_a_record_with_the_name_now_keeps_its_meaning(repo):
    # as 0.43 and 0.44 could write it: the path no file of the commit had is read as the name now of one of them
    repo.write("old.txt", ["x"])
    c = repo.commit("add\n\n" + D0)
    repo.g("mv", "old.txt", "new.txt")
    repo.commit("rename\n\n" + D0)
    repo.write("reviews/r.toml", ["version = 1", "[[attestations]]", f'commit = "{c}"', 'path = "new.txt"',
                                  'AI-Review = "A1"', 'AI-Reviewed-by = "GPT Sol 6 (OpenAI), new session"',
                                  'AI-Review-Findings = "minor"'])
    repo.commit("review\n\n" + D0)
    code, out = repo.cli("report", "--json")
    f = next(x for x in json.loads(out)["files"] if x["path"] == "new.txt")
    assert [(p["AI-Review"], p["Findings"]) for p in f["parts"]] == [("A1", "F1")], out
