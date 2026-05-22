from app.core.merger import volume_filter_arg


def test_volume_filter_arg_db() -> None:
    assert volume_filter_arg(6) == "6.0dB"
    assert volume_filter_arg(6.5) == "6.5dB"
