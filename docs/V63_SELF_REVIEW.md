# v6.3 自我審查（未使用 Codex；額度用完，2026-12-19 後可補跑）

審查日期：2026-12-15。範圍：index.html 的 v6.3 變更（第三個內嵌腳本，加上 renderCanvas 兩處、預設值與介面文字）、sw.js、manifest.webmanifest、CSP。

## 測試證據
- 改動前基準：既有五組 397 項全過（compare 64、features 106、toolbox 125、release 43、heic 59）。
- 改動後：同樣五組 397 項全過；另新增 tests/check_v63.py 56 項全過。
- 唯一動到的既有測試：check_heic.py 釘死主頁 CSP，改為允許 worker-src 'self' 與 manifest-src 'self'，並在它的假網站放入 sw.js／manifest（一般部署本來就會有）。

## 逐項風險
| 項目 | 風險 | 處理 |
|---|---|---|
| 預設標籤改中文 | 舊資料誤改 | 只改 defaults；舊設定檔、慣用版型、專案檔各自帶文字，測試 old.json 與舊版型仍可載入 |
| 新設定欄位（matchLight、showQR、qrUrl、qrCorner、qrSize） | 舊版開新專案檔 | 舊版遇到未知欄位只提示「已略過」，不會拒絕；欄位缺少時用預設值 |
| 自動對齊 | 背景雜亂時不準 | 找不到主體就說明並不動；可上一步；有旋轉時拒絕 |
| 光線一致 | 被拿來美化洗後 | 預設關、不被記住、幅度限制 ±20%、說明文字寫明不要用來讓洗後看起來比實際乾淨；Safari 18 前無 canvas filter，按鈕停用並說明 |
| QR | 內容被改成惡意網址 | 只接受 http(s)、上限 60 字元；以 OpenCV 實際掃描 4 種長度的網址與成品圖，皆正確 |
| 貼上照片 | 在輸入框打字時被搶走 | 輸入框與 contenteditable 不攔截，純文字貼上不攔截（測試） |
| 記住設定 | 壞資料、隱私 | 載入時走 sanitizeConfig；壞資料忽略（測試）；標題與日期不存；可關閉並刪除 |
| PWA／Service Worker | 舊檔卡住、CSP 放寬 | 網路優先、離線才用快取；CSP 只多 manifest-src／worker-src 'self'，腳本仍限雜湊；本機 file:// 不註冊 |
| drawPreview 外掛 | 與既有重繪衝突 | 只在其後加提示與滑桿重繪，例外被吞掉不影響主流程；全部既有測試通過 |
| 手機版面 | 桌機受影響 | 規則限於 max-width:820px；桌機截圖與測試無差異 |

## 已知限制（沒做、或做得有限）
- 沒有 AI 去背／污漬標示：需額外數十 MB 模型，與單檔離線與 CSP（connect-src 'none'）設計衝突。
- 自動對齊只做平移與縮放，不做旋轉、透視；兩張拍攝角度差很多時仍需手動。
- 沒有在真實手機、Safari、Firefox 上測過；Web Share 以模擬方式測（呼叫參數與檔案格式）。
- 既有介面仍有「最多」「最長邊」等字樣（工具箱的既有用語，測試依賴），本版沒有改動。
