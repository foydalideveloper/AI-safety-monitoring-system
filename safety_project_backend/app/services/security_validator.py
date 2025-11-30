# safety_project_backend/app/services/security_validator.py

import re
import logging

class SecurityResult:
    """A simple dataclass to hold the result of a security validation."""
    def __init__(self, is_safe: bool, reason: str = ""):
        self.is_safe = is_safe
        self.reason = reason

class AdvancedSecurityValidator:
    """Performs multi-layer validation on an LLM-generated SQL query."""
    def __init__(self):
        self.forbidden_keywords = {
            'destructive': ['DROP', 'DELETE', 'UPDATE', 'INSERT', 'ALTER', 'CREATE', 'TRUNCATE'],
            'suspicious': ['UNION', '--', 'EXEC', 'EXECUTE'],
            'unauthorized': ['GRANT', 'REVOKE', 'ATTACH', 'DETACH']
        }
        self.suspicious_patterns = [
            re.compile(r';\s*(DROP|DELETE|UPDATE)', re.IGNORECASE),
            re.compile(r'OR\s+\d+\s*=\s*\d+', re.IGNORECASE),
            re.compile(r'UNION\s+SELECT', re.IGNORECASE),
        ]

    def validate_query(self, sql: str) -> SecurityResult:
        """Runs the SQL query through all security validation layers."""
        sql_upper = sql.upper()
        for category, keywords in self.forbidden_keywords.items():
            for keyword in keywords:
                if re.search(r'\b' + keyword + r'\b', sql_upper):
                    reason = f"Blocked due to forbidden '{category}' keyword: {keyword}"
                    logging.warning(reason)
                    return SecurityResult(is_safe=False, reason=reason)

        for pattern in self.suspicious_patterns:
            if pattern.search(sql):
                reason = f"Blocked due to suspicious pattern: {pattern.pattern}"
                logging.warning(reason)
                return SecurityResult(is_safe=False, reason=reason)

        if not sql.strip().upper().startswith("SELECT"):
            reason = "Blocked because it is not a SELECT query."
            logging.warning(reason)
            return SecurityResult(is_safe=False, reason=reason)

        return SecurityResult(is_safe=True, reason="All security checks passed.")