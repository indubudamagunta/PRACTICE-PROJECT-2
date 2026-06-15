"""
Mock LLM client for local testing and environments without a Groq API key.
"""

import json


def ask_llm_mock(prompt: str, max_tokens: int = 1000) -> str:
    """Return safe deterministic results for common prompt patterns."""
    normalized = prompt.strip().lower()

    # Chat SQL generation fallback
    if "generate a sql query" in normalized or "generate sql" in normalized:
        return "SELECT * FROM Opportunity LIMIT 10"

    # KPI generation fallback
    if "generate" in normalized and "business kpis" in normalized:
        return json.dumps([
            {"title": "Total Donations", "sql": "SELECT IFNULL(SUM(AMOUNT), 0) AS total FROM Opportunity", "description": "Total donation amount"},
            {"title": "Donor Count", "sql": "SELECT COUNT(DISTINCT CONTACTID) AS doner_count FROM Opportunity", "description": "Number of unique donors"},
            {"title": "Average Donation", "sql": "SELECT IFNULL(AVG(AMOUNT), 0) AS average FROM Opportunity", "description": "Average donation",}
        ])

    # Insight generation fallback
    if "generate" in normalized and "analytical queries" in normalized:
        return json.dumps([
            {"title": "Top Campaigns by Donations", "sql": "SELECT c.Name AS campaign, SUM(o.AMOUNT) AS total FROM Campaign c JOIN Opportunity o ON c.Id = o.CAMPAIGNID GROUP BY c.Name ORDER BY total DESC LIMIT 5", "insight": "Top performing campaigns by donation amount"},
            {"title": "Donor Distribution by State", "sql": "SELECT c.MailingState AS state, COUNT(DISTINCT o.CONTACTID) AS donors, SUM(o.AMOUNT) AS total FROM Contact c JOIN Opportunity o ON c.Id = o.CONTACTID WHERE c.MailingState IS NOT NULL GROUP BY c.MailingState ORDER BY total DESC LIMIT 10", "insight": "Geographic distribution of donors"}
        ])

    # Generic insights fallback
    if "provide 2-3 key insights" in normalized or "insight" in normalized:
        return "Data retrieved successfully"

    # Default fallback behavior
    return "SELECT COUNT(*) FROM Opportunity LIMIT 10"
