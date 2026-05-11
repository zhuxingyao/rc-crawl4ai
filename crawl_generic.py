import json
import os
import asyncio
import argparse
import re
from pathlib import Path
from crawl4ai import AsyncWebCrawler, CrawlerRunConfig


def fix_table_format(markdown_content):
    """
    修复表格格式：
    1. 检测 Markdown 表格（通过分隔行 ---|--- 识别）
    2. 在表格首尾添加 ` 符号
    3. 在每行前后添加 | 符号
    4. 移除原始表格，只保留修复后的表格

    Args:
        markdown_content: Markdown 内容

    Returns:
        修复后的 Markdown 内容
    """
    lines = markdown_content.split('\n')
    new_lines = []
    i = 0

    while i < len(lines):
        line = lines[i]

        # 检测表格分隔行（---|---）
        if re.match(r'^[\s]*---[\s]*\|', line) or re.match(r'^[\s]*\|?[\s]*---', line):
            # 找到表格的开始（向上查找表头）
            table_start = i - 1
            while table_start >= 0 and lines[table_start].strip() and '|' in lines[table_start]:
                table_start -= 1
            table_start += 1

            # 找到表格的结束（向下查找数据行）
            table_end = i + 1
            while table_end < len(lines) and lines[table_end].strip() and '|' in lines[table_end]:
                table_end += 1
            table_end -= 1

            # 移除之前添加的非表格行（从 new_lines 中移除原始表头）
            # 检查 new_lines 的最后几行是否包含表头
            lines_to_remove = i - table_start
            if lines_to_remove > 0 and len(new_lines) >= lines_to_remove:
                new_lines = new_lines[:-lines_to_remove]

            # 提取表格内容并修复格式
            table_lines = []
            for j in range(table_start, table_end + 1):
                table_line = lines[j].strip()

                # 处理分隔行
                if re.match(r'^[\s]*---', table_line):
                    if not table_line.startswith('|'):
                        table_line = '|' + table_line
                    if not table_line.endswith('|'):
                        table_line = table_line + '|'
                # 处理表头和数据行
                else:
                    if not table_line.startswith('|'):
                        table_line = '| ' + table_line
                    if not table_line.endswith('|'):
                        table_line = table_line + ' |'

                table_lines.append(table_line)

            # 在表格首尾添加 ` 符号
            new_lines.append('`' + table_lines[0])
            new_lines.extend(table_lines[1:])
            new_lines.append('`')

            # 跳过已处理的表格行
            i = table_end + 1
        else:
            new_lines.append(line)
            i += 1

    return '\n'.join(new_lines)


def fix_heading_links(markdown_content):
    """
    修复标题中的超链接格式，使其能被 Coze 识别

    将 ## 标题[​](url) 转换为 ## 标题 [​]\(url\)

    Args:
        markdown_content: Markdown 内容

    Returns:
        修复后的 Markdown 内容
    """
    # 匹配标题中的超链接：## 标题[​](url "title")
    # 转换为：## 标题 [​]\(url "title"\)
    pattern = r'(^#{1,6}\s+.+?)(\[​\])\((https?://[^\)]+)\)'
    replacement = r'\1 \2\\(\3\\)'

    return re.sub(pattern, replacement, markdown_content, flags=re.MULTILINE)


def insert_section_metadata(markdown_content, base_url, json_keywords):
    """
    在 # 标题和每个 ## 标题上方插入 source_url 和 keywords

    Args:
        markdown_content: Markdown 内容
        base_url: 基础 URL
        json_keywords: JSON 中的 keywords 列表

    Returns:
        处理后的 Markdown 内容
    """
    lines = markdown_content.split('\n')
    new_lines = []
    h1_processed = False  # 标记是否已处理 # 标题
    h1_title = ""  # 保存 # 标题内容

    for line in lines:
        # 检查是否是 # 标题（文档标题）
        if not h1_processed and re.match(r'^# [^#]', line):
            # 提取标题文本
            title_text = re.sub(r'^# ', '', line)
            title_text = re.sub(r'\[​\].*$', '', title_text).strip()
            h1_title = title_text  # 保存 # 标题

            # 在 # 标题上方插入元数据
            new_lines.append("")  # 空行
            new_lines.append(f"source_url: {base_url}")
            new_lines.append(f"keywords: {title_text}")
            new_lines.append(line)
            h1_processed = True

        # 检查是否是 ## 标题（但不是 ###）
        elif re.match(r'^## [^#]', line):
            # 提取标题文本
            section_title = re.sub(r'^## ', '', line)
            section_title = re.sub(r'\[​\].*$', '', section_title).strip()

            # 生成章节 URL（带锚点）
            section_url = f"{base_url}#{section_title}"

            # 生成 keywords：如果 JSON 有 keywords 就使用 JSON 的，否则使用 "# 标题, ## 标题"
            if json_keywords:
                keywords = ', '.join(json_keywords)
            else:
                # 包含 # 标题，提供更好的上下文
                keywords = f"{h1_title}, {section_title}" if h1_title else section_title

            # 在 ## 标题上方插入元数据（带分段标记）
            new_lines.append("===>BREAK")  # 分段标记
            new_lines.append(f"source_url: {section_url}")
            new_lines.append(f"keywords: {keywords}")
            new_lines.append(line)
        else:
            new_lines.append(line)

    return '\n'.join(new_lines)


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

                # 6. 修复表格格式（在每行前后添加 | 符号）
                markdown_content = fix_table_format(markdown_content)

                # 7. 修复标题中的超链接格式（使 Coze 能够识别）
                markdown_content = fix_heading_links(markdown_content)

                # 8. 在 # 和 ## 标题上方插入 source_url 和 keywords
                markdown_content = insert_section_metadata(markdown_content, url, keywords)

                # 7. 构建存放目录
                save_dir = Path(output_dir) / library / platform
                save_dir.mkdir(parents=True, exist_ok=True)

                # 8. 文件名：使用父路径 + 标题，避免重名
                if parent_path:
                    file_name = f"{platform}_{parent_path.replace('/', '_')}_{title}.md"
                else:
                    file_name = f"{platform}_{title}.md"

                # 清理文件名中的非法字符
                file_name = file_name.replace("/", "_").replace("\\", "_").replace(":", "_")
                file_path = save_dir / file_name

                # 9. 直接写入 Markdown 内容（不添加 front-matter）
                file_path.write_text(markdown_content, encoding="utf-8")

                print(f"    ✅ 成功保存: {file_path}\n")
                success_count += 1

            except Exception as e:
                print(f"    ❌ 发生异常: {str(e)}\n")
                fail_count += 1
                continue

    # 10. 输出统计信息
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

