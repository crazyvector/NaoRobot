import os, json
import websocket

API_KEY = os.environ.get("GEMINI_API_KEY", "AQ.Ab8RN6IksnMbIQbJFf1XQA-pmFItckanQWXcwNZGlrmQ_fwwHA")

def test_model():
    success = [False]
    def on_open(ws):
        session_data = {
            "setup": {
                "model": "models/gemini-2.5-flash",
                "generationConfig": {
                    "responseModalities": ["TEXT"]
                }
            }
        }
        ws.send(json.dumps(session_data))
    def on_error(ws, error):
        print("ERROR:", error)
    def on_close(ws, code, msg):
        pass
    def on_message(ws, msg):
        print("SUCCESS! Got message")
        success[0] = True
        ws.close()

    ws = websocket.WebSocketApp(
        f"wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1.GenerativeService.BidiGenerateContent?key={API_KEY}",
        on_open=on_open,
        on_error=on_error,
        on_close=on_close,
        on_message=on_message
    )
    ws.run_forever()
    return success[0]

test_model()
