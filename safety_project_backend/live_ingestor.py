import cv2
import requests
import time
import base64
import numpy as np
import logging

# --- Configuration ---
RTSP_URL = 0  # Webcam
API_ENDPOINT = "http://172.30.1.75:8000/api/v1/analyze_frame"
STREAM_ID = "CAM_42_GATE_A"
CONFIDENCE = 0.5
FRAME_RATE_LIMIT = 2  # Reduced FPS to give the server time to breathe

logging.basicConfig(level=logging.INFO, format='%(asctime)s - Ingestor - %(levelname)s - %(message)s')

def analyze_live_stream():
    logging.info(f"Connecting to video source: {RTSP_URL}")
    cap = cv2.VideoCapture(RTSP_URL)

    if not cap.isOpened():
        logging.error("FATAL: Could not open video source.")
        return

    logging.info("Successfully connected. Starting ingestion loop.")
    
    while True:
        start_time = time.time()
        success, frame = cap.read()
        
        if not success:
            logging.warning("Stream ended. Retrying...")
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            time.sleep(3)
            continue

        # --- OPTIMIZATION 1: RESIZE IMAGE ---
        # Resize to 640px width. This makes the AI 4x faster compared to 1080p
        height, width = frame.shape[:2]
        new_width = 480
        new_height = int(height * (new_width / width))
        frame_resized = cv2.resize(frame, (new_width, new_height))

        # Encode
        _, buffer = cv2.imencode('.jpg', frame_resized)
        frame_base64 = base64.b64encode(buffer).decode('utf-8')
        
        payload = {
            "frame_data": frame_base64,
            "stream_id": STREAM_ID,
            "camera_name": "Gate A Inspection Camera",
            "confidence": CONFIDENCE
        }
        
        try:
            # --- OPTIMIZATION 2: INCREASE TIMEOUT ---
            # Increased from 5s to 30s to allow Docker CPU to catch up
            response = requests.post(API_ENDPOINT, json=payload, timeout=30)
            
            if response.status_code == 200:
                detections = response.json().get('detections', 0)
                logging.info(f"✅ Sent. Status: 200. Detections: {detections}")
            else:
                logging.warning(f"Server error: {response.status_code}")
            
        except requests.exceptions.ReadTimeout:
            logging.warning("⏳ Timeout: Server is processing slowly (Docker CPU load). Skipping frame.")
        except requests.exceptions.RequestException as e:
            logging.error(f"Connection Error: {e}")
            
        # Basic rate limiting
        time.sleep(1 / FRAME_RATE_LIMIT)

if __name__ == "__main__":
    analyze_live_stream()