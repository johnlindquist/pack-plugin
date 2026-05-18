# Pack Plugin

Standalone Codex plugin marketplace for local file bundling workflows.

## Plugin

- `standalone-bundler`: plans, previews, and generates focused AI context bundles without depending on a project-local CLI.

## Validate

```bash
python3 plugins/standalone-bundler/scripts/validate_plugin.py
python3 plugins/standalone-bundler/scripts/bundle_files.py --root plugins/standalone-bundler --include '**/*.md' --preview
```

## Install

```bash
codex plugin marketplace add johnlindquist/pack-plugin
```
