import os


def write(path, content, modification_time):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    os.utime(path, (modification_time, modification_time))


def test_copy_newer_files(tmp_path):
    from rafcon.utils.installation import copy_newer_files

    source, target = tmp_path / "source", tmp_path / "target"
    write(source / "new", "source", 100)
    write(source / "sub" / "folder" / "nested", "source", 100)
    write(source / "newer", "source", 200)
    write(source / "older", "source", 100)
    write(target / "newer", "target", 100)
    write(target / "older", "target", 200)
    write(target / "only_in_target", "target", 100)

    copy_newer_files(str(source), str(target))

    contents = {str(path.relative_to(target)): path.read_text() for path in target.rglob("*") if path.is_file()}
    assert contents == {"new": "source", "sub/folder/nested": "source", "newer": "source", "older": "target",
                        "only_in_target": "target"}
