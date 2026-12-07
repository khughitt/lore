"""Resolve recipe inclusion, content identities and the consuming project's local layer."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

from . import _format
from ._errors import PackError
from ._pack import Pack, load_pack
from ._reader import at_commit, git, relative, working_tree
from ._store import resolve_commit, tree_id


@dataclass(frozen=True)
class PinnedPack:
    name: str
    commit: str
    tree: str
    pack: Pack


@dataclass(frozen=True)
class LocalFile:
    path: str
    sha256: str
    text: str


@dataclass(frozen=True)
class Include:
    name: str
    commit: str


@dataclass(frozen=True)
class Resolution:
    name: str
    description: str
    role: str
    shared_at: str | None
    recipe_sha256: str
    includes: tuple[Include, ...]
    packs: tuple[PinnedPack, ...]
    local: tuple[LocalFile, ...]

    @property
    def id(self):
        value = dict(name=self.name, recipe=self.recipe_sha256, shared_at=self.shared_at,
                     includes=[[i.name, i.commit] for i in self.includes],
                     packs=[[p.name, p.tree] for p in self.packs])
        return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@dataclass
class Recipe:
    description: str
    role: str
    digest: str
    packs: list
    includes: list
    local: list


def _recipe(reader, name, commit):
    path = f"specialists/{name}.toml"
    if not _format.name(name):
        raise PackError(f"{path}: invalid specialist name")
    raw = reader.read(path)
    row = _format.toml(raw, path)
    extra = row.keys() - {"name", "role", "description", "local", "packs", "include"}
    if extra:
        raise PackError(f"{path}: unknown field {sorted(extra)[0]}")
    if row.get("name") != name or not all(_format.string(row.get(k)) for k in ("role", "description")):
        raise PackError(f"{path}: expected matching name, description and nonempty role")
    local = row.get("local", [])
    if not _format.strings(local) or (commit and "local" in row):
        raise PackError(f"{path}: local paths are permitted only as a list on a local recipe")

    def pins(group, field):
        entries = row.get(group, [])
        if not isinstance(entries, list):
            raise PackError(f"{path}: {group} must be an array of tables")
        for entry in entries:
            if not isinstance(entry, dict) or not _format.name(entry.get(field)) or entry.keys() - {field, "rev"}:
                raise PackError(f"{path}: invalid {group} entry")
            rev = entry.get("rev", commit)
            if not isinstance(rev, str) or not _format.COMMIT.fullmatch(rev):
                raise PackError(f"{path}: {entry[field]} requires a full commit id for rev")
            yield entry[field], rev

    packs, includes = list(pins("packs", "name")), list(pins("include", "specialist"))
    if not (packs or includes):
        raise PackError(f"{path}: expected packs or includes")
    return Recipe(row["description"], row["role"].strip(), sha256(raw).hexdigest(), packs, includes, local)


def _local_file(project, path):
    target = project / path
    if not relative(path) or not target.resolve().is_relative_to(project) or not target.is_file():
        raise PackError(f"{project}: local path {path} must be a regular file inside the project")
    try:
        raw = target.read_bytes()
        return LocalFile(path, sha256(raw).hexdigest(), raw.decode())
    except (OSError, UnicodeError) as error:
        raise PackError(f"{path}: {error}") from error


class _Composition:
    def __init__(self, store):
        self.store = store
        self.commits = set()
        self.packs = {}
        self.includes = {}
        self.providers = {"skill": {}, "flow": {}, "callable": {}}

    def verify_pin(self, commit):
        if commit not in self.commits:
            if resolve_commit(self.store, commit) != commit:
                raise PackError(f"{self.store}: {commit} is not a commit object")
            self.commits.add(commit)

    def add_pack(self, name, commit):
        self.verify_pin(commit)
        path = f"packs/{name}"
        tree = tree_id(self.store, commit, path)
        if existing := self.packs.get(name):
            if tree != existing.tree:
                raise PackError(f"{name}: conflicting pack content at {existing.commit} and {commit}")
            return
        try:
            pack = load_pack(at_commit(self.store, commit), path)
        except PackError as error:
            raise PackError(f"{self.store}@{commit}: {error}") from error
        for kind, entries in (("skill", pack.skills), ("flow", pack.flows), ("callable", pack.tools.keys() | pack.transforms.keys())):
            for key in entries:
                provider = self.providers[kind].setdefault(key, name)
                if provider != name:
                    raise PackError(f"{kind} {key} supplied by both {provider} and {name}")
        self.packs[name] = PinnedPack(name, commit, tree, pack)

    def visit(self, recipe, path, chain):
        try:
            for name, commit in recipe.packs:
                self.add_pack(name, commit)
            for name, commit in recipe.includes:
                self.verify_pin(commit)
                key = Include(name, commit)
                if key in chain:
                    raise PackError("include cycle: " + " -> ".join(i.name for i in (*chain, key)))
                if key not in self.includes:
                    self.includes[key] = None
                    child = _recipe(at_commit(self.store, commit), name, commit)
                    self.visit(child, f"specialists/{name}.toml", (*chain, key))
        except PackError as error:
            raise PackError(f"{path}: {error}") from error


def _resolve(store, name, commit, project=None):
    reader = at_commit(store, commit) if commit else working_tree(project)
    recipe = _recipe(reader, name, commit)
    composition = _Composition(store)
    composition.visit(recipe, f"specialists/{name}.toml", (Include(name, commit),) if commit else ())
    return Resolution(name, recipe.description, recipe.role, commit, recipe.digest,
                      tuple(composition.includes), tuple(composition.packs[k] for k in sorted(composition.packs)),
                      tuple(_local_file(project, p) for p in recipe.local))


def resolve_local(project: Path, name, store: Path):
    def common_dir(root):
        return Path(git(root, "rev-parse", "--path-format=absolute", "--git-common-dir").decode().rstrip("\n")).resolve()
    if common_dir(store) == common_dir(project):
        raise PackError(f"{store}: pass --at <revision> to load the shared recipe {name}")
    return _resolve(store, name, None, project.resolve())


def resolve_shared(store: Path, name, rev):
    return _resolve(store, name, resolve_commit(store, rev))

