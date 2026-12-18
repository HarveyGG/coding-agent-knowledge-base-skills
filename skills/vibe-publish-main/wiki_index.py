"""Render the knowledge homepage from the resulting Git tree's file paths."""

from urllib.parse import quote


def render_wiki_index(files):
    """Return deterministic Markdown for regular knowledge files."""
    lines = ["# Vibe Knowledge Wiki", "", "按项目和模块浏览已发布的知识文档。", ""]
    section = None
    for path, mode in sorted(files):
        parts = path.split("/")
        if (mode not in {"100644", "100755"} or len(parts) < 6 or parts[0] != "projects"
                or parts[2] != "modules" or not path.endswith(".md")):
            continue
        heading = (parts[1], parts[3])
        if heading != section:
            if section is not None:
                lines.append("")
            lines.extend([f"## `{heading[0]}` / `{heading[1]}`", ""])
            section = heading
        lines.append(f"- [`{'/'.join(parts[4:])}`](./{quote(path)})")
    if section is None:
        lines.append("暂无已发布的知识文档。")
    return "\n".join(lines) + "\n"
