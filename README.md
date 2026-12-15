# 沂恩對比圖管理器 & 圖片工具箱 v6.4

**單張修整、洗前洗後對比、勾選批次輸出。照片在瀏覽器處理，不需要 Python、後端或外部 API。**

[線上入口](https://brain113tw.github.io/en-laundry-compare-tool/) · [沂恩精緻洗衣坊](https://www.laundry.com.tw/) · [GitHub / Star](https://github.com/brain113tw/en-laundry-compare-tool)

需要客製化工具或網站？歡迎聯絡 [brain113tw](https://github.com/brain113tw)。

![工具箱操作介面（合成示意素材，非客戶照片）](docs/screenshots/toolbox.webp)

## v6.4 新增：圈出污漬放大（自己圈，自動放大）

在對比工作區右側「08 圈出污漬放大」按「開始圈選污漬」，再到洗前或洗後的照片上按住拖曳，圈出污漬（手機用手指，電腦用滑鼠）。工具會在角落放一個放大圖，原位畫一個圈，並用同色虛線連起來。洗前的圈是橘色，洗後是藍色。

- 每張照片可以圈 1 到 3 個；第 4 個會被拒絕並提示先刪除。
- 放大倍率可調 2 到 4 倍（相對於原位圈起來的大小）；放大圖位置可選右下、左下、右上、左上。
- 放大圖下方可顯示小標籤，例如「洗前1・放大」，文字可改（上限 12 字）。
- 清單中可逐一刪除，也可「清除全部放大圈」；「上一步」可以復原。
- 放大圖會出現在預覽、單張輸出與批次輸出，WEBP / PNG / SVG 都一樣。
- 圈選的位置跟著照片走：移動、縮放、旋轉照片時，圈也跟著移動。交換洗前 / 洗後時，放大圈跟著照片走；某一側換成別張照片時，該側的放大圈會清除。
- 放大圈會存在專案檔與批次組合中；舊的專案檔沒有放大圈，照常開啟。
- 完全在本機處理，不用下載任何東西，也不會自動判斷污漬位置。

## v6.3 新增功能

| 功能 | 做什麼 | 注意 |
|---|---|---|
| 洗前 / 洗後 中文標籤 | 預設標籤改成「洗前」「洗後」；另有「清洗前 / 清洗後」「BEFORE / AFTER」一鍵切換。介面上殘留的英文標題也改成中文。 | 舊的慣用版型、設定檔、專案檔保留各自存的文字，不會被改掉。 |
| 貼上照片 | 在 LINE、螢幕截圖或檔案總管複製圖片後，在頁面按 Ctrl+V（Mac 為 Cmd+V）直接加入；工具箱開著時也可以。 | 在輸入框打字時按 Ctrl+V 仍是貼文字。 |
| 自動對齊主體 | 找出兩張照片的主體，調成相近大小並置中，不用再一張張拖。 | 背景越單純越準；找不到主體會說明原因，可按「上一步」。有旋轉角度時請先「重設」。 |
| 拍攝光線提示與一致 | 兩張照片整體亮度差很多時，預覽下方會提醒；可勾選「拍攝光線一致」把兩張拉到相近（約 ±20%）。 | 只用來抵消拍攝光線不同，不要拿來讓洗後看起來比實際乾淨；預設關閉，也不會被記住。 |
| 店家 QR | 在成品角落加上 QR（預設 https://www.laundry.com.tw/），可改網址、位置、大小；預覽、單張與批次都會出現。 | QR 在本機產生，不連網。會蓋住照片一角，請選不影響主體的角落；輸出後建議用手機掃一次。 |
| 滑桿對比 | 新分頁，左右拖曳分界線直接給客人看洗前與洗後。 | 只是檢視，不影響輸出圖。 |
| 複製圖片 / 分享 | 「複製成品圖片」可直接貼到 LINE、FB；手機上「分享到 LINE / IG / FB…」會開啟系統分享選單。 | 分享用 JPG；瀏覽器不支援時按鈕會隱藏或提示改用下載。 |
| 標題與貼文文案 | 選品項與處理方式，一鍵填入標題並產生可複製的貼文文案。 | 文案由本機範本組成，請依實際案例修改。 |
| 依順序兩兩配對 | 手機連拍的 IMG_0001、IMG_0002…，第 1 張當洗前、第 2 張當洗後，一次建立多組批次。 | 建立前會先詢問；請到「批次」確認有沒有放反。 |
| 記住上次的設定 | 畫布、標籤、店名、QR 等設定下次開啟自動套用；可關閉，也有「還原為預設設定」。 | 只存在這台電腦的瀏覽器；標題、日期、光線一致不記。 |
| 手機版面 | 預覽放到最上面，按鈕改成大一點的三欄。 | |
| 安裝成 App（PWA） | 從 GitHub Pages 網址開啟時，Chrome / Edge / Safari 可「加入主畫面 / 安裝」，沒有網路也能開。 | 直接開本機 HTML 檔不受影響；離線快取採「有網路先抓新版」，更新不會被舊檔卡住。 |

不含 AI 模型：全部在瀏覽器內用一般演算法完成，不需要金鑰、不花錢、不傳照片。AI 去背、污漬放大標示需要額外下載數十 MB 的模型，與「單檔離線」的設計衝突，這版沒有做。

## 立即開始

解壓縮後，用 Chrome 或 Edge 開 `index.html`。不需要執行 BAT、安裝 Python、架設 localhost 或登入帳號。

開啟後保留原有對比工作區。按頂部 **「圖片工具箱・單張 / 批次」** 進入新的全畫面工具箱。單檔 `en_compare_manager_v6_2_toolbox.html` 與 `index.html` 的程式內容相同；二擇一即可。要在 Chrome、Edge 加入 iPhone 的 HEIC 照片，`vendor` 資料夾必須和這個 HTML 放在一起；其他功能只需要 HTML 本身。

完整說明：[使用手冊](docs/USER_GUIDE.md) · [可列印 HTML](docs/USER_GUIDE.html) · [更新到 GitHub](docs/DEPLOYMENT.md)

## 本版重點

| 功能 | v6.2 行為 |
|---|---|
| 左側工具列 | 尺寸壓縮、裁切、旋轉、一般加強、浮水印、隱私遮蔽、標記圖卡、批次輸出、慣用版型。只顯示目前工具設定，避免擠在一長串面板。 |
| 指定照片批次 | 點縮圖是編輯；勾選框才會納入 ZIP。可勾選搜尋結果，不會預設輸出全部照片。 |
| 每張獨立編輯 | 裁切、遮蔽、標記和通用設定分別保留在各張照片；切換照片不會遺失，關閉分頁則不保留。 |
| 常用工具箱版型 | 可命名儲存 12 組、套用、覆寫、刪除、匯出及匯入 JSON。與舊對比版型分開。 |
| 成品與原圖選區 | 裁切 / 遮蔽顯示原圖選區，明確標示「不是輸出」；按「看成品」檢查實際構圖。 |
| 拖曳與控制點 | 裁切框與遮蔽框可移動、拉四角；文字和 Logo 可移動、拉右下角縮放。 |
| 比例與旋轉 | 不再把任意比例硬拉伸。支援等比最長邊、百分比、固定畫布的完整保留或填滿裁切。90° 旋轉會正確交換長寬。 |
| 資料處理 | 基於 v5.9 安全補強的比較工具整合，保留 CSP 腳本雜湊、JSON 驗證、檔頭與容量檢查。 |
| 專案檔 | 「儲存專案檔」把原始照片與全部編輯存成一個 `.enproj` 檔，「開啟專案檔」即可接續：洗前／洗後指定、畫布與文字設定、位置縮放旋轉、批次組合、工具箱每張的裁切／遮蔽／標記、批次勾選、Logo，以及輸出檔名、批次格式與工具箱的檔名前綴。開啟時逐項驗證，不合格整份拒絕；照片先解碼成功才會取代目前內容。也可以把單一個 `.enproj` 檔拖進照片清單開啟。 |
| HEIC 照片 | iPhone 的 `.heic`／`.heif` 可以直接加入。Safari 17 以上由瀏覽器解碼；Chrome、Edge 改用隨附的解碼元件（`vendor` 資料夾），每張約 1 秒到數秒。直拍的照片會轉正，Display P3 的顏色會換算成 sRGB；專案檔保存的仍是原始 HEIC。 |
| 未儲存提醒 | 還有沒輸出、也沒存成專案檔的工作時，關閉或重新整理分頁會先詢問。每一份工作各自計算：對比圖在輸出後、批次組合在成功輸出 ZIP 後、工具箱的照片在輸出該張後視為完成，之後再修改會重新提醒。只是加入照片、切換照片或勾選不會觸發。 |
| 觸控 | 對比畫布支援單指拖曳、雙指捏合縮放（以兩指中點為中心）。放開一指後可用留下的那一指繼續拖曳，放回第二指可繼續縮放。 |
| 對比工作區照片 | 洗前／洗後各自可輸入旋轉角度或按 ↶↷ 轉 90°，版面會依旋轉後的長寬重新配置；照片清單每張可單獨「移除」（不刪原始檔），相關的對比指定與批次組合一併移除；按「上一步」可整張復原，連同工具箱的裁切／遮蔽／標記。 |

## 工具箱工作流程

1. **加入照片**，或把照片／資料夾拖進工具箱。
2. **點左側縮圖**，選擇要編輯的照片。勾選框是批次選取，與目前編輯照片不同。
3. 設定尺寸，裁切、轉正、遮蔽私密資訊，或加入文字 / Logo。
4. 按 **看成品**；需要知道容量時按 **計算目前格式容量**。
5. 單張按 **輸出目前單張**；多張先勾選，再到 **批次輸出 → 輸出勾選照片 → ZIP**。

### 批次的重要差異

v6.2 **不會忽略各張已設定的遮蔽**。批次依每張自己的尺寸、格式、裁切、遮蔽和標記輸出。

需要統一尺寸或浮水印時，先調好一張，勾選其他照片，再按 **將目前通用設定套到勾選照片**。該動作保留各張裁切、遮蔽和標記，不把第一張的局部選區硬套到不同照片。

ZIP 包含輸出圖片與 `export_report.json`。報告列出各圖的來源路徑、尺寸、位元組數、遮蔽數、成功／失敗與警告原文。輸出順序與照片清單相同；不同資料夾的同名照片會在檔名加上資料夾名稱，其餘重名才加編號。原始照片不會被覆寫。

## 輸出格式與容量

圖片工具箱支援 **WEBP / PNG / JPG**；原有對比工作區仍支援 **WEBP / PNG / SVG**。SVG 是完成圖的內嵌 PNG 包裝，不是可拆解向量稿。瀏覽器無法輸出 WEBP 時（例如 Safari），工具箱預設改用 JPG，對比工作區的批次格式改用 PNG，並在畫面上註明。

JPG / WEBP 支援品質 40–100 與目標容量。目標為 0 時不做容量搜尋；無法達成時會提示超標，維持指定尺寸，不偷偷縮小。PNG 不套用有損品質／目標容量；JPG 的透明區會填入選擇的背景色。

檔案由瀏覽器下載，不會自動寫入舊 BAT 工具的 `output` 資料夾。

## 隱私遮蔽

![遮蔽選區介面](docs/screenshots/privacy.webp)

提供實色、馬賽克與模糊。**姓名、電話、地址等敏感文字優先使用全不透明實色遮蔽**；模糊或馬賽克不是保證無法辨識的匿名化。

新畫或新增的遮蔽框不會自動選取：「遮蔽方式」與「強度」平常設定的是下一個框，在照片上點一下已有的框才會改它，面板會寫明目前調整的對象。馬賽克與模糊都畫在不透明底色上，透明背景的圖片（去背圖、貼圖）不會從遮蔽區透出原本的像素；又高又窄的圖（例如長截圖）輸出時，遮蔽不會比編輯畫面上看到的更細。輸出尺寸超過限制時，裁切與遮蔽頁仍顯示原圖並可照常編輯，成品預覽會改顯示提示，不會停在舊畫面。

模糊遮蔽與亮度／對比／飽和度調整依賴瀏覽器的 canvas filter；不支援的瀏覽器（例如 Safari 18 之前）會自動改用縮放模糊，調色滑桿則停用並在提示與輸出警告中註明，不會無聲輸出未遮蔽的照片。

請在「看成品」檢查所有個資區域，再輸出、放大檢視輸出檔後分享。切到「查看原圖」只供編輯檢查，不會移除輸出中的遮蔽。

## 慣用版型與備份

工具箱「慣用版型」儲存通用設定：尺寸、轉檔、品質、一般加強、文字與 Logo 位置。不儲存照片、Logo 圖檔、旋轉與鏡像、裁切、隱私遮蔽或標記；套用版型不會改變照片的旋轉。每張照片各自決定是否顯示 Logo；6.2.1 之前儲存的版型若帶有「顯示 Logo」，載入後會改為不顯示，需要時請在照片上勾選。Logo 每次重新開啟後需再選檔（專案檔會連同 Logo 一併保存）。

舊對比版型仍在原工作區，沿用原本的儲存鍵與 JSON 匯入方式。兩種版型不能混著匯入。

瀏覽器儲存不可用時，程式會提示「僅暫存分頁」，而不是假裝已永久保存。直接開本機 HTML 的儲存行為可能因瀏覽器或檔案位置不同而變化；請定期匯出 JSON，尤其在換電腦、更名、清除網站資料或更新前。

## 沿用的對比功能

洗前／洗後指定、拖曳照片、滾輪縮放、中間分隔比例、標題與店名、可拖曳橫條、文字旋轉與鎖定、慣用版型、批次案例，以及 FB / IG 不同比例預覽均保留。

社群預覽僅為幾何比例模擬，不是平台官方預覽，也不保證所有貼文版位相同。發布前請再確認平台實際結果。

## 本版沒有的功能

沒有後端、AI 放大、AI 自動去背、HTML / 網址轉圖片或自動辨識個資。一般銳利化不是 AI 修復。這版的標記圖卡使用文字、箭頭、矩形及圈選；沒有自動產生迷因內容或多頁排版。

本工具不會自動儲存。照片、Logo、裁切及遮蔽工作內容在分頁關閉／重新整理後不保留；要保留進度請按「儲存專案檔」。專案檔內含原始照片，請當成客戶資料保管，不要放進公開 repo。

## iPhone 的 HEIC 照片

HEIC／HEIF 在 Safari 17 以上由瀏覽器自己解碼。其他瀏覽器使用隨附的解碼元件 `vendor/heic-decoder.html`，內含未修改的 libheif-js 1.23.5（LGPL-3.0，見 [第三方元件聲明](vendor/THIRD_PARTY_NOTICES.md)）。這是本專案唯一的第三方程式碼，只在加入 HEIC 而瀏覽器無法顯示時才載入，並且關在沙箱框架裡執行：每張照片各用一個全新的解碼器，它拿得到的只有那一張照片的位元組，沒有網路，也碰不到工具本身、瀏覽器儲存空間或其他檔案。這條路徑在 Chrome／Edge 的核心（Chromium）實測過；Firefox 與 17 之前的 Safari 沒有實測。

只複製單一個 HTML、沒有 `vendor` 資料夾時，HEIC 會被略過並提示把資料夾放回去；放好後再加入一次即可，不必重新整理。其他格式不受影響。解碼後的方向依檔案內的旋轉資訊轉正。Display P3（iPhone 的預設色域）會換算成 sRGB；其他色彩描述檔不換算，操作紀錄會註明。HDR 增益圖、深度圖與同一檔案內的其他張不會使用。

一次載入的照片合計上限是 1.2 億像素；記憶體 8 GB 以上、以滑鼠或觸控板操作的電腦使用 Chrome 或 Edge 時是 2.4 億像素，大約 19 張 1200 萬像素或 9 張 2400 萬像素的照片。超過的照片會立刻略過並請你分批，不會先花時間解碼。

## 測試與安全範圍

本次比較工作區、工具箱、追加案例、新功能（專案檔、觸控縮放、未儲存提醒）與 HEIC 解碼合計 **365 項限定檢查通過**。包含真實圖片編碼、尺寸與位元組數、ZIP CRC、裁切／旋轉／遮蔽座標、指標拖曳、JSON 驗證與 CSP，以及 HEIC 解碼後的顏色、方向與沙箱隔離。

測試在 Linux Chromium / Playwright 執行：多數測試組以 `page.set_content` 載入，HEIC 測試組則實際從本機資料夾（`file://`）與本機網頁伺服器開啟。沒有在使用者的 Windows、Safari、Firefox、實體手機或平板上驗證，也沒有驗證原生檔案拖曳、作業系統另存新檔視窗或 GitHub Pages 線上部署；也未完成跨次開啟的瀏覽器持久儲存端到端測試。這不是零漏洞保證或外部安全認證。

詳見 [測試紀錄](docs/TEST_RESULTS.md)、[測試資料](tests/results.json) 與 [安全回報政策](SECURITY.md)。

## 維護者須知

程式採內嵌 JavaScript 雜湊 CSP。修改任一 `<script>` 內容後，需重算雜湊，否則腳本會被拒絕執行。可執行 `python tools/update_csp.py` 更新本版兩個入口；此命令是維護用途，一般使用者不需要 Python。

`vendor/heic-decoder.html` 由 `node tools/build_heic_decoder.mjs` 產生，內容是未修改的 libheif-js 與 `tools/heic_decoder_glue.js`。修改後者需要重新產生；`node tools/build_heic_decoder.mjs --check` 會核對元件的 SHA-256 與頁面內容。更新 GitHub 時 `vendor` 資料夾要一起上傳。

請勿上傳客戶照片、電話、地址、訂單、API Token、密碼、私鑰或資料庫備份。除了 HEIC 的備用解碼元件，程式依賴瀏覽器本身的圖片解碼功能，請維持瀏覽器更新。

技術參考：[Canvas 輸出](https://developer.mozilla.org/en-US/docs/Web/API/HTMLCanvasElement/toBlob) · [localStorage 行為](https://developer.mozilla.org/en-US/docs/Web/API/Window/localStorage) · [Pointer Capture](https://developer.mozilla.org/en-US/docs/Web/API/Element/setPointerCapture)

## 授權

本專案作者自己的程式與文件以 [MIT License](LICENSE) 授權（Copyright © 2026 Chiang Chiawei）。`vendor/` 裡的第三方元件維持各自原有授權，不會因為這份 MIT 而改授權；其中 libheif-js 為 LGPL-3.0，全文見 [vendor/LICENSE-libheif-js.txt](vendor/LICENSE-libheif-js.txt)，說明見 [第三方元件聲明](vendor/THIRD_PARTY_NOTICES.md)。

---

> 希望這個工具能幫助相關產業的各位節省時間，把省下的時間留給家人，也留給自己喜歡的事情。

沂恩精緻洗衣坊 · 歡迎在 GitHub 專案按下 ⭐ Star。

## English

A browser-only before/after photo tool and image toolbox for a laundry shop. Photos stay in the browser: no Python app, no backend, and no external API.

**Live demo:** [brain113tw.github.io/en-laundry-compare-tool](https://brain113tw.github.io/en-laundry-compare-tool/)

**Features**

- Before/after compare, titles, and Facebook / Instagram ratio previews
- Toolbox for one photo or a checked batch: resize, crop, rotate, watermark, privacy mask, marks, and ZIP export
- iPhone HEIC in Chrome and Edge through a sandboxed decoder in `vendor/`; Safari 17 and later uses the browser
- Save and reopen a project file, with a warning when work has not been exported yet

**Run locally**

Open `index.html` in Chrome or Edge. Nothing to install, and no local server. Keep the `vendor/` folder next to the HTML to add HEIC photos in Chrome or Edge.

Code and docs by Chiang Chiawei are under the [MIT License](LICENSE) (2026). Components in `vendor/` keep their own licenses; libheif-js is LGPL-3.0.

Need a custom tool or website? Get in touch: [brain113tw](https://github.com/brain113tw).
