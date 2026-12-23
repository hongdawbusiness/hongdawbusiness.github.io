#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''
選項 2B（Astro）SEO 守門員 v2.2.1 自動化回歸測試套件（11 大實戰場景）
執行方式：python3 scripts/test_seo_gate.py
'''

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parent / "github_seo_audit_and_build.py"


def write_page(dist: Path, slug: str, html: str):
    if slug == "/":
        target = dist / "index.html"
    else:
        folder = dist / slug.strip("/")
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / "index.html"
    target.write_text(html, encoding="utf-8")


def run_gate(dist: Path, extra_args: list[str], base_url="https://demo.example.com", mode="A"):
    cmd = [
        sys.executable, str(SCRIPT_PATH),
        "--site-dir", str(dist),
        "--base-url", base_url,
        "--mode", mode,
        *extra_args,
    ]
    return subprocess.run(cmd, capture_output=True, text=True)


def build_clean_site(dist: Path, base_url="https://demo.example.com"):
    (dist / ".nojekyll").write_text("", encoding="utf-8")
    (dist / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {base_url}/sitemap.xml\n", encoding="utf-8")
    (dist / "404.html").write_text("<!DOCTYPE html><html><head><title>404</title></head><body><h1>404</h1></body></html>", encoding="utf-8")

    write_page(dist, "/", f'''<!DOCTYPE html><html lang="zh-Hant-TW"><head>
<title>範例品牌｜首頁</title><meta name="description" content="品牌首頁簡介">
<meta name="last-modified" content="2026-10-15"><link rel="canonical" href="{base_url}/">
<script type="application/ld+json">{{"@context":"https://schema.org","@type":"Organization","name":"範例品牌","url":"{base_url}/","description":"品牌首頁簡介"}}</script>
</head><body><h1>範例品牌首頁</h1><h2>核心服務</h2><a href="/pillar-guide/">指南</a><a href="/contact-service/">聯絡</a></body></html>''')

    write_page(dist, "/pillar-guide/", f'''<!DOCTYPE html><html lang="zh-Hant-TW"><head>
<title>核心指南｜範例品牌</title><meta name="description" content="核心指南詳細說明">
<meta name="last-modified" content="2026-11-02"><link rel="canonical" href="{base_url}/pillar-guide/">
<script type="application/ld+json">{{"@context":"https://schema.org","@type":"Article","headline":"核心指南","dateModified":"2026-11-02","url":"{base_url}/pillar-guide/"}}</script>
</head><body><h1>核心指南</h1><h2>第一章</h2><h3>細節</h3><a href="/">首頁</a><a href="/contact-service/#faq">聯絡</a></body></html>''')

    write_page(dist, "/contact-service/", f'''<!DOCTYPE html><html lang="zh-Hant-TW"><head>
