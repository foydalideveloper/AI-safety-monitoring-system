# safety_project_backend/app/services/video_analyzer.py - COMPLETE FIXED VERSION

import cv2
import numpy as np
import logging
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import List, Tuple, Callable, Optional

from ultralytics import YOLO
from app.config import settings
from app.database.database_manager import DatabaseManager
from app.services.notification_service import NotificationService

class ComplianceStatus(Enum): 
    COMPLIANT = "Compliant"
    NON_COMPLIANT = "Non-Compliant"

@dataclass
class PersonState:
    track_id: int
    last_seen_frame: int
    zone_id: int = 0
    zone_entry_frame: int = -1
    zone_alert_sent: bool = False
    ppe_status: ComplianceStatus = ComplianceStatus.COMPLIANT
    non_compliant_streak: int = 0
    compliant_streak: int = 0
    ppe_alert_sent: bool = False
    last_bbox: Tuple[int, int, int, int] = (0, 0, 0, 0)
    last_violation_type: str = ""

class SafetyAnalyzer:
    def __init__(self, progress_callback: Optional[Callable] = None):
        self.progress_callback = progress_callback
        self.snapshot_dir = Path(settings.SNAPSHOTS_DIR)
        self.snapshot_dir.mkdir(exist_ok=True)
        try:
            self.model = YOLO(settings.MODEL_PATH)
            self.violation_classes = {name for name in self.model.names.values() if 'NO-' in name}
        except Exception as e:
            logging.error(f"FATAL: Could not load YOLO model: {e}", exc_info=True)
            raise e
        self.db_manager = DatabaseManager()
        self.notifier = NotificationService()
        logging.info("SafetyAnalyzer initialized.")

    def _associate_ppe_to_person(self, person_bbox, violation_bbox):
        vx1, vy1, vx2, vy2 = violation_bbox
        v_center_x, v_center_y = (vx1 + vx2) / 2, (vy1 + vy2) / 2
        px1, py1, px2, py2 = person_bbox
        return px1 < v_center_x < px2 and py1 < v_center_y < py2

    def _parse_zones(self, zones_str: str, target_w: int, target_h: int, map_w: int, map_h: int) -> List[np.ndarray]:
        zones = []
        if not all([zones_str, map_w > 0, map_h > 0]): 
            return zones
        x_scale, y_scale = target_w / map_w, target_h / map_h
        for line in zones_str.strip().split('\n'):
            try:
                coords = [int(c.strip()) for c in line.split(',')]
                scaled_coords = [int(coords[i] * x_scale) if i % 2 == 0 else int(coords[i] * y_scale) for i in range(len(coords))]
                if len(scaled_coords) >= 6: 
                    zones.append(np.array(scaled_coords, np.int32).reshape((-1, 1, 2)))
            except (ValueError, IndexError): 
                logging.warning(f"Skipping invalid zone: {line}")
        return zones

    def _is_in_zone(self, bbox: Tuple, zones: List) -> int:
        if not zones: 
            return 0
        x1, _, x2, y2 = bbox
        bottom_center = (int((x1 + x2) / 2), y2)
        for i, zone_poly in enumerate(zones):
            if cv2.pointPolygonTest(zone_poly, bottom_center, False) >= 0: 
                return i + 1
        return 0
    
    def analyze_frame(self, frame: np.ndarray, stream_id: str, camera_name: str, conf_thr: float) -> list[dict]:
        """
        Performs single-frame, low-latency analysis for live streams.
        """
        
        # 1. Image Preprocessing (Resize/Scale)
        target_w = 1280
        (orig_h, orig_w) = frame.shape[:2]
        target_h = int(target_w * (orig_h / orig_w))
        resized_frame = cv2.resize(frame, (target_w, target_h))

        # 2. Run the YOLO Model (using detect, not track)
        results = self.model(resized_frame, conf=conf_thr, verbose=False)
        
        detected_events = []

        if results[0].boxes and len(results[0].boxes) > 0:
            for idx, box in enumerate(results[0].boxes.cpu().numpy()):
                class_name = self.model.names.get(int(box.cls[0]))
                
                # FIX: Generate safe ID since box.id is None when using detect()
                track_id_safe = int(hash(f"{stream_id}_{datetime.now().timestamp()}_{idx}") % 100000)

                # Simplified logic: if it's a violation class, log it immediately.
                if class_name in self.violation_classes:
                    # 3. Create Event Data
                    event_type = "PPE Violation"
                    severity = "High"
                    
                    # 4. Save Snapshot
                    snapshot_filename = f"{stream_id}_live_{datetime.now().strftime('%H%M%S%f')}_ppe.jpg"
                    snapshot_path = self.snapshot_dir / snapshot_filename
                    cv2.imwrite(str(snapshot_path.resolve()), frame)
                    
                    details = {"violation_type": class_name, "track_id": track_id_safe}
                    event_data = {
                        "timestamp": datetime.now().isoformat(), 
                        "event_type": event_type, 
                        "camera_id": camera_name, 
                        "track_id": track_id_safe, 
                        "details": details, 
                        "snapshot_path": str(snapshot_path), 
                        "severity": severity
                    }
                    
                    # 5. Log to DB and Append to return list
                    self.db_manager.log_event(event_data)
                    detected_events.append(event_data)

                    # 6. Send Immediate Alert 
                    self.notifier.send_alert_with_image(
                        f"LIVE ALERT: {camera_name} - {class_name} detected.", 
                        str(snapshot_path)
                    )

        return detected_events
    
    def _translate_alert(self, message: str, language: str) -> str:
        translations = {
            "russian": {
                "ALERT: Person (ID {track_id}) in Zone {zone_id} for {duration:.1f}s.": "ТРЕВОГА: Человек (ID {track_id}) в Зоне {zone_id} в течение {duration:.1f}с.",
                "ALERT: Person (ID {track_id}) has a {violation_type} violation for {duration:.1f}s.": "ТРЕВОГА: У человека (ID {track_id}) нарушение ({violation_type}) в течение {duration:.1f}с."
            },
            "uzbek": {
                "ALERT: Person (ID {track_id}) in Zone {zone_id} for {duration:.1f}s.": "DIQQAT: Shaxs (ID {track_id}) {zone_id}-zonada {duration:.1f} soniya davomida.",
                "ALERT: Person (ID {track_id}) has a {violation_type} violation for {duration:.1f}s.": "DIQQAT: Shaxsda (ID {track_id}) {violation_type} qoidabuzarligi {duration:.1f} soniya davomida aniqlandi."
            }
        }
        return translations.get(language.lower(), {}).get(message, message)

    def process_video(self, job_id: str, video_path: str, original_filename: str, conf_thr: float, zones_str: str, map_w: int, map_h: int, language: str) -> List[dict]:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened(): 
            raise IOError(f"Could not open video file: {video_path}")
        
        detected_events = []
        
        try:
            fps = cap.get(cv2.CAP_PROP_FPS) or 30
            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            target_w = 1280
            target_h = int(target_w * (cap.get(cv2.CAP_PROP_FRAME_HEIGHT) / cap.get(cv2.CAP_PROP_FRAME_WIDTH)))
            zones = self._parse_zones(zones_str, target_w, target_h, map_w, map_h)
            person_tracker = {}

            VIOLATION_CONFIRMATION_FRAMES = int(fps * 0.8)
            COMPLIANCE_RECOVERY_FRAMES = int(fps * 1.0)
            ZONE_ALERT_FRAMES = int(fps * 1.0)
            TRACKING_TIMEOUT_FRAMES = int(fps * 3.0)
            
            for frame_num in range(total_frames):
                success, frame = cap.read()
                if not success: 
                    break
                if frame_num % 2 != 0: 
                    continue
                if self.progress_callback: 
                    self.progress_callback(frame_num + 1, total_frames)
                
                resized_frame = cv2.resize(frame, (target_w, target_h))
                results = self.model.track(resized_frame, persist=True, conf=conf_thr, verbose=False)
                
                if results[0].boxes is None or results[0].boxes.id is None: 
                    continue
                
                boxes = results[0].boxes.cpu().numpy()
                person_detections = [b for b in boxes if self.model.names.get(int(b.cls[0])) == 'Person']
                violation_detections = [b for b in boxes if self.model.names.get(int(b.cls[0])) in self.violation_classes]

                for p_det_box in person_detections:
                    track_id = int(p_det_box.id[0])
                    state = person_tracker.setdefault(track_id, PersonState(track_id=track_id, last_seen_frame=frame_num))
                    state.last_seen_frame, state.last_bbox = frame_num, tuple(map(int, p_det_box.xyxy[0]))

                    def create_and_save_snapshot(event_type: str) -> str:
                        snapshot_filename = f"{job_id}_frame_{frame_num}_{event_type}.jpg"
                        snapshot_path = self.snapshot_dir / snapshot_filename
                        cv2.imwrite(str(snapshot_path.resolve()), frame)
                        return str(snapshot_path)

                    zone_id = self._is_in_zone(state.last_bbox, zones)
                    if zone_id > 0:
                        if state.zone_entry_frame == -1: 
                            state.zone_entry_frame = frame_num
                        if not state.zone_alert_sent and (frame_num - state.zone_entry_frame) > ZONE_ALERT_FRAMES:
                            duration = (frame_num - state.zone_entry_frame) / fps
                            snapshot_path_str = create_and_save_snapshot("zone")
                            details = {"zone_id": zone_id, "duration_seconds": round(duration, 1)}
                            event_data = {
                                "timestamp": datetime.now().isoformat(), 
                                "event_type": "Zone Intrusion", 
                                "camera_id": original_filename, 
                                "track_id": track_id, 
                                "details": details, 
                                "snapshot_path": snapshot_path_str, 
                                "severity": "Medium"
                            }
                            self.db_manager.log_event(event_data)
                            detected_events.append(event_data)
                            
                            alert_template = "ALERT: Person (ID {track_id}) in Zone {zone_id} for {duration:.1f}s."
                            message = self._translate_alert(alert_template, language).format(track_id=track_id, zone_id=zone_id, duration=duration)
                            self.notifier.send_alert_with_image(message, snapshot_path_str)
                            state.zone_alert_sent = True
                    else:
                        state.zone_entry_frame = -1
                        state.zone_alert_sent = False
                    
                    associated_violations = [v_box for v_box in violation_detections if self._associate_ppe_to_person(state.last_bbox, tuple(map(int, v_box.xyxy[0])))]
                    if associated_violations:
                        state.non_compliant_streak += 2
                        state.compliant_streak = 0
                        if not state.ppe_alert_sent and state.non_compliant_streak > VIOLATION_CONFIRMATION_FRAMES:
                            duration = (state.non_compliant_streak / fps) * 2
                            violation_type = self.model.names.get(int(associated_violations[0].cls[0]), "PPE Violation")
                            snapshot_path_str = create_and_save_snapshot("ppe")
                            details = {"violation_type": violation_type, "duration_seconds": round(duration, 1)}
                            event_data = {
                                "timestamp": datetime.now().isoformat(), 
                                "event_type": "PPE Violation", 
                                "camera_id": original_filename, 
                                "track_id": track_id, 
                                "details": details, 
                                "snapshot_path": snapshot_path_str, 
                                "severity": "High"
                            }
                            self.db_manager.log_event(event_data)
                            detected_events.append(event_data)

                            alert_template = "ALERT: Person (ID {track_id}) has a {violation_type} violation for {duration:.1f}s."
                            message = self._translate_alert(alert_template, language).format(track_id=track_id, violation_type=violation_type, duration=duration)
                            self.notifier.send_alert_with_image(message, snapshot_path_str)
                            state.ppe_alert_sent = True
                    else:
                        state.compliant_streak += 1
                        if state.compliant_streak > COMPLIANCE_RECOVERY_FRAMES:
                            state.non_compliant_streak = 0
                            state.ppe_alert_sent = False

                expired_ids = [tid for tid, state in person_tracker.items() if frame_num - state.last_seen_frame > TRACKING_TIMEOUT_FRAMES]
                for tid in expired_ids: 
                    del person_tracker[tid]
        
        finally:
            if cap: 
                cap.release()
        
        return detected_events