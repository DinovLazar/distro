# apt and pacman on Wisp (Phase 1.05, D-1.05-1, D-1.05-2).
#
# Wisp's own system is a signed image that can't take apt or pacman
# packages, so these commands install into an Ubuntu or an Arch box
# (Distrobox) instead, made the first time you use them. `sudo apt install
# vlc` and `pacman -S btop` just work, and the apps show up in the app grid.
# The work is done by /usr/libexec/wisp/wisp-box (see its --help).
#
# Only interactive shells get these names, and as shell functions, which
# programs started from the shell don't inherit: install scripts that look
# for apt or pacman to guess which system they are on still see Fedora.
# To turn it off, put WISP_BOXES=off in ~/.bashrc before it sources
# /etc/bashrc.

if [ -n "${BASH_VERSION:-}${ZSH_VERSION:-}" ]; then
    # Commands from the boxes, after all of Wisp's own: a box never hides one.
    case ":${PATH}:" in
        *":${HOME}/.local/share/wisp/boxes/bin:"*) ;;
        *) PATH="${PATH}:${HOME}/.local/share/wisp/boxes/bin" ;;
    esac

    case "$-" in
        *i*)
            if [ "${WISP_BOXES:-on}" != "off" ] && [ -x /usr/libexec/wisp/wisp-box ]; then
                # Each name only while Wisp itself has no program of that name.
                for __wisp_tool in apt apt-get apt-cache dpkg pacman yay paru makepkg; do
                    if [ ! -e "/usr/bin/${__wisp_tool}" ] && [ ! -e "/usr/sbin/${__wisp_tool}" ]; then
                        eval "${__wisp_tool}() { /usr/libexec/wisp/wisp-box ${__wisp_tool} \"\$@\"; }"
                    fi
                done
                unset __wisp_tool

                # `sudo apt …` goes to the box too, with no password: it
                # changes the box, not Wisp. Everything else is plain sudo.
                sudo() {
                    case "${1:-}" in
                        apt | apt-get | apt-cache | dpkg | pacman | yay | paru | makepkg)
                            if [ ! -e "/usr/bin/$1" ] && [ ! -e "/usr/sbin/$1" ]; then
                                /usr/libexec/wisp/wisp-box "$@"
                                return
                            fi
                            ;;
                    esac
                    command sudo "$@"
                }
            fi
            ;;
    esac
fi
