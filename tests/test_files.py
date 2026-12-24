#!/usr/bin/env python3
"""File handling: the listing and fingerprint commands, copies for the review, and the update instructions. Needs no model."""
import os, re, shutil, subprocess, tempfile
from pathlib import Path

import run_eval

ROOT = Path(__file__).parent.parent
SKILL = (ROOT / "skills/read-before-install/SKILL.md").read_text()

# The skill, the test runner and this test must use the same listing command.
(LIST, FINGERPRINT), = [block.splitlines() for block in re.findall(r"```bash\n(.*?)```", SKILL, re.S)]
assert LIST == " ".join(run_eval.LISTING)

with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    skill, outside = d / "skill", d / "outside.txt"
    outside.write_text("private")
    (skill / ".hidden/deep").mkdir(parents=True)
    (skill / ".hidden/deep/run.sh").write_text("echo x\n")
    names = ["a\x01b", "a\x02b", "a\\001b", "a\n-rw-r--r-- 1 u g 5 fake.md"]
    for name in names: (skill / name).write_text("x\n")
    os.symlink(outside, skill / "data.md")
    os.symlink("/no/such/file", skill / "broken.md")

    out = run_eval.listing(skill)
    assert "./.hidden/deep:" in out and "run.sh" in out, out
    assert f"data.md -> {outside}" in out, out
    assert len([l for l in out.split("./.hidden:")[0].splitlines() if l.startswith("-rw")]) == len(names), out  # no faked lines
    assert len({l.split()[-1] for l in out.splitlines() if re.search(r" a\\", l) and "fake" not in l}) == 3, out  # different names look different

    # Links stay links, also broken ones. The outside file must not enter the review.
    run_eval.copy(skill, d / "copy")
    assert (d / "copy/data.md").is_symlink() and (d / "copy/broken.md").is_symlink()

    # The fingerprint depends on names and contents only. A change that the listing cannot show still changes it.
    def fingerprint(folder):
        out = subprocess.run(FINGERPRINT, shell=True, cwd=folder, capture_output=True, text=True, check=True).stdout
        assert re.fullmatch(r"[0-9a-f]{64}\s+-\n", out), out
        return out
    script, first = skill / ".hidden/deep/run.sh", fingerprint(skill)
    old, seen = script.stat(), run_eval.listing(skill)
    script.write_text("echo y\n"); os.utime(script, ns=(old.st_atime_ns, old.st_mtime_ns))
    assert run_eval.listing(skill) == seen and fingerprint(skill) != first
    script.write_text("echo x\n")
    assert fingerprint(skill) == first
    (skill / ".git").mkdir(); (skill / ".git/config").write_text("x"); (skill / "empty").mkdir()
    assert fingerprint(skill) == first  # neither is installed as content
    shutil.copytree(skill, d / "installed", symlinks=True, ignore=shutil.ignore_patterns(".git"))
    assert fingerprint(d / "installed") == first
    script.rename(skill / "run.sh")
    assert fingerprint(skill) != first

    # A failed run leaves no temporary folder behind and is reported as a failure.
    (d / "tmp").mkdir()
    tempfile.tempdir = str(d / "tmp")
    result = run_eval.one(d, "missing-case", "skill", "no-model", SKILL, 0)
    tempfile.tempdir = None
    assert result["error"] and result["verdict"] is None and not list((d / "tmp").iterdir()), result

# `cp -R` over an older copy keeps files that were removed upstream, so the README must not suggest it.
assert "cp -R" not in (ROOT / "README.md").read_text()
print("ok")
