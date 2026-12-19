# Contributing Guidelines

Thank you for your interest in contributing to the Open-Source Meta Router for LLMs project.

We welcome contributions that improve the dataset, multilingual evaluation, model integration, routing algorithms, benchmarking, and documentation.

## 1. How to Contribute

1. Open an issue before starting large changes, so work isn't duplicated.
2. Fork this repository.
3. Create a new branch for your changes.
4. Make your changes.
5. Test your changes before submitting.
6. Submit a Pull Request with a clear description of your contribution.

## 2. Contribution Areas

- Telugu, Tamil, and Hindi multilingual prompt dataset development.
- Romanized and code-mixed language evaluation.
- LLM model integration and API support.
- Intelligent model routing algorithms.
- Prompt language and script detection.
- Token usage, cost, and latency analysis.
- Router Auditor development.
- Testing, documentation, and bug fixes.

## 3. Coding Guidelines

- Write clear and readable Python code.
- Use meaningful variable and function names.
- Follow the existing repository structure.
- Add tests for new functionality where practical.
- Document important changes.

## 4. Dataset Contribution Guidelines

- Follow the dataset format defined in `docs/schema.md`.
- Include the source and license information for external datasets.
- Avoid duplicate prompts.
- Keep matched prompt variations linked through their `intent_id`.
- Have a native speaker write or review Romanized and code-mixed prompts.
- Set the `provenance` field to show how each prompt was made (`human`, `machine`, `machine_human_edited`, or `external_dataset`).
- Do not include real personal data, names of private individuals, or text copied from private chats.
- Do not modify previously collected raw model outputs.

## 5. Experiment Guidelines

- Record model names and versions.
- Record token usage, cost, and latency.
- Keep experiment configurations reproducible.
- Document changes to evaluation methods and scoring prompts in `docs/`.
- Do not edit or overwrite old scores. Add new scores as new records.

## 6. Security Guidelines

- Never upload API keys, passwords, or private credentials.
- Store sensitive configuration values in environment variables.
- Do not commit private user data.

## 7. Licensing of Contributions

By contributing, you agree to release your contribution under the license that applies to the part you contribute to: the MIT License for code, and the dataset license (see `DATA_LICENSE`) for data.

## 8. Project Status

This project is currently under research and development. Contribution guidelines may evolve as the project progresses.

Thank you for helping improve this project!
