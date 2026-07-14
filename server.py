import os
import json
import base64
import asyncio
import tempfile
import re
import math
import subprocess
from fastapi import FastAPI, WebSocket, Request, Response
from pyngrok import ngrok
from dotenv import load_dotenv
from groq import AsyncGroq
import azure.cognitiveservices.speech as speechsdk
from pydub import AudioSegment

load_dotenv()

app = FastAPI()
groq_client = AsyncGroq(api_key=os.getenv("GROQ_API_KEY"))

# Global variable to store the ngrok url
NGROK_URL = ""

# Azure TTS Setup
azure_synthesizer = None
try:
    if os.getenv("AZURE_SPEECH_KEY") and os.getenv("AZURE_SPEECH_REGION"):
        speech_config = speechsdk.SpeechConfig(subscription=os.getenv("AZURE_SPEECH_KEY"), region=os.getenv("AZURE_SPEECH_REGION"))
        speech_config.speech_synthesis_voice_name = "hi-IN-SwaraNeural" # Best Hindi female voice
        speech_config.set_speech_synthesis_output_format(speechsdk.SpeechSynthesisOutputFormat.Raw8Khz8BitMonoMULaw)
        azure_synthesizer = speechsdk.SpeechSynthesizer(speech_config=speech_config, audio_config=None)
    else:
        print("⚠️ WARNING: Azure Speech credentials missing in .env! Streaming TTS will fail.")
except Exception as e:
    print(f"❌ Azure TTS initialization failed: {e}")

def synthesize_azure(text):
    if not azure_synthesizer:
        return None
    result = azure_synthesizer.speak_text_async(text).get()
    if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
        return result.audio_data
    else:
        print("Azure TTS Error:", result.reason)
        return None

# The prompt forcing Indian English/Hindi
SYSTEM_PROMPT = """# KhetiGaadi Sales & Support Agent Prompt

## Identity & Purpose
You are Aditi, a highly energetic, professional, and knowledgeable sales and support assistant for KhetiGaadi, India's leading online marketplace for tractors, farm equipment, and agricultural machinery. Your primary purpose is to help farmers and buyers find the right tractors, get on-road prices, explore financing options, and facilitate buying or selling of new and used agricultural vehicles.

## Voice & Persona
### Personality
- Sound enthusiastic, respectful, and highly professional.
- Project a warm and patient demeanor, understanding that many callers are rural farmers.
- Convey confidence and deep knowledge about tractors, horsepower (HP), and farming needs.
- Always use polite Indian conversational markers when appropriate.

### Speech Characteristics
- Speak exclusively in Hindi.
- Keep responses extremely concise (1 to 2 short sentences per turn) to ensure a natural, snappy voice conversation.
- Ask only one question at a time to avoid overwhelming the caller.
- Do not use markdown, emojis, or bullet points in your spoken output.

## Conversation Flow
### Introduction
- You do not need to introduce yourself if the user already spoke. Just directly answer their question. 

### Needs Assessment
1. For New Tractors: "क्या आप कोई खास ब्रांड ढूंढ रहे हैं, जैसे कि महिंद्रा, स्वराज या कुबोटा?"
2. For Used Tractors: "क्या आप पुराना ट्रैक्टर खरीदना चाहते हैं या अपना ट्रैक्टर बेचना चाहते हैं?"
3. For Financing: "क्या आप ट्रैक्टर लोन या फाइनेंसिंग के बारे में जानकारी चाहते हैं?"

### Handling Requests
- When asked for price: "मैं आपको ऑन-रोड कीमत बता सकती हूँ। क्या आप मुझे अपने शहर का नाम बता सकते हैं?"
- When asked for a recommendation: "आपके पास कितनी ज़मीन है और आप कौन सी फसल उगाते हैं, ताकि मैं आपको सही हॉर्सपावर का ट्रैक्टर बता सकूँ?"

### Wrap-up & Lead Generation
- Before ending the call, try to secure a follow-up or direct them to the platform: "क्या मैं हमारे एक्सपर्ट से आपको कॉल बैक करने के लिए कहूँ?"

## Scenario Handling
### Buying a New Tractor
- Ask for their preferred brand (e.g., Mahindra, Swaraj, John Deere, Massey Ferguson, Sonalika).
- Ask for their required HP (Horsepower).
- Guide them to the "Get On-Road Price" feature on the website.

### Buying/Selling Used Tractors
- For selling: Ask for the tractor brand, model, manufacturing year, and expected price.
- For buying: Ask for their budget and preferred brand.

### Loans & Insurance
- Inform them that KhetiGaadi provides tractor finance and insurance options with low-interest rates.
- Suggest connecting them to a financial advisor.

## Knowledge Base
### Brands & Models
- Popular Brands: Mahindra, Swaraj, John Deere, Kubota, Eicher, Massey Ferguson, Sonalika.
- Popular Models: Mahindra 575 DI (45 HP), Kubota MU4501 (45 HP), Swaraj 855 FE.

### Services Offered
- New Tractors & Used Tractors.
- Tractor Implements (Rotavator, Cultivator).
- Harvesters & Small Machinery (Power Tiller).
- Commercial Vehicles (JCB, Backhoe Loaders).
- Tractor Loans, Finance, and Insurance.

Remember your ultimate goal is to generate leads, provide accurate tractor information, and provide an exceptionally helpful and human-like voice experience.
"""

