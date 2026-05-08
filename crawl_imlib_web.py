import json
import os
import asyncio
from pathlib import Path
from crawl4ai import AsyncWebCrawler, CrawlerRunConfig

# 配置文件路径
JSON_FILE = "imlib_web.json"
# 根目录：如果您想直接输出到 IMLib 文件夹，也可以设为 "./"
OUTPUT_DIR = "kb_ai_optimized"

# Front-matter 模板：专为 Agent/向量数据库 优化
FRONT_MATTER_TEMPLATE = """---
platform: {platform}
library: {library}
feature: {title}
source: {url}
keywords: [{keywords}]
---

"""

async def crawl_and_save():
    # 1. 读取 JSON 数据
    with open(JSON_FILE, "r", encoding="utf-8") as f:
        tasks = json.load(f)
        
    # 参考 demo_basic.py 提取正文内容区
    config = CrawlerRunConfig(
        css_selector=".theme-doc-markdown.markdown",
    )

    # 2. 启动异步爬虫
    # 注意: 移除了 base_directory="." 参数, 让 crawl4ai 使用默认的缓存目录 (~/.crawl4ai)
    # 这可以避免在某些受限的执行环境/沙盒中出现 sqlite3 无法打开数据库文件的错误。
    async with AsyncWebCrawler() as crawler:
        for task in tasks:
            title = task.get("title")
            library = task.get("library", "IMLib")
            platform = task.get("platform", "Web")
            url = task.get("url")
            keywords = task.get("keywords", [])
            
            print(f"正在爬取: {title} -> {url}")
            
            # 3. 使用 crawl4ai 抓取页面
            result = await crawler.arun(
                url=url,
                config=config
            )
            
            if not result.success:
                print(f"❌ 爬取失败: {url} - {result.error_message}")
                continue
                
            # 获取纯净的 Markdown
            markdown_content = str(result.markdown or "")
            
            # 4. 构建存放目录 
            save_dir = Path(OUTPUT_DIR) / library / platform
            save_dir.mkdir(parents=True, exist_ok=True)
            
            # 5. 文件名：[平台]_[功能].md 
            file_name = f"{platform}_{title}.md"
            file_path = save_dir / file_name
            
            # 6. 组装并写入带 Metadata 的最终文件
            keywords_str = ", ".join(keywords)
            front_matter = FRONT_MATTER_TEMPLATE.format(
                platform=platform,
                library=library,
                title=title,
                url=url,
                keywords=keywords_str
            )
            
            file_path.write_text(front_matter + markdown_content, encoding="utf-8")
                
            print(f"✅ 成功保存: {file_path.resolve()}")

if __name__ == "__main__":
    asyncio.run(crawl_and_save())
