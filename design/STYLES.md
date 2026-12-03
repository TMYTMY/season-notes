# 視覺風格系統（設計候選 → 全站樣式）

本目錄係 **Career Notes 的視覺語言唯一來源**。任何 agent 改 UI 前，先讀本文，再讀被選中的樣板頁。

## 1. 三個步驟

1. 比較：開 `design/compare.html`（六格 390px 全頁並排），或直接開 `design/style-<key>.html`。六頁內容、數字、文案完全相同，只有顏色、字體、間距、構圖規則不同。
2. 揀一個 key：`a` 維修牆簡報板、`b` 深夜轉播包裝、`c` 車手手帳、`d` 霓虹街機、`e` 藍晒技術圖、`f` 絲網印刷海報。
3. 推上全站：`python3 tools/style_tokens.py <key>` → 產生 `design/tokens.css`；分角色就用 `--as game`／`--as poster`（見 4b）。同時把 `AGENTS.md` 的 Lock 行改成該風格名。

未揀之前，`main` 的視覺仍然係方向 A（見 `AGENTS.md`），`design/style-*.html` 只係候選，唔影響 live。

## 2. 檔案責任

| 檔案 | 角色 | 可以點改 |
|---|---|---|
| `design/style-<key>.html` | 候選樣板頁，每個風格的行內實作 | 只可以改自己那個 key |
| `design/style-<key>.json` | 風格 metadata（名、定位、palette、type、三條規則） | 同上 |
| `design/tokens.css` | **產生檔**：被選中風格的 `:root` token 區塊 | 唔准手改，用 `style_tokens.py` 重生 |
| `design/compare.html` | 三格比較頁 | 由 `tools/style_compare.py` 生成 |
| `tools/style_tokens.py` | 提取＋驗證 30 個必要 token | 只改驗證清單，唔改提取邏輯 |
| `tools/style_compare.py` | 生成比較頁 | 只改版面 |

## 3. Token 合約（30 個必要變數，三個風格共用同一組名稱）

顏色：`--bg`、`--bg-2`、`--panel`、`--panel-2`、`--line`、`--line-2`、`--fg`、`--fg-muted`、`--accent`、`--accent-ink`、`--ok`、`--warn`、`--danger`
字體：`--font-display`、`--font-body`、`--font-num`
形狀：`--radius-card`、`--radius-btn`、`--border-w`
間距：`--space-1` … `--space-6`
字級：`--fs-display`、`--fs-title`、`--fs-body`、`--fs-label`、`--fs-micro`

語義約定（唔係裝飾，係規則）：

- `--accent` 只用於**主行動**（實心按鈕）與玩家自身數值；唔可以用嚟標題、標籤、邊框、toast 全部都用。
- `--ok`／`--warn`／`--danger` 表達風險，**必須**同時有明度差與形狀／符號（●／▲／■／斜紋），唔准只靠紅綠相。
- `--border-w` 預設 1px；用 2px 以上就要有理由（例如選中狀態）。
- 全部頁面顏色同尺寸只可以經這些變數或由它們 `calc()` 推導；頁面內散落硬編 hex 視為缺陷。

## 4. 六個候選

| key | 名稱 | 定位 | 底色 | 強調色 | 標題字體 | 構圖規則 |
|---|---|---|---|---|---|---|
| a | 維修牆簡報板 Pit-wall Editorial | 玩家坐在維修牆前讀數據下判斷，每張卡係一頁賽前簡報 | `#0c1424` midnight navy | `#f0be4d` 琥珀金 | 系統無襯線真粗體 | 像素舞台＝簡報頂部現場照（細白邊、內部 1px 分隔），資料用左右兩欄小表 |
| b | 深夜轉播包裝 Broadcast Graphics | 每個決定係一段直播，像素場景係現場訊號 | `#081326` 深海藍 | `#3bc9f6` 冷青 | 窄體大寫拉丁＋中文粗體緊排 | 16:9 訊號框＋下三分之一資訊條；選項做成無線電頻道單行（序號＋成功率） |
| c | 車手手帳 Paddock Notebook | 少年車手七年的筆記本與剪報 | `#f4f1e8` 暖紙 | `#d8e468` 螢光黃綠 | 系統襯線 | 單欄闊留白、虛線分隔筆記條目；深色像素相片係全頁唯一深色方塊 |
| d | 霓虹街機 Neon Arcade | 凌晨街頭手掣面板＋CRT 監看器 | `#08070d` 近黑 | `#ff45a2` 洋紅／`#2ef2ff` 電光青 | 等寬粗體大寫 | 斜切角面板、CRT 框、街機選單（游標＋風險格） |
| e | 藍晒技術圖 Blueprint | 車房牆上的工程圖紙，讀尺寸料號落決定 | `#1d3f6e` 晒圖藍 | 米白線稿／朱紅印章 | 等寬大寫 | 極淡方格網、現場照＋`FIG. 1` 圖說、零件表選項、簽核表報告 |
| f | 絲網印刷海報 Screen-print | 兩色粗字大色塊的賽事海報 | 米白紙 `#efe7d6` | 深墨黑／橙紅 | 極粗緊排中文 | 塊面式版面、粗分隔線、實心／空心／斜紋風險階、巨型評級字母 |

每個風格的完整 palette、type stack 同三條核心規則寫在 `design/style-<key>.json`，值以該檔為準。

