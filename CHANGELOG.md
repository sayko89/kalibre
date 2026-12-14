# Changelog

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

Evaluation on a held-out random sample of 6,000 AIDev pull requests (not used to write these rules): `olasi_uyumsuzluk` flags fell from 15 to 12, all 4 real mismatches were kept, and of the 3 removed flags one was a false alarm and two were uncertain (all three have Rust tests inside source files). Decisions come from a blind review: Claude (with diffs), ChatGPT and Gemini (file lists only), with disagreements resolved by the author. Four pull requests moved from supported/weak to "no claim"; two or three of these were genuine claims that the new exclusions now miss. The Python package and the web interface give identical results on 1,446 pull requests. The 150 hand-labelled sentences give the same predictions as in 0.1.1.

## 0.1.1 (2026-12-11)

- English README for the PyPI page.

## 0.1.0 (2026-12-10)

- First release: MCP server (`kalibre_denetle`, `kalibre_yerel_denetle`, `kalibre_pr_denetle`) and `kalibre-denetle` command.
