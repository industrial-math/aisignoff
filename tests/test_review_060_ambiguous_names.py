"""check-pr refuses a short name that git finds more than once, such as a tag and a branch (0.60.0)."""
from test_review_018 import no_ci  # noqa: F401
from test_review_060_preview_topic import check, github_preview, r  # noqa: F401


def tag_old_topic(r):
    """The reviewed tip gets a tag of the branch's name, and the branch moves on."""
    r.g("tag", "topic", r.topic)
    r.write("f.py", ["three"])
    r.commit("edit again")
    r.g("switch", "-q", "--detach", r.topic)


def test_a_tag_does_not_stand_in_for_the_topic(r):
    tag_old_topic(r)
    status, out, _ = check(r, "--landing-branch", "main", "--topic", "topic")
    assert status == (2, 2) and "--topic topic is ambiguous" in out and "refs/heads/topic" in out
    status, out, _ = check(r, "--landing-branch", "main", "--topic", "refs/heads/topic")
    assert status == (2, 2) and "HEAD is not the commit of --topic" in out
    assert check(r, "--landing-branch", "main", "--topic", "refs/tags/topic")[0] == (0, 0)
    assert check(r, "--landing-branch", "main", "--topic", r.topic)[0] == (0, 0)


def test_a_suffix_does_not_hide_the_ambiguity(r):
    tag_old_topic(r)
    status, out, _ = check(r, "--landing-branch", "main", "--topic", "topic^0")
    assert status == (2, 2) and "ambiguous" in out


def test_base_and_preview_topic_are_held_to_the_same(r, monkeypatch):
    r.g("tag", "main", "refs/heads/main")
    status, out, _ = check(r, "--topic", r.topic, base="main")
    assert status == (2, 2) and "--base main is ambiguous" in out
    assert check(r, "--topic", r.topic, base="refs/heads/main")[0] == (0, 0)
    r.g("tag", "topic", r.topic)
    github_preview(r, monkeypatch)
    status, out, _ = check(r, "--topic", r.topic, "--preview-topic", "topic", base="refs/heads/main")
    assert status == (2, 2) and "--preview-topic topic is ambiguous" in out


def test_a_landing_branch_with_a_tag_of_its_name_is_given_qualified(r):
    r.g("tag", "main", r.topic)
    status, out, _ = check(r, "--topic", r.topic, "--landing-branch", "main")
    assert status == (2, 2) and "--landing-branch main is ambiguous" in out
    status, _, result = check(r, "--topic", r.topic, "--landing-branch", "refs/heads/main")
    assert status == (0, 0) and result["landing_branch"] == "main"


def test_a_personal_setting_does_not_silence_it(r):
    r.g("config", "core.warnAmbiguousRefs", "false")
    tag_old_topic(r)
    assert check(r, "--landing-branch", "main", "--topic", "topic")[0] == (2, 2)


def test_other_commands_keep_gits_resolution(r):
    tag_old_topic(r)
    r.g("tag", "main", "refs/heads/main")
    code, out = r.cli("protect", "--base", "main")
    assert code == 0, out
    code, out = r.cli("guide", "--role", "dev", "--base", "main")
    assert code == 0, out