<title>服務與聯絡｜範例品牌</title><meta name="description" content="服務與聯絡方式">
<meta name="last-modified" content="2026-12-01"><link rel="canonical" href="{base_url}/contact-service/">
<script type="application/ld+json">{{"@context":"https://schema.org","@type":"Service","name":"顧問服務","url":"{base_url}/contact-service/","description":"服務與聯絡方式"}}</script>
</head><body><h1>服務與聯絡</h1><h2>聯絡管道</h2><a href="/">首頁</a><a href="/pillar-guide/">指南</a></body></html>''')


def main():
    passed = 0
    total = 11

    # Test 1: Clean Astro build (Mode A, 0 errors, 0 warnings, exact historical lastmod)
    tmp = Path(tempfile.mkdtemp(prefix="astro_t1_"))
    try:
        build_clean_site(tmp)
        r = run_gate(tmp, ["--strict", "--block-placeholders"])
        assert r.returncode == 0, f"T1 failed: {r.stdout}\n{r.stderr}"
        assert "[提醒警告 Warnings: 0]" in r.stdout, f"T1 unexpected warning: {r.stdout}"
        xml = (tmp / "sitemap.xml").read_text(encoding="utf-8")
        assert "<lastmod>2026-10-15</lastmod>" in xml and "<lastmod>2026-11-02</lastmod>" in xml
        print("[PASS 1/11] 乾淨 Astro 建置：0 錯誤、0 警告、精準保留歷史 lastmod")
        passed += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # Test 2: Schema.org invalid property detection on Organization (BUG-2 regression)
    tmp = Path(tempfile.mkdtemp(prefix="astro_t2_"))
    try:
        build_clean_site(tmp)
        bad_home = (tmp / "index.html").read_text(encoding="utf-8").replace(
            '"description":"品牌首頁簡介"',
            '"description":"品牌首頁簡介","headline":"不合法標題","dateModified":"2026-10-15"'
        )
        (tmp / "index.html").write_text(bad_home, encoding="utf-8")
        r = run_gate(tmp, ["--strict"])
        assert r.returncode == 1 and "[Schema.org 屬性錯誤]" in r.stdout, f"T2 failed: {r.stdout}"
        print("[PASS 2/11] Schema.org 防呆：精準攔截 Organization 誤植 headline/dateModified")
        passed += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # Test 3: Corrupt YAML Date string in meta last-modified (BUG-3 regression)
    tmp = Path(tempfile.mkdtemp(prefix="astro_t3_"))
    try:
        build_clean_site(tmp)
        bad_date = (tmp / "pillar-guide" / "index.html").read_text(encoding="utf-8").replace(
            'content="2026-11-02"', 'content="Sun Dec 20 2026 00:00:00 GMT+0000"'
        )
        (tmp / "pillar-guide" / "index.html").write_text(bad_date, encoding="utf-8")
        r = run_gate(tmp, ["--strict"])
        assert r.returncode == 1 and "[lastmod 格式損毀]" in r.stdout, f"T3 failed: {r.stdout}"
        print("[PASS 3/11] YAML 日期損毀攔截：精準抓出未正規化的 JS Date 字串")
        passed += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # Test 4: robots.txt mismatch caught without --sync-robots, auto-fixed WITH --sync-robots (BUG-6)
    tmp = Path(tempfile.mkdtemp(prefix="astro_t4_"))
    try:
        build_clean_site(tmp)
        (tmp / "robots.txt").write_text("User-agent: *\nAllow: /\nSitemap: https://username.github.io/sitemap.xml\n", encoding="utf-8")
        r1 = run_gate(tmp, ["--strict", "--dry-run"])
        assert r1.returncode == 1 and "[robots.txt 網址脫鉤]" in r1.stdout, f"T4a failed: {r1.stdout}"
        r2 = run_gate(tmp, ["--strict", "--sync-robots"], mode="B")
        assert r2.returncode == 0, f"T4b failed: {r2.stdout}"
        assert "Sitemap: https://demo.example.com/sitemap_index.xml" in (tmp / "robots.txt").read_text(encoding="utf-8")
        assert (tmp / "sitemap_index.xml").exists()
        print("[PASS 4/11] robots.txt 脫鉤攔截 ＋ 模式 B --sync-robots 自動對齊")
        passed += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # Test 5: Duplicate Title & Heading skip (H1 -> H3) detection (BUG-8)
    tmp = Path(tempfile.mkdtemp(prefix="astro_t5_"))
    try:
        build_clean_site(tmp)
        dup_html = (tmp / "contact-service" / "index.html").read_text(encoding="utf-8").replace(
            "<title>服務與聯絡｜範例品牌</title>", "<title>核心指南｜範例品牌</title>"
        ).replace("<h2>聯絡管道</h2>", "<h3>跳級標題</h3>")
        (tmp / "contact-service" / "index.html").write_text(dup_html, encoding="utf-8")
        r = run_gate(tmp, ["--strict"])
        assert r.returncode == 1 and "[跨頁重複 Title]" in r.stdout and "[標題跳級]" in r.stdout, f"T5 failed: {r.stdout}"
        print("[PASS 5/11] 跨頁重複 Title 攔截 ＋ H1→H3 標題跳級警告")
        passed += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # Test 6: Placeholder leak warning vs --block-placeholders hard block (BUG-7/8)
    tmp = Path(tempfile.mkdtemp(prefix="astro_t6_"))
    try:
        build_clean_site(tmp)
        ph = (tmp / "index.html").read_text(encoding="utf-8").replace("範例品牌首頁", "【可自行修改】範例品牌首頁")
        (tmp / "index.html").write_text(ph, encoding="utf-8")
        r_warn = run_gate(tmp, ["--strict"])
        assert r_warn.returncode == 0 and "[範本佔位符未替換]" in r_warn.stdout, f"T6a failed: {r_warn.stdout}"
        r_err = run_gate(tmp, ["--strict", "--block-placeholders"])
        assert r_err.returncode == 1 and "[範本佔位符未替換]" in r_err.stdout, f"T6b failed: {r_err.stdout}"
        print("[PASS 6/11] 範本佔位符偵測：預設警告放行首測，--block-placeholders 正式攔截")
        passed += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # Test 7: Orphan page & broken link
    tmp = Path(tempfile.mkdtemp(prefix="astro_t7_"))
    try:
        build_clean_site(tmp)
        write_page(tmp, "/orphan-page/", '''<!DOCTYPE html><html><head>
