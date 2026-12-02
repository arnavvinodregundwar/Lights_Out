"""before_invocation hook: run every user message through a Bedrock Guardrail.

Deny on any intervention or truncated context. If the guardrail call itself
fails, the exception propagates and the harness applies failureMode=deny.
"""
import os

_client = None


def _bedrock():
    global _client
    if _client is None:
        import boto3
        _client = boto3.client("bedrock-runtime")
    return _client


def _user_text_blocks(messages):
    blocks = []
    for msg in messages:
        if msg.get("role") != "user":
            continue
        for part in msg.get("content", []):
            if "text" in part and part["text"].strip():
                blocks.append({"text": {"text": part["text"]}})
    return blocks


def lambda_handler(event, _context, client=None):
    ctx = event["context"]
    if ctx.get("truncated"):
        return {"decision": "deny", "reason": "Request too large to inspect."}

    blocks = _user_text_blocks(ctx.get("messages", []))
    if not blocks:
        return {"decision": "allow", "reason": "No user text to inspect."}

    resp = (client or _bedrock()).apply_guardrail(
        guardrailIdentifier=os.environ["GUARDRAIL_ID"],
        guardrailVersion=os.environ.get("GUARDRAIL_VERSION", "DRAFT"),
        source="INPUT",
        content=blocks,
    )
    if resp.get("action") == "GUARDRAIL_INTERVENED":
        return {"decision": "deny", "reason": "Blocked by guardrail."}
    return {"decision": "allow", "reason": "Guardrail passed."}
