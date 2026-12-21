export SHELL=/usr/bin/zsh

HISTFILE=$HOME/.zsh_history
HISTSIZE=2000
SAVEHIST=1000
[[ -e $HISTFILE ]] || (umask 077; : >> "$HISTFILE")
setopt INC_APPEND_HISTORY HIST_IGNORE_DUPS HIST_IGNORE_SPACE

xiaomi_prompt() {
    case $PWD in
        "$HOME"|/root) PROMPT='Xiaomi > ' ;;
        /) PROMPT='Xiaomi / > ' ;;
        *) PROMPT='Xiaomi %d/ > ' ;;
    esac
}
autoload -Uz add-zsh-hook
add-zsh-hook precmd xiaomi_prompt
PROMPT_EOL_MARK=''

bindkey -e
bindkey '\e[F' end-of-line
if zmodload zsh/terminfo && [[ -n ${terminfo[kend]} ]]; then
    bindkey "$terminfo[kend]" end-of-line
fi
ZSH_AUTOSUGGEST_STRATEGY=(history)
if [[ -r /usr/share/zsh-autosuggestions/zsh-autosuggestions.zsh ]]; then
    source /usr/share/zsh-autosuggestions/zsh-autosuggestions.zsh
fi
