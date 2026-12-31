import os

from app.database import DatabaseConnection


def estimate_gemini_cost(input_tokens: int, output_tokens: int) -> float:
    input_rate = float(os.getenv("GEMINI_INPUT_COST_PER_MILLION", "0.10")) / 1_000_000
    output_rate = float(os.getenv("GEMINI_OUTPUT_COST_PER_MILLION", "0.40")) / 1_000_000
    return round(input_tokens * input_rate + output_tokens * output_rate, 8)


def record_operation(
    connection: DatabaseConnection,
    *,
    operation_name: str,
    conversation_id: str | None,
    model: str | None,
    input_tokens: int,
    output_tokens: int,
    estimated_cost_usd: float,
    usage_source: str,
    cost_status: str,
) -> None:
    connection.execute(
        "INSERT INTO ai_usage "
        "(operation_name, conversation_id, model, input_tokens, output_tokens, "
        "estimated_cost_usd, usage_source, cost_status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            operation_name,
            conversation_id,
            model,
            input_tokens,
            output_tokens,
            estimated_cost_usd,
            usage_source,
            cost_status,
        ),
    )
