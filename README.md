# research-cli

Agent-facing CLI that searches papers and the web by calling **BGPT**, **Brave Search**, **Exa**, **Firecrawl**, **Reddit**, **Sploitus**, **Exploit-DB**, **Malpedia**, **X**, and **TGStat** HTTP APIs directly, plus **Telegram** as a user MTProto client for history/download (Telethon, not Bot API, not MCP).

Agents should follow [`skills/research-cli/SKILL.md`](skills/research-cli/SKILL.md).

For the private API and its two-file Python skill, see [Hosted Research CLI](docs/HOSTED.md).

## Install

Binaries (no Python on the machine) from [Releases](https://github.com/ErcinDedeoglu/research-cli/releases):

```bash
# macOS Apple Silicon
curl -fsSL -o research-cli \
  https://github.com/ErcinDedeoglu/research-cli/releases/latest/download/research-cli-Darwin-arm64
chmod +x research-cli && ./research-cli --help
```

Other artifacts: `research-cli-Linux-x86_64`, `research-cli-Linux-aarch64`, `research-cli-Windows-x86_64.exe`. Intel Macs should use the zipapp. Unsigned macOS downloads may need `xattr -d com.apple.quarantine research-cli`.

With Python 3.11+ (no pip):

```bash
curl -fsSL -o research-cli.pyz \
  https://github.com/ErcinDedeoglu/research-cli/releases/latest/download/research-cli.pyz
python3 research-cli.pyz --help
```

With pip:

```bash
pip install "git+https://github.com/ErcinDedeoglu/research-cli.git"
research-cli --help
```

From a checkout:

```bash
pip install -e .
# or: PYTHONPATH=src python -m research_cli --help
```

Push to `main` for the [hosted API](docs/HOSTED/operations.md#automatic-delivery-and-recovery). The Checks workflow tests the service and packages the two-file client. Once enrolled, KCD pins the tested image in `container-stacks` and deploys it through Ansible. No special commit message is needed.

[Native releases](docs/RELEASE.md) run separately by manual dispatch on `main`. The release workflow calculates SemVer from conventional commits and updates `src/research_cli/__init__.py`, the version source for both `research-cli --version` and `pyproject.toml`.

Standalone binaries and `research-cli.pyz` check for a newer release **after** ordinary commands, including `--version`. Once the background update finishes, later invocations use the new file. `research-cli --self-update` runs the updater in the foreground. `RESEARCH_CLI_NO_UPDATE=1` disables background updates. For pip installs, `--self-update` prints an upgrade command instead.

**Linux upgrades from v0.15.1 or earlier:** If the updater repeatedly reports `busy` with no other commands running, the old binary may be waiting on its own launcher. Close other copies and replace it once with the matching Linux binary from a [newer release](https://github.com/kenopahq/research-cli/releases/latest). Verify with `RESEARCH_CLI_NO_UPDATE=1 research-cli --version`.

## Local feedback preview

`research-cli feedback preview` validates a synthetic summary without sending it, loading provider keys or running the updater. The optional [pinned client setup](docs/FEEDBACK.md) is separate from research commands. See the [two native examples and skip rules](skills/research-cli/SKILL.md#feedback-preview). No live delivery or flush command is available.

## Providers

| Command | API | Auth |
| --- | --- | --- |
| `research-cli bgpt search QUERY` | `POST https://bgpt.pro/api/mcp-search` | optional `BGPT_API_KEY` |
| `research-cli brave search QUERY` | `GET https://api.search.brave.com/res/v1/web/search` | `BRAVE_API_KEY` or `BRAVE_SEARCH_API_KEY` |
| `research-cli brave llm-context QUERY` | `GET https://api.search.brave.com/res/v1/llm/context` | same as Brave search |
| `research-cli exa search QUERY` | `POST https://api.exa.ai/search` | `EXA_API_KEY` |
| `research-cli exa contents URL` | `POST https://api.exa.ai/contents` | `EXA_API_KEY` |
| `research-cli firecrawl scrape URL` | `POST https://api.firecrawl.dev/v2/scrape` | `FIRECRAWL_API_KEY` |
| `research-cli firecrawl search QUERY` | `POST https://api.firecrawl.dev/v2/search` | `FIRECRAWL_API_KEY` |
| `research-cli firecrawl map URL` | `POST https://api.firecrawl.dev/v2/map` | `FIRECRAWL_API_KEY` |
| `research-cli firecrawl papers search QUERY` | `GET https://api.firecrawl.dev/v2/search/research/papers` | `FIRECRAWL_API_KEY` |
| `research-cli firecrawl papers inspect ID` | `GET .../papers/{id}` | `FIRECRAWL_API_KEY` |
| `research-cli firecrawl papers read ID --question Q` | `GET .../papers/{id}?query=` | `FIRECRAWL_API_KEY` |
| `research-cli firecrawl papers related ID --intent T` | `GET .../papers/{id}/similar` | `FIRECRAWL_API_KEY` |
| `research-cli sploitus search QUERY` | `POST https://sploitus.com/search` | none |
| `research-cli sploitus exploit ID` | `GET https://sploitus.com/exploit?id=` | none |
| `research-cli sploitus cve CVE` | `GET https://sploitus.com/cve/{id}` | none |
| `research-cli sploitus product NAME` | `GET https://sploitus.com/product/{slug}` | none |
| `research-cli sploitus latest` | `GET https://sploitus.com/latest` | none |
| `research-cli sploitus autocomplete Q` | `GET https://sploitus.com/autocomplete` | none |
| `research-cli exploitdb search QUERY` | `GET https://www.exploit-db.com/search` (XHR JSON) | none |
| `research-cli malpedia search QUERY` | `GET https://malpedia.caad.fkie.fraunhofer.de/api/find/{family,actor}` | none |
| `research-cli malpedia family ID` | `GET .../api/get/family/{id}` | none |
| `research-cli malpedia yara ID` | `GET .../api/get/yara/{id}` | none |
| `research-cli malpedia bib --family ID` | `GET .../api/get/bib/family/{id}` | none |
| `research-cli x search QUERY` | X web GraphQL SearchTimeline | `X_AUTH_TOKEN` + `X_CT0` |
| `research-cli x thread URL` | Public FxTwitter API `/2/conversation/{id}` | none |
| `research-cli telegram search QUERY` | TGStat Premium-search `GET /search` + `POST /search/list` | `TGSTAT_IDR` + `TGSTAT_SIRK` (errors name **tgstat**) |
| `research-cli telegram sources QUERY` | Premium-search mentioning channels | same |
| `research-cli telegram mentions QUERY` | `POST /search/mentions-chart` | same |
| `research-cli telegram export QUERY` | `POST /search/export/xls` (xlsx) | same |
| `research-cli telegram catalogs` | Static country/language/category lists | none |
| `research-cli telegram history @user` | MTProto `messages.getHistory` | `TELEGRAM_API_ID` + `TELEGRAM_API_HASH` + `TELEGRAM_SESSION` (errors name **telegram**) |
| `research-cli telegram get URL` | One message body | same |
| `research-cli telegram download URL` | MTProto `download_media` | same |

## Tests

```bash
pip install -e .
PYTHONPATH=src python -m unittest discover -s tests -v
```
