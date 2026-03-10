from flask import Flask, request, jsonify, Response, stream_with_context
from flask_cors import CORS
import requests
import os
import json
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
CORS(app, resources={
    r"/api/*": {
        "origins": "*",
        "methods": ["POST", "GET", "OPTIONS"],
        "allow_headers": ["Content-Type", "Authorization"]
    }
})

OPENROUTER_API_KEY = os.getenv('OPENROUTER_API_KEY')
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "meta-llama/llama-3-8b-instruct"

@app.route('/api/chat', methods=['POST'])
def chat():
    """Non-streaming endpoint (fallback)"""
    try:
        data = request.json
        messages = data.get('messages', [])
        
        if not OPENROUTER_API_KEY:
            return jsonify({"success": False, "error": "API key not configured"}), 400
        
        headers = {
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:3000",
            "X-Title": "ChatGPT Clone"
        }
        
        payload = {
            "model": MODEL,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 1000
        }
        
        response = requests.post(OPENROUTER_URL, headers=headers, json=payload, timeout=30)
        response.raise_for_status()
        result = response.json()
        
        return jsonify({
            "success": True,
            "message": result['choices'][0]['message']['content']
        })
        
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/chat/stream', methods=['POST', 'OPTIONS'])
def chat_stream():
    """Streaming endpoint"""
    if request.method == 'OPTIONS':
        return '', 204
        
    @stream_with_context
    def generate():
        try:
            data = request.json
            messages = data.get('messages', [])
            
            if not OPENROUTER_API_KEY:
                yield f"data: {json.dumps({'error': 'API key not configured'})}\n\n"
                return
            
            headers = {
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "http://localhost:3000",
                "X-Title": "ChatGPT Clone"
            }
            
            payload = {
                "model": MODEL,
                "messages": messages,
                "temperature": 0.7,
                "max_tokens": 1000,
                "stream": True
            }
            
            response = requests.post(
                OPENROUTER_URL,
                headers=headers,
                json=payload,
                stream=True,
                timeout=60
            )
            
            for line in response.iter_lines():
                if line:
                    line = line.decode('utf-8')
                    if line.startswith('data: '):
                        data_str = line[6:]
                        if data_str == '[DONE]':
                            break
                        try:
                            chunk = json.loads(data_str)
                            if 'choices' in chunk and len(chunk['choices']) > 0:
                                delta = chunk['choices'][0].get('delta', {})
                                if 'content' in delta:
                                    yield f"data: {json.dumps({'content': delta['content']})}\n\n"
                        except json.JSONDecodeError:
                            continue
                            
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
    
    return Response(
        generate(),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'X-Accel-Buffering': 'no',
            'Access-Control-Allow-Origin': '*'
        }
    )

@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({
        "status": "healthy",
        "model": MODEL,
        "streaming": True
    })

if __name__ == '__main__':
    app.run(debug=True, port=5000, host='0.0.0.0')