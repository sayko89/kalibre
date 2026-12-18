<div align="center">

# kalibre-mcp

**A coding agent says "added tests". Did it?**

An MCP server that checks whether the test claims in a pull-request description are supported by the pull request's diff.

[![PyPI](https://img.shields.io/pypi/v/kalibre-mcp?color=1764d8)](https://pypi.org/project/kalibre-mcp/)
[![Python](https://img.shields.io/badge/python-3.10%2B-1764d8)](https://pypi.org/project/kalibre-mcp/)
[![MCP](https://img.shields.io/badge/MCP-server-0b1b24)](https://modelcontextprotocol.io)
[![License: MIT](https://img.shields.io/badge/license-MIT-6b8591)](https://github.com/sayko89/kalibre/blob/main/LICENSE)

</div>

Coding agents often write statements such as "Added unit tests for the parser" in their PR descriptions. Kalibre extracts these claims and compares them with the changed test files, added assertions and inline tests in the diff, so that an agent (or a reviewer) can catch descriptions that claim work the code does not contain.

![How Kalibre works: the description is cleaned, rules and a classifier find test claims, the diff is searched for evidence, and a result is given](https://raw.githubusercontent.com/sayko89/kalibre/main/docs/images/kalibre_flow.png)

## Quick start

```bash
claude mcp add kalibre -- uvx kalibre-mcp
```

Then ask your agent: *"Check https://github.com/apache/arrow/pull/48984 with Kalibre."*

## Features

- Detects test-related claims in PR descriptions: tests added, tests not run, tests passing
- Filters claims with a rule-based detector followed by a trained text classifier
- Identifies test files across languages, including inline tests (Rust, Go, Zig) and assertion lines
- Works on a local git repository, a pasted diff, or a GitHub pull request URL
- Runs fully offline except when fetching a pull request from GitHub
- No API keys required; `GITHUB_TOKEN` is optional for higher GitHub rate limits

## Installation

Requires Python 3.10+. The recommended way is [uv](https://docs.astral.sh/uv/), which downloads and runs the package on demand:

```bash
uvx kalibre-mcp
```

Or install with pip:

```bash
pip install kalibre-mcp
```

## Configuration

### Claude Code

```bash
claude mcp add kalibre -- uvx kalibre-mcp
```

### Claude Desktop

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "kalibre": {
      "command": "uvx",
      "args": ["kalibre-mcp"]
    }
  }
}
```

### Cursor

Add the same `mcpServers` block to `.cursor/mcp.json` in your project.

### Optional environment variables

| Variable | Description |
|---|---|
| `GITHUB_TOKEN` | GitHub token used by `kalibre_pr_denetle` (unauthenticated requests are limited to 60 per hour) |
| `KALIBRE_MODEL` | Path to an alternative classifier model file |

## Tools

All tools are read-only: they do not modify files, repositories or pull requests. Each tool declares this through MCP tool annotations (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`).

### `kalibre_yerel_denetle`
Compares a PR description with the local diff between a base branch and `HEAD`. Intended to be called by an agent right before it opens a pull request.

| Argument | Type | Description |
|---|---|---|
| `aciklama` | string | The pull-request description (Markdown is accepted) |
| `repo_yolu` | string | Path to the local repository (default: `.`) |
| `taban_dal` | string | Base branch (default: `main`) |

### `kalibre_denetle`
Compares a PR description with a unified diff or a list of changed file paths.

| Argument | Type | Description |
|---|---|---|
| `aciklama` | string | The pull-request description |
| `diff_veya_dosyalar` | string | A unified diff, or one changed file path per line |

### `kalibre_pr_denetle`
Fetches a pull request from GitHub and checks its description against its diff.

| Argument | Type | Description |
|---|---|---|
| `pr_url` | string | URL of the pull request, e.g. `https://github.com/owner/repo/pull/123` |

### Result levels

![Kalibre web interface showing a possible mismatch for apache/arrow #48984](https://raw.githubusercontent.com/sayko89/kalibre/main/docs/images/kalibre_arayuz.png)


| Level | Meaning |
|---|---|
| `destekleniyor` | Supported: the claimed tests appear in the diff with assertions |
| `zayif_kanit` | Weak evidence: test files changed but no assertions were found, or only a submodule changed (title "Doğrulanamadı") |
| `olasi_uyumsuzluk` | Possible mismatch: tests are claimed, but no test file or inline test is in the diff |
| `bos_pr` | Empty pull request: no changed files |
| `beyan_yok` | No test claim was found in the description |
| `kanit_yok` | No diff or file list was provided |

Tool names, arguments and messages are in Turkish.

## Command-line usage

The package also installs a `kalibre-denetle` command:

```bash
kalibre-denetle https://github.com/apache/arrow/pull/48984
kalibre-denetle --aciklama description.md --diff changes.diff --json
```

## Example agent instruction

Add the following to your project's `CLAUDE.md` or `AGENTS.md`:

```text
Before opening a pull request, write the description and call kalibre_yerel_denetle.
If the result is olasi_uyumsuzluk, either add the missing tests or correct the description.
If you could not run the tests, say so explicitly in the description.
```

## How it works

1. The description is cleaned (code blocks, templates and links removed) and split into sentences.
2. Rules select sentences that claim tests were added, excluding negated, future-tense, documentation or CI-related sentences and unchecked checklist items.
3. A classifier (word and character n-gram TF-IDF with logistic regression, trained on 150 hand-labelled sentences) keeps the sentences that are genuine claims.
4. The diff is scanned for test files, added assertion lines and inline test markers, and the evidence is compared with the claims.

## Limitations

- The classifier is applied only to sentences selected by the rules; claims the rules miss are not detected.
- The training set is small (150 sentences, single annotator) and has not yet been validated on independent data. Cross-validated AUC is 0.85.
- CI results are not used, so Kalibre cannot tell whether tests actually run or pass, or whether they are meaningful.
- Results are suggestions for review, not verdicts. Precision of `olasi_uyumsuzluk` is low: on a held-out random sample of 6,000 AIDev pull requests, 3 of the 12 pull requests flagged by version 0.1.2 (25%, 95% CI 9-53%) were real mismatches. Later versions remove some false alarms from that sample, but the sample was then no longer held out. In the accompanying study, 15 of 29 manually inspected suspicious pull requests were confirmed with live GitHub data.
- Remaining false alarms mostly come from sentences that mention tests without claiming new ones (task lists, references to existing tests or other pull requests, CI jobs) and from test directories that are not recognised (for example `t/` in git).

## Background

Kalibre was developed as part of a data-mining study of 332,406 closed pull requests written by coding agents, using the [AIDev](https://huggingface.co/datasets/hao-li/AIDev) dataset. The repository also contains a browser-based interface and the research scripts.

## Feedback

Each result includes a link that opens a pre-filled GitHub issue for reporting a wrong result. Confirmed reports are added to the training data of later model versions, each evaluated on a fixed held-out test set.

## Changelog

See [CHANGELOG.md](https://github.com/sayko89/kalibre/blob/main/CHANGELOG.md).

## Links

- Source code: https://github.com/sayko89/kalibre
- Issues: https://github.com/sayko89/kalibre/issues

## License

MIT
