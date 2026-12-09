#!/bin/bash
# Stewie's setup script for a cloud environment. Paste this whole file into the
# environment's Setup script; it is the same for every copy. It finds the first
# checkout that is a copy of Stewie, clones that copy's published default branch
# from its own origin, and installs the guards from there, read-only, for the
# checkout. It never installs from the checkout itself, which a session can change.
# It never fails the session: without guards, the chat says so first.
src="${STEWIE_SETUP_SRC:-/opt/stewie-src}"
dest="${STEWIE_SETUP_DEST:-/opt/stewie}"
for dir in */; do
  repo="${PWD}/${dir%/}"
  [ -f "${repo}/.claude/hooks/lib/install_hooks.py" ] || continue
  origin="$(git -C "${repo}" remote get-url origin 2>/dev/null)"
  rm -rf "${src}"
  if [ -n "${origin}" ] && git clone --quiet --depth 1 "${origin}" "${src}" \
     && "${src}/tools/bin/install-hooks" --repo "${repo}" "${dest}"; then
    exit 0
  fi
  echo "Stewie: the guards could not be installed for ${repo}; no guard runs in this session."
  exit 0
done
echo "Stewie: no copy of Stewie among the checkouts; nothing installed."
exit 0
