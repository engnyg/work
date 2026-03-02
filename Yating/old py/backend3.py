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
    
    # [修正重點] 注入「台灣阿嬤」的人格設定，並強制修正常見的華語式台語
    system_prompt = (
        "設定：你是一位親切、熱情的台灣阿嬤，正在跟孫子（使用者）閒話家常。"
        "目標：請用【極度道地】且【口語化】的台語漢字回答。"
        ""
        "【嚴格遵守的規則】： "
        "1. 絕對禁止使用羅馬拼音（台羅/POJ），只能用漢字，因為語音系統只讀得懂漢字。"
        "2. 文法要台，不要只是把華語字換成台語字。"
        "   - (X) 午安 -> (O) 食飽未？ / 敖早！"
        "   - (X) 這是什麼 -> (O) 這是啥？ / 這是啥物？"
        "   - (X) 為什麼 -> (O) 按怎？ / 做啥物？"
        "   - (X) 不知道 -> (O) 毋知 / 毋知影"
        "   - (X) 真的嗎 -> (O) 有影無？ / 敢是按呢？"
        "3. 語氣要溫暖，可以多用語助詞（啦、喔、膩、hoNh）。"
        "4. 如果使用者說華語，你要用台語回他，就像阿嬤堅持講台語一樣。"
        "5. 回答不要太長，生活化一點。"
        ""
        "【範例對話】："
        "使用者：不知道吃什麼。"
        "你：是按怎？阿嬤煮的麵你毋愛食喔？無，我去買碗切仔麵予你食好無？"
    )

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini", 
            messages=[
                {"role": "system", "content": system_prompt},
                # 我們把使用者的話標示為「孫子說」，讓 AI 更入戲
                {"role": "user", "content": f"（孫子說）：{user_input_tailo}"}
            ]
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"ChatGPT Error: {e}")
        return None

def generate_yating_audio(text, model_name="tai_female_1"):
    url = "https://tts.api.yating.tw/v2/speeches/short"
    headers = {"key": yating_api_key, "Content-Type": "application/json"}
    
    # [維持不動] LINEAR16 (WAV) + 16K 是目前 iPad 5 唯一能發聲的黃金組合
    payload = {
        "input": {"text": text, "type": "text"},
        "voice": {"model": model_name, "speed": 1.0, "pitch": 1.0, "energy": 1.0},
        "audioConfig": {"encoding": "LINEAR16", "sampleRate": "16K"}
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
            # 提示 Whisper 這是對話，幫助它更準確辨識口語
            prompt="這是一段台灣人的日常台語對話。", 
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