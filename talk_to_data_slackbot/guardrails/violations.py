class GuardrailViolation(Exception):
    """Generated SQL or code broke a guardrail rule and must not run."""
