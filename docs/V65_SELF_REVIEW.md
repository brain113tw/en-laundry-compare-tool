# v6.5 自我審查

範圍：新增對比工作區右側「09 點陣圖轉向量圖（PNG/JPG → SVG）」。只在本機分支 feat/v65-vectorize，未推送、未上線。沒有第二位審查者，以下是自行審查。

## 測試
- 基準（47ebc1d）：既有七組 495 項全過（compare 64、features 106、toolbox 125、release 43、heic 59、v63 56、callout 42）。
- 修改後：既有七組 495 項全過；新增 tests/check_vector.py 46 項全過（Chromium 桌面）、46 項全過（Chromium 390 手機模擬）、45 項全過（WebKit 桌面）、46 項全過（WebKit iPhone 13 尺寸與觸控模擬）。WebKit 不跑 file:// 那一項。
- 既有測試只改了一處：check_callout.py 的版本檢查由 v6.4 改成 v6.5。

## 審查確認
- 把新增的面板、樣式、兩段腳本拿掉並還原版本字樣與 CSP 後，index.html 與 47ebc1d 逐字相同：既有程式沒有被改動。
- 既有 localStorage 鍵與格式沒動；新面板只用新鍵 en_compare_vec_v1。
- CSP 仍只允許雜湊內嵌腳本，connect-src 'none' 不變；Worker 由同站 vendor 載入。
- 拖入或貼到新面板的檔案不會同時加進對比照片清單；在面板外貼上仍照舊加入照片清單。
- 下載的 SVG 只含 svg 與 path 元素，沒有 script 或外部參照。

## 過程中發現並修正
- 新腳本結尾標籤寫錯，腳本沒執行；已修正並重算 CSP。
- Worker 沒送出工作；已補上 postMessage。
- 逾時或被中止的舊 Worker 可能影響下一次轉檔；逾時只停止自己的 Worker，已結束的工作忽略之後的 Worker 事件。
- 雜訊照片在高細節下 SVG 可達 40 MB 以上，顯示預覽時畫面停頓約 4 到 5 秒；改成超過 8 MB 不顯示預覽，仍可下載。

## 風險與限制
- 沒有在真實 iPhone、真實 Safari 上測過；WebKit 是 Linux 版 Playwright WebKit 27.2。
- iPhone 下載 SVG 時，Safari 可能直接開啟檔案而不是存檔，需要使用者自行儲存。
- 去背只去掉和圖片邊緣相連、顏色接近邊緣底色的區域；底色不均或漸層背景去不乾淨。
- 以 file:// 直接開啟時，Chromium 不允許啟動 Worker，改在頁面內轉檔，轉大圖時畫面可能短暫停頓。
- 一般照片轉出來的 SVG 很大，也不像照片，說明文字已提醒。
