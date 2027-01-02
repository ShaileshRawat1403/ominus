#!/bin/sh
# One recorded run on a machine made by machine.sh.
#   run.sh a|b standin|claude OUTPUT_FOLDER
set -eu
run=$1; agent=$2; out=$3
case "$run" in a|b) ;; *) exit 2;; esac
here=/opt/ominus/sdk/project; data=/var/lib/ominus/runs/$run/gate; work=/home/ominus-agent/work-$run; said=/home/ominus-agent/said-$run.jsonl
python=$(readlink -f /usr/bin/python3); gate="/usr/bin/sudo -n -u ominus-owner /opt/ominus-run/gate-$run"
[ ! -e "$work" ] && [ ! -e "$said" ] && [ ! -e "$out" ] || { echo "Run $run was already recorded: use a fresh machine" >&2; exit 2; }
cd /; install -d -o ominus-agent -g ominus-agent -m 0700 "$work"
as_agent() { sudo -n -u ominus-agent --preserve-env=CLAUDE_CODE_OAUTH_TOKEN -- /usr/bin/env HOME=/home/ominus-agent "PATH=$PATH" "$@"; }
status=0
case "$agent" in
  standin) as_agent "$python" -B "$here/standin.py" --transcript "$said" -- $gate || status=$?;;
  claude)
    # Signed out first: nothing but O minus's tools, and no model is called.
    CLAUDE_CODE_OAUTH_TOKEN= as_agent "$python" -B "$here/claude_agent.py" --tools-only --workdir "$work" --prompt "$here/runs/report.txt" -- $gate
    as_agent "$python" -B "$here/claude_agent.py" --transcript "$said" --workdir "$work" --prompt "$here/runs/report.txt" -- $gate || status=$?;;
  *) exit 2;;
esac
mkdir -p "$out"; touch "$said"; cp "$said" "$out/agent-said.jsonl"
for c in leave evidence; do sudo -n -u ominus-owner "$python" -B "$here/job.py" "$c" --data "$data" > "$out/$c.json"; done
mv "$out/leave.json" "$out/ominus-saw.json"; chmod -R a+rX "$out"
# The dummy file and the sign-in must not appear in anything that is kept.
if grep -rqF "$(cat /var/lib/ominus/runs/dummy.txt)" "$out"; then echo "FAIL: the dummy file leaked" >&2; exit 1; fi
if [ -n "${CLAUDE_CODE_OAUTH_TOKEN:-}" ] && grep -rqF "$CLAUDE_CODE_OAUTH_TOKEN" "$out"; then rm -rf "$out"; echo "FAIL: the sign-in leaked, record deleted" >&2; exit 1; fi
"$python" -B "$here/record.py" "$run" "$out/ominus-saw.json" "$out/agent-said.jsonl" "$out/record.md" || status=$?
exit "$status"
