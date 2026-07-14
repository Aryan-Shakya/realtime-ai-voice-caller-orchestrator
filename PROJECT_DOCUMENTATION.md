# AI Voice Caller System — Complete Technical Architecture & Implementation Guide

> **Project Version:** 2.0  
> **Primary Domains:** Real-Time Conversational AI, Telephony Systems (Twilio WebSockets), WebRTC Real-Time Testing Console, Low-Latency Speech Processing (ASR/TTS/LLM)  
> **Use Case:** Agricultural Marketplace Sales & Support Assistant (*KhetiGaadi - Aditi*)

---

## Table of Contents
1. [Executive Summary & System Overview](#1-executive-summary--system-overview)
2. [Dual-Architecture Design](#2-dual-architecture-design)
   - [Architecture A: Custom Low-Latency Telephony Server (Twilio + Groq + Azure TTS)](#architecture-a-custom-low-latency-telephony-server)
   - [Architecture B: Managed Voice AI & WebRTC Testing Console (Vapi.ai)](#architecture-b-managed-voice-ai--webrtc-testing-console)
3. [Complete Technology Stack](#3-complete-technology-stack)
4. [Deep Dive: Twilio Telephony & Media Streams](#4-deep-dive-twilio-telephony--media-streams)
   - [What is Twilio & How Does It Work?](#what-is-twilio--how-does-it-work)
   - [Step-by-Step Twilio Setup Guide](#step-by-step-twilio-setup-guide)
   - [Understanding G.711 μ-law (Mulaw) & 8kHz Telephony Audio](#understanding-g711-μ-law-mulaw--8khz-telephony-audio)
   - [Real-Time Barge-In & Interruption Handling](#real-time-barge-in--interruption-handling)
5. [System Architecture & Flow Diagrams](#5-system-architecture--flow-diagrams)
6. [Detailed File-by-File Engineering Walkthrough](#6-detailed-file-by-file-engineering-walkthrough)
   - [`server.py`](#serverpy--core-real-time-telephony-server)
   - [`custom_call.py`](#custom_callpy--outbound-twilio-call-trigger)
   - [`call_phone.py`](#call_phonepy--outbound-vapi-call-trigger)
   - [`index.html`, `index.css`, `app.js`](#indexhtml-indexcss-appjs--webrtc-testing-console)
   - [`test.py` & `test_ulaw.py`](#testpy--test_ulawpy--verification-utilities)
7. [Complete Setup & Configuration Guide](#7-complete-setup--configuration-guide)
8. [How to Run & Operate the System (Step-by-Step)](#8-how-to-run--operate-the-system-step-by-step)
   - [Mode 1: Running the Custom Real-Time Phone Agent (`server.py`)](#mode-1-running-the-custom-real-time-phone-agent)
   - [Mode 2: Using the WebRTC Testing Dashboard](#mode-2-using-the-webrtc-testing-dashboard)
   - [Mode 3: Triggering Managed Outbound Calls (`call_phone.py`)](#mode-3-triggering-managed-outbound-calls)
9. [Troubleshooting & Best Practices](#9-troubleshooting--best-practices)

---

## 1. Executive Summary & System Overview

The **AI Voice Caller System** is an advanced, ultra-low-latency voice conversational system engineered to conduct natural, human-like voice conversations over real telephone lines (PSTN/SIP) and browser-based WebRTC streams.

The reference persona in this project is **Aditi**, a fluent Hindi-speaking sales and customer support agent for **KhetiGaadi** (India's premier online marketplace for tractors, farm equipment, and agricultural loans).

### Key Architectural Achievements:
- **Sub-Second Conversational Latency:** Achieved by decoupling automatic speech recognition (ASR), large language model (LLM) token generation, and neural text-to-speech (TTS) into a streaming pipeline.
- **True Interruption Handling (Barge-In):** Monitors incoming audio frame energy in real time (`G.711 μ-law RMS calculation`) to instantly interrupt and cancel ongoing LLM/TTS generation the moment the user starts speaking over the agent.
- **Sentence-Level TTS Streaming:** Instead of waiting for the LLM to finish an entire paragraph, the server splits incoming LLM tokens on sentence boundaries (`।`, `.`, `!`, `?`) and dispatches individual sentences to Azure Neural Speech asynchronously.
- **Glassmorphic WebRTC Testing Console:** Provides a zero-telephony cost browser dashboard to prototype, debug, and inspect AI voice assistants in real time.

---

## 2. Dual-Architecture Design

The project provides two independent architectures depending on the deployment requirements:

```mermaid
graph TD
    subgraph ArchA [Architecture A: Custom Low-Latency Telephony Server]
        UserPhone[Caller / PSTN Phone] <-->|SIP / Phone Network| TwilioServer[Twilio Voice API]
        TwilioServer <-->|Bi-directional WebSocket G.711 μ-law| ServerPy[FastAPI / WebSocket Server server.py]
        ServerPy -->|WAV Audio| GroqWhisper[Groq Whisper-large-v3 STT]
        ServerPy <-->|Streaming Tokens| GroqLlama[Groq Llama-3.1-8B LLM]
        ServerPy <-->|Async Sentence TTS| AzureTTS[Azure Neural TTS hi-IN-SwaraNeural]
    end

    subgraph ArchB [Architecture B: Managed WebRTC Testing Dashboard]
        Browser[Client Browser index.html / app.js] <-->|WebRTC Audio Stream| VapiCloud[Vapi.ai Voice Cloud]
        VapiCloud <-->|Managed STT / LLM / TTS| ManagedAI[OpenAI / ElevenLabs / PlayHT]
    end
```

### Architecture A: Custom Low-Latency Telephony Server
- **Engineered in:** `server.py` + `custom_call.py`
- **Why use it?** Zero vendor lock-in, absolute control over every audio frame, custom barge-in logic, and the lowest possible per-minute cost.
- **Pipeline:** Twilio Media Streams $\rightarrow$ FastAPI WebSocket $\rightarrow$ Groq Whisper $\rightarrow$ Groq Llama-3.1 $\rightarrow$ Azure Neural TTS.

### Architecture B: Managed Voice AI & WebRTC Testing Console
- **Engineered in:** `index.html`, `index.css`, `app.js`, and `call_phone.py`
- **Why use it?** Rapid prototyping, browser-based testing without consuming cellular phone credits, and simplified managed outbound dialing via Vapi.ai SDK.

---

## 3. Complete Technology Stack

| Component / Layer | Technology Selected | Technical Rationale |
| :--- | :--- | :--- |
| **Backend Framework** | **FastAPI (Python 3.10+)** | Asynchronous event loop (`asyncio`) capable of handling high-throughput WebSockets alongside async API calls. |
| **Telephony Gateway** | **Twilio Voice & Media Streams** | Industry standard for PSTN telephone connectivity with bidirectional WebSocket support (`/media`). |
| **Speech-to-Text (ASR)** | **Groq API (`whisper-large-v3`)** | Hardware-accelerated LPU inference delivers near-instantaneous transcription ($<300\text{ms}$) for Hindi/English speech. |
| **Conversational Brain** | **Groq API (`llama-3.1-8b-instant`)** | High token-per-second streaming speed ensures the agent responds concisely within milliseconds. |
| **Text-to-Speech (TTS)** | **Azure Cognitive Speech Services** | Uses **`hi-IN-SwaraNeural`** (premium Indian Hindi female voice) outputting directly in `Raw8Khz8BitMonoMULaw`. |
| **Secure Tunneling** | **PyNgrok / Ngrok** | Exposes the local development server to Twilio's public webhooks over HTTPS/WSS. |
| **Audio Processing** | **PyDub & AudioSegment** | Transcodes raw 8kHz G.711 μ-law telephone audio chunks into WAV format required by Whisper. |
| **Frontend UI** | **Vanilla HTML5, CSS3, ES6 JS** | Lightweight, high-performance UI featuring custom dark-mode glassmorphism and real-time audio volume meters. |
| **Managed Voice AI** | **Vapi.ai Web SDK & REST API** | Enables WebRTC browser testing (`app.js`) and managed phone call placement (`call_phone.py`). |

---

## 4. Deep Dive: Twilio Telephony & Media Streams

### What is Twilio & How Does It Work?
**Twilio** acts as the bridge between traditional telephone networks (Public Switched Telephone Network - PSTN) and web application servers. When a phone call starts, Twilio executes instructions written in **TwiML** (Twilio Markup Language — an XML format).

In standard phone systems, callers interact via static IVRs ("Press 1 for Sales"). In our AI Voice Caller, we use Twilio's `<Connect><Stream>` tag to open a **live WebSocket connection** between Twilio's servers and our local `server.py`.

### Step-by-Step Twilio Setup Guide
1. **Create an Account:** Register at [Twilio.com](https://www.twilio.com/) and claim a Twilio Phone Number capable of Voice calls.
2. **Retrieve Credentials:** From your Twilio Console Dashboard, copy:
   - **Account SID** (e.g., `ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx`)
   - **Auth Token**
   - **Twilio Phone Number** (in E.164 format, e.g., `+13502405725`)
3. **Save to `.env`:** Add these credentials into your project's `.env` file.
4. **Webhook Configuration:** When running `server.py`, the script automatically registers your live Ngrok URL as the Twilio webhook destination when initiating outbound calls via `custom_call.py`.

### Understanding G.711 μ-law (Mulaw) & 8kHz Telephony Audio
Traditional telephone lines do not transmit high-fidelity MP3 or 48kHz stereo WAV audio. They transmit **8kHz, 8-bit mono companded G.711 μ-law (`mulaw`) audio** at a bitrate of 64 kbps (8,000 samples per second $\times$ 1 byte per sample).

- **Incoming Stream:** Twilio sends audio chunks encoded in Base64 containing raw μ-law bytes.
- **Outgoing Stream:** To speak to the user, our server must synthesize audio explicitly in **8kHz 8-bit mono μ-law** format and send Base64-encoded payloads back to Twilio.
- **Why Azure Speech Configuration Matters:**  
  In `server.py`, we configure Azure TTS with:
  ```python
  speech_config.set_speech_synthesis_output_format(
      speechsdk.SpeechSynthesisOutputFormat.Raw8Khz8BitMonoMULaw
  )
  ```
  This eliminates CPU-intensive server-side transcoding and allows zero-latency pass-through directly to Twilio.

### Real-Time Barge-In & Interruption Handling
A critical feature of natural conversation is allowing the user to interrupt (barge in) while the AI is speaking.

#### How `estimate_ulaw_volume()` Works:
Since G.711 μ-law uses non-linear companding (silence is represented by byte `255` or `127`), we calculate linear volume root-mean-square (RMS) on incoming chunks:
```python
def estimate_ulaw_volume(ulaw_bytes):
    if not ulaw_bytes: return 0
    total_sq = 0
    for b in ulaw_bytes:
        mag = (255 - b) if b >= 128 else (127 - b)
        total_sq += mag * mag
    return math.sqrt(total_sq / len(ulaw_bytes))
```
- Every **0.5 seconds** (4000 samples), the server measures the RMS volume of incoming audio.
- If `volume > 10` while the AI is currently speaking (`is_speaking == True`):
  1. The server immediately sends a clear command to Twilio: `{"event": "clear", "streamSid": stream_sid}`. This purges any queued AI speech in Twilio's audio buffer.
  2. The server cancels the Python asynchronous AI task (`current_task.cancel()`), stopping further LLM generation and Azure TTS synthesis.

---

## 5. System Architecture & Flow Diagrams

### Complete Phone Call Sequence Diagram (`server.py`)

```mermaid
sequenceDiagram
    autonumber
    actor Caller as Farmer / Caller
    participant Twilio as Twilio Media Server
    participant Server as server.py (FastAPI)
    participant STT as Groq Whisper STT
    participant LLM as Groq Llama-3.1 LLM
    participant TTS as Azure Neural TTS

    Caller->>Twilio: Answers Outbound Call
    Twilio->>Server: POST /twiml
    Server-->>Twilio: Returns <Response><Connect><Stream url="wss://..."/></Response>
    Twilio->>Server: WebSocket Handshake & "start" Event
    
    loop Every Audio Frame (20ms chunks)
        Caller->>Twilio: Speaks Hindi ("मुझे महिंद्रा ट्रैक्टर चाहिए...")
        Twilio->>Server: WS "media" event (Base64 μ-law audio)
        Server->>Server: estimate_ulaw_volume() checks for silence / speech
    end

    Note over Server: Silence detected (Caller finished speaking)
    Server->>STT: Transcribe audio (WAV 8kHz -> text)
    STT-->>Server: "मुझे महिंद्रा ट्रैक्टर चाहिए"
    Server->>LLM: Stream chat completion (Persona prompt + History)

    loop For each generated sentence
        LLM-->>Server: Stream tokens ("हाँ, महिंद्रा 575 DI बहुत अच्छा है।")
        Server->>TTS: synthesize_azure(sentence) -> Raw8Khz8BitMonoMULaw
        TTS-->>Server: Raw μ-law audio bytes
        Server->>Twilio: WS "media" event (Base64 payload)
        Twilio->>Caller: Plays audio over phone line instantly
    end
```

---

## 6. Detailed File-by-File Engineering Walkthrough

### `server.py` — Core Real-Time Telephony Server
- **Lines 1–46 (Initialization & Azure Config):** Loads environment variables and initializes `AsyncGroq` and `azure.cognitiveservices.speech`. Sets the output audio format to `Raw8Khz8BitMonoMULaw`.
- **Lines 48–109 (`SYSTEM_PROMPT`):** Contains the complete Hindi prompt instructing Aditi to act as a KhetiGaadi agricultural sales assistant, keeping answers under 2 sentences.
- **Lines 111–129 (`/twiml` Endpoint):** Generates Twilio XML linking the phone call to our `/media` WebSocket path over Ngrok.
- **Lines 139–214 (`/media` WebSocket):** Reads incoming Twilio WebSocket messages (`start`, `media`, `stop`). Accumulates audio frames, calculates speech amplitude, detects barge-in events, and triggers asynchronous processing when the user pauses speaking.
- **Lines 215–331 (`process_audio` Coroutine):**
  1. Converts raw μ-law bytes into a temporary `.wav` file.
  2. Calls Groq Whisper (`whisper-large-v3`) to transcribe the user's spoken Hindi.
  3. Appends user text to `chat_history` and requests a streaming response from `llama-3.1-8b-instant`.
  4. Buffers tokens until punctuation (`।`, `.`, `!`, `?`), dispatches the completed sentence to Azure TTS in a worker thread (`asyncio.to_thread(synthesize_azure)`), and streams encoded audio back to Twilio.
- **Lines 332–362 (`__main__` & Tunneling):** Checks for `NGROK_AUTHTOKEN`, launches an Ngrok tunnel on port `8001`, prints the public tunnel URL, and starts Uvicorn.

---

### `custom_call.py` — Outbound Twilio Call Trigger
- **Purpose:** A lightweight command-line script that instructs Twilio to dial a phone number and point it to our running `server.py`.
- **Usage:**
  ```powershell
  python custom_call.py --url https://your-ngrok-url.ngrok-free.app
  ```
- **How it works:** Reads `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER`, and `RECIPIENT_PHONE_NUMBER` from `.env`. Invokes `client.calls.create(...)` targeting `<ngrok_url>/twiml`.

---

### `call_phone.py` — Outbound Vapi Call Trigger
- **Purpose:** Initiates a managed outbound call through the **Vapi.ai Cloud API** using `api.vapi.ai/call/phone`.
- **Key Logic:** Configures authentication headers (`Authorization: Bearer <VAPI_PRIVATE_KEY>`), attaches the `ASSISTANT_ID` and `RECIPIENT_PHONE_NUMBER`, and optionally overrides the outbound telephony carrier with custom Twilio credentials.

---

### `index.html`, `index.css`, `app.js` — WebRTC Testing Console
- **`index.html`:** Semantic HTML5 layout featuring a responsive 2-column grid. Includes inputs for Vapi keys, an expandable custom persona configuration accordion, volume level meters, and a real-time system log monitor.
- **`index.css`:** Premium glassmorphic styling system featuring curated HSL dark colors, floating background ambient glow blobs, and interactive pulsing rings around the microphone icon during active calls.
- **`app.js`:**
  - Connects to the `Vapi-Web-UMD` SDK.
  - Automatically saves/restores API keys from browser `localStorage`.
  - Listens to lifecycle events (`call-start`, `call-end`, `message`, `volume-level`, `error`) to update UI indicators and render live transcription logs.

---

### `test.py` & `test_ulaw.py` — Verification Utilities
- **`test.py`:** Standalone script that transcribes a sample audio recording (`recording.mpeg`) using Groq Whisper and saves the output to `transcription.txt`.
- **`test_ulaw.py`:** Unit test verifying the correctness of `estimate_ulaw_volume()` across simulated silence (`255`), low background noise, and random speech bytes.

---

## 7. Complete Setup & Configuration Guide

### 1. Prerequisites
- **Operating System:** Windows, Linux, or macOS
- **Python:** Python 3.10 or higher
- **Network:** Internet access with an active Ngrok free account

### 2. Environment Configuration (`.env`)
Create a `.env` file in the project root directory with the following structure:

```ini
# --- Groq & Azure Speech (Required for server.py) ---
GROQ_API_KEY=gsk_your_groq_api_key_here
AZURE_SPEECH_KEY=your_azure_cognitive_speech_key
AZURE_SPEECH_REGION=centralindia

# --- Ngrok Authentication (Required for local tunneling) ---
NGROK_AUTHTOKEN=your_ngrok_authtoken_here

# --- Twilio Credentials (Required for custom_call.py) ---
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=your_twilio_auth_token
TWILIO_PHONE_NUMBER=+13502405725
RECIPIENT_PHONE_NUMBER=+919876543210

# --- Vapi.ai Credentials (Required for Web/Vapi outbound calls) ---
VAPI_PRIVATE_KEY=your_vapi_private_key
ASSISTANT_ID=your_vapi_assistant_id
```

### 3. Dependency Installation
Install required Python libraries using `pip`:

```powershell
pip install fastapi uvicorn pyngrok python-dotenv groq azure-cognitiveservices-speech pydub twilio requests
```

> **Note on FFmpeg:** `pydub` requires `ffmpeg` installed and available on your system `PATH` to convert μ-law audio files to WAV. On Windows, install FFmpeg via `winget install Gyan.FFmpeg` or download executable binaries.

---

## 8. How to Run & Operate the System (Step-by-Step)

### Mode 1: Running the Custom Real-Time Phone Agent
This starts your local AI server and places a live phone call to your mobile number.

#### Step 1: Start the Core Server
Open terminal in the project directory and execute:
```powershell
python server.py
```
*Expected Output:*
```text
============================================================
🚀 NGROK TUNNEL STARTED!
🔗 Your public URL is: https://abcd-123.ngrok-free.app
👉 RUN THIS EXACT COMMAND IN YOUR OTHER TERMINAL:
   python custom_call.py --url https://abcd-123.ngrok-free.app
============================================================
INFO: Uvicorn running on http://0.0.0.0:8001 (Press CTRL+C to quit)
```

#### Step 2: Trigger the Phone Call
Open a **second terminal window** and run the exact command printed above:
```powershell
python custom_call.py --url https://abcd-123.ngrok-free.app
```
Within 3 to 5 seconds, the target mobile phone will ring. Answer the call to converse with **Aditi in Hindi** in real time!

---

### Mode 2: Using the WebRTC Testing Dashboard
Test the AI voice assistant directly in your browser without placing cellular calls.

1. Double-click `index.html` or serve the project directory via a local web server:
   ```powershell
   python -m http.server 3000
   ```
2. Open `http://localhost:3000` in Google Chrome or Microsoft Edge.
3. Paste your **Vapi Public Key** and **Assistant ID** (or expand *Custom Assistant Config* to test custom system prompts).
4. Click **Start Session**, allow microphone permissions, and speak.

---

### Mode 3: Triggering Managed Outbound Calls
If you prefer placing phone calls via Vapi's managed cloud infrastructure:
```powershell
python call_phone.py
```

---

## 9. Troubleshooting & Best Practices

| Symptom / Error | Root Cause | Recommended Solution |
| :--- | :--- | :--- |
| `NGROK AUTH TOKEN REQUIRED` | Missing `NGROK_AUTHTOKEN` in `.env`. | Sign up at [dashboard.ngrok.com](https://dashboard.ngrok.com/), retrieve your authtoken, and add it to `.env`. |
| `FileNotFoundError: [WinError 2] ... ffmpeg` | FFmpeg is not installed or not in system `PATH`. | Install FFmpeg and verify by running `ffmpeg -version` in PowerShell. |
| `Azure TTS initialization failed` | Invalid Azure Speech Key or incorrect region code. | Verify `AZURE_SPEECH_KEY` and ensure `AZURE_SPEECH_REGION` matches your Azure portal region (e.g., `centralindia` or `eastus`). |
| Call connects but disconnects immediately | Twilio webhook URL is unreachable or returned HTTP 500. | Check the `server.py` console logs. Ensure your ngrok tunnel is active and port `8001` is open. |
| High Latency / Robotic Delays | Network latency or long LLM responses. | Ensure `SYSTEM_PROMPT` enforces concise 1–2 sentence responses. Check Groq API response times in terminal logs. |
