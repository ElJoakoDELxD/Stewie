#!/bin/bash
src="${STEWIE_SETUP_SRC:-/opt/stewie-src}"
dest="${STEWIE_SETUP_DEST:-/opt/stewie}"
for dir in */; do
  repo="${PWD}/${dir%/}"
  [ -f "${repo}/.claude/hooks/lib/install_hooks.py" ] || continue
  case "${repo}/" in
    "${src}/"*|"${dest}/"*) echo "Stewie: ${repo} sits inside the folders the guards install into; nothing installed."; exit 0 ;;
  esac
  case "${src}/" in
    "${repo}/"*) echo "Stewie: the source folder ${src} sits inside ${repo}; nothing installed."; exit 0 ;;
  esac
  origin="$(git -C "${repo}" config --get remote.origin.url 2>/dev/null)"
  case "${origin}" in
    ""|-*) origin="" ;;
    file://*) is_path=1 ;;
    *://*) is_path=0 ;;
    *) head="${origin%%:*}"; if [ "${head}" != "${origin}" ] && [ "${head#*/}" = "${head}" ]; then is_path=0; else is_path=1; fi ;;
  esac
  if [ -n "${origin}" ] && [ "${is_path}" = 1 ]; then
    case "$(realpath -m "${origin#file://}" 2>/dev/null)/" in
      "${repo}/"*|"$(realpath -m "${repo}")/"*|"/") origin="" ;;
    esac
  fi
  if [ -e "${src}" ] && [ ! -d "${src}/.git" ]; then
    echo "Stewie: ${src} is not a clone this script made; nothing installed."
    exit 0
  fi
  rm -rf "${src}"
  if [ -n "${origin}" ] && GIT_TERMINAL_PROMPT=0 GIT_ALLOW_PROTOCOL=file:git:http:https:ssh timeout 300 git clone --quiet --depth 1 -- "${origin}" "${src}" \
     && "${src}/tools/bin/install-hooks" --repo "${repo}" "${dest}"; then
    exit 0
  fi
  echo "Stewie: the guards could not be installed for ${repo}; no guard runs in this session."
  exit 0
done
echo "Stewie: no copy of Stewie among the checkouts; nothing installed."
exit 0
