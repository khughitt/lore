"""Load a recipe or serve one item from a previously identified resolution."""
from pathlib import Path
import sys

from .._delivery import callable_text, instruction_text, load_text, topic_text
from .._errors import PackError
from .._format import name
from .._recipe import resolve_local, resolve_shared
from .._store import git_root, locate


def run_specialist(args, cwd, env):
    try:
        if not name(args.name):
            raise PackError(f"invalid specialist name {args.name!r}")
        store = locate(env, args.store)
        if args.at is not None:
            resolved = resolve_shared(store, args.name, args.at)
        else:
            project = git_root(cwd)
            path = f"specialists/{args.name}.toml"
            if not (project / path).exists():
                raise PackError(f"no local recipe {path} in {project}; pass --at <revision> to load the shared recipe")
            resolved = resolve_local(project, args.name, store)
        if args.command == "load":
            print(load_text(resolved, store if args.store is not None else None), end="")
            return 0
        if resolved.id != args.resolution:
            raise PackError("the specialist now resolves differently from the load that printed this command; run load again")
        item = args.topic or args.skill or args.flow or args.transform or args.tool or ""
        parts = item.split("/")
        if len(parts) != 2 or not all(parts):
            raise PackError(f"{item!r}: expected PACK/ITEM")
        if args.topic:
            print(topic_text(resolved, *parts), end="")
        else:
            cache = Path(env["XDG_CACHE_HOME"]) if env.get("XDG_CACHE_HOME") else Path(env["HOME"]) / ".cache"
            cache = cache / "lore/packs"
            if args.skill or args.flow:
                kind = "flow" if args.flow else "skill"
                print(instruction_text(resolved, store, parts[0], kind, parts[1], cache), end="")
            else:
                kind = "transform" if args.transform else "tool"
                print(callable_text(resolved, store, parts[0], kind, parts[1], cache), end="")
    except (PackError, OSError) as error:
        print(f"lore specialist: {error}", file=sys.stderr)
        return 1
    return 0

