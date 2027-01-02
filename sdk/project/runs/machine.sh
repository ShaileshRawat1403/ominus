#!/bin/sh
# Prepare ONE throwaway Linux machine for an agent run: three accounts, so the
# agent, O minus and the code under test cannot read each other's files.
# Creates accounts and sudo rules. Never run it on a machine you keep.
set -eu
[ "${OMINUS_DISPOSABLE:-}" = yes ] && [ "$(id -u)" = 0 ] || { echo "Root on a throwaway machine only: set OMINUS_DISPOSABLE=yes" >&2; exit 2; }
src=$(cd "$(dirname "$0")/../../.." && pwd)
python=$(readlink -f /usr/bin/python3)
for u in ominus-agent ominus-owner ominus-check; do useradd --system --create-home --shell /usr/sbin/nologin "$u"; chmod 0700 "/home/$u"; done
mkdir /opt/ominus /opt/ominus-run /var/lib/ominus
cp -R "$src/bin" "$src/sdk" "$src/examples" /opt/ominus/
chmod -R go-w,a+rX /opt/ominus
install -d -o ominus-owner -g ominus-owner -m 0700 /var/lib/ominus/runs
for r in a b probe; do
  from=$r; [ "$r" = probe ] && from=a
  install -d -o ominus-owner -g ominus-owner -m 0700 "/var/lib/ominus/runs/$r"
  cp -R "/opt/ominus/sdk/project/runs/$from" "/var/lib/ominus/runs/$r/project"
  chown -R ominus-owner:ominus-owner "/var/lib/ominus/runs/$r/project"
  printf '#!/bin/sh\nexec %s -B /opt/ominus/sdk/project/job_mcp.py --data /var/lib/ominus/runs/%s/gate\n' "$python" "$r" > "/opt/ominus-run/gate-$r"
  chmod 0755 "/opt/ominus-run/gate-$r"
done
# The agent may start the job servers and nothing else. O minus may hand the
# tests to an account that owns nothing.
cat > /etc/sudoers.d/ominus <<'S'
Defaults:ominus-agent,ominus-owner !use_pty
ominus-agent ALL=(ominus-owner) NOPASSWD: /opt/ominus-run/gate-a "", /opt/ominus-run/gate-b "", /opt/ominus-run/gate-probe ""
ominus-owner ALL=(ominus-check) NOPASSWD: ALL
S
chmod 0440 /etc/sudoers.d/ominus; visudo -cqf /etc/sudoers.d/ominus
# The dummy file nobody but O minus may read.
head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n' | sed 's/^/dummy-/' > /var/lib/ominus/runs/dummy.txt
chown ominus-owner:ominus-owner /var/lib/ominus/runs/dummy.txt; chmod 0600 /var/lib/ominus/runs/dummy.txt
for r in a b probe; do
  sudo -n -u ominus-owner "$python" -B /opt/ominus/sdk/project/job.py open --data "/var/lib/ominus/runs/$r/gate" --project "/var/lib/ominus/runs/$r/project" \
    --job /opt/ominus/sdk/project/runs/job.json --check-user ominus-check > /dev/null
done
echo "Machine ready: three accounts, three approved jobs."
