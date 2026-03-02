from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import openai
from taibun import Converter
import requests
import os
from dotenv import load_dotenv

# 1. 載入設定
load_dotenv()
openai_api_key = os.getenv("OPENAI_API_KEY")
yating_api_key = os.getenv("YATING_API_KEY")

# 2. 初始化 FastAPI
app = FastAPI()

# 允許跨域 (讓手機可以連線)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 初始化台羅轉換器
t = Converter(system='Tailo', dialect='south') 

# --- 核心功能 ---
def get_chatgpt_response(user_input_tailo):
    client = openai.OpenAI(api_key=openai_api_key)
    system_prompt = "你是一個會講流利台語的台灣人助手。請用「台語」回答。重要：請務必輸出「台語漢字」，因為我要傳給 TTS 朗讀系統。"
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini", 
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"使用者說: {user_input_tailo}"}
            ]
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"ChatGPT Error: {e}")
        return None

def generate_yating_audio(text, model_name="tai_female_1"):
    url = "https://tts.api.yating.tw/v2/speeches/short"
    headers = {"key": yating_api_key, "Content-Type": "application/json"}
    payload = {
        "input": {"text": text, "type": "text"},
        "voice": {"model": model_name, "speed": 1.0, "pitch": 1.0, "energy": 1.0},
        "audioConfig": {"encoding": "MP3", "sampleRate": "22K"}
    }
    try:
        response = requests.post(url, headers=headers, json=payload)
        if response.status_code == 201:
            data = response.json()
            if "audioContent" in data:
                return data["audioContent"]
        return None
    except Exception as e:
        print(f"Yating Error: {e}")
        return None

# --- 路由設定 ---

# 首頁：直接回傳 index.html
@app.get("/")
async def read_index():
    return FileResponse("index.html")

# 處理錄音 API
@app.post("/process_audio")
async def process_audio(file: UploadFile = File(...)):
    if not openai_api_key or not yating_api_key:
        return JSONResponse({"status": "error", "message": "缺少 API Key"}, status_code=500)

    try:
        # 1. 讀取錄音檔
        audio_bytes = await file.read()
        
        # 2. Whisper 聽寫
        client = openai.OpenAI(api_key=openai_api_key)
        transcript = client.audio.transcriptions.create(
            model="whisper-1", 
            file=("audio.webm", audio_bytes, "audio/webm"), 
            language="zh", 
            prompt="這是一段台語對話。", 
            temperature=0.0
        )
        user_hanzi = transcript.text
        if not user_hanzi: return JSONResponse({"status": "error", "message": "沒聽到聲音"})

        # 3. ChatGPT
        user_tailo = t.get(user_hanzi)
        ai_reply_hanzi = get_chatgpt_response(user_tailo)
        if not ai_reply_hanzi: return JSONResponse({"status": "error", "message": "AI 沒反應"})

        # 4. 雅婷 TTS
        audio_base64 = generate_yating_audio(ai_reply_hanzi)

        return {
            "status": "success",
            "user_text": user_hanzi,
            "user_tailo": user_tailo,
            "ai_text": ai_reply_hanzi,
            "audio_data": audio_base64
        }

    except Exception as e:
        return JSONResponse({"status": "error", "message": str(e)}, status_code=500)

if __name__ == "__main__":
    import uvicorn
    # 使用 Port 8000
    uvicorn.run(app, host="0.0.0.0", port=8000)