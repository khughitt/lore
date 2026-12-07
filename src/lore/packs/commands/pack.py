"""Check or exercise a working pack, or print a statement review digest."""
from pathlib import Path
import sys

from .._errors import PackError
from .._pack import load_pack
from .._reader import working_tree
from .._statements import statement_digest


def run_pack(args, cwd, env):
    root = (Path(cwd) / args.dir).resolve()
    try:
        pack = load_pack(working_tree(root.parent), root.name)
        if args.command == "check":
            for name in pack.flows:
                print(f"flow {name}: fresh")
            for name in pack.transforms:
                status = "exercised" if name in pack.exercised else "declared"
                print(f"transform {name}: {status}")
            for name in pack.tools:
                status = "exercised" if name in pack.exercised else "declared"
                print(f"tool {name}: {status}")
        if args.command == "exercise":
            from .._exercise import exercise
            print(exercise(root, pack, args.names, env, args.docker_image_id), end="")
        if args.command == "digest":
            for topic in pack.topics:
                for statement in topic.statements:
                    if statement.id == args.statement_id:
                        print(statement_digest(statement, pack.sources))
                        return 0
            raise PackError(f"{root}: no statement {args.statement_id}")
    except (PackError, OSError) as error:
        for line in str(error).splitlines():
            print(f"lore pack: {line}", file=sys.stderr)
        return 1
    return 0

