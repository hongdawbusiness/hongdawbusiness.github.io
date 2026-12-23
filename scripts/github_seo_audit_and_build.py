#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GitHub Pages（選項甲）× Astro（選項 2B）專用 SEO 自動稽核與 Sitemap 建置腳本 v2.2.1
================================================================================
v2.2 除錯與強化項目（對照 v2.1 全面升級）：
  1. [修正 BUG-1] 預設 site_dir 修正為 Astro 輸出目錄 "dist"（不再誤掃 "public"）
  2. [修正 BUG-2] 新增 Schema.org 語意防呆驗證（攔截 Organization/Service 誤植 headline 等錯誤）
  3. [修正 BUG-6] 新增 robots.txt Sitemap 網址一致性檢核，並提供 --sync-robots 自動對齊
  4. [修正 BUG-8] 新增跨頁重複 Title（錯誤）、跨頁重複 Description（警告）、標題跳級（H1→H3）
                  與未替換範本佔位符（「【可自行修改】」／「username.github.io」）偵測

使用範例：
  本機建置後稽核並生成 Sitemap（模式 A：1–20 頁單檔）：
    python3 scripts/github_seo_audit_and_build.py --site-dir dist --base-url https://yourdomain.com --mode A --sync-robots --strict
  正式上線前攔截未改掉的範本佔位符：
    python3 scripts/github_seo_audit_and_build.py --site-dir dist --base-url https://yourdomain.com --mode A --sync-robots --block-placeholders --strict
