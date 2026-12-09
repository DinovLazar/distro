#!/bin/sh
# What an Ubuntu or Arch box holds (Phase 1.05, D-1.05-2). Runs inside the
# box, through /run/host (where distrobox shows the host's files), started
# by /usr/libexec/wisp/wisp-box. It only reads; wisp-box decides what goes in
# the app grid and the terminal.
#
#   box-state.sh <ubuntu|arch> <file of packages to leave out | ->
#
# With - in place of the file, no commands are listed (only packages and
# apps: what the box holds when it is made).
# Prints one line per item:
#   P <package>          a package someone asked for (not one pulled in by another)
#   B <package> <path>   a command of such a package, left out when it is in the file
#   A <path>             an app launcher that shows in an app grid
# Plain POSIX sh: the boxes have no Python.

family="$1"
leave_out="${2:--}"
tmp="$(mktemp)" || exit 1
trap 'rm -f "$tmp" "$tmp.new"' EXIT

case "$family" in
    ubuntu) apt-mark showmanual 2>/dev/null ;;
    arch) pacman -Qeq 2>/dev/null ;;
    *) echo "box-state.sh: unknown box family '$family'" >&2; exit 2 ;;
esac | LC_ALL=C sort -u > "$tmp"

while IFS= read -r p; do
    [ -n "$p" ] && printf 'P %s\n' "$p"
done < "$tmp"

if [ "$leave_out" = "-" ]; then
    : > "$tmp.new"
elif [ -f "$leave_out" ]; then
    grep -vxF -f "$leave_out" "$tmp" > "$tmp.new" || :
else
    cp "$tmp" "$tmp.new"
fi

while IFS= read -r p; do
    [ -n "$p" ] || continue
    case "$family" in
        ubuntu) dpkg -L "$p" ;;
        arch) pacman -Qlq "$p" ;;
    esac 2>/dev/null | while IFS= read -r f; do
        case "$f" in
            /usr/bin/?* | /bin/?* | /usr/games/?* | /usr/local/bin/?*)
                case "$f" in */) continue ;; esac
                if [ -f "$f" ] && [ -x "$f" ]; then
                    printf 'B %s %s\n' "$p" "$f"
                fi
                ;;
        esac
    done
done < "$tmp.new"

for d in /usr/share/applications /usr/local/share/applications; do
    for f in "$d"/*.desktop; do
        [ -f "$f" ] || continue
        grep -qiE '^(NoDisplay|Hidden)[[:space:]]*=[[:space:]]*true' "$f" && continue
        grep -q '^Exec=' "$f" || continue
        grep -qE '^Type[[:space:]]*=[[:space:]]*Application' "$f" || continue
        printf 'A %s\n' "$f"
    done
done
exit 0
