import asyncio
from pathlib import Path

from crawl4ai import AsyncWebCrawler, CrawlerRunConfig


async def main() -> None:
    config = CrawlerRunConfig(
        css_selector=".theme-doc-markdown.markdown",
    )

    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(
            url="https://docs.rongcloud.cn/web-im-uikit",
            config=config,
        )

    markdown_content = str(result.markdown or "")
    output_path = Path("web-im-uikit.md")
    output_path.write_text(markdown_content, encoding="utf-8")
    print(f"Markdown 已导出到: {output_path.resolve()}")


if __name__ == "__main__":
    asyncio.run(main())

