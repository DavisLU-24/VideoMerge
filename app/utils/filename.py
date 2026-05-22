"""输出文件名校验与规范化。"""

from __future__ import annotations

from app.utils.logger import default_merged_basename

_INVALID_CHARS = '<>:"/\\|?*'


def resolve_output_basename(raw: str) -> tuple[str, str | None]:
    """
    返回 (用于保存的文件名, 错误信息)。
    若用户留空或只含空白，则使用默认时间戳文件名，error 为 None。
    """
    stripped = raw.strip()
    if not stripped:
        return default_merged_basename(), None

    if "/" in stripped or "\\" in stripped:
        return "", "请只填写文件名，不要输入完整路径（输出目录请用「浏览」选择）。"

    if ".." in stripped:
        return "", "文件名不能包含 .."

    base = stripped
    if not base or base in {".", ".."}:
        return default_merged_basename(), None

    for ch in _INVALID_CHARS:
        if ch in base:
            return "", f"文件名不能包含字符: {ch!r}"

    if any(ord(c) < 32 for c in base):
        return "", "文件名含有非法控制字符"

    if base.endswith("."):
        return "", "文件名不能以 . 结尾"

    lower = base.lower()
    if "." not in lower:
        base = f"{base}.mp4"

    return base, None
