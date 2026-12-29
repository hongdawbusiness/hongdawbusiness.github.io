// ============================================================================
// 宏達食品材料行（宏達商行）— 全站單一事實來源設定檔（v2.4）
// 若未來改綁獨立自有網域，只需同步修改此處 siteUrl 與 .github/workflows/deploy-astro-seo.yml
// ============================================================================
const env = globalThis.process?.env ?? {};

export const siteConfig = {analytics: {
    ga4MeasurementId: 'G-3ZKPWB7XSL',
  },
  // 正式網站根網址（結尾不可加斜線 /；CI 部署時優先讀取 env.SITE_URL）
  siteUrl: (env.SITE_URL || 'https://hongdawbusiness.github.io').replace(/\/+$/, ''),

  // 樣式表快取版本號（每次更動 style.css 時遞增，強制瀏覽器與 CDN 載入新版樣式）
  cssVersion: '20261226',

  // Sitemap 模式：1–20 頁維持 'A'（單檔 sitemap.xml）；50 頁以上再切 'B'
  sitemapMode: (env.SITEMAP_MODE || 'A').toUpperCase(),

  siteName: '宏達食品材料行',
  alternateName: '宏達商行',
  authorName: '宏達食品材料行（宏達商行）',
  defaultDescription:
    '宏達食品材料行（統編37567267）位於臺南東區崇學路170號，專營食品材料與免洗批發；週日公休、僅收現金、可開統一發票，電話06-2902612。',

  // 門市結構化實體資料（100% 同步輸出至 LocalBusiness JSON-LD）
  business: {
    name: '宏達食品材料行',
    alternateName: '宏達商行',
    taxID: '37567267',
    telephoneDisplay: '06-2902612',
    telephoneIntl: '+886-6-290-2612',
    telephoneHref: 'tel:+88662902612',
    paymentAccepted: 'Cash',
    currenciesAccepted: 'TWD',
    priceRange: '$',
    areaServed: '臺南市',
    address: {
      postalCode: '701',
      addressLocality: '臺南市',
      streetAddress: '東區崇信里崇學路170號',
      addressCountry: 'TW',
      fullDisplay: '701 臺南市東區崇信里崇學路 170 號',
    },
    geo: {
      latitude: 22.981569,
      longitude: 120.224997,
      mapsUrl: 'https://www.google.com/maps/search/?api=1&query=22.981569,120.224997',
    },
    openingHoursSpecification: [
      {
        '@type': 'OpeningHoursSpecification',
        dayOfWeek: ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'],
        opens: '07:30',
        closes: '19:00',
      },
      {
        '@type': 'OpeningHoursSpecification',
        dayOfWeek: ['Saturday'],
        opens: '09:00',
        closes: '17:00',
      },
    ],
    // 單頁預設社群分享圖（1200x675 WebP）
    defaultImage: '/assets/images/hongda-storefront-chongxue.webp',
    // LocalBusiness 多圖陣列（首頁與位置頁共用相同 #localbusiness 實體圖集，避免單頁衝突）
    images: [
      '/assets/images/hongda-storefront-chongxue.webp',
      '/assets/images/hongda-store-interior-bright.webp',
    ],
    // 若日後有官方 Facebook、LINE 官方帳號或 Google 商家短網址，可填入此陣列做 sameAs 實體互證
    sameAs: ['https://findbiz.nat.gov.tw/fts/business/37567267/12100000000009127667'],
  },

  // 全站主導覽與文末延伸閱讀清冊（皆為扁平斜線路徑，杜絕孤兒頁與斷鏈）
  navPages: [
    { href: '/', label: '首頁與門市資訊' },
    { href: '/products/', label: '品項分類與採購' },
    { href: '/location/', label: '地址與營業時間' },
    { href: '/faq/', label: '常見問題 FAQ' },
  ],
};
