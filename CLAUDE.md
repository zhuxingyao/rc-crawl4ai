# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a learning project for crawl4ai, a web crawling library. The project crawls documentation from RongCloud (融云) and saves it as structured Markdown files with front-matter metadata for use with AI agents and vector databases.

## Key Scripts

### crawl_generic.py
Generic web crawler that reads JSON configuration files and crawls pages based on the configuration. This is the main production script.

**Usage:**
```bash
.venv/bin/python3 crawl_generic.py <json_file> [-o output_dir] [-s css_selector]
```

**Examples:**
```bash
# Crawl IMLib Web documentation
.venv/bin/python3 crawl_generic.py imlib_web.json

# Crawl product documentation with custom output directory
.venv/bin/python3 crawl_generic.py product.json -o kb_product

# Use custom CSS selector
.venv/bin/python3 crawl_generic.py imlib_web.json -s ".content-wrapper"
```

### kb.py
Earlier version of the crawler with a different architecture (feature-based organization). This script is less flexible than crawl_generic.py.

**Usage:**
```bash
.venv/bin/python3 kb.py
```

## Architecture

### Data Flow
1. **Input**: JSON configuration files (imlib_web.json, product.json) define:
   - Page titles, URLs, keywords
   - Library and platform metadata
   - Hierarchical structure (with optional `children` arrays)

2. **Processing**: 
   - `flatten_tasks()` recursively flattens nested JSON structures
   - AsyncWebCrawler fetches pages using crawl4ai
   - CSS selector extracts main content (default: `.theme-doc-markdown.markdown`)

3. **Output**: Markdown files with YAML front-matter:
   ```markdown
   ---
   platform: Web
   library: IMLib
   feature: 快速上手
   source: https://docs.rongcloud.cn/web-imlib/quickstart
   keywords: [IMLib, 快速上手, Web]
   ---
   
   [page content]
   ```

### Directory Structure
- **Input configs**: `imlib_web.json`, `product.json` at root
- **Output directories**:
  - `kb_ai_optimized/`: Output from crawl_generic.py (organized by library/platform)
  - `kb_product/`: Product documentation output
  - `.crawl4ai/`: crawl4ai cache and temporary files

### JSON Configuration Format
```json
[
  {
    "title": "Page Title",
    "library": "IMLib",
    "platform": "Web",
    "keywords": ["keyword1", "keyword2"],
    "url": "https://example.com/page",
    "children": [...]  // Optional nested pages
  }
]
```

## Development Environment

**Python version**: 3.14 (see .venv)

**Virtual environment**: `.venv/` (already set up)

**Activate venv**:
```bash
source .venv/bin/activate
```

**Key dependencies**:
- crawl4ai: Web crawling with async support
- asyncio: Async/await support

## Common Tasks

### Add a new documentation source
1. Create a JSON config file following the format in `imlib_web.json` or `product.json`
2. Run: `.venv/bin/python3 crawl_generic.py your_config.json -o output_directory`

### Modify CSS selector for different sites
Use the `-s` flag to specify a different CSS selector:
```bash
.venv/bin/python3 crawl_generic.py config.json -s ".main-content"
```

### Re-crawl existing documentation
Simply re-run the same command - files will be overwritten with fresh content.

## Important Notes

- All crawling is asynchronous using AsyncWebCrawler
- File names are sanitized to remove illegal characters (/, \, :)
- Parent paths are included in filenames to avoid collisions (e.g., `Web_连接相关_连接.md`)
- The front-matter format is optimized for AI agents and vector databases
- Chinese content is fully supported (UTF-8 encoding)
