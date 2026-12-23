import { defineConfig } from 'astro/config';
import { siteConfig } from './src/site.config.mjs';

export default defineConfig({
  site: siteConfig.siteUrl,
  // 鎖定全站統一尾隨斜線 / 與目錄型輸出（dist/slug/index.html），杜絕 .html 重複網址
  trailingSlash: 'always',
  build: {
    format: 'directory',
  },
});
