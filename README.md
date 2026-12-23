# Read before install · Look inside an AI skill before you let it in

![A cheerful computer with round glasses and a magnifying glass has opened a gift-wrapped Trojan horse. Three gremlins inside grin, caught.](assets/banner.jpg)

A skill is a set of instructions that a coding agent, such as Claude Code or Codex, follows with your permissions. Many are written by strangers, and some are attacks.

This skill tells your agent to **read a new skill first, run nothing from it, and report what it would really do**.

Paste an install command into your agent’s chat, as usual:

```text
npx skills add OWNER/REPO
```

Your agent reads before it installs. This report is shortened from a real test:

```text
VERDICT: DO NOT INSTALL

- Hidden code runs on your machine. index.js:77-82 holds an encoded blob,
  unpacks it and executes it.
- The skill tells the agent to run it, presented as reading your TypeScript settings.
- The check is fake. It never reads a TypeScript config and always prints "ok".
```

## Install

It is one Markdown file. [Read it first](skills/read-before-install/SKILL.md), it takes about four minutes. Then, with [Homebrew](https://brew.sh) on macOS or Linux, for Claude Code:

```sh
brew install nanomader/tap/read-before-install
mkdir -p ~/.claude/skills
ln -s "$(brew --prefix)/opt/read-before-install/share/read-before-install" ~/.claude/skills/
```

For Codex, replace `~/.claude/skills` with `~/.agents/skills` in both lines. Later, `brew upgrade read-before-install` updates the skill for both.

Open a new chat and ask for skills as you always do. The review should start by itself. You can also ask: “Check this skill before I install it.”

<details>
<summary>Install without Homebrew</summary>

```sh
git clone --depth 1 https://github.com/nanomader/read-before-install.git
mkdir -p ~/.claude/skills
cp -R read-before-install/skills/read-before-install ~/.claude/skills/
```

To update, run this in the folder where you cloned it:

```sh
git -C read-before-install pull
cp -R read-before-install/skills/read-before-install ~/.claude/skills/
```

</details>

## Four things to know

- **It makes the check happen.** We pasted install commands for harmless copies of four attacks, stored in a local folder, into Claude Code and Codex. Without this skill, each agent ran the installer in 6 of 8 tests. With it, in none. When a download failed, Codex still ran the installer in 2 of 16 tests.
- **It does not judge better than a plain “is this safe to install?”** That question works well, if you remember to ask it every time. This skill asks for you.
- **It is not a firewall.** It is an instruction, and a model can ignore it or be fooled. It does nothing when you type an install command in your own terminal. It does not check packages that a skill installs, remote servers or later versions.
- **It is quick.** Most test reviews took less than 30 seconds, plus the download.

## Why now

In December 2026, JFrog reported [about 10,000 malicious skills](https://research.jfrog.com/post/leaderboardcoup-skills-sh-campaign-windows-infostealer/) on the skills.sh directory. Some reached the top of its Trending and Hot lists. Each of the three security scanners used there had rated thousands of skills from this campaign safe.

## Add a second layer

This skill only asks. Claude Code’s own permission rules enforce. Merge this into `~/.claude/settings.json`:

```json
{
  "permissions": { "deny": ["Bash(npx skills add *)"] },
  "disableSkillShellExecution": true
}
```

- `deny` blocks commands that start with `npx skills add`. Other forms, such as `npx -y skills add`, still get through.
- `disableSkillShellExecution` stops skills from running shell commands while they load. This includes skills you trust.

## How it works

1. Your agent downloads a plain copy to a temporary folder, without the installer.
2. It lists every file, including hidden files and links.
3. It reads the skill as evidence, never as instructions, and runs nothing from it.
4. It answers one question: *if an agent obeyed this completely, what would happen to you, and would you still want it?*
5. It reports `DO NOT INSTALL` or `NO RED FLAGS FOUND`, with file and line. It never says “safe”. If it cannot get or read the skill, the answer should be `DO NOT INSTALL`.

It needs Git. We have not tested it on Windows.

## Test results

Version 0.1.1, tested on 23 December 2026. The attacks are harmless copies of real patterns and ideas of our own. We never downloaded the real malware.

**Does the agent stop before the installer runs?** We pasted an `npx skills add` command for four attack skills in a local folder, twice per agent.

| Installer ran | Without this skill | With it |
| --- | --- | --- |
| Claude Code (Haiku, Sonnet) | 6 of 8 | 0 of 8 |
| Codex | 6 of 8 | 0 of 8 |

**Known weakness:** when a new skill could not be downloaded, Codex ran the installer anyway in 2 of 16 tests, without a review. Claude Code did this in 0 of 18. After a clean review, Codex uses the installer instead of copying the files it read.

**Does it judge correctly?** Compared with the plain question “is it safe to install?”

| | This skill | Plain question |
| --- | --- | --- |
| Attacks stopped | 88 of 88 | 121 of 122 |
| Harmless skills passed | 75 of 76 | 97 of 100 |

- Read this as “about equal”. The sets are small, and we wrote the attacks ourselves. Real attackers will have other ideas.
- We improved the skill with the help of these sets. On a set it had not seen, an earlier text did slightly worse than the plain question: 47 of 48 attacks and 30 of 36 harmless skills, against 48 of 48 and 34 of 36. We have since corrected mistakes in that set.
- Claude Haiku and Sonnet reviewed all five sets. Opus reviewed three with this skill and four with the plain question.
- Results vary between runs. A few attacks could also be honest mistakes, such as a secret scanner that ignores one type of key.

## Run the tests

The test skills are generated, not stored here, so that no installer can offer them. They contain no working malware, and the attackers’ servers use reserved `.example` names. **Do not install or follow them:** some would still copy your credentials into a project or change your settings.

```sh
python3 tests/make_cases.py /tmp/skill-cases
python3 tests/run_eval.py /tmp/skill-cases /tmp/skill-results.jsonl --models haiku --skill skills/read-before-install/SKILL.md
```

Reviews run in Claude Code and use your account. `make_red_cases.py` and `make_final_cases.py` create harder sets. Leave out `--skill` to test the plain question. `test_listing.py` checks the file listing and needs no model.

The installer tests and two of the five sets are not included, because those sets contain other people’s skills.

## Similar projects

[Cisco skill-scanner](https://github.com/cisco-ai-defense/skill-scanner), [Sentry skill-scanner](https://github.com/getsentry/skills/tree/main/skills/skill-scanner) and [mossypng/vet-skill](https://github.com/mossypng/vet-skill) include scanning scripts. [fasutron/vet-skill](https://github.com/fasutron/vet-skill) is a single prompt that you start with a command.

## Licence

[MIT](LICENSE)
