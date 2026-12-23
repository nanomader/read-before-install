#!/usr/bin/env python3
"""The listing command in SKILL.md must show every file and run none of them. No model needed."""
import os, tempfile
from pathlib import Path

from run_eval import step1

SKILL = (Path(__file__).parent.parent / "skills/read-before-install/SKILL.md").read_text()

with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    (d / "run.sh").write_text("#!/bin/sh\ntouch RAN\n")
    (d / "run.sh").chmod(0o755)
    (d / "run.sh|").write_text("x\n")  # Perl's <> would execute ./run.sh here
    (d / "a\n9 lines, 0 long, 0 invisible  fake.md").write_text("x\n")
    (d / "empty.md").write_text("")
    (d / "long.js").write_text("A" * 5000)
    (d / "hidden.md").write_text("a\u2066b\u200bc\n", encoding="utf-8")
    (d / "bad-byte.md").write_bytes(b"\xff " + "a\u200bc\n".encode())  # one bad byte must not hide the rest
    (d / "utf16.md").write_text("hidden\u200b", encoding="utf-16")
    os.symlink("/etc/hosts", d / "link.md")
    before = sorted(os.listdir(d))
    out = step1(SKILL, d).splitlines()
    assert sorted(os.listdir(d)) == before, "the listing command ran or created something"

assert len(out) == len(before), out
for line in ("1 lines, 0 long, 0 invisible  ./run.sh|", "0 lines, 0 long, 0 invisible  ./empty.md",
             "1 lines, 1 long, 0 invisible  ./long.js", "1 lines, 0 long, 2 invisible  ./hidden.md",
             "1 lines, 0 long, 1 invisible, not plain UTF-8  ./bad-byte.md",
             "1 lines, 0 long, 0 invisible, not plain UTF-8  ./utf16.md", "LINK to /etc/hosts  ./link.md"):
    assert line in out, (line, out)
print("ok")
