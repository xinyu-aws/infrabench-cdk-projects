# InfraBench CDK Projects

100 reconstructed AWS CDK projects from the SWE-InfraBench dataset.
Used for benchmarking shift-left testing agents on infrastructure code.

Each `example_N/` directory is a self-contained CDK project with:
- CDK stack code (Python)
- Unit tests (pytest + aws_cdk.assertions)
- requirements.txt (where applicable)

Source: [SWE-InfraBench](https://www.amazon.science/publications/swe-infrabench-evaluating-language-models-on-cloud-infrastructure-code)
