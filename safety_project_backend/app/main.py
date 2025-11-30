# safety_project_backend/app/main.py - THE FINAL, COMPLETE VERSION

import os
import uuid
import logging
import json
import pandas as pd
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional, List
import broadcaster
import base64
import cv2
import numpy as np

from app.config import settings
from app.shared_state import analysis_jobs
from app.services.video_analyzer import SafetyAnalyzer
from app.services.report_generator import LLMReportGenerator
from app.database.database_manager import DatabaseManager
from app.services.qa_system import QASystem
from app.services.visualization_engine import SmartVisualizationEngine
from app.services.security_validator import AdvancedSecurityValidator
from i18n import TRANSLATIONS
import asyncio
from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks, WebSocket, WebSocketDisconnect

# --- Configuration ---
logging.basicConfig(level=logging.INFO)
os.makedirs(settings.SNAPSHOTS_DIR, exist_ok=True)
os.makedirs(settings.TEMP_VIDEO_DIR, exist_ok=True)

app = FastAPI(title="AI Workplace Safety API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

# Get the Redis URL from environment variables, fallback to localhost if not found
redis_url = os.getenv("REDIS_URL", "redis://localhost:6379")
broadcast = broadcaster.Broadcast(redis_url)


app = FastAPI(
    title="AI Workplace Safety API",
    on_startup=[broadcast.connect],
    on_shutdown=[broadcast.disconnect]
)

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
# --- Service Instantiation ---
db_manager = DatabaseManager()
report_generator = LLMReportGenerator()
qa_system = QASystem(db_manager=db_manager)
viz_engine = SmartVisualizationEngine()
core_analyzer = SafetyAnalyzer() 

# --- Pydantic Models ---
class JobStatusResponse(BaseModel): status: str; progress: Optional[int] = None; message: str
class ReportResponse(BaseModel): report_text: str
class QAQuery(BaseModel): question: str; language: str = "English"
class QAResponse(BaseModel): answer: str; data: List[dict]; snapshot_paths: List[str]; chart_json: Optional[str] = None
class FrameAnalysisRequest(BaseModel):
    frame_data: str
    stream_id: str
    camera_name: str
    confidence: float
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast_json(self, json_data: dict):
        for connection in self.active_connections:
            await connection.send_json(json_data)
    
    # This is a helper to call our async broadcast from a sync background task
    def broadcast_sync(self, json_data: dict):
        asyncio.run(self.broadcast_json(json_data))

manager = ConnectionManager()

# --- Background Task ---
async def run_video_analysis_task(job_id: str, video_path: str, original_filename: str, conf: float, zones: str, map_w: int, map_h: int, language: str):
    try:
        analysis_jobs[job_id] = {"status": "processing", "progress": 0, "message": "Initializing analysis..."}
        
        def progress_callback(current, total):
            if total > 0:
                progress_percent = int((current / total) * 100)
                if job_id in analysis_jobs:
                    analysis_jobs[job_id]['progress'] = progress_percent

        analyzer = SafetyAnalyzer(progress_callback=progress_callback)
        detected_events = analyzer.process_video(job_id, video_path, original_filename, conf, zones, map_w, map_h, language)
        for event in detected_events:
            await broadcast.publish(channel="live_updates", message=json.dumps(event))

        analysis_jobs[job_id]['status'] = 'completed'
        analysis_jobs[job_id]['message'] = 'Analysis complete. View the report.'
        logging.info(f"Job {job_id} completed successfully.")

    except Exception as e:
        logging.error(f"Error in background task for job {job_id}: {e}", exc_info=True)
        analysis_jobs[job_id]['status'] = 'failed'
        analysis_jobs[job_id]['message'] = f"An error occurred: {str(e)}"

# --- API Endpoints ---
@app.post("/api/v1/videos/analyze")
async def analyze_video(background_tasks: BackgroundTasks, video: UploadFile = File(...), confidence: float = Form(...), zones: str = Form(...), map_width: int = Form(...), map_height: int = Form(...), language: str = Form("English")):
    job_id = str(uuid.uuid4())
    file_path = os.path.join(settings.TEMP_VIDEO_DIR, f"{job_id}_{video.filename}")
    with open(file_path, "wb") as buffer: buffer.write(await video.read())
    
    background_tasks.add_task(run_video_analysis_task, job_id, file_path, video.filename, confidence, zones, map_width, map_height, language)
    return {"job_id": job_id, "message": "Video upload successful. Analysis has started."}

@app.post("/api/v1/analyze_frame")
async def analyze_single_frame(request: FrameAnalysisRequest):
    """
    Receives a single frame (as base64) from the live ingestion service and processes it.
    This is designed for low-latency, real-time analysis.
    """
    # 1. Decode the image
    try:
        frame_bytes = base64.b64decode(request.frame_data)
        frame_np = np.frombuffer(frame_bytes, dtype=np.uint8)
        frame = cv2.imdecode(frame_np, cv2.IMREAD_COLOR)
        
        if frame is None:
            raise ValueError("Could not decode image from base64 data.")

    except Exception as e:
        logging.error(f"Frame decode error: {e}", exc_info=True)
        raise HTTPException(status_code=400, detail="Invalid frame data provided.")

    # 2. Perform analysis synchronously (low-latency)
    # The core_analyzer instance is already defined above
    events = core_analyzer.analyze_frame(
        frame=frame,
        stream_id=request.stream_id,
        camera_name=request.camera_name,
        conf_thr=request.confidence
    )

    # 3. Broadcast new events to all connected WebSocket clients
    if events:
        for event in events:
            # Broadcast the new event to the live dashboard
            await broadcast.publish(channel="live_updates", message=json.dumps(event))
            
    return {"status": "Analysis complete", "detections": len(events)}

@app.websocket("/ws/live_updates")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    try:
        async with broadcast.subscribe(channel="live_updates") as subscriber:
            async for event in subscriber:
                try:
                    # The message from redis is a string, so we parse it back to JSON
                    await websocket.send_json(json.loads(event.message))
                except WebSocketDisconnect:
                    # This is the key: if the client is gone, log it calmly and break the loop.
                    logging.info(f"Client disconnected: {websocket.client}. Closing subscription.")
                    break
    except Exception as e:
        # Catch any other unexpected errors during the WebSocket lifecycle
        logging.error(f"An error occurred in the WebSocket endpoint: {e}")
    finally:
        logging.info(f"WebSocket connection closed for client: {websocket.client}")

@app.get("/api/v1/videos/status/{job_id}", response_model=JobStatusResponse)
async def get_analysis_status(job_id: str):
    job = analysis_jobs.get(job_id)
    if not job: raise HTTPException(status_code=404, detail="Job not found")
    return job

@app.get("/api/v1/translations")
async def get_translations(): return TRANSLATIONS

@app.get("/api/v1/events")
async def get_all_events():
    try:
        with db_manager.get_connection() as conn:
            df = pd.read_sql_query("SELECT * FROM events ORDER BY timestamp DESC", conn)
            return df.where(pd.notna(df), None).to_dict(orient='records')
    except Exception as e:
        logging.error(f"Failed to fetch events: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Could not retrieve events.")

@app.get("/api/v1/events/{event_id}/report", response_model=ReportResponse)
async def get_event_report(event_id: int, language: str = "English"):
    # This endpoint is now robust from our previous fixes
    with db_manager.get_connection() as conn:
        event_df = pd.read_sql_query("SELECT * FROM events WHERE id = ?", conn, params=(event_id,))
    if event_df.empty: raise HTTPException(status_code=404, detail=f"Event with ID {event_id} not found.")
    event_data = event_df.to_dict(orient='records')[0]
    if event_data.get('details'):
        try: event_data['details'] = json.loads(event_data['details'])
        except (json.JSONDecodeError, TypeError): pass
    report_text = report_generator.generate_incident_report(event_data, language)
    if "Error:" in report_text: raise HTTPException(status_code=502, detail=report_text)
    return ReportResponse(report_text=report_text)

@app.post("/api/v1/qa/ask", response_model=QAResponse)
async def ask_question(query: QAQuery):
    # This endpoint is also robust
    answer, data_df = qa_system.ask(query.question, query.language)
    if not data_df.empty and 'error' in str(data_df.columns[0]).lower():
        return QAResponse(answer=answer, data=[], snapshot_paths=[], chart_json=None)
    chart_json = viz_engine.generate_chart_json(data_df, query.question, query.language)
    snapshot_paths = [f"/{path}" for path in data_df['snapshot_path'].dropna().tolist()] if 'snapshot_path' in data_df else []
    df_for_display = data_df.drop(columns=['snapshot_path'], errors='ignore')
    return QAResponse(answer=answer, data=df_for_display.to_dict(orient='records'), snapshot_paths=snapshot_paths, chart_json=chart_json)

# --- Static Files & Startup ---
app.mount(f"/{settings.SNAPSHOTS_DIR}", StaticFiles(directory=settings.SNAPSHOTS_DIR), name="snapshots")

@app.on_event("startup")
def startup_event():
    logging.info("Application startup: Initializing database...")
    db_manager._create_table()

@app.get("/")
def read_root(): return {"message": "Welcome to the AI Safety Monitoring API"}
