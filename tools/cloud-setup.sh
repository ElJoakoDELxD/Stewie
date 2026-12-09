#!/bin/bash
src="${STEWIE_SETUP_SRC:-/opt/stewie-src}"
dest="${STEWIE_SETUP_DEST:-/opt/stewie}"
for dir in */; do
  repo="${PWD}/${dir%/}"
  [ -f "${repo}/.claude/hooks/lib/install_hooks.py" ] || continue
  origin="$(git -C "${repo}" config --get remote.origin.url 2>/dev/null)"
  local_path=""
  case "${origin}" in
    ""|-*) origin="" ;;
    /*|./*|../*|file://*) local_path="$(realpath -m "${origin#file://}" 2>/dev/null)" ;;
  esac
  case "${local_path}/" in
    "${repo}/"*) origin="" ;;
  esac
  case "${repo}/" in
    "${src}/"*|"${dest}/"*) origin="" ;;
  esac
  if [ -e "${src}" ] && [ ! -d "${src}/.git" ]; then
    echo "Stewie: ${src} is not a clone this script made; nothing installed."
    exit 0
  fi
  rm -rf "${src}"
  if [ -n "${origin}" ] && GIT_TERMINAL_PROMPT=0 timeout 300 git clone --quiet --depth 1 -- "${origin}" "${src}" \
     && "${src}/tools/bin/install-hooks" --repo "${repo}" "${dest}"; then
    exit 0
  fi
  echo "Stewie: the guards could not be installed for ${repo}; no guard runs in this session."
  exit 0
done
echo "Stewie: no copy of Stewie among the checkouts; nothing installed."
exit 0
