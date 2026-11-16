# CarsonVoice BETA

獨立 PTT + 本機 Whisper，辨識固定句式後寫入 `Carson QOL/CarsonVoice.cmd`，由 CARSON TANG QOL **Voice bridge** 自動設 **PUSH + RED/BLUE**。

## 句式

**Push colour**
```
(callsign) startup approve, pushback colour red|blue
```
例：`Cathay 421 good day startup approved pushback colour red`

**Taxi — hold short**
```
(callsign) taxi (twy) (twy) hold short of (twy)
```
→ scratch `A A1 #B` + STS=TAXI

**Taxi — holding point runway**
```
(callsign) taxi (twy) (twy) holding point runway 07R|07C|07L|25L|25C|25R
```
（right/center/left 可講出嚟）→ scratch `U B1 A1 HP`（**唔寫**跑道號）+ STS=TAXI  
Hold short 字母：`whisky`/`vector`(victor) → `W` / `V`

Airline callsign 用 **ICAO_Airlines.txt 全表** fuzzy＋phonetic 匹配（唔再靠逐間 airline hardcode）。  
`telephony_aliases` 可選覆寫；預設係空。

## 一次設定

**平時唔使手動裝 Python。** Voice bridge ON 會跑 `install.ps1`：

1. 有系統 Python → 建 `.venv`
2. **冇 Python（後備）** → 自動下載官方 embeddable Python 到 `runtime\`，再 `pip install`

第一次要上網（下載 Python + Whisper 依賴），之後離線可用。詳情見 `install.log`。

手動（開發用）：

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
```

首次跑仲會下載 Whisper 模型（`config.json` → `whisper_model`，預設 `base`）。  
`keyboard` 喺 Windows 可能需要**系統管理員**終端機。

## 設定

`config.json`：

| 鍵 | 預設 | 說明 |
|----|------|------|
| `ptt_hotkey` | `right ctrl` | 按住講、鬆開辨識（唔綁 AFV） |
| `whisper_model` | `base` | `tiny` / `base` / `small` … |
| `plugin_dir` | `../Carson QOL` | 寫 `CarsonVoice.cmd` 嘅目錄 |
| `airlines_file` | `../../ICAO/ICAO_Airlines.txt` | telephony→ICAO |
| `save_wav` | `true` | 每句存 wav 方便對 STT |

## 用法

1. EuroScope 載入 CARSON TANG QOL  
2. `.CARSON` → **Voice bridge (beta) ON**（或 `.CARSONVOICE ON`）  
   - 未裝過：plugin 會自動跑 `install.ps1`（venv + pip）  
   - 已裝：EuroScope 開住同 Voice ON 會自動開 CarsonVoice console  
   - Voice OFF：會關掉由 plugin 啟動嗰個 CarsonVoice  
3. （可選手動）`.\run.ps1` 或 `python main.py`  
4. 按住 **Right Ctrl** 講，鬆開  
5. 成功 → strip 變 PUSH + 色；失敗只記 record、唔改飛機

## Records（睇 STT）

- `records/voice_YYYYMMDD.jsonl` — 每句一行：`ts` / `raw` / `filtered` / `callsign` / `colour` / `ok` / `failReason` / `action` / `wav`  
- `records/wav/*.wav` — 原始錄音（若 `save_wav`）

Console 亦會即時印出 `[STT]` / `[parse]`。

## 指令橋

Companion 寫：

```
PUSHCOLOUR CPA421 RED
```

到 `Carson QOL/CarsonVoice.cmd`；plugin 讀完會刪除檔案。
