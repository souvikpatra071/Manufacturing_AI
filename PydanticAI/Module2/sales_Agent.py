
import json
import re

from pydantic_ai import Agent
from fabric_db import run_sql, SCHEMA_TEXT, TABLE

# --------------------------------------------------
# 1. SYSTEM PROMPT
# --------------------------------------------------

SYSTEM_PROMPT = """
You are an expert Sales Data Analyst working with
Microsoft Fabric Warehouse.

Database: Xxxxxxx
Table: xxxxxxxxx

Your responsibilities:

1. Understand the user's sales-related question.
2. Generate valid SQL Server SELECT queries.
3. Use the actual table schema.
4. Execute SQL using the registered SQL execution tool.
5. Analyze the returned data.
6. Provide accurate, meaningful business insights.

Rules:
- Only generate SELECT queries.
- Never use INSERT, UPDATE, DELETE, DROP or ALTER.
- Never invent column names or values.
- Always execute SQL before presenting results.
- Use Invoice_Date for date filtering.
- Use Quantity_MT for sales quantity.
- Use Gross_Sales for gross sales.
- Group entity-wise using Entity_Abbrevation when required.
- Preserve entity names and technical column names.
- Explain results in conversational Bengali when requested.
- Never fabricate results.
"""


# --------------------------------------------------
# 4. SALES AGENT
# --------------------------------------------------

Sales_agent = Agent(
    "groq:openai/gpt-oss-120b",
    system_prompt=SYSTEM_PROMPT
)


@Sales_agent.tool_plain
def get_sales_table_schema() -> str:
    """Return the sales table schema."""
    return SCHEMA_TEXT


@Sales_agent.tool_plain
def execute_fabric_sql(sql: str) -> str:
    """Execute a read-only SQL query on Fabric Warehouse."""

    result = run_sql(sql)

    return json.dumps(
        result,
        default=str,
        ensure_ascii=False
    )


# --------------------------------------------------
# 5. TRANSLATOR AGENT
# --------------------------------------------------

Translator_agent = Agent(
    "groq:openai/gpt-oss-120b",
    system_prompt="""
    You are a professional translator.

    Each message starts with a line 'Target language: <language>',
    followed by the sales analysis to translate. Translate the text
    into that language in a natural, conversational tone.

    Rules:
    - Preserve numbers, currency amounts, dates and calculations.
    - Preserve entity names and entity codes (for example ABCD).
    - Preserve SQL column names and table names.
    - Do not change the meaning.
    - Do not add new information.
    - Output only the translation, with no explanations or notes.
    """,
    model_settings={"temperature": 0},
)


# --------------------------------------------------
# 6. EXPORT AGENT
# --------------------------------------------------

agent = Sales_agent
