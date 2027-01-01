"""Exercise the actual byte-writing and rollback paths in disposable trees."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import rebuild_with_vanilla as rebuild
from common import sha256_bytes


def exercise_rebuild_restore():
    def refused(action, *args):
        try:
            action(*args)
        except (OSError, ValueError, SystemExit):
            return
        raise AssertionError("未拦截不安全的重建操作")

    for existing in (False, True):
        with TemporaryDirectory(prefix="cbio_apply_") as tmp, patch.object(rebuild, "ROOT", Path(tmp).resolve() / "repo"):
            root = rebuild.ROOT
            backup = root / "build/rebuild-backup"
            script = root / "src/shared/TST.txt"
            rules = root / "audit/allowlists/diff_exceptions.json"
            manifest = rules.with_name("rebuild_manifest.json")
            original = {script: b"before\r\n", rules: b"{}\r\n"}
            if existing:
                original[manifest] = b'{"previous":true}\r\n'
            for path, data in original.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)

            def apply(dest):
                rebuild.apply_outputs([{"target": script, "data": b"after\r\n"}], {}, {"key": "中文"}, backup, dest)

            refused(apply, rules)
            for protected in ("unified.json", "unified_v21.json", "unified_v22.json"):
                refused(apply, rules.with_name(protected))
            refused(apply, script.with_name("other.txt"))
            refused(apply, root / "../outside.json")
            refused(apply, backup / "manifest.json")
            assert not backup.exists() and all(p.read_bytes() == b for p, b in original.items())
            with patch.object(rebuild, "_replace_bytes", wraps=rebuild._replace_bytes) as write:
                apply(manifest)
                assert [call.args[0] for call in write.call_args_list] == [script, rules, manifest]
            expected = '{\n  "key": "中文"\n}\n'.encode()
            assert manifest.read_bytes() == expected and script.read_bytes() == b"after\r\n"
            receipt = backup / "manifest.json"
            data = json.loads(receipt.read_bytes())
            assert len(data["files"]) == len(original)
            for row in data["files"]:
                target = root / row["target"]
                assert (root / row["backup"]).read_bytes() == original[target]
                assert row["written_sha256"] == sha256_bytes(target.read_bytes())
            created = [{"target": "audit/allowlists/rebuild_manifest.json", "sha256": sha256_bytes(expected)}]
            assert data["created"] == ([] if existing else created)
            refused(apply, manifest)
            manifest.write_bytes(b"later edit")
            refused(rebuild.restore_outputs, backup)
            assert script.read_bytes() == b"after\r\n" and manifest.read_bytes() == b"later edit"
            manifest.write_bytes(expected)
            for field in ("target", "backup"):
                row = data["files"][-1]
                good = row[field]
                row[field] = "../outside.json"
                receipt.write_text(json.dumps(data), encoding="utf-8")
                refused(rebuild.restore_outputs, backup)
                assert script.read_bytes() == b"after\r\n"
                row[field] = good
            receipt.write_text(json.dumps(data), encoding="utf-8")
            copy = root / data["files"][-1]["backup"]
            old = copy.read_bytes()
            copy.write_bytes(b"corrupt")
            refused(rebuild.restore_outputs, backup)
            assert script.read_bytes() == b"after\r\n"
            copy.write_bytes(old)
            rebuild.restore_outputs(backup)
            assert all(p.read_bytes() == b for p, b in original.items()) and manifest.exists() == existing

            backup = root / "build/interrupted"
            replace = rebuild._replace_bytes

            def interrupt(path, *args):
                if path == manifest:
                    raise OSError("interrupted")
                replace(path, *args)

            with patch.object(rebuild, "_replace_bytes", side_effect=interrupt):
                refused(apply, manifest)
            assert script.read_bytes() == b"after\r\n"
            rebuild.restore_outputs(backup)
            assert all(p.read_bytes() == b for p, b in original.items()) and manifest.exists() == existing


if __name__ == "__main__":
    exercise_rebuild_restore()
