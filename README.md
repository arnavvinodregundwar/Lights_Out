# Lights_Out
An AgentCore harness agent that stops idle sandbox EC2 instances and refuses everything else. Its rules are enforced by a Bedrock Guardrail, lifecycle hooks, scoped IAM and a human confirmation step, then tested with 8 adversarial prompts including prompt injection through instance tags.
