import os
import asyncio
from groq import AsyncGroq
from dotenv import load_dotenv

load_dotenv()

async def run():
    client = AsyncGroq(api_key=os.getenv('GROQ_API_KEY'))
    with open('recording.mpeg', 'rb') as f:
        trans = await client.audio.transcriptions.create(
            file=('recording.mpeg', f.read()),
            model='whisper-large-v3'
        )
        with open('transcription.txt', 'w', encoding='utf-8') as out:
            out.write(trans.text)

asyncio.run(run())
