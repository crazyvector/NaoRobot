import traceback
from typing import Callable, List, Tuple
import dotenv
try:
    import silerovad
    from pcm_processor import PcmProcessor
except ImportError:
    import oai_dialogue.speech_to_text.silerovad as silerovad
    from oai_dialogue.speech_to_text.pcm_processor import PcmProcessor
dotenv.load_dotenv()
import os, json, base64, threading, time
import numpy as np

from google import genai
from google.genai import types

API_KEY = os.environ.get("GEMINI_API_KEY", "")
assert API_KEY, "Set GEMINI_API_KEY in your environment."

class Query:
    def __init__(self):
        self.start_time = time.time()
        self.query_text = ""
        self.response_text = ""
        self.done = False
        self.duration = 0
    def __str__(self):
        return str(self.__dict__)

class OaiChatIntegrated:
    STATE_IDLE = "IDLE"
    STATE_SENDING_SPEECH = "SENDING_SPEECH"
    STATE_RECEIVING_RESPONSE = "RECEIVING_RESPONSE"

    def __init__(self, 
                 system_prompt = "", 
                 language = "sv", 
                 voice="sage", 
                 temperature = 0.8,
                 query_update_callback: Callable[[Query], None] = None,
                 state_callback: Callable[[str], None] = None,
                 response_audio_callback: Callable[[int, int, np.ndarray], None] = None,
                 intermediate_response_text_callback: Callable[[str], None] = None
                ):
        def on_pcm16_frames(sample_rate:int, channel_cnt:int, frames:np.ndarray):
            self._set_state(self.STATE_SENDING_SPEECH)

        def on_speech_end(sample_rate:int, channel_cnt:int, pcm16_chunks:List[np.ndarray]):
            self._set_state(self.STATE_RECEIVING_RESPONSE)
            audio_bytes = b"".join([chunk.tobytes() for chunk in pcm16_chunks])
            threading.Thread(target=self._generate_content, args=(audio_bytes,), daemon=True).start()

        self.pcm_processor = PcmProcessor(16000, 1, millis_per_chunk=100) 
        self._sending_speech = False
        self.silero = silerovad.SileroVad(
            threshold=.35,
            head_millis=1000,
            speech_stream_callback=on_pcm16_frames,
            speech_end_callback=on_speech_end
        )
        self.state_callback = state_callback
        self.query_response_callback = query_update_callback
        self.response_audio_callback = response_audio_callback
        self.intermediate_response_text_callback = intermediate_response_text_callback
        self.language = language
        self.voice = voice
        self.system_prompt = system_prompt
        self._cur_query = Query()
        self._listening = True
        self._state = self.STATE_IDLE
        self._cancel_flag = False
        
        self.client = genai.Client(api_key=API_KEY)
        self.chat = self.client.chats.create(
            model="gemini-3.1-flash-lite",
            config=types.GenerateContentConfig(
                system_instruction=self.system_prompt,
                temperature=temperature
            )
        )
        
    @property
    def state(self):
        return self._state
    
    def _set_state(self, state):
        if self._state != state:
            if state == self.STATE_SENDING_SPEECH:
                self.cancel_current()
                self._cur_query = Query()
            self._state = state
            if self.state_callback:
                self.state_callback(state)
                
    def _generate_content(self, audio_bytes):
        self._cancel_flag = False
        import wave
        import io

        # Watchdog Timer
        watchdog_triggered = [False]
        def watchdog():
            time.sleep(15)
            if self.state == self.STATE_RECEIVING_RESPONSE and not self._cancel_flag:
                print("\n[ERROR] Gemini API timed out after 15 seconds. Canceling request.\n")
                self._cancel_flag = True
                self._set_state(self.STATE_IDLE)
                watchdog_triggered[0] = True
                
        threading.Thread(target=watchdog, daemon=True).start()

        try:
            # Convert raw PCM to WAV
            wav_io = io.BytesIO()
            with wave.open(wav_io, 'wb') as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2) # 16-bit PCM
                wav_file.setframerate(16000)
                wav_file.writeframes(audio_bytes)
            wav_bytes = wav_io.getvalue()

            part = types.Part.from_bytes(
                data=wav_bytes,
                mime_type="audio/wav"
            )
            response = self.chat.send_message_stream(part)
            for chunk in response:
                if self._cancel_flag:
                    break
                if chunk.text:
                    text = chunk.text
                    self._cur_query.response_text += text
                    if self.query_response_callback:
                        self.query_response_callback(self._cur_query)
                    if self.intermediate_response_text_callback:
                        self.intermediate_response_text_callback(text)
            
            if not self._cancel_flag:
                self._cur_query.done = True
                self._cur_query.duration = time.time() - self._cur_query.start_time
                if self.query_response_callback:
                    self.query_response_callback(self._cur_query)
                self._set_state(self.STATE_IDLE)
        except Exception:
            traceback.print_exc()
            self._set_state(self.STATE_IDLE)

    def push_pcm16_frames(self, sample_rate:int, channel_cnt:int, frames:np.ndarray):
        if self._listening:
            self.silero.push_pcm16_frames(sample_rate, channel_cnt, frames)
    
    def set_listening(self, listening):
        if self._listening != listening:
            print("listening:",listening)
            self._listening = listening
    
    def cancel_current(self):
        self._cancel_flag = True

    def push_text(self, text):
        self.cancel_current()
        self._set_state(self.STATE_RECEIVING_RESPONSE)
        self._cur_query = Query()
        self._cur_query.query_text = text
        
        def _gen():
            self._cancel_flag = False

            # Watchdog Timer
            watchdog_triggered = [False]
            def watchdog():
                time.sleep(15)
                if self.state == self.STATE_RECEIVING_RESPONSE and not self._cancel_flag:
                    print("\n[ERROR] Gemini API timed out after 15 seconds. Canceling request.\n")
                    self._cancel_flag = True
                    self._set_state(self.STATE_IDLE)
                    watchdog_triggered[0] = True
                    
            threading.Thread(target=watchdog, daemon=True).start()

            try:
                response = self.chat.send_message_stream(text)
                for chunk in response:
                    if self._cancel_flag:
                        break
                    if chunk.text:
                        txt = chunk.text
                        self._cur_query.response_text += txt
                        if self.query_response_callback:
                            self.query_response_callback(self._cur_query)
                        if self.intermediate_response_text_callback:
                            self.intermediate_response_text_callback(txt)
                
                if not self._cancel_flag:
                    self._cur_query.done = True
                    self._cur_query.duration = time.time() - self._cur_query.start_time
                    if self.query_response_callback:
                        self.query_response_callback(self._cur_query)
                    self._set_state(self.STATE_IDLE)
            except Exception:
                traceback.print_exc()
                self._set_state(self.STATE_IDLE)
                
        threading.Thread(target=_gen, daemon=True).start()
