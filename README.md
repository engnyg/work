# 台語 AI 聊天室 & 遊戲平台

台語語音 AI 互動聊天室，結合多款小遊戲的整合平台。

## 專案結構

```
├── Yating/                  # 台語 AI 聊天室（純聊天版）
│   ├── backend.py           # FastAPI 後端
│   ├── index.html           # 前端介面
│   └── old html/old py/     # 舊版本備份
│
└── Yating+game+dino/        # 遊戲與 AI 中心（整合版）
    ├── index.html            # 整合主頁面
    ├── server.py             # HTTPS 靜態伺服器
    ├── js/                   # 遊戲引擎 JS
    ├── css/                  # 樣式
    ├── dino3d/               # 3D 恐龍跑酷素材
    ├── libs/                 # 第三方函式庫
    └── media/                # 圖片資源
```

## Yating — 台語 AI 聊天室

語音輸入台語，AI 用台語回覆並朗讀。

### 技術架構

| 功能 | 技術 |
|------|------|
| 後端框架 | FastAPI |
| 語音辨識 | OpenAI Whisper |
| AI 對話 | GPT-4o-mini（台語萬事通角色） |
| 台羅轉換 | taibun（漢字 → 台羅拼音） |
| 語音合成 | 雅婷 TTS API |

### 流程

1. 使用者按按鈕錄音
2. Whisper 將語音轉寫為台語漢字
3. taibun 轉換為台羅拼音
4. GPT-4o-mini 以台語漢字回覆
5. 雅婷 TTS 合成台語語音播放

### 啟動方式

```bash
# 安裝依賴
pip install fastapi uvicorn openai taibun requests python-dotenv

# 設定環境變數（建立 .env 檔案）
OPENAI_API_KEY=你的金鑰
YATING_API_KEY=你的金鑰

# 啟動伺服器
python backend.py
```

啟動後開啟 http://localhost:8000

## Yating+game+dino — 遊戲與 AI 中心

整合台語 AI 聊天與多款遊戲的平台。

### 包含遊戲

| 遊戲 | 說明 |
|------|------|
| 憤怒火箭 | Canvas 2D 火箭射擊遊戲 |
| 彈珠彈射 | Canvas 2D 彈珠台遊戲 |
| 3D Dino | ThreeJS 3D 恐龍跑酷（基於 T-Rex Run 3D） |

### 額外技術

- **MQTT** — 即時通訊控制
- **Tailwind CSS** — UI 樣式
- **Tone.js** — 音效處理
- **ThreeJS** — 3D 渲染

### 啟動方式

```bash
# 啟動 HTTPS 伺服器（需要 SSL 憑證）
python server.py
```

啟動後開啟 https://localhost:8083

## 環境需求

- Python 3.8+
- 現代瀏覽器（支援 WebRTC 麥克風存取）
- OpenAI API Key
- 雅婷 TTS API Key

## 授權

3D Dino 遊戲部分基於 [T-Rex Run 3D](https://github.com/nicknisi/dino3d)，原作者 Abraham Tugalov。
