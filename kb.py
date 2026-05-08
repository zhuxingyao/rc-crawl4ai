import asyncio
import json
import re
from pathlib import Path
from typing import Any

from crawl4ai import AsyncWebCrawler, CrawlerRunConfig

# 知识库配置文件路径
CONFIG_PATH = Path("imlib.json")
# 知识库输出目录
OUTPUT_DIR = Path("kb_by_feature")
# 知识库页面选择器
SELECTOR = ".theme-doc-markdown.markdown"


# 安全文件名
def _safe_filename(name: str) -> str:
    cleaned = re.sub(r"[\\/:*?\"<>|]+", "_", name.strip())
    cleaned = re.sub(r"\s+", "_", cleaned)
    return cleaned or "untitled"


# 加载任务
def _load_tasks(path: Path) -> list[dict[str, Any]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("配置文件顶层必须是数组")
    return raw


# 渲染功能 Markdown
def _render_feature_markdown(
    title: str,
    library: str,
    content: str,
    platform_blocks: list[dict[str, str]],
) -> str:
    lines: list[str] = [f"# 功能：{title}", ""]
    if content:
        lines.extend([f"> 说明：{content}", ""])

    for item in platform_blocks:
        platform = item["platform"]
        url = item["url"]
        body = item["body"]
        lines.extend(
            [
                "---",
                "",
                f"## 平台：{platform}",
                "",
                f"关键字：{library} / {title} / {platform}",
                "",
                f"来源：{url}",
                "",
                body if body else "_无可用内容_",
                "",
            ]
        )

    return "\n".join(lines).strip() + "\n"


# 移除第一个 Markdown 标题
def _remove_first_markdown_header(markdown_text: str) -> str:
    lines = markdown_text.splitlines()
    for i, line in enumerate(lines):
        if re.match(r"^\s{0,3}#{1,6}\s+\S+", line):
            return "\n".join(lines[:i] + lines[i + 1 :]).strip()
    return markdown_text.strip()


# 爬取平台
async def _crawl_platform(
    crawler: AsyncWebCrawler,
    crawl_config: CrawlerRunConfig,
    platform: dict[str, Any],
) -> dict[str, str]:
    name = str(platform.get("name", "未知平台")).strip()
    url = str(platform.get("url", "")).strip()
    if not url:
        return {"platform": name, "url": "", "body": "_未配置 URL_"}

    try:
        result = await crawler.arun(url=url, config=crawl_config)
        if not result.success:
            body = f"_抓取失败：{result.error_message or '未知错误'}_"
        else:
            raw_markdown = str(result.markdown or "")
            body = _remove_first_markdown_header(raw_markdown)
    except Exception as exc:
        body = f"_抓取异常：{exc}_"

    return {"platform": name, "url": url, "body": body}


# 爬取功能
async def _crawl_feature(
    crawler: AsyncWebCrawler,
    crawl_config: CrawlerRunConfig,
    feature: dict[str, Any],
) -> tuple[str, str] | None:
    title = str(feature.get("title", "")).strip() or "未命名功能"
    content = str(feature.get("content", "")).strip()
    library = str(feature.get("library", "")).strip()
    platforms = feature.get("platforms", [])
    if not isinstance(platforms, list):
        print(f"[跳过] {title}: platforms 不是数组")
        return None

    platform_blocks: list[dict[str, str]] = []
    print(f"[开始] 功能：{title}（平台数: {len(platforms)}）")

    for platform in platforms:
        block = await _crawl_platform(crawler, crawl_config, platform)
        platform_blocks.append(block)
        print(f"  - {block['platform']}: 完成")

    file_name = f"{_safe_filename(title)}.md"
    output_path = OUTPUT_DIR / file_name
    markdown = _render_feature_markdown(title, library, content, platform_blocks)
    output_path.write_text(markdown, encoding="utf-8")
    print(f"[导出] {output_path.resolve()}")
    return title, file_name


# 主函数
async def main() -> None:
    tasks = _load_tasks(CONFIG_PATH)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    crawl_config = CrawlerRunConfig(css_selector=SELECTOR)
    index_lines = ["# 知识库索引（按功能）", ""]

    async with AsyncWebCrawler() as crawler:
        for feature in tasks:
            result = await _crawl_feature(crawler, crawl_config, feature)
            if result is None:
                continue
            title, file_name = result
            index_lines.append(f"- [{title}]({file_name})")

    (OUTPUT_DIR / "README.md").write_text("\n".join(index_lines) + "\n", encoding="utf-8")
    print(f"\n全部完成，输出目录：{OUTPUT_DIR.resolve()}")


if __name__ == "__main__":
    asyncio.run(main())
