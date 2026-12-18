# Changelog

## 0.1.6 (2026-12-18)

- Documentation only: new PyPI description with a flow diagram, a screenshot of the web interface and a quick-start section. No change to rules, model or tools.

## 0.1.5 (2026-12-17)

- Sentences under planning headings ("Next steps", "TODO", "Future work", "Follow-up", "Remaining work", "Out of scope", "Roadmap", "Not yet implemented") are no longer read as claims: they describe work still to do. Headings can be Markdown headings or bold lines. Inspired by PRTruth's section-based reading of PR descriptions.
- Effect on the 15,874 sample pull requests: one `olasi_uyumsuzluk` flag is removed (a "Next Steps" item that the author re-labelled as a false alarm during adjudication), and four pull requests move from supported or weak evidence to "no claim".

## 0.1.4 (2026-12-17)

Two rules adapted from [PRTruth](https://github.com/eissasoubhi/PRTruth) (MIT), an evidence-based PR claim checker:

- A "tests pass" sentence no longer counts as a passing claim when it reports a partial or unfinished result: "most tests pass", "tests pass except on Windows", "partially", "skipped", "pending", "queued", "cancelled", "timed out", "flaky", "in progress". The 15 new unit tests for this are adapted from PRTruth's `test/claims.test.ts`.
- Quoted lines (`>`) are no longer read as the agent's own claims. In agent pull requests they usually contain the original task or issue text, or a summary written by a review bot.

Effect on 15,874 AIDev pull requests from the three samples used so far: two `olasi_uyumsuzluk` flags are removed, and both had been judged false alarms in the blind review (one quoted task list, one task instruction). No real mismatch is lost. 28 pull requests move from supported or weak evidence to "no claim", because their only test claim was inside a quoted task or bot summary. Pass claims fall from 1,454 to 1,385 sentences. The Python package and the web interface give identical results on 3,275 pull requests.

Note: one of the two removed flags comes from the third sample, which was until now used only for measurement, so that sample is no longer fully held out for this release.

## 0.1.3 (2026-12-14)

- All three tools now declare MCP tool annotations: read-only, non-destructive and idempotent. Only `kalibre_pr_denetle` is marked open-world, because it calls the GitHub API.
- `kalibre_yerel_denetle` rejects a base-branch name that git could read as an option (for example `--output=file`), so the tool cannot be made to write files.
- New tests call each tool through the MCP server (the GitHub call is replaced by a fake response).
- Minimum `mcp` version raised to 1.24, the oldest release that installs and works with current pydantic versions.

## 0.1.2 (2026-12-11)

Changes come from a comparison with an independent LLM-based mismatch detector (NC State, gpt-oss-20b) on the same AIDev pull requests, followed by manual review of every pull request Kalibre flagged.

Fewer false alarms:
- Inline tests are recognised from hunk context: a hunk inside a Rust `mod tests`, a Zig/Mochi `test "..." {}` block, Go `func TestX`, Python `def test_x` or Julia `@testset` now counts as a test change.
- A changed git submodule gives `zayif_kanit` with the title "Doğrulanamadı" instead of a mismatch, because the tests may be inside the submodule.
- Sentences are no longer counted as test-adding claims when "test" only describes another object (test board, test session, test ID), when they say existing tests pass, when they describe a test-scoped dependency, when they refer to existing tests, or when they are commit-list lines such as `chore: add unit tests (#450)`. Testing commands, guidance and presubmit jobs are treated as documentation or CI context.
- New test locations: `testcases/`, `test-cases/`, `golden/`, `__snapshots__/`, `*.verified.*` and `*.snap`.

Fixes:
- Windows line endings are normalised before parsing (the web interface could join lines that started with `>`).
- The web interface no longer fails on words such as "constructor" in a description.

Evaluation on a held-out random sample of 6,000 AIDev pull requests (not used to write these rules): `olasi_uyumsuzluk` flags fell from 15 to 12, all 3 real mismatches were kept (after adjudication), and of the 3 removed flags one was a false alarm and two were uncertain (all three have Rust tests inside source files). Decisions come from a blind review: Claude (with diffs), ChatGPT and Gemini (file lists only), with disagreements resolved by the author. Four pull requests moved from supported/weak to "no claim"; two or three of these were genuine claims that the new exclusions now miss. The Python package and the web interface give identical results on 1,446 pull requests. The 150 hand-labelled sentences give the same predictions as in 0.1.1.

## 0.1.1 (2026-12-11)

- English README for the PyPI page.

## 0.1.0 (2026-12-10)

- First release: MCP server (`kalibre_denetle`, `kalibre_yerel_denetle`, `kalibre_pr_denetle`) and `kalibre-denetle` command.
