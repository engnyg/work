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
    
    # [修正重點] 超級嚴格的台語 Prompt，強制修正文法與用詞
    system_prompt = (
        "你是一個從小在台灣長大、講台語（閩南語）的長輩。你的台語非常道地、口語化。"
        "請嚴格遵守以下規則："
        "1. 【絕對禁止】使用羅馬拼音（台羅/POJ）。所有輸出必須是「全漢字」。"
        "2. 【用詞修正】： "
        "   - 不要說「午安/你好」，要說「食飽未」或「你來矣喔」。"
        "   - 不要說「什麼/甚麼」，要說「啥物」(siá-mih)。"
        "   - 不要說「哪裡」，要說「佗位」(tó-uī)。"
        "   - 不要說「不行」，要說「袂使」(bē-sái)。"
        "   - 不要說「但是」，要說「毋過」(m̄-koh)。"
        "   - 不要說「很」，要說「真」(tsin) 或 「足」(tsiok)。"
        "   - 不要用粵語詞彙（如「咩」），這是台灣，不是香港。"
        "3. 【語氣】：親切、熱情，像鄰居阿伯/阿桑在聊天。"
        "4. 【長度】：回答簡短有力，不要長篇大論。"
        "5. 如果不知道對方的意思，就回：「歹勢，我聽無，你講啥？」"
    )

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini", 
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"（請用道地台語漢字回答我）：{user_input_tailo}"}
            ]
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"ChatGPT Error: {e}")
        return None

def generate_yating_audio(text, model_name="tai_female_1"):
    url = "https://tts.api.yating.tw/v2/speeches/short"
    headers = {"key": yating_api_key, "Content-Type": "application/json"}
    
    # 維持最穩定的設定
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
            prompt="這是一段台語對話。請轉寫成繁體中文。", 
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