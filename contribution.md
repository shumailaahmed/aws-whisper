# Contributing to aws-whisper

Thank you for your interest in contributing! This project welcomes issues and pull requests that improve functionality, documentation, and reliability while keeping AWS operations read-only.

## How to Contribute
- Fork the repository and create a feature branch.
- Keep changes focused and small with a clear purpose.
- Write clear commit messages (Conventional Commits recommended).
- Open a Pull Request with a concise description and testing notes.

## Development Setup
- Python 3.9+
- Optional: virtual environment
- Install deps: `pip install -e .`

## Coding Guidelines
- Maintain cross-platform compatibility (Windows and Ubuntu).
- Keep AWS interactions read-only (describe/list/get).
- Prefer structured outputs: `summary`, `details`, `raw`.
- Avoid logging secrets; mask sensitive values when surfaced.

## Testing
- Manual: run `aws-whisper ask` queries against a read-only AWS account.
- Add unit tests when adding non-trivial logic (e.g., normalization, parsing).

## Pull Request Checklist
- [ ] Adds or improves a read-only action
- [ ] Handles errors gracefully with informative summaries
- [ ] Updates README or docs when behavior changes
- [ ] Includes region handling and action alias normalization when relevant

## Reporting Issues
- Provide the command, environment, and observed output.
- Include expected behavior and any relevant AWS service/region.

