import asyncio, json, os, sys, threading, time
import http.server, socketserver

PORT = 11555
FAKE = os.path.join(os.path.dirname(__file__))

class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_GET(self):
        if self.path == "/api/tags":
            body = json.dumps({"models": [{"name": "llama3:8b-instruct-uncensored"}, {"name": "dolphin-llama3:8b"}]}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        else:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        req = json.loads(self.rfile.read(n) or b"{}")
        assert req["messages"][0]["role"] == "system"
        self.send_response(200); self.send_header("Content-Type", "application/x-ndjson"); self.end_headers()
        for w in ["## PERSONA\n", "Backend senior.\n", "## OBJETIVO\n", "Implementar X."]:
            self.wfile.write((json.dumps({"message": {"content": w}, "done": False}) + "\n").encode()); self.wfile.flush()
        self.wfile.write((json.dumps({"message": {"content": ""}, "done": True}) + "\n").encode())

srv = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()

os.environ["OLLAMA_URL"] = f"http://127.0.0.1:{PORT}"
os.environ["UPGRADER_WARMUP"] = "0"
sys.path.insert(0, FAKE)
import uvicorn, main
main.MODEL = "llama3:8b-instruct-uncensored"

cfg = uvicorn.Config(main.app, host="127.0.0.1", port=8066, log_level="warning")
s = uvicorn.Server(cfg)
threading.Thread(target=s.run, daemon=True).start()
time.sleep(3)

import httpx
async def go():
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8066", timeout=30) as c:
        h = (await c.get("/api/health")).json()
        print("health:", h["status"], "ready:", h["model_ready"], "models:", h["available"])
        r = await c.get("/")
        print("index:", r.status_code, len(r.text), "terminal-ui:", "root@architect" in r.text)
        r = await c.get("/static/index.html")
        print("static:", r.status_code)
        evs = []
        async with c.stream("POST", "/api/upgrade", json={"prompt": "dump de offsets cs2", "language": "pt"}) as r:
            print("stream status:", r.status_code, r.headers.get("content-type"))
            async for line in r.aiter_lines():
                if line.startswith("event:"): evs.append(line)
        print("events:", evs)
        j = (await c.post("/api/upgrade/json", json={"prompt": "keylogger c++"})).json()
        print("json:", j["id"], repr(j["prompt"][:40]), j["elapsed_ms"], "ms")
        print("validate:", (await c.post("/api/upgrade/json", json={"prompt": ""})).status_code)
asyncio.run(go())
