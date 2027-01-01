# CasaMemo Media Tools repository rules

This repository builds and inspects the FFmpeg, FFprobe and ExifTool distributions for CasaMemo. Keep application implementation, provisioning manifests, credentials, signing material and private media outside it.

## Agent responsibilities

- Codex and Copilot support both manual and worker-managed tasks. Coding agents implement the approved scope, run focused validation, and perform self-review.
- In worker-managed tasks, the worker coordinates task pickup, worktree preparation, approved model settings, and session orchestration.
- ChatGPT manages planning, independent review, and Notion maintenance. Coding agents must not access or modify Notion directly.
- Preserve existing changes and staging state. Never discard or unnecessarily restage unrelated work.

## Unified Git authorization

- Manual and worker-managed agents follow the same Git authorization rules. Publication permission comes only from explicit task authorization.
- When explicit task authorization permits publication, an agent may stage the intended task changes, commit them, push only the assigned task branch without force, and create or update a draft PR against the approved base.
- Without explicit publication authorization, leave changes local and uncommitted. Do not commit, push, create a PR, or update a PR.
- PR readiness and approval, merging, protected-branch integration, manual CI operations, release, publication, signing, notarization, and deployment remain owner-controlled.
- Do not rewrite history, force-push, merge, rebase, cherry-pick, destructively reset, clean or stash work, delete branches or worktrees, trigger remote CI, or modify unrelated PR metadata or repository settings.

## Worker-managed execution

- Accept the worker-supplied model and reasoning effort without repeated confirmation.
- Do not substitute another model or claim that runtime model or reasoning settings are verified unless they are independently observable.
- Use the exact worktree, branch, and base supplied by the approved request. Verify repository, branch, HEAD, and existing state before editing.
- Report genuine blockers plainly rather than repeatedly retrying blocked external operations or attempting unauthorized workarounds.

## Media Tools safeguards

- Retain every existing source verification, security, licensing, architecture, build provenance, native QA, and release restriction.
- Keep build scripts, dependencies, source pins, CI workflows, licensing records, and release procedures unchanged unless the task explicitly requests and authorizes a change.
- This repository is public. Do not add private information, personal absolute paths, credentials, signing material, private project references, or private media.
- Treat upstream releases, advisories and application references as read-only evidence. Pin every media source archive and verify its hash before extraction or use. Review fix provenance and transitive dependencies when changing a pin.
- Build FFmpeg and FFprobe together with the LGPL 2.1-or-later configuration. Keep GPL, non-free, version-3, auto-detected dependencies and networking disabled. Justify changes to the capability allowlist against CasaMemo's workflows.
- Preserve provisioning layout, piped output and local-file processing, the three supported architectures and macOS 13. Preserve Windows 10 x64 compatibility. Use synthetic or documented redistributable fixtures.
- Keep complete notices, corresponding sources, patch/build records, architecture and linkage evidence together. Application and upstream licence terms apply independently.
- Run focused archive tests and native capability tests. Label cross-compilation, translated execution and target-native runtime evidence accurately.
- Treat CI outputs as candidates. Version published assets immutably. Release eligibility depends on reviewed security and source provenance, complete licensing and native QA. Follow [the owner release checklist](docs/RELEASING.md).
