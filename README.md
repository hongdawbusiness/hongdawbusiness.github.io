# 宏達食品材料行（宏達商行）— Astro v2.2.1 在地 SEO 專屬網站

本專案已完整載入「宏達食品材料行（登記名稱：宏達商行｜統一編號：37567267）」已確認之門市資訊與兩大供應類別，並內建 `@graph` 結構化資料（`LocalBusiness`、`WebSite`、`Article`、`FAQPage`、`BreadcrumbList`）與 v2.2.1 嚴格 SEO 守門員。

## 解壓後 4 步直接推上 GitHub 上線

### 第 1 步：確認 GitHub 倉庫名稱
至 GitHub 登入宏達專屬帳號 **`hongdawbusiness`**，建立**公開（Public）空白倉庫**：
* 倉庫名稱務必填寫：**`hongdawbusiness.github.io`**（不可勾選 Add README 或 .gitignore）。
* 若改用其他帳號或自有網域，請同步修改 `src/site.config.mjs` 的 `siteUrl` 與 `.github/workflows/deploy-astro-seo.yml` 的 `env.SITE_URL`。

### 第 2 步：（強烈建議）對照店內實際貨架微調品項清單
打開 **`src/pages/products.md`**，依宏達崇學路門市實際常備貨架，增刪品類表格中的列（刪除未常態販售品項、補上主力特色品類），完成後將頂部 `lastmod` 更新為當日日期。

### 第 3 步：本機驗證並推送至 GitHub（Windows / macOS / Linux 指令完全統一）
```bash
npm run seo:test          # 1. 跑 11 項 SEO 守門員回歸測試
npm install               # 2. 安裝 Astro 5（請將產生的 package-lock.json 一併提交）
npm run dev               # 3. 瀏覽 http://localhost:4321/ 確認畫面無誤
npm run build             # 4. 編譯靜態網頁至 dist/
npm run seo:audit:prod    # 5. 正式站嚴格稽核（0 錯誤才推上線）

# 首次推送上 GitHub：
git init
git branch -M main
git add .
git commit -m "feat: 上線宏達食品材料行 Astro SEO 網站"
git remote add origin https://github.com/hongdawbusiness/hongdawbusiness.github.io.git
git push -u origin main
```

### 第 4 步：開啟 GitHub Actions 部署來源並提交 GSC
1. 進入 GitHub 倉庫 **`Settings → Pages → Build and deployment → Source`**，切換為 **`GitHub Actions`**。
2. 至 **`Actions`** 分頁確認 7 步驟全部綠燈通過。
3. 實測開啟以下 4 網址：
   * `https://hongdawbusiness.github.io/`
   * `https://hongdawbusiness.github.io/products/`
   * `https://hongdawbusiness.github.io/robots.txt`
   * `https://hongdawbusiness.github.io/sitemap.xml`
4. 至 Google Search Console 驗證 `https://hongdawbusiness.github.io/` 並提交 `sitemap.xml`，同時用 Google 複合式結果測試檢查首頁 `LocalBusiness` 與 `/faq/` `FAQPage`。

## 未來補上傳門市照片與外部商家連結（加分優化）
1. 將崇學路門市外觀實拍圖壓縮為 WebP（150KB 以下）放進 `public/assets/img/storefront.webp`。
2. 在 `src/site.config.mjs` 的 `business.defaultImage` 填入 `'/assets/img/storefront.webp'`；如有官方社群或 Google 商家檔案網址，亦可填入 `business.sameAs` 陣列，母版將自動同步輸出至 Open Graph 與 JSON-LD。