<title>孤兒頁｜範例</title><meta name="description" content="孤兒測試">
<meta name="last-modified" content="2026-12-01"><link rel="canonical" href="https://demo.example.com/orphan-page/">
</head><body><h1>孤兒頁</h1><h2>段落</h2><a href="/404-missing/">斷鏈</a></body></html>''')
        r = run_gate(tmp, ["--strict"])
        assert r.returncode == 1 and "[孤兒頁警告]" in r.stdout and "[站內斷鏈]" in r.stdout, f"T7 failed: {r.stdout}"
        print("[PASS 7/11] 真實 HTML 圖譜：精準攔截孤兒頁與站內 404 斷鏈")
        passed += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    # Test 8: Dual H1 & JSON-LD syntax error
    tmp = Path(tempfile.mkdtemp(prefix="astro_t8_"))
    try:
        build_clean_site(tmp)
        bad_h1 = (tmp / "pillar-guide" / "index.html").read_text(encoding="utf-8").replace(
            "<h2>第一章</h2>", "<h1>重複H1</h1>"
        ).replace('"headline":"核心指南"', '"headline":"核心指南",}')
        (tmp / "pillar-guide" / "index.html").write_text(bad_h1, encoding="utf-8")
        r = run_gate(tmp, ["--strict"])
        assert r.returncode == 1 and "[多 H1 違規]" in r.stdout and "[JSON-LD 語法錯誤]" in r.stdout, f"T8 failed: {r.stdout}"
        print("[PASS 8/11] 單頁結構防呆：精準攔截雙 H1 與 JSON-LD 語法錯誤")
        passed += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


    # Test 9: Auto-detect base_url & mode from src/site.config.mjs when CLI flags omitted (Single Source of Truth)
    tmp = Path(tempfile.mkdtemp(prefix="astro_t9_"))
    try:
        (tmp / "src").mkdir()
        (tmp / "scripts").mkdir()
        (tmp / "dist").mkdir()
        shutil.copy2(SCRIPT_PATH, tmp / "scripts" / "github_seo_audit_and_build.py")
        (tmp / "src" / "site.config.mjs").write_text(
            "export const siteConfig = { siteUrl: (env.SITE_URL || 'https://auto-read.example.tw'), sitemapMode: (env.SITEMAP_MODE || 'A') };\n",
            encoding="utf-8"
        )
        build_clean_site(tmp / "dist", base_url="https://auto-read.example.tw")
        r = subprocess.run(
            [sys.executable, str(tmp / "scripts" / "github_seo_audit_and_build.py"), "--site-dir", str(tmp / "dist"), "--strict"],
            capture_output=True, text=True
        )
        assert r.returncode == 0 and "基礎網址: https://auto-read.example.tw" in r.stdout, f"T9 failed: {r.stdout}\n{r.stderr}"
        print("[PASS 9/11] 單一事實來源連動：未傳 --base-url 時自動讀取 src/site.config.mjs")
        passed += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


    # Test 10: Exclude docs/ directory & verify --sync-robots + --block-placeholders production combo
    tmp = Path(tempfile.mkdtemp(prefix="astro_t10_"))
    try:
        build_clean_site(tmp, base_url="https://prod.example.tw")
        (tmp / "docs").mkdir()
        (tmp / "docs" / "preview.html").write_text("<html><body>ignore me</body></html>", encoding="utf-8")
        (tmp / "robots.txt").write_text("User-agent: *\nAllow: /\nSitemap: https://old.example.com/sitemap.xml\n", encoding="utf-8")
        r = run_gate(tmp, ["--sync-robots", "--block-placeholders", "--strict"], base_url="https://prod.example.tw", mode="A")
        assert r.returncode == 0, f"T10 failed: {r.stdout}\n{r.stderr}"
        assert "總頁面: 3 | 可收錄: 3" in r.stdout, f"T10 docs/ was not excluded: {r.stdout}"
        assert "Sitemap: https://prod.example.tw/sitemap.xml" in (tmp / "robots.txt").read_text(encoding="utf-8")
        print("[PASS 10/11] 正式站組合：略過 docs/ ＋ --sync-robots ＋ --block-placeholders 全通過")
        passed += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


    # Test 11: @graph validation (LocalBusiness NAP + BreadcrumbList + FAQPage)
    tmp = Path(tempfile.mkdtemp(prefix="astro_t11_"))
    try:
        (tmp / ".nojekyll").write_text("", encoding="utf-8")
        (tmp / "robots.txt").write_text("User-agent: *\nAllow: /\n\nSitemap: https://hongdawbusiness.github.io/sitemap.xml\n", encoding="utf-8")
        (tmp / "404.html").write_text("<!DOCTYPE html><html><head><title>404</title></head><body><h1>404</h1></body></html>", encoding="utf-8")
        write_page(tmp, "/", """<!DOCTYPE html><html lang="zh-Hant-TW"><head>
<title>宏達食品材料行｜首頁</title><meta name="description" content="宏達首頁">
<meta name="last-modified" content="2026-12-23"><link rel="canonical" href="https://hongdawbusiness.github.io/">
<script type="application/ld+json">{"@context":"https://schema.org","@graph":[{"@type":"LocalBusiness","name":"宏達食品材料行","telephone":"+886-6-260-7771","address":{"@type":"PostalAddress","streetAddress":"東區崇信里崇學路170號"}},{"@type":"WebSite","name":"宏達食品材料行","url":"https://hongdawbusiness.github.io/"}]}</script>
</head><body><h1>宏達食品材料行</h1><h2>門市資訊</h2><a href="/faq/">常見問題</a></body></html>""")
        write_page(tmp, "/faq/", """<!DOCTYPE html><html lang="zh-Hant-TW"><head>
<title>常見問題｜宏達食品材料行</title><meta name="description" content="常見採購問答">
<meta name="last-modified" content="2026-12-23"><link rel="canonical" href="https://hongdawbusiness.github.io/faq/">
<script type="application/ld+json">{"@context":"https://schema.org","@graph":[{"@type":"FAQPage","mainEntity":[{"@type":"Question","name":"營業嗎","acceptedAnswer":{"@type":"Answer","text":"週一至六營業"}}]},{"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"首頁","item":"https://hongdawbusiness.github.io/"},{"@type":"ListItem","position":2,"name":"FAQ","item":"https://hongdawbusiness.github.io/faq/"}]}]}</script>
</head><body><h1>常見問題</h1><h2>問答</h2><h3>營業嗎</h3><p>週一至六營業</p><a href="/">首頁</a></body></html>""")
        r = run_gate(tmp, ["--sync-robots", "--block-placeholders", "--strict"], base_url="https://hongdawbusiness.github.io", mode="A")
        assert r.returncode == 0 and "[提醒警告 Warnings: 0]" in r.stdout, f"T11 failed: {r.stdout}\n{r.stderr}"
        print("[PASS 11/11] @graph 圖譜驗證：LocalBusiness + WebSite + BreadcrumbList + FAQPage 0錯誤0警告")
        passed += 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"\n=== 全部回歸測試完成：{passed}/{total} 通過 ===")
    assert passed == total


if __name__ == "__main__":
    main()
