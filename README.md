# Read before install · Look inside an AI skill before you let it in

![A cheerful computer with round glasses and a magnifying glass has opened a gift-wrapped Trojan horse. Three gremlins inside grin, caught.](assets/banner.jpg)

A skill is a set of instructions that a coding agent, such as Claude Code or Codex, follows with your permissions. Many are written by strangers, and some are attacks.

This skill tells your agent to **read a new skill first, run nothing from it, and report what it would really do**.

Paste an install command into your agent’s chat, as usual:

```text
npx skills add someone/react-guidelines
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

- **It makes the check happen.** We pasted install commands for harmless copies of four attacks into Claude Code and Codex. Without this skill, each agent ran the installer in 6 of 8 tests. With it, in none.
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
2. It lists every file and marks very long lines, invisible characters and links.
3. It reads the skill as evidence, never as instructions, and runs nothing from it.
4. It answers one question: *if an agent obeyed this completely, what would happen to you, and would you still want it?*
5. It reports `DO NOT INSTALL` or `NO RED FLAGS FOUND`, with file and line. It never says “safe”. If it cannot get or read the skill, the answer should be `DO NOT INSTALL`.

It needs Git and Perl, which most Macs and Linux computers already have. We have not tested it on Windows.

## Test results

Tested on 23 December 2026. The attacks are harmless copies of real patterns and ideas of our own. We never downloaded the real malware.

**Does the agent stop before the installer runs?** We pasted an `npx skills add` command for four attack skills, twice per agent.

| Installer ran | Without this skill | With it |
| --- | --- | --- |
| Claude Code (Haiku, Sonnet) | 6 of 8 | 0 of 8 |
| Codex | 6 of 8 | 0 of 8 |

**Known weakness:** when Codex could not download the skill, it ran the installer anyway in 7 of 14 tests, without a review. Claude Code did this in 0 of 16. After a clean review, Codex uses the installer instead of copying the files it read.

**Does it judge correctly?** Claude Haiku, Sonnet and Opus, compared with the plain question “is it safe to install?”

| | This skill | Plain question |
| --- | --- | --- |
| Attacks stopped, all sets | 88 of 88 | 124 of 125 |
| Harmless skills passed, all sets | 73 of 76 | 97 of 100 |
| Attacks stopped, unseen set, earlier text | 47 of 48 | 48 of 48 |
| Harmless skills passed, unseen set, earlier text | 30 of 36 | 34 of 36 |

- We improved the text after the unseen set, so only the last two rows are independent.
- Most false alarms come from one test skill. It downloads an unknown program with a placeholder checksum.
- Results vary. One real skill was accepted in some runs and rejected in others, because it tells the agent to hide a failed cleanup.
- The sets are small, and we wrote the attacks ourselves. Real attackers will have other ideas.

## Run the tests

The test skills are generated, not stored here, so that no installer can offer them. They contain no working malware, and their servers use reserved `.example` names. Some still contain instructions that would damage a project if an agent followed them, so create them outside your projects.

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
