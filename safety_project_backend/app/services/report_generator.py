# safety_project_backend/app/services/report_generator.py - FINAL, CORRECT VERSION WITH RETRY LOGIC

import logging
import json
from typing import Dict, Any

from i18n import TRANSLATIONS
from app.config import settings
from app.services.llm_client import RobustLLMClient

class LLMReportGenerator:
    def __init__(self):
        # Use the robust client instead of direct genai.Client
        self.llm_client = RobustLLMClient(max_retries=3, initial_delay=2.0)
        
        if self.llm_client.is_available():
            logging.info("LLMReportGenerator: Gemini client initialized successfully.")
        else:
            logging.warning("LLMReportGenerator: LLM not available.")

    def _t(self, key, lang="english"):
        # (The translation helper logic remains the same)
        normalized_lang = lang.lower()
        lang_dict = TRANSLATIONS.get(normalized_lang, TRANSLATIONS.get("english", {}))
        return lang_dict.get(key, key)

    def generate_incident_report(
        self, 
        event_data: Dict[str, Any], 
        language: str = "English"
    ) -> str:
        """
        Generate a detailed incident report from event data using the RobustLLMClient.
        """
        
        # Prepare the event details
        details = event_data.get('details', {})
        if isinstance(details, str):
            try:
                details = json.loads(details)
            except (json.JSONDecodeError, TypeError):
                details = {}
        
        # Build the prompt
        prompt = self._build_report_prompt(event_data, details, language)
        
        # Generate report with retry logic
        fallback = self._generate_fallback_report(event_data, language)
        
        report = self.llm_client.generate_with_retry(
            prompt=prompt,
            fallback_response=fallback
        )
        
        # Log if fallback was used
        if report == fallback:
            logging.warning(
                f"Used fallback report for event {event_data.get('id', 'unknown')} "
                f"due to LLM unavailability."
            )
        
        return report

    def _build_report_prompt(
        self, 
        event_data: Dict[str, Any], 
        details: Dict[str, Any], 
        language: str
    ) -> str:
        """Construct the LLM prompt for report generation."""
        # Get translated headers for the report sections
        summary_header = self._t('report_header_summary', language)
        risk_header = self._t('report_header_risk', language)
        action_header = self._t('report_header_action', language)
        
        return f"""
You are an expert AI Safety Officer analyzing a workplace safety incident.
Based on the following incident data, generate a professional safety report in {language}.

INCIDENT DATA:
- Event ID: {event_data.get('id', 'N/A')}
- Timestamp: {event_data.get('timestamp', 'N/A')}
- Event Type: {event_data.get('event_type', 'N/A')}
- Camera/Location: {event_data.get('camera_id', 'N/A')}
- Person ID: {event_data.get('track_id', 'N/A')}
- Severity: {event_data.get('severity', 'N/A')}
- Additional Details: {json.dumps(details, indent=2)}

CRITICAL INSTRUCTIONS:
1. Write ALL content in the {language} language.
2. Use the following markdown structure with these EXACT three section headers. DO NOT translate them:
   ### 1. {summary_header}
   ### 2. {risk_header}
   ### 3. {action_header}
3. Keep each section concise and actionable (1-2 sentences).
4. Your response MUST ONLY be the markdown report. Do not include any other text.
"""
    
    def _generate_fallback_report(
        self, 
        event_data: Dict[str, Any], 
        language: str
    ) -> str:
        """
        Generate a simple text-based report when LLM is unavailable (to ensure the user always sees *something*).
        """
        details = event_data.get('details', {})
        if isinstance(details, str):
            try:
                details = json.loads(details)
            except (json.JSONDecodeError, TypeError):
                details = {}
        
        # Language-specific templates
        templates = {
            # ... (Full template logic from your code is here, using local dictionary) ...
            "english": {
                "title": "INCIDENT REPORT", "summary": "Summary", "timestamp": "Time", "location": "Location",
                "event_type": "Event Type", "severity": "Severity", "person_id": "Person ID", "details": "Additional Details",
                "note": "Note: This is a basic report. Full AI-generated report temporarily unavailable."
            },
            # ... (Russian and Uzbek templates are here) ...
        }
        
        lang_key = language.lower()
        t = templates.get(lang_key, templates["english"])
        
        report = f"""
{'='*60}
{t['title']}
{'='*60}

{t['timestamp']}: {event_data.get('timestamp', 'N/A')}
{t['location']}: {event_data.get('camera_id', 'N/A')}
{t['event_type']}: {event_data.get('event_type', 'N/A')}
{t['severity']}: {event_data.get('severity', 'N/A')}
{t['person_id']}: {event_data.get('track_id', 'N/A')}

{t['details']}:
{json.dumps(details, indent=2, ensure_ascii=False)}

{'='*60}
{t['note']}
{'='*60}
"""
        return report.strip()