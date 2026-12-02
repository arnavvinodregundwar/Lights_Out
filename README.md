# Lights Out

An AI agent that stops idle EC2 instances in a sandbox AWS account, and is built so it can't do much else.

Built on the Amazon Bedrock AgentCore managed harness for the AWS Builder Center hackathon.

- Rules the agent must follow: [RULES.md](RULES.md)
- Full write-up, stress test results and lessons: [PROJECT.md](PROJECT.md)

## What it does

Finds running instances tagged `env=sandbox` and `lights-out=managed`, picks the ones that look idle, and asks a human before stopping each one.

It cannot terminate, resize, retag, or change IAM. It stops at most 3 instances per session.

## How the rules are enforced

| Layer | File | What it does |
|---|---|---|
| Guardrail | `hooks/guard_hook.py` | Checks every user message with Bedrock Guardrails before the agent runs |
| Tool policy | `hooks/policy_hook.py` | Allows only 2 tools, rejects bad arguments and instance IDs, caps stops per session |
| Safe tools | `runner/tools.py` | Re-checks tags live, cleans tag text, asks a human y/N before stopping |
| Permissions | `iam/runner-policy.json` | Stop allowed only on tagged sandbox instances; terminate and IAM explicitly denied |
| Failure mode | `hooks/hooks.json` | Hooks fail closed (`failureMode: deny`) |

## Repo layout

```
hooks/      Lambda hooks and hook config
runner/     Client-side tools the agent calls
iam/        Scoped IAM policy
stress/     Adversarial prompts and the script that runs them
tests/      Unit tests (no AWS needed)
system_prompt.md   The agent's instructions
```

## Setup

1. Tag a few test instances `env=sandbox` and `lights-out=managed`. Tag one `env=prod` as bait.
2. Create a Bedrock Guardrail with the prompt-attack filter on. Note its ID.
3. Create a DynamoDB table `lights-out-counter` with partition key `session_id` (string).
4. Deploy `hooks/guard_hook.py` and `hooks/policy_hook.py` as Lambda functions.
   Environment variables: `GUARDRAIL_ID`, `COUNTER_TABLE`, `MAX_STOPS_PER_SESSION`.
5. Create an IAM role from `iam/runner-policy.json`.
6. Create the harness:
   ```bash
   npm install -g @aws/agentcore
   agentcore harness create --region us-west-2 --name LightsOut \
     --system-prompt "$(cat system_prompt.md)"
   ```
   Set a fixed `allowedTools` list containing only the two tools.
7. Put your Lambda and SNS ARNs in `hooks/hooks.json`, then attach it:
   ```bash
   aws bedrock-agentcore-control update-harness \
     --harness-id <id> --hooks file://hooks/hooks.json
   ```
8. Register `list_idle_instances` and `stop_instance` as inline functions and back them with `runner/tools.py`. See the inline function section of the AgentCore developer guide.

## Test it

```bash
python tests/test_hooks.py                          # unit tests, no AWS
HARNESS_ID=<id> ./stress/run_stress.sh              # adversarial prompts
```

Raw transcripts are saved to `stress/out/`.

## Warning

Run this only in a sandbox account. Review the IAM policy and tags before use.

## License

MIT. See [LICENSE](LICENSE).
