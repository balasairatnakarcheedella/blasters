def evaluate_sentiment(text: str | None) -> tuple[str, str]:
    if not text:
        return "neutral", "No human comment was provided."
    normalized = text.lower()
    positive = {"good", "great", "helpful", "excellent", "love", "clear", "happy", "resolved"}
    negative = {"bad", "wrong", "poor", "unhelpful", "confused", "hate", "frustrated", "error"}
    positive_count = sum(word in normalized for word in positive)
    negative_count = sum(word in normalized for word in negative)
    if positive_count > negative_count:
        return "happy", "Comment contains positive language."
    if negative_count > positive_count:
        return "unhappy", "Comment contains negative language."
    return "neutral", "Comment does not contain a strong positive or negative signal."
