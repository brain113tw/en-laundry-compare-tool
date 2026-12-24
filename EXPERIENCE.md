# EXPERIENCE

### 2026-12-24 v6.5 點陣圖轉向量圖（新增功能）
Situation: 在對比圖工具（單一 HTML、CSP 只允許雜湊過的內嵌腳本、connect-src 'none'、worker-src 'self'）新增 PNG/JPG 轉 SVG 面板。
What failed at baseline: 基準 495 項全過，但沒有轉向量功能。開發中遇到：新內嵌腳本的結尾標籤被寫成 <\/script>，CSP 重算工具找不到它，腳本沒執行；Worker 建好卻忘了 postMessage，畫面一直停在「轉換中」；測試的等待函式在換圖後立刻看到上一張的結果，誤判大圖沒有縮小。
What fixed it (with evidence): 描圖放在 vendor/vector-worker.js（worker-src 'self' 允許同站 Worker），同一份 imagetracerjs 也內嵌在頁面，file:// 無法啟動 Worker 時改在頁面內轉。修正後 Chromium、WebKit、WebKit iPhone 尺寸模擬的新測試全過，既有 495 項全過。
What didn't help: 用 wait_for_function 等結果——頁面 CSP 不允許 unsafe-eval，Playwright 的字串等待會被擋；改用輪詢 evaluate。
Rule for next time: 改完 index.html 先確認每個 <script> 都有對應的 CSP 雜湊、頁面上的新全域函式存在，再用輪詢檢查非同步結果。
