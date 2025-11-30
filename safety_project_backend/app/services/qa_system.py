# safety_project_backend/app/services/qa_system.py - THE ABSOLUTE FINAL, COMPLETE AND CORRECT VERSION

import logging
import re
import pandas as pd
from typing import Tuple
from google import genai

from app.config import settings
from app.database.database_manager import DatabaseManager
from app.services.security_validator import AdvancedSecurityValidator
from app.services.llm_client import RobustLLMClient

class QASystem:
    """
    Handles the entire Text-to-SQL and Q&A pipeline, enabling natural language queries
    against the safety events database.
    """
    def __init__(self, db_manager: DatabaseManager):
        self.db_manager = db_manager
        self.security_validator = AdvancedSecurityValidator()
        self.llm_client = RobustLLMClient(max_retries=3, initial_delay=2.0)
        
        if self.llm_client.is_available():
            logging.info("QASystem: LLM Client initialized successfully.")
        else:
            logging.warning("QASystem: LLM not initialized due to missing API key.")

    def ask(self, user_question: str, language: str = "english") -> Tuple[str, pd.DataFrame]:
        """Orchestrates the full Text-to-SQL pipeline."""
        
        # Step 1: Convert question to SQL (uses the RobustLLMClient with retry)
        sql_query_raw = self._get_sql_from_question(user_question)
        
        if "QUERY_ERROR" in sql_query_raw or "Unable to generate" in sql_query_raw:
             return ("I'm having trouble connecting to the AI service right now. Please try again in a moment.", pd.DataFrame([{"error": sql_query_raw}]))

        # Step 2: Clean and validate the generated SQL (The missing method is here)
        cleaned_sql = self._aggressively_clean_sql(sql_query_raw)
        if not cleaned_sql:
            return ("Sorry, I could not generate a valid database query.", pd.DataFrame([{"error": "LLM returned an empty query."}]))
        
        # Step 3: Security validation
        security_result = self.security_validator.validate_query(cleaned_sql)
        if not security_result.is_safe:
            logging.warning(f"Blocked unsafe query: '{cleaned_sql}'. Reason: {security_result.reason}")
            return ("For security reasons, I could not execute the generated query.", pd.DataFrame([{"error": security_result.reason}]))

        # Step 4: Execute the query
        query_result_df = self._execute_sql_query(cleaned_sql)
        
        # Step 5: Generate natural language response
        natural_language_response = self._get_natural_language_response(user_question, query_result_df, language)
        
        return natural_language_response, query_result_df

    def _get_sql_from_question(self, user_question: str) -> str:
        """Uses an LLM with your proven Gradio prompt to convert a natural language question into an SQL query."""
        if not self.llm_client.is_available(): return "QUERY_ERROR: LLM is not configured."

        # --- YOUR DEFINITIVE, WORKING GRADIO PROMPT ---
        master_prompt_template = """
        You are a Text-to-SQL bot. Your sole purpose is to convert a user's question into a valid SQLite query.
        **CRITICAL INSTRUCTIONS:**
        - Your output MUST be ONLY the raw SQLite query.
        - DO NOT provide any explanation, comments (like -- or /*), or any text other than the SQL code itself.
        - DO NOT wrap the SQL in Markdown backticks (```).

        Here is the database schema you must use:
        Table: "events"
        Columns:
        - id (INTEGER, PRIMARY KEY)
        - timestamp (TEXT, ISO 8601 format like '2025-11-05T19:10:19.964928')
        - event_type (TEXT: "Zone Intrusion" or "PPE Violation")
        - camera_id (TEXT)
        - track_id (INTEGER)
        - details (TEXT, JSON string)
        - severity (TEXT)
        - snapshot_path (TEXT)

        **IMPORTANT SQL LITE DATE/TIME RULES:**
        - To filter by time, you MUST use the `datetime()` function on the `timestamp` column.
        - Use `datetime('now')` for the current time.
        - Use `datetime('now', '-7 days')` for 7 days ago.
        - Use `datetime('now', '-1 months')` for one month ago.
        - Use `datetime('now', '-24 hours')` for 24 hours ago.
        - When ordering by time, you MUST specify the column: `ORDER BY timestamp DESC`.
        - To get the snapshot path, you MUST SELECT the `snapshot_path` column.

        ---
        Examples:
        Question: "how many total alerts?"
        SQL Query: SELECT COUNT(*) FROM events;

        Question: "what were the last 2 snapshots?"
        SQL Query: SELECT snapshot_path FROM events ORDER BY timestamp DESC LIMIT 2;

        Question: "show me all ppe violations from the last week"
        SQL Query: SELECT * FROM events WHERE event_type = 'PPE Violation' AND timestamp >= datetime('now', '-7 days');

        Question: "who had the most alerts in the last 24 hours?"
        SQL Query: SELECT track_id, COUNT(*) as event_count FROM events WHERE timestamp >= datetime('now', '-24 hours') GROUP BY track_id ORDER BY event_count DESC LIMIT 1;

        Question: "How many alerts were recorded today?"
        SQL Query:
        SELECT COUNT(*) FROM events WHERE date(timestamp) = date('now');

        Question: "What is the total number of safety events this week?"
        SQL Query:
        SELECT COUNT(*) FROM events WHERE timestamp >= datetime('now', '-7 days');

        Question: "Count all PPE violations."
        SQL Query:
        SELECT COUNT(*) FROM events WHERE event_type = 'PPE Violation';

        Question: "How many people entered restricted zones?"
        SQL Query:
        SELECT COUNT(*) FROM events WHERE event_type = 'Zone Intrusion';

        Question: "What is the total number of alerts detected across all cameras?"
        SQL Query:
        SELECT COUNT(*) FROM events;

        Question: "How many unsafe behaviors were logged yesterday?"
        SQL Query:
        SELECT COUNT(*) FROM events WHERE date(timestamp) = date('now', '-1 day');

        Question: "Show me the total number of helmet violations."
        SQL Query:
        SELECT COUNT(*) FROM events WHERE json_extract(details, '$.missing_ppe') = 'details_no-hardhat';

        Question: "How many alerts happened during the night shift?"
        (SQL assumes night = 00:00–06:00)
        SQL Query:
        SELECT COUNT(*) FROM events WHERE strftime('%H', timestamp) BETWEEN '00' AND '06';

        Question: "Count all events related to zone intrusion."
        SQL Query:
        SELECT COUNT(*) FROM events WHERE event_type = 'Zone Intrusion';

        Question: "What is the number of alerts with severity level 'high'?"
        SQL Query:
        SELECT COUNT(*) FROM events WHERE severity = 'High';
        ---
        If you cannot generate a query, you MUST return only the phrase: "QUERY_ERROR: Cannot answer question."
        User question: "{user_question}"
        SQL Query:
        """
        # --- END OF YOUR DEFINITIVE, WORKING GRADIO PROMPT ---

        try:
            # CHANGE IS HERE: Removed "model='gemini-2.5-flash'"
            # We let the client use the default MODEL_ENGINE from config
            response = self.llm_client.generate_with_retry(
                prompt=master_prompt_template.format(user_question=user_question),
                system_role="You are an expert SQL Data Scientist."
            )

            return response.strip()
        except Exception as e:
            logging.error(f"Failed to generate SQL query: {e}")
            return f"QUERY_ERROR: An exception occurred - {e}"

    def _aggressively_clean_sql(self, sql_query: str) -> str:
        """A robust function to sanitize LLM-generated SQL, removing comments and formatting."""
        if not isinstance(sql_query, str): return ""
        
        # Remove Markdown and comments
        sql_query = sql_query.strip().replace("```sql", "").replace("```", "").replace("`", "")
        sql_query = re.sub(r"/\*.*?\*/", "", sql_query, flags=re.DOTALL)
        sql_query = re.sub(r"--.*$", "", sql_query, flags=re.MULTILINE)
        
        # Find the start of the actual SQL query
        match = re.search(r"\b(SELECT|WITH)\b", sql_query, re.IGNORECASE)
        if match: sql_query = sql_query[match.start():]
        else: return ""
        
        return sql_query.strip().rstrip(';')

    def _execute_sql_query(self, sql_query: str) -> pd.DataFrame:
        """Execute the SQL query against the database."""
        return self.db_manager.execute_query(sql_query)

    def _get_natural_language_response(self, user_question: str, query_result: pd.DataFrame, language: str) -> str:
        """Convert database results into a natural language answer."""
        
        if not self.llm_client.is_available(): return "LLM service is not available."
        
        # Check for error columns in the dataframe
        if not query_result.empty and 'error' in str(query_result.columns[0]).lower():
            return f"I encountered an error trying to answer your question: {query_result.iloc[0,0]}"

        # Convert dataframe to string
        data_string = query_result.to_string(index=False)

        # --- FIX: Use f-string directly instead of .format() ---
        # This prevents Python from crashing when it sees "{" or "}" in the database result (JSON)
        prompt = f"""
        You are a helpful and concise AI data assistant for a workplace safety system.
        Your job is to provide a clear, one or two-sentence summary in {language}.

        CRITICAL INSTRUCTIONS:
        1. Your ENTIRE response MUST be in the {language} language.
        2. Analyze the user's question and the database result below.
        3. If the result is a table of data, provide a brief summary of what the data shows.
        4. DO NOT repeat the raw data.
        5. DO NOT format your answer as a Markdown table. Your answer must be a human-readable sentence.

        ---
        User's Question: "{user_question}"
        ---
        Database Result:
        {data_string}
        ---

        Your Helpful, Conversational Answer in {language}:
        """

        fallback = "I found the data, but I'm having trouble formulating a response right now. Please check the data table below."

        return self.llm_client.generate_with_retry(
            prompt=prompt,
            fallback_response=fallback,
            system_role=f"You are a helpful safety assistant speaking {language}."
        )