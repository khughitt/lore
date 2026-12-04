from .conftest import lore, write_pack


def test_pack_cli(tmp_path):
    base = write_pack(tmp_path)
    check = lore(tmp_path, "pack", "check", base)
    assert (check.returncode, check.stdout, check.stderr) == (0, b"", b"")
    digest = lore(tmp_path, "pack", "digest", base, "wid-meas-002")
    assert digest.returncode == 0 and digest.stdout.strip() in (base / "knowledge/measuring.md").read_bytes()
    (base / "tools/count").unlink()
    (base / "sources.toml").unlink()
    check = lore(tmp_path, "pack", "check", base)
    assert check.returncode == 1 and len(check.stderr.splitlines()) >= 2
    assert all(line.startswith(b"lore pack: ") for line in check.stderr.splitlines())

