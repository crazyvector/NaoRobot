import os, json, urllib.request

API_KEY = os.environ.get("GEMINI_API_KEY", "AQ.Ab8RN6IksnMbIQbJFf1XQA-pmFItckanQWXcwNZGlrmQ_fwwHA")
url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:streamGenerateContent?alt=sse&key={API_KEY}"

data = {
    "contents": [{
        "parts": [{"text": "Hello, how are you?"}]
    }],
    "systemInstruction": {
        "parts": [{"text": "You are a helpful assistant."}]
    }
}
req = urllib.request.Request(url, data=json.dumps(data).encode('utf-8'), headers={'Content-Type': 'application/json'})
with urllib.request.urlopen(req) as response:
    for line in response:
        if line.strip():
            print(line.decode('utf-8').strip())