## 4b. 已定組合：e（遊戲）＋ f（海報）

2026-12-03 負責人決定兩個方向都保留，按**版面角色**分工，唔係二選一：

| 版面 | 風格 | token 檔 | 理由 |
|---|---|---|---|
| `career.html` 全部遊戲畫面（intro／分配／決策卡／賽道／章節報告） | e 藍晒技術圖 | `design/tokens-game.css` | 高資訊密度、要讀數字同情境，工程文件語言最襯 |
| `index.html` 主頁 hub（成就牆、技能店、封面） | f 絲網印刷海報 | `design/tokens-poster.css` | 瀏覽同炫耀成就為主，海報語言最搶眼 |
| 任何未來的宣傳頁／單頁分享 | f | `design/tokens-poster.css` | 同上 |

規則：

1. **一頁只可以用一套 token。** 跨頁出現兩種風格係設計意圖（工作文件 vs 海報），同頁混用即係違規。
2. 產生方式：`python3 tools/style_tokens.py e --as game`、`python3 tools/style_tokens.py f --as poster`。手改 token 檔一律當缺陷。
3. 兩套 token 都係 30 個同名變數，所以元件 CSS 可以共用；換頁只換 token 檔，唔換結構。
4. `AGENTS.md` 的 Lock 行改成兩行：`Visual direction — game: e (blueprint); hub: f (screen-print)`。
5. 逐步套用：先改 token 引入，再逐段把硬編顏色換成變數；每段跑 `tools/play_test.py`，全部完成再跑
   `tools/card_audit.py`、`tools/run_fixtures.py`、`tools/race_engine_test.py`，最後上 live 對 sha。

## 5. 全站硬規則（任何風格都適用）

1. 390px 下 `document.documentElement.scrollWidth` 必須等於 390，唔准橫向捲。
2. 所有可點元素 ≥44px 高。
3. 文字對比 ≥4.5:1（大字 ≥3:1）；邊框、分隔線等非文字元件 ≥3:1。
4. 正文 ≥14px、標籤 ≥13px、micro ≥12px；關鍵數字唔准用 12px 以下。
5. 風險狀態唔准只靠色相；要符號、形狀或斜紋。
6. 像素舞台整數倍放大（canvas 160×90，CSS 320px＝2×），唔准 2.25× 之類非整數。
7. 零外部請求：唔准 Google Fonts、CDN、遠端圖片；單檔離線可開。
8. 中文唔准用 `letter-spacing`（只可以用在拉丁字母）。
9. 不可點的 chip／徽章／資料框**唔准**用同按鈕一樣的實心框造型；停用狀態要寫原因。
10. 唔准出現真實車隊、車手、賽道、機構名；頁面標題保持中性。
11. 主行動排第一、次行動（回主頁）排後面，唔可以倒置。
12. 文案：玩家可見文字係繁體中文書面語；數字用千位分隔。

## 6. 套用到 `career.html` 的步驟（揀完風格才做）

1. `python3 tools/style_tokens.py <key>`，確認 30 個 token 齊。
2. 把 `career.html` 第 9–14 行的舊 `:root` 換成 `design/tokens.css` 的內容；刪掉第 88 行起像素風 override 段內重複定義的 `--px-*` 變數（`--gold`／`--px-amber` 同值重複係現存缺陷）。
3. 逐段把硬編 hex 換成變數；`grep -nE "#[0-9a-fA-F]{3,6}" career.html` 之後，每個剩下的 hex 都要係在 `:root` 以內。
4. 修改唔可以一次過重寫整個檔：每次只改一段，跑一次 `tools/play_test.py`，綠燈才繼續。
5. 全部段落改完，跑第 7 節四條命令，再上 live 驗 sha。

## 7. 驗證（每次交貨前）

```bash
cd /opt/data/work/season-notes
python3 tools/style_tokens.py <key> --check                       # token 齊全
python3 tools/style_compare.py                                    # 比較頁可重建
PLAYWRIGHT_CHROME_PATH=/opt/data/.agent-browser/browsers/chrome-151.0.7922.71/chrome \
  /opt/data/.venv/bin/python tools/style_audit.py --all                # 六頁硬規則逐頁驗
PLAYWRIGHT_CHROME_PATH=/opt/data/.agent-browser/browsers/chrome-151.0.7922.71/chrome \
  /opt/data/.venv/bin/python tools/play_test.py --door f4 --seed 11   # 實跑一局＋390px＋44px
PLAYWRIGHT_CHROME_PATH=… python3 tools/card_audit.py --file career.html
```

`tools/style_audit.py` 就係這條的執行版：390 無溢出、零 http 請求、canvas 整數 ≥2×、可點區域 ≥44px、文字對比 ≥4.5:1（大字 ≥3:1）、無 pageerror，全部逐頁印出數字；任何一項肥佬 exit 1。改任何樣板頁之後跑一次，唔准靠肉眼睇圖落結論。

## 8. 禁止

- 唔准自創第七個風格；要新方向就先加 `design/style-<newkey>.html` 並在本文登記，再交負責人揀。
- 唔准手改 `design/tokens.css`；唔准在頁面內繞過 token 寫死顏色。
- 唔准同時推兩個風格上 `main`；`AGENTS.md` 的 Lock 行只可以指向一個 key。
- 唔准為咗令檢查變綠而放寬上面第 5 節任何一條。
