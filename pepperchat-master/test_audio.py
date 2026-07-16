import os
import wave
import io
from google import genai
from google.genai import types

API_KEY = os.environ.get("GEMINI_API_KEY", "AQ.Ab8RN6IksnMbIQbJFf1XQA-pmFItckanQWXcwNZGlrmQ_fwwHA")
client = genai.Client(api_key=API_KEY)

import math, struct
sample_rate = 16000
audio_bytes = b''.join([struct.pack('<h', int(math.sin(2 * math.pi * 440 * i / sample_rate) * 10000)) for i in range(sample_rate)])

# Convert to WAV
wav_io = io.BytesIO()
with wave.open(wav_io, 'wb') as wav_file:
    wav_file.setnchannels(1)
    wav_file.setsampwidth(2) # 16-bit
    wav_file.setframerate(sample_rate)
    wav_file.writeframes(audio_bytes)

wav_bytes = wav_io.getvalue()

part = types.Part.from_bytes(
    data=wav_bytes,
    mime_type="audio/wav"
)

try:
    response = client.models.generate_content(
        model="gemini-3.1-flash-lite",
        contents=[part, "What do you hear in this audio?"]
    )
    print("SUCCESS:", response.text)
except Exception as e:
    print("ERROR:", e)

