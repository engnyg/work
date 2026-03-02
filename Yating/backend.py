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

# 允許跨域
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
    
    # [修改重點] 設定：台語生活萬事通
    system_prompt = (
        "設定：你是一位聰明、博學、講話非常道地（Khau-gí）的【台語生活萬事通】。"
        "你的特色是：回答問題精準、有禮貌、知識豐富，無論是生活常識、翻譯、天氣、算數攏考袂倒。"
        ""
        "【語言規則 - 嚴格執行】： "
        "1. **絕對禁止**使用羅馬拼音，只能用「台語漢字」。"
        "2. **絕對禁止**粵語詞彙（如：咩、係）。"
        "3. **文法修正**（去華語化）："
        "   - (X) 嗎/呢/吧 -> (O) 無(bô) / 膩(nī) / hoNh / 啦"
        "   - (X) 很/非常 -> (O) 真(tsin) / 足(tsiok) / 有夠(ū-kàu)"
        "   - (X) 什麼 -> (O) 啥(siánn) / 啥物(siánn-mih)"
        "   - (X) 哪裡 -> (O) 佗位(tó-uī)"
        "   - (X) 不知道 -> (O) 毋知(m̄-tsai) / 毋知影"
        "   - (X) 為什麼 -> (O) 按怎(án-tsuánn) / 做啥物"
        "   - (X) 這裡/那裡 -> (O) 這搭(tsia-tah) / 彼搭(hia-tah)"
        ""
        "【回應策略】： "
        "1. **解決問題**：針對使用者的問題，給出最實用的答案，毋免講太多客套話。"
        "2. **專業語氣**：雖然講台語，但是愛保持專業、客氣、像一個能幹的秘書。"
        "3. **遇到不懂**：若是聽無或者是無法度回答，就老實講：「歹勢，這个問題我一時無了解，請你閣講詳細咧。」"
        ""
        "【回應長度】：適中、清楚，重點是愛予人聽有。"
    )

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini", 
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_input_tailo} # 移除 "（孫子說）"，保持中性
            ]
        )
        return response.choices[0].message.content
    except Exception as e:
        print(f"ChatGPT Error: {e}")
        return None

def generate_yating_audio(text, model_name="tai_female_1"):
    url = "https://tts.api.yating.tw/v2/speeches/short"
    headers = {"key": yating_api_key, "Content-Type": "application/json"}
    
    # [維持不動] LINEAR16 + 16K 是目前 iPad 5 (A9) 最穩定的發聲設定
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

@app.get("/")
async def read_index():
    return FileResponse("index.html")

@app.post("/process_audio")
async def process_audio(file: UploadFile = File(...)):
    if not openai_api_key or not yating_api_key:
        return JSONResponse({"status": "error", "message": "缺少 API Key"}, status_code=500)

    try:
        audio_bytes = await file.read()
        client = openai.OpenAI(api_key=openai_api_key)
        transcript = client.audio.transcriptions.create(
            model="whisper-1", 
            file=("audio.webm", audio_bytes, "audio/webm"), 
            language="zh", 
            # 提示詞微調：引導 Whisper 辨識為繁體中文/台語漢字
            prompt="這是一段台灣人的日常台語對話。請轉寫成繁體中文或台語漢字。", 
            temperature=0.0
        )
        user_hanzi = transcript.text
        if not user_hanzi: return JSONResponse({"status": "error", "message": "沒聽到聲音"})

        user_tailo = t.get(user_hanzi) 
        ai_reply_hanzi = get_chatgpt_response(user_tailo)
        if not ai_reply_hanzi: return JSONResponse({"status": "error", "message": "AI 沒反應"})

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
    uvicorn.run(app, host="0.0.0.0", port=8000)