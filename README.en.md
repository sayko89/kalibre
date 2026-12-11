# Kalibre

**Checks whether a coding agent's test claims in a pull-request description are backed by the code.**

When an AI coding agent writes "Added unit tests for …" in a pull request, is it true? Kalibre finds test claims in the PR description (*added tests*, *did not test*, *tests pass*), compares them with the test files and added assertions in the PR's diff, and flags possible mismatches.

![Kalibre web interface flagging apache/arrow #48984 as a possible mismatch](https://raw.githubusercontent.com/sayko89/kalibre/main/docs/images/kalibre_arayuz.png)

Kalibre was built as the final project of a Data Mining course at Samsun University (Software Engineering), *"Coding-agent self-reports: what can we measure, and what can't we?"*. The research analysed 332k closed agent pull requests from the [AIDev](https://huggingface.co/datasets/hao-li/AIDev) dataset. The user interface and messages are in Turkish.

## Install as an agent plugin (MCP)

Kalibre is a [Model Context Protocol](https://modelcontextprotocol.io) server. Coding agents such as Claude Code, Claude Desktop and Cursor can call it to check their own PR description against their own diff before opening a pull request. Only [uv](https://docs.astral.sh/uv/) is needed; the package is downloaded on first run.

**Claude Code**
```bash
claude mcp add kalibre -- uvx kalibre-mcp
```

**Claude Desktop** (`claude_desktop_config.json`) and **Cursor** (`.cursor/mcp.json`)
```json
{ "mcpServers": { "kalibre": { "command": "uvx", "args": ["kalibre-mcp"] } } }
```

Then ask the agent: *"Check https://github.com/apache/arrow/pull/48984 with Kalibre."*

| Tool | What it does |
|---|---|
| `kalibre_yerel_denetle` | Takes `git diff base...HEAD` in a local repository and compares it with a PR description |
| `kalibre_denetle` | Compares a given description with a given diff or list of changed files |
| `kalibre_pr_denetle` | Fetches a GitHub pull request and checks it (optional `GITHUB_TOKEN`) |

## Command line
```bash
uvx --from kalibre-mcp kalibre-denetle https://github.com/apache/arrow/pull/48984
uvx --from kalibre-mcp kalibre-denetle --aciklama description.md --diff changes.diff
```
After `pip install kalibre-mcp`, the `kalibre-mcp` and `kalibre-denetle` commands are available directly.

## How it works
1. **Find the claim.** The description is cleaned and split into sentences. Rules look for "added tests" patterns and drop negated, future-tense, documentation or CI sentences and unchecked checklist boxes.
2. **Filter the claim.** Sentences flagged by the rules pass through a text classifier trained on 150 hand-labelled sentences (word and character n-gram TF-IDF + logistic regression; AUC 0.85 in cross-validation).
3. **Compare with evidence.** Changed files are matched against test-file rules; added lines are scanned for assertions and for inline tests in languages such as Rust, Go and Zig.
4. **Result.** *Supported*, *weak evidence*, *possible mismatch: check*, *empty PR* or *no claim*.

> The result is a **suggestion to review, not a verdict.** In the study, 15 of 29 manually inspected suspicious cases were confirmed as real mismatches using live GitHub data.

## Limitations
- The classifier was trained only on sentences flagged by the rule-based detector, so it is applied only to those sentences as a second-stage filter. It cannot find claims the rules miss.
- The training data is 150 sentences labelled by a single annotator; the model has not yet been validated on independent data.
- Kalibre does not see whether tests actually run and pass (no CI logs), and does not judge whether a test is meaningful.

## Feedback
Every result includes a "report a wrong result" link that opens a pre-filled GitHub issue. Reports are reviewed by hand and, once confirmed, added to the training data of the next model version. Each version is evaluated on a fixed held-out test set; the model never learns unsupervised.

## Links
- Source code, web interface and research scripts: https://github.com/sayko89/kalibre
- Issues and feedback: https://github.com/sayko89/kalibre/issues

## License
MIT. The AIDev dataset is distributed under its own license (CC-BY-4.0).
