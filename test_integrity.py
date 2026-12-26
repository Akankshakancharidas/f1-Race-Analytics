import integrity


def test_manifest_detects_tampering(tmp_path):
    root = tmp_path
    f = root / "raw" / "a.csv"
    f.parent.mkdir()
    f.write_text("x,y\n1,2\n")
    manifest = root / "manifest.json"
    integrity.record_files(manifest, root, [f])

    assert integrity.verify_manifest(manifest, root)[0]["status"] == "OK"

    f.write_text("x,y\n1,3\n")                      # silent edit
    assert integrity.verify_manifest(manifest, root)[0]["status"] == "MISMATCH"

    f.unlink()
    assert integrity.verify_manifest(manifest, root)[0]["status"] == "MISSING"


def test_untracked_file_is_reported(tmp_path):
    f = tmp_path / "b.csv"
    f.write_text("1")
    res = integrity.verify_manifest(tmp_path / "manifest.json", tmp_path, only=[f])
    assert res[0]["status"] == "UNTRACKED"
