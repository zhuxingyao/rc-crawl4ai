import json
import os
import asyncio
import argparse
from pathlib import Path
from crawl4ai import AsyncWebCrawler, CrawlerRunConfig

# Front-matter 模板：专为 Agent/向量数据库 优化
FRONT_MATTER_TEMPLATE = """---
platform: {platform}
library: {library}
feature: {title}
source: {url}
keywords: [{keywords}]
---

"""

def flatten_tasks(data, parent_path=""):
    """
    递归展开 JSON 数据，将嵌套的 children 展开为扁平列表

    Args:
        data: JSON 数据（列表或字典）
        parent_path: 父级路径，用于构建层级关系

    Returns:
        扁平化的任务列表
    """
    tasks = []

    if isinstance(data, list):
        for item in data:
            tasks.extend(flatten_tasks(item, parent_path))
    elif isinstance(data, dict):
        # 如果当前节点有 url，添加到任务列表
        if "url" in data and data["url"]:
            task = {
                "title": data.get("title", ""),
                "library": data.get("library", ""),
                "platform": data.get("platform", ""),
                "url": data.get("url", ""),
                "keywords": data.get("keywords", []),
                "parent_path": parent_path
            }
            tasks.append(task)

        # 递归处理 children
        if "children" in data and data["children"]:
            current_title = data.get("title", "")
            new_parent_path = f"{parent_path}/{current_title}" if parent_path else current_title
            tasks.extend(flatten_tasks(data["children"], new_parent_path))

    return tasks


async def crawl_and_save(json_file, output_dir="kb_ai_optimized", css_selector=".theme-doc-markdown.markdown"):
    """
    通用爬虫函数：读取 JSON 配置，爬取页面并保存为 Markdown

    Args:
        json_file: JSON 配置文件路径
        output_dir: 输出目录
        css_selector: CSS 选择器，用于提取页面内容
    """
    # 1. 读取 JSON 数据
    print(f"📖 正在读取配置文件: {json_file}")
    with open(json_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    # 2. 展开嵌套的任务列表
    tasks = flatten_tasks(data)
    print(f"📋 共找到 {len(tasks)} 个待爬取的页面\n")

    if not tasks:
        print("⚠️  没有找到有效的 URL，请检查 JSON 文件格式")
        return

    # 3. 配置爬虫
    config = CrawlerRunConfig(
        css_selector=css_selector,
    )

    # 4. 启动异步爬虫
    success_count = 0
    fail_count = 0

    async with AsyncWebCrawler() as crawler:
        for idx, task in enumerate(tasks, 1):
            title = task["title"]
            library = task["library"]
            platform = task["platform"]
            url = task["url"]
            keywords = task["keywords"]
            parent_path = task["parent_path"]

            print(f"[{idx}/{len(tasks)}] 正在爬取: {title}")
            print(f"    URL: {url}")

            # 5. 使用 crawl4ai 抓取页面
            try:
                result = await crawler.arun(url=url, config=config)

                if not result.success:
                    print(f"    ❌ 爬取失败: {result.error_message}\n")
                    fail_count += 1
                    continue

                # 获取纯净的 Markdown
                markdown_content = str(result.markdown or "")

                if not markdown_content.strip():
                    print(f"    ⚠️  页面内容为空，跳过\n")
                    fail_count += 1
                    continue

                # 6. 构建存放目录
                # 目录结构: output_dir/library/platform/
                save_dir = Path(output_dir) / library / platform
                save_dir.mkdir(parents=True, exist_ok=True)

                # 7. 文件名：使用父路径 + 标题，避免重名
                # 例如: Web_连接相关_连接.md
                if parent_path:
                    file_name = f"{platform}_{parent_path.replace('/', '_')}_{title}.md"
                else:
                    file_name = f"{platform}_{title}.md"

                # 清理文件名中的非法字符
                file_name = file_name.replace("/", "_").replace("\\", "_").replace(":", "_")
                file_path = save_dir / file_name

                # 8. 组装并写入带 Metadata 的最终文件
                keywords_str = ", ".join(keywords) if keywords else ""
                front_matter = FRONT_MATTER_TEMPLATE.format(
                    platform=platform,
                    library=library,
                    title=title,
                    url=url,
                    keywords=keywords_str
                )

                file_path.write_text(front_matter + markdown_content, encoding="utf-8")

                print(f"    ✅ 成功保存: {file_path}\n")
                success_count += 1

            except Exception as e:
                print(f"    ❌ 发生异常: {str(e)}\n")
                fail_count += 1
                continue

    # 9. 输出统计信息
    print("=" * 60)
    print(f"✨ 爬取完成！")
    print(f"   成功: {success_count} 个")
    print(f"   失败: {fail_count} 个")
    print(f"   总计: {len(tasks)} 个")
    print(f"   输出目录: {Path(output_dir).resolve()}")
    print("=" * 60)


def main():
    """
    主函数：解析命令行参数并执行爬取任务
    """
    parser = argparse.ArgumentParser(
        description="通用网页爬虫：基于 JSON 配置爬取页面并保存为 Markdown",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  # 爬取 imlib_web.json 中的所有页面
  .venv/bin/python3 crawl_generic.py imlib_web.json

  # 爬取 product.json 并指定输出目录
  .venv/bin/python3 crawl_generic.py product.json -o kb_product

  # 自定义 CSS 选择器
  .venv/bin/python3 crawl_generic.py imlib_web.json -s ".content-wrapper"
        """
    )

    parser.add_argument(
        "json_file",
        help="JSON 配置文件路径（如 imlib_web.json 或 product.json）"
    )

    parser.add_argument(
        "-o", "--output",
        default="kb_ai_optimized",
        help="输出目录（默认: kb_ai_optimized）"
    )

    parser.add_argument(
        "-s", "--selector",
        default=".theme-doc-markdown.markdown",
        help="CSS 选择器，用于提取页面内容（默认: .theme-doc-markdown.markdown）"
    )

    args = parser.parse_args()

    # 检查 JSON 文件是否存在
    if not os.path.exists(args.json_file):
        print(f"❌ 错误: 找不到文件 {args.json_file}")
        return

    # 执行爬取任务
    asyncio.run(crawl_and_save(
        json_file=args.json_file,
        output_dir=args.output,
        css_selector=args.selector
    ))


if __name__ == "__main__":
    main()
