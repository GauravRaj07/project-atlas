import os, json, re, threading, time
import requests
from dotenv import load_dotenv

load_dotenv()

class VisionGrounder:
    """Async-ready grounding adapter. Returns bbox [x,y,w,h] and optional HSV color."""
    def __init__(self):
        self.url = os.getenv("VISION_API_URL", "").strip()
        self.key = os.getenv("VISION_API_KEY", "").strip()
        self.model = os.getenv("VISION_MODEL", "").strip()

    def ground(self, frame, description):
        h, w = frame.shape[:2]
        if not self.url or not self.key or not self.model:
            # Offline fallback: central ROI, useful for synthetic/demo tests only.
            return {"bbox": [int(w*.30), int(h*.30), int(w*.40), int(h*.40)],
                    "source": "offline_mock"}

        import cv2, base64
        ok, encoded = cv2.imencode(".jpg", frame)
        if not ok:
            raise RuntimeError("Could not encode frame")
        import base64
        image = base64.b64encode(encoded.tobytes()).decode()
        prompt = (
            "Locate this object in the image: " + description +
            ". Return ONLY JSON: {\"bbox\":[x,y,width,height],"
            "\"present\":true}. Coordinates are pixel coordinates in this image. "
            "If absent return {\"present\":false}."
        )
        payload = {"model": self.model, "messages": [{"role":"user","content":[
            {"type":"text","text":prompt},
            {"type":"image_url","image_url":{"url":"data:image/jpeg;base64,"+image}}
        ]}], "temperature":0}
        response = requests.post(self.url, headers={
            "Authorization":"Bearer "+self.key,
            "Content-Type":"application/json"
        }, json=payload, timeout=20)
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        match = re.search(r"\{.*\}", content, re.S)
        if not match:
            raise ValueError("Grounder did not return JSON")
        result = json.loads(match.group())
        if not result.get("present", True):
            return {"present":False, "source":"api"}
        result["source"] = "api"
        return result

class AsyncGroundingWorker:
    def __init__(self, grounder):
        self.grounder = grounder
        self.lock = threading.Lock()
        self.result = None
        self.error = None
        self.started = False
        self.last_sync = 0

    def submit(self, frame, description):
        with self.lock:
            if self.started:
                return False
            self.started = True
        snapshot = frame.copy()
        def work():
            try:
                value = self.grounder.ground(snapshot, description)
                with self.lock:
                    self.result = value
                    self.error = None
                    self.last_sync = time.time()
            except Exception as exc:
                with self.lock:
                    self.error = str(exc)
            finally:
                with self.lock:
                    self.started = False
        threading.Thread(target=work, daemon=True).start()
        return True

    def latest(self):
        with self.lock:
            return self.result, self.error, self.last_sync, self.started