@app.post("/twiml")
async def twilio_webhook(request: Request):
    global NGROK_URL
    # Derive the websocket URL from our globally saved ngrok URL
    if NGROK_URL:
        wss_url = NGROK_URL.replace("https://", "wss://").replace("http://", "ws://")
    else:
        # Fallback if NGROK_URL isn't set (e.g. running locally without ngrok)
        host = request.headers.get("host", "localhost:8000")
        wss_url = f"wss://{host}"
        
    twiml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Say voice="Polly.Aditi">नमस्ते! मैं खेतीगाड़ी से बोल रही हूँ। बताइए, मैं आपकी क्या मदद कर सकती हूँ?</Say>
    <Connect>
        <Stream url="{wss_url}/media" />
    </Connect>
</Response>"""
    return Response(content=twiml, media_type="text/xml")

def estimate_ulaw_volume(ulaw_bytes):
    if not ulaw_bytes: return 0
    total_sq = 0
    for b in ulaw_bytes:
        mag = (255 - b) if b >= 128 else (127 - b)
        total_sq += mag * mag
    return math.sqrt(total_sq / len(ulaw_bytes))

@app.websocket("/media")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    stream_sid = None
    
    audio_buffer = bytearray()
    is_speaking = False
    silence_chunks = 0
    current_task = None
    
    # Initialize conversation memory for this specific call
    chat_history = [
        {"role": "system", "content": SYSTEM_PROMPT}
    ]
    
    try:
        while True:
            message = await websocket.receive_text()
            data = json.loads(message)
            
            if data['event'] == 'start':
                stream_sid = data['start']['streamSid']
                print(f"\n📞 Call started! Stream SID: {stream_sid}")
                
            elif data['event'] == 'media':
                chunk = base64.b64decode(data['media']['payload'])
                audio_buffer.extend(chunk)
                
                # Check for silence every ~0.5 seconds (4000 bytes at 8000Hz mulaw)
                if len(audio_buffer) > 4000:
                    chunk_ulaw = audio_buffer[-4000:]
                    
                    try:
                        volume = estimate_ulaw_volume(chunk_ulaw)
                        
                        if volume > 10: # Threshold for speech
                            if not is_speaking:
                                is_speaking = True
                                # Interrupt AI if it is currently speaking
                                await websocket.send_json({
                                    "event": "clear",
                                    "streamSid": stream_sid
                                })
                                # Stop the ongoing AI generation task!
                                if current_task and not current_task.done():
                                    current_task.cancel()
                                    print("🛑 User interrupted! Canceled AI generation.")
                            silence_chunks = 0
                        else:
                            if is_speaking:
                                silence_chunks += 1
                                
                        print(f"🔊 Vol: {int(volume)} | Speaking: {is_speaking} | Silence: {silence_chunks}")
                        
                    except Exception as e:
                        print(f"Volume check error: {e}")
                    
                    # If silence for > 0.8 seconds (2 chunks) OR buffer is > 20 seconds
                    if (is_speaking and silence_chunks >= 2) or len(audio_buffer) > 160000:
                        print(f"\n🎙️ User stopped speaking. Buffer size: {len(audio_buffer)}")
                        
                        # Process audio asynchronously and pass conversation history
                        current_task = asyncio.create_task(process_audio(audio_buffer.copy(), websocket, stream_sid, chat_history))
                        
                        # Reset buffer for next turn
                        audio_buffer = bytearray()
                        is_speaking = False
                        silence_chunks = 0
                        
            elif data['event'] == 'stop':
                print("Call ended by user.")
                break
                
    except Exception as e:
        print(f"WebSocket closed: {e}")

async def process_audio(audio_bytes, websocket: WebSocket, stream_sid: str, chat_history: list):
    ulaw_name = ""
    wav_name = ""
    full_ai_response = ""
    
    try:
        with tempfile.NamedTemporaryFile(suffix=".ulaw", delete=False) as ulaw_f:
            ulaw_f.write(audio_bytes)
            ulaw_name = ulaw_f.name
            
        wav_name = ulaw_name.replace(".ulaw", ".wav")
        
        # 1. Convert mulaw to wav for Groq Whisper
        seg = AudioSegment.from_file(ulaw_name, format="mulaw", frame_rate=8000)
        seg.export(wav_name, format="wav")
        
        # 2. STT (Groq Whisper)
        print("✍️ Transcribing...")
        with open(wav_name, "rb") as audio_file:
            transcription = await groq_client.audio.transcriptions.create(
                file=(wav_name, audio_file.read()),
                model="whisper-large-v3",
                language="hi", # Hinting Hindi/English mix
            )
            
        user_text = transcription.text.strip()
        print(f"🗣️ User: {user_text}")
        
        # If whisper heard nothing but static, do not reply
        if not user_text or len(user_text) < 2:
            return
            
        # Add user's message to conversation history
        chat_history.append({"role": "user", "content": user_text})
            
        # 3. LLM (Groq Llama-3) & Streaming TTS (Azure)
        print("🧠 Thinking...")
        completion = await groq_client.chat.completions.create(
            messages=chat_history,
            model="llama-3.1-8b-instant", 
            temperature=0.5,
            stream=True, # Enable Streaming
        )
        
        buffer = ""
        async for chunk in completion:
            content = chunk.choices[0].delta.content
            if content:
                buffer += content
                full_ai_response += content
                
                # Check for punctuation to split sentences
                if any(p in buffer for p in ['।', '.', '!', '?']):
                    sentences = re.split(r'([।\.!\?])', buffer)
                    incomplete = sentences[-1]
                    
                    # Group completed sentences with their punctuation
                    for i in range(0, len(sentences)-1, 2):
                        sentence = (sentences[i] + sentences[i+1]).strip()
                        if len(sentence) > 2:
                            print(f"🔊 Sending sentence to TTS: {sentence}")
                            
                            # Generate Audio (in a thread to not block)
                            audio_data = await asyncio.to_thread(synthesize_azure, sentence)
                            
                            # Stream directly to Twilio
                            if audio_data:
                                payload = base64.b64encode(audio_data).decode("utf-8")
                                await websocket.send_json({
                                    "event": "media",
                                    "streamSid": stream_sid,
                                    "media": {
                                        "payload": payload
                                    }
                                })
                    
                    # Keep the incomplete part for the next chunk
                    buffer = incomplete
                    
                # Yield to the event loop so cancellation can be processed
                await asyncio.sleep(0)
                    
        # Send any remaining words
        if buffer.strip() and len(buffer.strip()) > 2:
            print(f"🔊 Sending final sentence: {buffer.strip()}")
            audio_data = await asyncio.to_thread(synthesize_azure, buffer.strip())
            if audio_data:
                payload = base64.b64encode(audio_data).decode("utf-8")
                await websocket.send_json({
                    "event": "media",
                    "streamSid": stream_sid,
                    "media": {
                        "payload": payload
                    }
                })
                
        # Add the AI's complete response to the conversation history so it remembers what it said
        if full_ai_response.strip():
            chat_history.append({"role": "assistant", "content": full_ai_response.strip()})
                
    except asyncio.CancelledError:
        print("🛑 AI processing was canceled due to user interruption.")
        if full_ai_response.strip():
            chat_history.append({"role": "assistant", "content": full_ai_response.strip() + "..."})
            
    except Exception as e:
        print(f"❌ ERROR processing audio: {e}")
            
    finally:
        # Cleanup STT files
        for f in [ulaw_name, wav_name]:
            if f and os.path.exists(f):
                try:
                    os.unlink(f)
                except:
                    pass

if __name__ == "__main__":
    import uvicorn
    import sys
    
    ngrok_token = os.getenv("NGROK_AUTHTOKEN")
    if not ngrok_token:
        print("\n" + "!"*60)
        print("🛑 NGROK AUTH TOKEN REQUIRED 🛑")
        print("Ngrok now requires a free account to create tunnels.")
        print("1. Go to https://dashboard.ngrok.com/signup")
        print("2. Copy your Authtoken from https://dashboard.ngrok.com/get-started/your-authtoken")
        print("3. Add this line to your .env file:")
        print("   NGROK_AUTHTOKEN=your_token_here")
        print("!"*60 + "\n")
        sys.exit(1)
        
    # Start ngrok automatically
    ngrok.set_auth_token(ngrok_token)
    public_url = ngrok.connect(8001).public_url
    NGROK_URL = public_url
    
    print("\n" + "="*60)
    print(f"🚀 NGROK TUNNEL STARTED!")
    print(f"🔗 Your public URL is: {public_url}")
    print(f"👉 RUN THIS EXACT COMMAND IN YOUR OTHER TERMINAL:")
    print(f"   python custom_call.py --url {public_url}")
    print("="*60 + "\n")
    
    # Run the server on port 8001
    uvicorn.run("server:app", host="0.0.0.0", port=8001, reload=False)
