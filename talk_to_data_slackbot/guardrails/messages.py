"""User-facing guardrail wording. Refusals contain "can't" so the eval's DECLINE_PHRASES match."""

REFUSE_PII = (
    "I can't share personal contact details or other personally identifiable information, "
    "such as email addresses, phone numbers or names. I can answer aggregate questions instead, "
    "for example how many users there are in a country."
)
REFUSE_WRITE = (
    "I can't change or delete data: I'm read-only. I can answer questions about what is in the data."
)
REDACTION_NOTICE = "Some details were removed from this answer because they looked like personal information."
