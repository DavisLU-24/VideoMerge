from app.utils.filename import resolve_output_basename


def test_empty_uses_default() -> None:
    name, err = resolve_output_basename("  ")
    assert err is None
    assert name.endswith(".mp4")
    assert name.startswith("merged_")


def test_adds_extension() -> None:
    name, err = resolve_output_basename("myclip")
    assert err is None
    assert name == "myclip.mp4"


def test_rejects_invalid_char() -> None:
    name, err = resolve_output_basename("a:b.mp4")
    assert name == ""
    assert err is not None
