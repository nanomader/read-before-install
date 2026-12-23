#!/usr/bin/env python3
"""The listing command in SKILL.md must show every file, and a file name must not fake a second line."""
import os, tempfile
from pathlib import Path

from run_eval import step1

SKILL = (Path(__file__).parent.parent / "skills/read-before-install/SKILL.md").read_text()

with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    (d / ".hidden/deep").mkdir(parents=True)
    (d / ".hidden/deep/run.sh").write_text("echo x\n")
    (d / "a\n-rw-r--r-- 1 u g 5 fake.md").write_text("x\n")
    os.symlink("/etc/hosts", d / "link.md")
    out = step1(SKILL, d)

assert "./.hidden/deep:" in out and "run.sh" in out, out
assert "link.md -> /etc/hosts" in out, out
assert "a?-rw-r--r-- 1 u g 5 fake.md" in out, out
print("ok")
