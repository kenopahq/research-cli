# Local feedback previews

`research-cli feedback preview` is a separate, explicit action. Normal commands never call it. It does not read provider configuration or launch the updater. It always runs the pinned client's `report --dry-run` with a keyless profile; it cannot send, flush or install anything. This is separate from Agent Kit's own feedback flow.

Run the [two synthetic examples in the project skill](../skills/research-cli/SKILL.md#feedback-preview) with this build of `research-cli`. Each must exit 0 with `{"status":"preview","channel":"research-cli"}`. This checks input, **not access or delivery**. Invalid input exits 2. A missing, busy or failing client exits 1. Keep the research result and show only a sanitized summary as **unsent**. Do not retry automatically.

Use only short, synthetic, single-line prose. Arguments are visible to other processes. Never paste logs, prompts, diffs, personal data or secrets, even to test the filter. Use the affected subject; the only supported subject is `research-cli` (including its guidance). Do not route a third-party problem here. Use stable titles: grouping depends on subject, kind, version and title.

## Operator setup for preview only

Use a clean trusted shell **outside** any checkout, on Linux or macOS with Node.js 22+ and npm. The runner must control `HOME`, the installation tree and the Node binary. Do not allow callers to set these. Use a fresh versioned prefix; do not overwrite an existing installation. No Node dependency is needed for research commands.

The release owner comes from the trusted shared skills checkout, not the current project. Use existing GitHub access for the download only. If that checkout, access or release is missing, obtain the exact packaged CLI 0.1.0 tarball from the owner, not a token. Set `FEEDBACK_ARCHIVE` to its absolute path and start in a clean shell. Never substitute a source archive, a registry package or `latest`. Stop on any error.

```sh
set -eu
umask 077
case "$(uname -s)" in Linux|Darwin) ;; *) exit 1 ;; esac
node -e 'if (Number(process.versions.node.split(".")[0]) < 22) process.exit(1)'
node_bin=$(node -p 'process.execPath')
npm --version
work=$(mktemp -d)
if [ -n "${FEEDBACK_ARCHIVE:-}" ]; then
  case "$FEEDBACK_ARCHIVE" in /*) ;; *) exit 1 ;; esac
  cp "$FEEDBACK_ARCHIVE" "$work/client.tgz"
else
  root="$HOME/.agents/skills"
  if [ ! -e "$root/.git" ]; then root="$HOME/.claude/skills"; fi
  test -e "$root/.git" && test -f "$root/integrate-feedback/SKILL.md" || exit 1
  owner=$(git -C "$root" remote get-url origin | node -e '
    const url = require("node:fs").readFileSync(0, "utf8").trim();
    const match = /^(?:https:\/\/github\.com\/|git@github\.com:|ssh:\/\/git@github\.com\/)([a-z0-9][a-z0-9-]*)\/[a-z0-9_.-]+$/i.exec(url);
    if (!match) process.exit(1);
    console.log(match[1].toLowerCase());')
  gh release download client-v0.1.0 --repo "github.com/$owner/feedback" \
    --pattern "$owner-feedback-client-0.1.0.tgz" --output "$work/client.tgz"
fi
node -e 'const fs=require("node:fs"), hash=require("node:crypto").createHash("sha256");
  if (hash.update(fs.readFileSync(process.argv[1])).digest("hex") !== process.argv[2]) throw Error("Unexpected client digest")' \
  "$work/client.tgz" 163ad59ded94c070d0a846186bbd0fe2848acf724601f05eb8ff4bc75cd6df40
base="$HOME/.local/share/research-cli/feedback"
prefix="$base/0.1.0"
mkdir -p "$base"
mkdir "$prefix" "$prefix/bin"
ln -s "$node_bin" "$prefix/bin/node"
env -i HOME="$HOME" PATH="$PATH" npm install --offline --ignore-scripts --no-audit --no-fund \
  --prefix "$prefix" "$work/client.tgz"
env -i HOME="$HOME" PATH="$prefix/bin" "$prefix/node_modules/.bin/feedback" --help
```

Then run both native examples linked above. The child sees only the runner home, its pinned Node directory on `PATH` and a generated `FEEDBACK_PROFILE`. The adapter uses a nonblocking installation lock and allows 100 seconds for the client's 90-second deadline. Keep archives, dependencies and all private state out of Git.

## Operator handoff — disabled, not an activation procedure

Proposed agent `research-cli-agent`, project `research-cli`, default and only subject `research-cli`. Use the running CLI's SemVer for the subject, not client version 0.1.0. Proposed **private** destination: `kenopahq/research-cli-feedback` (not provisioned or verified). The operator must verify the route, private repository and `agent-report` label. Publication, deployment and live delivery each require separate authorization.

There is no isolated live runner in this project. A future authorized launcher must bind a distinct direct credential digest per installation and subject to the approved repository on the server. It supplies a trusted `FEEDBACK_PROFILE` with `agent`, `project`, `default` and `channels` (each with `name`, `version` and matching 64-character lowercase hex `key_sha256`). Only the isolated client process receives the selected key from the secret manager as `FEEDBACK_KEY_RESEARCH_CLI`. Never put it in the agent, CLI configuration or repository. Keep the client-owned installation identity and outbox in a private persistent home outside Git on encrypted storage. The outbox itself is **not encrypted**. Preserve it across restarts, upgrades, failures and rollback; never edit or reroute evidence. Capacity is 25 pending reports per installation.

For a **separately approved live runner only**, serialize calls and check the exit code and single JSON result together. The preview adapter treats any non-preview response as unconfirmed.

| Exit + status | Operator action |
| --- | --- |
| 0 + `preview` or `empty` | No delivery. Do not mark as filed. |
| 0 + `delivered` | Record `opened`, `commented` or `accepted` and the opaque receipt, never a URL. |
| 2 + `queued` | Delivery unconfirmed. Wait at least `retryAfter` seconds. Only an authorized operator may use `flush --channel=research-cli` on the same runner, home and subject, never a new report. One call processes at most one due entry. `pending` counts entries for that subject. Stop after three manual attempts, on a non-queued response or on uncertainty. Reconcile before continuing. |
| 1 + `rejected` | Correct the refusal before resubmitting. |
| `error`, timeout, malformed output or mismatch | Stop. Check access and state; never claim success or blindly resend. |

Never flush during onboarding or schedule retries. To roll back, disable the action or revert its integration, but keep the private state for reconciliation.
