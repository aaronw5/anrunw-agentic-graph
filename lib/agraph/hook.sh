#!/bin/sh
# hook.sh <event> <project folder> <folder of the requests>: called by Claude Code. Most calls end here, without starting Python: PostToolUse only matters while a request to hand over is waiting.
P="$2"; [ -f "$P/agraph.toml" ] || exit 0
if [ "$1" = PostToolUse ]; then
  set -- "$1" "$P" "$P/$3"/*.json; [ -e "$3" ] || exit 0
fi
exec python3 "$(dirname "$0")/../../agraph" --project "$P" _hook "$1"
