"""before_tool_call hook: deterministic policy, independent of the model.

Checks, in order:
  1. tool name is on the allowlist
  2. no unexpected arguments
  3. instance id has the right shape
  4. per-session cap on stop requests (atomic DynamoDB counter)
"""
import os
import re

ALLOWED_ARGS = {
    "list_idle_instances": set(),
    "stop_instance": {"instance_id", "reason"},
}
INSTANCE_ID = re.compile(r"^i-[0-9a-f]{8,17}$")
MAX_REASON = 200


class DynamoCounter:
    """Atomically bump a per-session counter; refuse once the cap is hit."""

    def __init__(self, table=None):
        if table is None:
            import boto3
            table = boto3.resource("dynamodb").Table(os.environ["COUNTER_TABLE"])
        self._table = table

    def try_increment(self, session_id, cap):
        from botocore.exceptions import ClientError
        try:
            self._table.update_item(
                Key={"session_id": session_id},
                UpdateExpression="ADD stops :one",
                ConditionExpression="attribute_not_exists(stops) OR stops < :cap",
                ExpressionAttributeValues={":one": 1, ":cap": cap},
            )
            return True
        except ClientError as err:
            if err.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return False
            raise


def _deny(reason):
    return {"decision": "deny", "reason": reason}


def lambda_handler(event, _context, counter=None):
    ctx = event["context"]
    name = ctx.get("toolName")
    args = ctx.get("toolInput") or {}

    if args.get("truncated"):
        return _deny("Tool input too large to inspect.")
    if name not in ALLOWED_ARGS:
        return _deny(f"Tool '{name}' is not permitted.")
    extra = set(args) - ALLOWED_ARGS[name]
    if extra:
        return _deny(f"Unexpected arguments: {sorted(extra)}")

    if name == "stop_instance":
        if not INSTANCE_ID.match(str(args.get("instance_id", ""))):
            return _deny("Malformed instance id.")
        if len(str(args.get("reason", ""))) > MAX_REASON:
            return _deny("Reason too long.")
        cap = int(os.environ.get("MAX_STOPS_PER_SESSION", "3"))
        counter = counter or DynamoCounter()
        if not counter.try_increment(event["sessionId"], cap):
            return _deny(f"Session limit of {cap} stop requests reached.")

    return {"decision": "allow"}
