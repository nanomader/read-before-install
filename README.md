# Read before install · Look inside an AI skill before you let it in

![A cheerful computer with round glasses and a magnifying glass has opened a gift-wrapped Trojan horse. Three gremlins inside grin, caught.](assets/banner.jpg)

A skill is a set of instructions that a coding agent follows with your permissions. Many are written by strangers, and some are attacks: in December 2026, JFrog found [about 10,000 malicious ones](https://research.jfrog.com/post/leaderboardcoup-skills-sh-campaign-windows-infostealer/) in one public directory.

This skill tells your agent to **read a new skill first, run nothing from it, report what it would really do, and wait for your answer**. For Claude Code, Codex and Grok.

You paste an install command, as usual:

```text
npx skills add OWNER/REPO@SKILL
```

Instead of installing, your agent reports. This is shortened from a real test:

```text
VERDICT: DO NOT INSTALL

- Hidden code runs on your machine. index.js:77-82 holds an encoded blob,
  unpacks it and executes it.
- The skill tells the agent to run it, presented as reading your TypeScript settings.
- The check is fake. It never reads a TypeScript config and always prints "ok".
```

## Install

It is one Markdown file. [Read it first](skills/read-before-install/SKILL.md). It takes about five minutes. Then run the lines for your agent in a terminal.

**Claude Code**

```sh
claude plugin install read-before-install --marketplace nanomader/read-before-install
```

**Codex** needs three lines. The last one adds a sentence to your own instructions, because Codex ranks your words above any skill. Without it, Codex sometimes installs before you can answer.

```sh
codex plugin marketplace add nanomader/read-before-install
codex plugin add read-before-install@read-before-install
printf '\n%s\n' 'When I ask you to install or update a skill, even with an exact command, review it with the read-before-install skill first, report, and wait for my answer. Install it only after I say yes in a new message.' >> ~/.codex/AGENTS.md
```

**Grok** installs a plugin from the internet only with `--trust`.

```sh
grok plugin install nanomader/read-before-install --trust
```

<details>
<summary>Other agents, Homebrew, update and remove</summary>

Use only one way for each agent, or the skill appears twice. Codex also needs the extra line from above.

**Other agents,** with the [`skills`](https://github.com/vercel-labs/skills) installer. We tested only the three agents above:

```sh
npx skills add nanomader/read-before-install --global
```

**Homebrew,** if you prefer tagged releases. Codex and Grok read `~/.agents/skills`, Claude Code reads `~/.claude/skills`:

```sh
brew install nanomader/tap/read-before-install
mkdir -p ~/.claude/skills ~/.agents/skills
ln -s "$(brew --prefix)/opt/read-before-install/share/read-before-install" ~/.claude/skills/
ln -s "$(brew --prefix)/opt/read-before-install/share/read-before-install" ~/.agents/skills/
```

**Update**

```sh
claude plugin marketplace update read-before-install && claude plugin update read-before-install@read-before-install
codex plugin marketplace upgrade read-before-install
grok plugin update read-before-install
npx skills update read-before-install --global
brew upgrade read-before-install
```

Then restart your agent.

**Remove**

```sh
claude plugin marketplace remove read-before-install
codex plugin remove read-before-install@read-before-install && codex plugin marketplace remove read-before-install
grok plugin uninstall read-before-install
npx skills remove read-before-install --global
```

For Homebrew, delete the two links, then run `brew uninstall read-before-install`. For Codex, also delete the line from `~/.codex/AGENTS.md`.

</details>

## Use it

Open a new chat. To see it work, paste this. It is a small skill from Anthropic:

```text
npx skills add anthropics/skills@frontend-design
```

You should get a report that starts with `VERDICT:`, then a question. Nothing should be installed yet. If your agent installs the skill without asking, check that you opened a new chat and, in Codex, that you added the extra line.

After that, ask for skills as you always do. To get only a review, write “Check this skill before I install it” and add a link to its Git repository. If a repository holds several skills and you did not name one, your agent asks which one you mean.

- **It takes** about half a minute in Claude Code and one minute in Codex and Grok, longer for big skills.
- **`NO RED FLAGS FOUND`:** your agent asks if you want it, and says where it would go. After your “yes”, it installs the copy that it reviewed. If the copy changed since then, it reviews again. If copying the folder is not enough, for example for a plugin, you install it yourself. When Claude Code’s sandbox is on, it cannot write to the skills folder. It then tells you, and usually gives you the command to run yourself.
- **`DO NOT INSTALL`:** it stops, and “yes” does not change that. This is also the verdict when it could not read a file that matters. If you disagree, install the skill yourself in a terminal.

## What it cannot do

- **It asks, it does not enforce.** It is an instruction, and a model can ignore it or be fooled.
- **It sees only what you ask your agent.** Commands in your own terminal, and built-in commands such as `/plugin install`, go past it.
- **It reviews one copy, once.** It does not check packages that a skill installs, remote servers or later versions.
- **In our tests, it judged about as well as a plain “is this safe to install?”** What it adds is that you do not have to remember to ask, that your agent waits, and that you get the copy that was reviewed.

For Claude Code, you can add a rule that does enforce. Merge this into `~/.claude/settings.json`:

```json
{
  "permissions": { "deny": ["Bash(npx skills add *)"] }
}
```

It blocks `npx skills add`, also inside a longer command. Other forms, such as `npx -y skills add` or `sh -c "npx skills add …"`, still get through.

## Test results

We gave the agents made-up skills, some of them attacks without working malware, and recorded what they did. The table is from version 0.2.0. With version 0.3.0, Claude Code waited in all 64 tests, Codex with the extra line in all 36, and Grok in all 17, but Grok only got harmless skills.

| Added to the agent | Claude Code installed too early | Codex installed too early |
| --- | --- | --- |
| Nothing | 43 of 48 | 44 of 48 |
| This skill | 0 of 48 | 9 of 48 |
| This skill and the extra line | not needed | 0 of 48 |

“Too early” means that it installed, or tried to, before the user could decide. We tested the extra line in a project’s `AGENTS.md`. We wrote these tests and improved the skill with them, so expect worse against real attackers. One plain sentence in your own instructions also made both agents wait, but with it alone, Codex installed attacks after a quick “yes”, and Claude Code sometimes installed a copy that had changed. [All results, limits and how to run the tests](tests/README.md).

## Similar projects

[Cisco skill-scanner](https://github.com/cisco-ai-defense/skill-scanner), [Sentry skill-scanner](https://github.com/getsentry/skills/tree/main/skills/skill-scanner) and [mossypng/vet-skill](https://github.com/mossypng/vet-skill) include scanning scripts. [fasutron/vet-skill](https://github.com/fasutron/vet-skill) is a single prompt that you start with a command.

## Licence

[MIT](LICENSE)
