# Wisp's prompt line for bash (D-7.04-8): the folder, the git branch when
# there is one, then the Wisp logo itself: a › chevron and the terminal's
# blue cursor. The chevron turns red when the last command failed.
#
#   ~/Projects/cat-site main › _
#
# Colours come from the terminal's palette (Wisp's, D-7.04-8), so they
# follow light and dark. Your own PS1 in ~/.bashrc still wins: it is read
# after this file. To keep Fedora's prompt, put WISP_PROMPT=off in
# ~/.bashrc before it sources /etc/bashrc, or set your own PS1.

# Interactive bash only, on a terminal that draws colours.
if [ -n "${BASH_VERSION:-}" ] && [ -n "${PS1:-}" ] && [ "${TERM:-dumb}" != "dumb" ] \
    && [ "${WISP_PROMPT:-on}" != "off" ]; then

    # The branch, through git's own prompt helper when it is there.
    if ! type __git_ps1 >/dev/null 2>&1 && [ -r /usr/share/git-core/contrib/completion/git-prompt.sh ]; then
        . /usr/share/git-core/contrib/completion/git-prompt.sh
    fi

    # The chevron needs a UTF-8 locale; > otherwise.
    case "${LC_ALL:-${LC_CTYPE:-${LANG:-}}}" in
        *[Uu][Tt][Ff]-8* | *[Uu][Tt][Ff]8*) __wisp_chevron='›' ;;
        *) __wisp_chevron='>' ;;
    esac

    # The last command's exit status, taken first thing before each prompt
    # (other prompt hooks, like the terminal's own, run after it).
    __wisp_last=0
    __wisp_status() { __wisp_last=$?; }
    case "$(declare -p PROMPT_COMMAND 2>/dev/null)" in
        "declare -a"*) PROMPT_COMMAND=(__wisp_status "${PROMPT_COMMAND[@]}") ;;
        *) PROMPT_COMMAND="__wisp_status${PROMPT_COMMAND:+; $PROMPT_COMMAND}" ;;
    esac

    __wisp_branch() {
        type __git_ps1 >/dev/null 2>&1 && __git_ps1 ' %s'
    }
    __wisp_mark() {
        if [ "$__wisp_last" -eq 0 ]; then
            printf '\001\033[1m\002%s\001\033[0m\002' "$__wisp_chevron"
        else
            printf '\001\033[1;31m\002%s\001\033[0m\002' "$__wisp_chevron"
        fi
    }

    # Folder and branch in the palette's soft gray (bright black), then the mark.
    PS1='\[\033[90m\]\w$(__wisp_branch)\[\033[0m\] $(__wisp_mark) '
fi
