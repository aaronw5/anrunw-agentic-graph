#!/bin/sh
# hook.sh <program> <kind of event> <project folder> <queue folder, relative to it>: called by the program at an event, with the event as JSON on the standard input.
# It ends here, without starting Python, when there is nothing to do: "tool" matters only while a request, a reminder or a message is waiting, "command" only if a word of a forbidden command occurs in it.
[ -f "$3/agraph.toml" ] || exit 0
Q="$3/$4"; A="$(dirname "$0")/../../agraph"
case "$2" in
  tool) in=
    for f in "$Q"/remind/*.json; do          # a reminder is for one agent: for all others Python is not started
      [ -e "$f" ] || break
      [ -n "$in" ] || in=$(cat)
      b=${f##*/}; b=${b%.json}; mine=
      if [ "$b" = main ]; then case "$in" in *'"agent_id"'*) ;; *) mine=1;; esac; else case "$in" in *"$b"*) mine=1;; esac; fi
      [ -n "$mine" ] && { printf '%s' "$in" | python3 "$A" --project "$3" _hook "$1" "$2"; exit 0; }
    done
    for f in "$Q"/handover/*.json "$Q"/mail/*/*.json; do
      [ -e "$f" ] || continue
      [ -n "$in" ] || exec python3 "$A" --project "$3" _hook "$1" "$2"
      printf '%s' "$in" | python3 "$A" --project "$3" _hook "$1" "$2"; exit 0
    done; exit 0;;
  command) in=$(cat)          # without the file of words, before the first check, every command is looked at
    if [ -f "$Q/forbidden.words" ]; then [ -s "$Q/forbidden.words" ] || exit 0; printf '%s' "$in" | grep -qiEf "$Q/forbidden.words" || exit 0; fi
    printf '%s' "$in" | python3 "$A" --project "$3" _hook "$1" "$2"; exit 0;;
esac
exec python3 "$A" --project "$3" _hook "$1" "$2"