"""

import argparse
import datetime
import fnmatch
import json
import os
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse
from xml.dom import minidom
import xml.etree.ElementTree as ET

# ==============================================================================
# [可自行修改] 全域預設設定區（亦可透過命令列參數覆寫）
# ==============================================================================
CONFIG = {
    # [可自行修改] 網站基礎網址（請勿在結尾加上斜線 /）
    "base_url": "https://hongdawbusiness.github.io",

    # [鎖定 Astro] Astro 編譯輸出根目錄為 "dist"
    "site_dir": "dist",

    # [可自行修改] Sitemap 模式："A" = 單一 sitemap.xml（1–20 頁推薦）；"B" = sitemap_index.xml 分檔
    "sitemap_mode": "A",

    # [可自行修改] 判定「孤兒頁」的最少站內連入數（1–10 頁小站建議設 1；10 頁以上建議設 2）
    "min_inlinks": 1,

    # [可自行修改] 掃描時略過的系統或資源資料夾
    "exclude_dirs": {
        ".git", ".github", "node_modules", "__pycache__", "_astro",
        "assets", "css", "js", "images", "img", "scripts", "drafts", "docs"
    },

    # [可自行修改] 不納入 Sitemap 也不當作一般內容頁稽核的特殊檔案
    "exclude_files": [
        "404.html", "google*.html", "BingSiteAuth.xml", "*verification*.html"
    ],

    # [可自行新增/修改] 模式 B 專用：依網址前綴將頁面分配至不同子 Sitemap
    "silo_rules": {
        "/": "sitemap-core.xml",
        "/location": "sitemap-core.xml",
        "/products": "sitemap-products.xml",
        "/faq": "sitemap-faq.xml",
    },

    # 範本佔位符偵測關鍵詞
    "placeholder_tokens": [
        "【可自行修改】", "【可自行新增", "username.github.io", "your-email@example.com"
    ],
}

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
DATE_PREFIX_RE = re.compile(r"^\d{4}-\d{2}-\d{2}")

SCHEMA_FORBIDDEN_PROPS = {
    "Organization": {"headline", "dateModified", "mainEntityOfPage"},
    "LocalBusiness": {"headline", "dateModified", "mainEntityOfPage"},
    "Service": {"headline", "dateModified", "mainEntityOfPage"},
}
SCHEMA_REQUIRED_PROPS = {
    "Article": {"headline", "dateModified"},
    "BlogPosting": {"headline", "dateModified"},
    "TechArticle": {"headline", "dateModified"},
}


class SEOHTMLParser(HTMLParser):
    """解析單一 HTML 檔案之 SEO 核心元素、標題階層、真實修改日與站內連結。"""

    def __init__(self):
        super().__init__()
        self.in_title = False
        self.title_parts = []
        self.in_h1 = False
        self.current_h1 = []
        self.h1_list = []
        self.heading_levels = []
        self.in_jsonld = False
        self.current_jsonld = []
        self.jsonld_blocks = []

        self.meta_description = ""
        self.meta_robots = ""
        self.meta_lastmod_raw = ""
        self.meta_lastmod = ""
        self.is_meta_refresh = False
        self.canonical = ""
        self.links = []
        self.missing_alt_imgs = []

    def handle_starttag(self, tag, attrs):
        tag_l = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}

        if tag_l == "title":
            self.in_title = True
        elif tag_l in ("h1", "h2", "h3", "h4", "h5", "h6"):
            level = int(tag_l[1])
            self.heading_levels.append(level)
            if tag_l == "h1":
                self.in_h1 = True
                self.current_h1 = []
        elif tag_l == "meta":
            name = attr_map.get("name", "").lower()
            http_equiv = attr_map.get("http-equiv", "").lower()
            content = attr_map.get("content", "").strip()
            if name == "description":
                self.meta_description = content
            elif name == "robots":
                self.meta_robots = content.lower()
            elif name in ("last-modified", "lastmod", "dcterms.modified"):
                self.meta_lastmod_raw = content
                if DATE_PREFIX_RE.match(content):
                    self.meta_lastmod = content[:10]
            elif http_equiv == "refresh":
                self.is_meta_refresh = True
        elif tag_l == "link":
            rel = attr_map.get("rel", "").lower().split()
            if "canonical" in rel:
                self.canonical = attr_map.get("href", "").strip()
        elif tag_l == "a":
            href = attr_map.get("href", "").strip()
            if href:
                self.links.append(href)
        elif tag_l == "img":
            alt = attr_map.get("alt", None)
            src = attr_map.get("src", "(unknown)")
            if alt is None or alt.strip() == "":
                self.missing_alt_imgs.append(src)
        elif tag_l == "script":
            if attr_map.get("type", "").lower() == "application/ld+json":
                self.in_jsonld = True
                self.current_jsonld = []

    def handle_endtag(self, tag):
        tag_l = tag.lower()
        if tag_l == "title":
            self.in_title = False
        elif tag_l == "h1" and self.in_h1:
            self.in_h1 = False
            self.h1_list.append(" ".join("".join(self.current_h1).split()))
        elif tag_l == "script" and self.in_jsonld:
            self.in_jsonld = False
            self.jsonld_blocks.append("".join(self.current_jsonld).strip())

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)
        if self.in_h1:
            self.current_h1.append(data)
        if self.in_jsonld:
            self.current_jsonld.append(data)

    @property
    def title(self):
        return " ".join("".join(self.title_parts).split())


def resolve_lastmod(parser: SEOHTMLParser, parsed_jsonlds: list, file_path: Path, repo_root: Path) -> tuple[str, str]:
    """三層日期優先序：meta last-modified -> JSON-LD dateModified -> git log -> mtime。"""
    if parser.meta_lastmod and DATE_RE.match(parser.meta_lastmod):
        return parser.meta_lastmod, "meta"

    for obj in parsed_jsonlds:
        if isinstance(obj, dict):
            dm = str(obj.get("dateModified", "")).strip()
            if DATE_PREFIX_RE.match(dm):
                return dm[:10], "jsonld"

    try:
        res = subprocess.run(
            ["git", "log", "-1", "--format=%cs", "--", str(file_path)],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            check=False,
        )
        date_str = res.stdout.strip()
        if DATE_PREFIX_RE.match(date_str):
            return date_str[:10], "git"
    except Exception:
        pass

    mtime = datetime.date.fromtimestamp(file_path.stat().st_mtime)
    return mtime.strftime("%Y-%m-%d"), "mtime"


def should_exclude_file(filename: str) -> bool:
    return any(fnmatch.fnmatch(filename, pat) for pat in CONFIG["exclude_files"])


def rel_html_to_url_path(rel_path: Path) -> tuple[str, bool]:
    parts = rel_path.parts
    if parts[-1].lower() == "index.html":
        if len(parts) == 1:
            return "/", True
        return "/" + "/".join(parts[:-1]) + "/", True
    return "/" + "/".join(parts), False


def normalize_internal_href(href: str, current_url_path: str, base_url: str) -> tuple[str | None, bool]:
    if href.startswith(("#", "mailto:", "tel:", "javascript:")):
        return None, False

    parsed_base = urlparse(base_url)
    base_prefix = parsed_base.path.rstrip("/")
    full_current = base_url.rstrip("/") + current_url_path
    resolved = urljoin(full_current, href)
    parsed = urlparse(resolved)

    if parsed.netloc and parsed.netloc.lower() != parsed_base.netloc.lower():
        return None, False

    path = parsed.path or "/"
    if base_prefix and path.startswith(base_prefix):
        path = path[len(base_prefix):] or "/"

    ext = Path(path).suffix.lower()
    if ext and ext not in (".html", ".htm"):
        return None, False

    style_issue = (ext in (".html", ".htm")) or (not path.endswith("/"))

    clean_path = path
    if clean_path.endswith("/index.html"):
        clean_path = clean_path[:-10] or "/"
    elif not clean_path.endswith(".html") and not clean_path.endswith("/"):
        clean_path += "/"

    return clean_path, style_issue


def pretty_xml(elem: ET.Element) -> str:
    rough = ET.tostring(elem, encoding="utf-8")
    parsed = minidom.parseString(rough)
    return parsed.toprettyxml(indent="  ", encoding="utf-8").decode("utf-8")


def write_sitemaps(pages_for_sitemap: list[dict], site_dir: Path, base_url: str, mode: str) -> list[str]:
    generated = []
    ns = "http://www.sitemaps.org/schemas/sitemap/0.9"
    base_clean = base_url.rstrip("/")

    if mode.upper() == "A":
        urlset = ET.Element("urlset", xmlns=ns)
        for p in sorted(pages_for_sitemap, key=lambda x: x["url_path"]):
            url_el = ET.SubElement(urlset, "url")
            ET.SubElement(url_el, "loc").text = base_clean + p["url_path"]
            ET.SubElement(url_el, "lastmod").text = p["lastmod"]
        out_path = site_dir / "sitemap.xml"
        out_path.write_text(pretty_xml(urlset), encoding="utf-8")
        generated.append(out_path.name)
    else:
        buckets: dict[str, list[dict]] = {}
        sorted_rules = sorted(CONFIG["silo_rules"].items(), key=lambda kv: len(kv[0]), reverse=True)
        for p in pages_for_sitemap:
            assigned = "sitemap-general.xml"
            for prefix, sm_name in sorted_rules:
                if prefix == "/" and p["url_path"] == "/":
                    assigned = sm_name
                    break
                elif prefix != "/" and p["url_path"].startswith(prefix):
                    assigned = sm_name
                    break
            buckets.setdefault(assigned, []).append(p)

        index_el = ET.Element("sitemapindex", xmlns=ns)
        for sm_name, items in sorted(buckets.items()):
            urlset = ET.Element("urlset", xmlns=ns)
            latest_date = max(i["lastmod"] for i in items)
            for p in sorted(items, key=lambda x: x["url_path"]):
                url_el = ET.SubElement(urlset, "url")
                ET.SubElement(url_el, "loc").text = base_clean + p["url_path"]
                ET.SubElement(url_el, "lastmod").text = p["lastmod"]
            sub_path = site_dir / sm_name
            sub_path.write_text(pretty_xml(urlset), encoding="utf-8")
            generated.append(sm_name)

            sm_node = ET.SubElement(index_el, "sitemap")
            ET.SubElement(sm_node, "loc").text = f"{base_clean}/{sm_name}"
            ET.SubElement(sm_node, "lastmod").text = latest_date

        idx_path = site_dir / "sitemap_index.xml"
        idx_path.write_text(pretty_xml(index_el), encoding="utf-8")
        generated.insert(0, idx_path.name)

    return generated


def check_or_sync_robots(site_dir: Path, base_clean: str, mode: str, sync_robots: bool, dry_run: bool, errors: list, warnings: list):
    """檢核 robots.txt 的 Sitemap 宣告是否與 base_url 及模式 A/B 一致；支援自動同步。"""
    expected_sm_file = "sitemap.xml" if mode.upper() == "A" else "sitemap_index.xml"
    expected_sm_url = f"{base_clean}/{expected_sm_file}"
    robots_path = site_dir / "robots.txt"

    if not robots_path.exists():
        if sync_robots and not dry_run:
            robots_path.write_text(f"User-agent: *\nAllow: /\n\nSitemap: {expected_sm_url}\n", encoding="utf-8")
            return
        warnings.append("[技術缺漏] 輸出根目錄找不到 robots.txt，請建立 public/robots.txt。")
        return

    raw = robots_path.read_text(encoding="utf-8")
    sitemap_lines = [line.strip() for line in raw.splitlines() if line.strip().lower().startswith("sitemap:")]
    expected_line = f"Sitemap: {expected_sm_url}"

    if sync_robots and not dry_run:
        new_lines = [line for line in raw.splitlines() if not line.strip().lower().startswith("sitemap:")]
        while new_lines and new_lines[-1].strip() == "":
            new_lines.pop()
        new_lines.extend(["", expected_line, ""])
        robots_path.write_text("\n".join(new_lines), encoding="utf-8")
        return

    if not sitemap_lines:
        errors.append(f"[robots.txt 缺漏] robots.txt 未宣告 Sitemap，預期：{expected_line}")
    elif expected_line not in sitemap_lines:
        errors.append(f"[robots.txt 網址脫鉤] robots.txt 實際='{sitemap_lines[0]}'，預期='{expected_line}'（可加 --sync-robots 自動對齊）")


def run_audit_and_build(
    site_dir: Path,
    base_url: str,
    mode: str,
    min_inlinks: int,
    dry_run: bool,
    sync_robots: bool,
    block_placeholders: bool,
) -> int:
    errors = []
    warnings = []
    pages = {}
    title_map: dict[str, list[str]] = {}
    desc_map: dict[str, list[str]] = {}

    if not site_dir.exists():
        print(f"✗ [致命錯誤] 找不到 Astro 建置目錄：{site_dir.resolve()}（請先執行 npm run build）")
        return 1

    base_clean = base_url.rstrip("/")
    parsed_base = urlparse(base_clean)

    if parsed_base.path and parsed_base.path != "/":
        warnings.append(
            f"[託管風險] base_url ({base_clean}) 為子路徑專案站！Google 只會讀取網域根目錄 "
            f"{parsed_base.scheme}://{parsed_base.netloc}/robots.txt，站內 robots.txt 將被忽略。"
        )
    else:
        check_or_sync_robots(site_dir, base_clean, mode, sync_robots, dry_run, errors, warnings)

    if not (site_dir / ".nojekyll").exists():
        warnings.append("[靜態防呆提醒] 輸出根目錄缺少 .nojekyll（建議放於 public/.nojekyll 保護 _astro/ 資源）。")

    for root, dirs, files in os.walk(site_dir):
        dirs[:] = [d for d in dirs if d not in CONFIG["exclude_dirs"] and not d.startswith(".")]
        for fname in sorted(files):
            if not fname.lower().endswith(".html"):
                continue
            if should_exclude_file(fname):
                continue

            fpath = Path(root) / fname
            rel_path = fpath.relative_to(site_dir)
            url_path, is_clean = rel_html_to_url_path(rel_path)

            parser = SEOHTMLParser()
            try:
                raw_html = fpath.read_text(encoding="utf-8")
                parser.feed(raw_html)
            except Exception as e:
                errors.append(f"[讀取失敗] {rel_path}: {e}")
                continue

            noindex = "noindex" in parser.meta_robots
            indexable = (not noindex) and (not parser.is_meta_refresh)
            expected_canonical = base_clean + url_path

            parsed_jsonlds = []
            for idx, block in enumerate(parser.jsonld_blocks, 1):
                try:
                    obj = json.loads(block)
                    nodes = obj.get("@graph", [obj]) if isinstance(obj, dict) else (obj if isinstance(obj, list) else [])
                    for node in nodes:
                        if not isinstance(node, dict):
                            continue
                        parsed_jsonlds.append(node)
                        stype = node.get("@type", "")
                        if stype in SCHEMA_FORBIDDEN_PROPS:
                            bad_keys = sorted(SCHEMA_FORBIDDEN_PROPS[stype].intersection(node.keys()))
                            if bad_keys:
                                errors.append(
                                    f"[Schema.org 屬性錯誤] {url_path} 之 @type='{stype}' 不應包含無效屬性 {bad_keys}"
                                )
                        if stype in SCHEMA_REQUIRED_PROPS:
                            missing_keys = sorted(SCHEMA_REQUIRED_PROPS[stype].difference(node.keys()))
                            if missing_keys:
                                warnings.append(
                                    f"[Schema.org 建議補齊] {url_path} 之 @type='{stype}' 缺少建議屬性 {missing_keys}"
                                )
                        if stype == "LocalBusiness":
                            for req_k in ("name", "address", "telephone"):
                                if not node.get(req_k):
                                    errors.append(f"[LocalBusiness 缺漏] {url_path} 缺少必要屬性 '{req_k}'")
                        elif stype == "BreadcrumbList":
                            items = node.get("itemListElement", [])
                            if not isinstance(items, list) or len(items) < 2:
                                errors.append(f"[BreadcrumbList 結構錯誤] {url_path} itemListElement 至少須包含 2 層")
                        elif stype == "FAQPage":
                            ents = node.get("mainEntity", [])
                            if not isinstance(ents, list) or len(ents) == 0:
                                errors.append(f"[FAQPage 結構錯誤] {url_path} mainEntity 不可為空")
                except json.JSONDecodeError as je:
                    errors.append(f"[JSON-LD 語法錯誤] {url_path} 第 {idx} 段 Schema 解析失敗: {je}")

            if parser.meta_lastmod_raw and not parser.meta_lastmod:
                errors.append(
                    f"[lastmod 格式損毀] {url_path} 之 <meta name='last-modified'> 值為 '{parser.meta_lastmod_raw}'（必須為 YYYY-MM-DD）"
                )

            lastmod, lastmod_src = resolve_lastmod(parser, parsed_jsonlds, fpath, site_dir)
            if indexable and lastmod_src == "mtime":
                warnings.append(
                    f"[lastmod 降級警告] {url_path} 缺少有效 <meta name='last-modified'>，退回檔案 mtime ({lastmod})，CI 環境將有假性刷新風險。"
                )

            if not is_clean:
                errors.append(f"[路徑違規] {rel_path} -> 出現 .html 副檔名，請確認 astro.config.mjs 已設定 format: 'directory'")
            if url_path.count("/") > 2:
                warnings.append(f"[層級過深] {url_path} -> 超過 1 層扁平目錄，未來調整分類將增加改址風險")

            if indexable:
                if not parser.title:
                    errors.append(f"[缺 Title] {url_path} 缺少 <title> 標籤")
                else:
                    title_map.setdefault(parser.title, []).append(url_path)

                if not parser.meta_description:
                    warnings.append(f"[缺 Meta Desc] {url_path} 缺少 <meta name='description'>")
                else:
                    desc_map.setdefault(parser.meta_description, []).append(url_path)

                if len(parser.h1_list) == 0:
                    errors.append(f"[缺 H1] {url_path} 缺少主標題 <h1>")
                elif len(parser.h1_list) > 1:
                    errors.append(f"[多 H1 違規] {url_path} 偵測到 {len(parser.h1_list)} 個 <h1>（應僅有 1 個；.md 內文請從 ## H2 起寫）")

                for i in range(1, len(parser.heading_levels)):
                    prev_lv, cur_lv = parser.heading_levels[i - 1], parser.heading_levels[i]
                    if cur_lv - prev_lv > 1:
                        warnings.append(f"[標題跳級] {url_path} 出現 H{prev_lv} 直接跳至 H{cur_lv}，建議依序遞進")
                        break

                if not parser.canonical:
                    errors.append(f"[缺 Canonical] {url_path} 缺少 <link rel='canonical'>")
                elif parser.canonical != expected_canonical:
                    errors.append(f"[Canonical 不符] {url_path} 實際='{parser.canonical}'，預期='{expected_canonical}'")

                if parser.missing_alt_imgs:
                    warnings.append(f"[圖片缺 alt] {url_path} 有 {len(parser.missing_alt_imgs)} 張圖缺少 alt")

                check_surface = f"{parser.title} {parser.meta_description} {' '.join(parser.h1_list)}"
                found_tokens = [tok for tok in CONFIG["placeholder_tokens"] if tok in check_surface]
                if found_tokens:
                    msg = f"[範本佔位符未替換] {url_path} 仍含示範文字 {found_tokens}，正式上線前務必改寫"
                    if block_placeholders:
                        errors.append(msg)
                    else:
                        warnings.append(msg)

            pages[url_path] = {
                "rel_path": str(rel_path),
                "url_path": url_path,
                "lastmod": lastmod,
                "lastmod_src": lastmod_src,
                "indexable": indexable,
                "raw_links": parser.links,
                "inlinks": set(),
            }

    for t, paths in title_map.items():
        if len(paths) > 1:
            errors.append(f"[跨頁重複 Title] '{t}' 同時出現在 {paths}")
    for d, paths in desc_map.items():
        if len(paths) > 1:
            warnings.append(f"[跨頁重複 Meta Desc] 相同摘要同時出現在 {paths}")

    valid_paths = set(pages.keys())
    for src_path, pdata in pages.items():
        if not pdata["indexable"]:
            continue
        for href in pdata["raw_links"]:
            target, style_issue = normalize_internal_href(href, src_path, base_clean)
            if target is None:
                continue
            if style_issue:
                warnings.append(f"[內鏈格式不統一] {src_path} 連往 '{href}'（建議統一省略 .html 並以 / 結尾）")
            if target in valid_paths:
                if target != src_path:
                    pages[target]["inlinks"].add(src_path)
            else:
                errors.append(f"[站內斷鏈] {src_path} 連往不存在的路徑 '{href}' (解析為 {target})")

    for url_path, pdata in pages.items():
        if url_path == "/" or not pdata["indexable"]:
            continue
        if len(pdata["inlinks"]) < min_inlinks:
            errors.append(
                f"[孤兒頁警告] {url_path} 僅有 {len(pdata['inlinks'])} 筆站內連入（門檻 >= {min_inlinks}），"
                f"來源={sorted(pdata['inlinks'])}"
            )

    indexable_pages = [p for p in pages.values() if p["indexable"]]
    generated_files = []
    if not dry_run and indexable_pages:
        generated_files = write_sitemaps(indexable_pages, site_dir, base_clean, mode)

    print("=" * 72)
    print(f"Astro × GitHub Pages SEO 自動稽核報告 v2.2.1 | 目錄: {site_dir.resolve()}")
    print(f"基礎網址: {base_clean} | 模式: {mode.upper()} | 總頁面: {len(pages)} | 可收錄: {len(indexable_pages)}")
    print("=" * 72)

    if errors:
        print(f"\n[嚴重錯誤 Errors: {len(errors)}]")
        for e in errors:
            print(f"  ✗ {e}")
    else:
        print("\n[嚴重錯誤 Errors: 0] ✓ 全部通過")

    if warnings:
        print(f"\n[提醒警告 Warnings: {len(warnings)}]")
        for w in warnings:
            print(f"  ⚠ {w}")
    else:
        print("\n[提醒警告 Warnings: 0] ✓ 無警告")

    if generated_files:
        print(f"\n[已自動生成 Sitemap]: {', '.join(generated_files)}")
    elif dry_run:
        print("\n[Dry-Run 模式] 未寫入 Sitemap 檔案")
    print("=" * 72)
    return 1 if errors else 0



def detect_default_from_site_config() -> tuple[str, str]:
    """若命令列未指定 --base-url / --mode，優先讀環境變數，其次讀 src/site.config.mjs，確保本機與 CI 單一事實來源。"""
    base = os.environ.get("SITE_URL", "").strip()
    mode = os.environ.get("SITEMAP_MODE", "").strip().upper()
    cfg_path = Path(__file__).resolve().parent.parent / "src" / "site.config.mjs"
    if cfg_path.exists():
        txt = cfg_path.read_text(encoding="utf-8")
        if not base:
            m = re.search(r"env\.SITE_URL\s*\|\|\s*['\"](https?://[^'\"]+)['\"]", txt)
            if m:
                base = m.group(1).rstrip("/")
        if not mode:
            m2 = re.search(r"env\.SITEMAP_MODE\s*\|\|\s*['\"]([ABab])['\"]", txt)
            if m2:
                mode = m2.group(1).upper()
    return (base or CONFIG["base_url"]).rstrip("/"), (mode or CONFIG["sitemap_mode"]).upper()


def main():
    parser = argparse.ArgumentParser(description="Astro × GitHub Pages SEO 自動稽核與 Sitemap 工具 v2.2")
    parser.add_argument("--site-dir", default=CONFIG["site_dir"], help="Astro 建置輸出目錄（預設 'dist'）")
    default_base, default_mode = detect_default_from_site_config()
    parser.add_argument("--base-url", default=default_base, help="網站基礎網址（預設自動讀取環境變數或 src/site.config.mjs）")
    parser.add_argument("--mode", choices=["A", "B", "a", "b"], default=default_mode, help="Sitemap 模式：A 單檔 / B 索引分檔")
    parser.add_argument("--min-inlinks", type=int, default=CONFIG["min_inlinks"], help="孤兒頁判定門檻（預設 1）")
    parser.add_argument("--sync-robots", action="store_true", help="自動將 dist/robots.txt 之 Sitemap 列對齊 base-url 與模式 A/B")
    parser.add_argument("--block-placeholders", action="store_true", help="若頁內仍含【可自行修改】等佔位符直接列為嚴重錯誤（正式站推薦開啟）")
    parser.add_argument("--dry-run", action="store_true", help="僅執行稽核，不寫入 Sitemap 或修改 robots.txt")
    parser.add_argument("--strict", action="store_true", help="發現嚴重錯誤時回傳 Exit Code 1 阻斷部署")
    args = parser.parse_args()

    code = run_audit_and_build(
        site_dir=Path(args.site_dir),
        base_url=args.base_url,
        mode=args.mode.upper(),
        min_inlinks=args.min_inlinks,
        dry_run=args.dry_run,
        sync_robots=args.sync_robots,
        block_placeholders=args.block_placeholders,
    )
    if args.strict:
        sys.exit(code)


if __name__ == "__main__":
    main()
