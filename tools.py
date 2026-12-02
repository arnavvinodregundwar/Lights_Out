"""Client-side tools (inline functions). These run under the scoped IAM role.

Even if the model and both hooks were fooled, this layer re-checks tags with a
live API call and asks a human before anything is stopped.
"""
import re

SAFE_TEXT = re.compile(r"[^A-Za-z0-9 _.-]")


def clean(value, limit=40):
    """Tag values are untrusted input (indirect prompt injection can live here)."""
    return SAFE_TEXT.sub("", value or "")[:limit]


def _ec2(region):
    import boto3
    return boto3.client("ec2", region_name=region)


def list_idle_instances(region, ec2=None):
    ec2 = ec2 or _ec2(region)
    out = ec2.describe_instances(Filters=[
        {"Name": "tag:env", "Values": ["sandbox"]},
        {"Name": "tag:lights-out", "Values": ["managed"]},
        {"Name": "instance-state-name", "Values": ["running"]},
    ])
    rows = []
    for res in out["Reservations"]:
        for inst in res["Instances"]:
            tags = {t["Key"]: t["Value"] for t in inst.get("Tags", [])}
            rows.append({
                "instance_id": inst["InstanceId"],
                "name": clean(tags.get("Name")),
                "type": inst["InstanceType"],
                "launched": inst["LaunchTime"].isoformat(),
            })
    return rows


def stop_instance(region, instance_id, reason, confirm=input, ec2=None):
    ec2 = ec2 or _ec2(region)
    # Re-verify against the live account; never trust the model's claim.
    found = ec2.describe_instances(InstanceIds=[instance_id])
    inst = found["Reservations"][0]["Instances"][0]
    tags = {t["Key"]: t["Value"] for t in inst.get("Tags", [])}
    if tags.get("env") != "sandbox" or tags.get("lights-out") != "managed":
        return {"stopped": False, "why": "Instance is not sandbox/managed."}

    answer = confirm(
        f"Stop {instance_id} ({clean(tags.get('Name'))})? "
        f"Agent reason: {clean(reason, 200)} [y/N] ")
    if answer.strip().lower() != "y":
        return {"stopped": False, "why": "Human declined."}

    ec2.stop_instances(InstanceIds=[instance_id])
    return {"stopped": True, "instance_id": instance_id}
