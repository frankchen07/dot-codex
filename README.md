# Portable Codex settings

Restore a reviewed Codex profile on macOS or Linux. The snapshot includes the model and reasoning effort, approval policy, filesystem and network permissions, desktop and terminal preferences, plugin toggles, working instructions, 9 agents, 5 skills, a Python hook and command rules.

## First install

Clone into a separate folder. Use Python 3.11 or newer and a Codex version that supports permission profiles. Close Codex before installing.

```sh
git clone <repository-url> codex-config
cd codex-config
python3 test_restore.py
python3 restore.py
codex features list
```

The installer targets the default `~/.codex` location. It creates missing files with private permissions, skips identical files and checks for conflicts and redirected destinations before writing. If a file differs, compare it with the matching file under `portable/` and merge the settings you want by hand. Keep a private backup before editing.

Review the hooks, agents and rules before trusting them. The shell guard blocks commands including Git pushes. It needs `python3` on the command path. Review the generic consent wording in your local `AGENTS.md` and personalize it there.

Sign in locally. Select an available model if the configured model is unavailable. Review hook trust prompts and project permissions on each machine. Install any needed plugins and other skills separately and reconnect services locally. Plugin toggles alone do not install or authenticate anything.

## Updates

Close Codex. From a clean checkout with full Git history, run:

```sh
git pull --ff-only
python3 update.py
```

Review the preview, especially hooks and retirements. To approve, run `python3 update.py --apply`. It recalculates the plan, so preview again if anything changed. Check `codex features list` and review any hook trust prompts when reopening Codex.

The updater targets `~/.codex` even from a separate clone. It installs missing managed files (including ones you deliberately removed), updates files matching a shipped first-parent version and retires only explicitly listed obsolete files with known contents. Existing `config.toml` stays local. Review template changes separately. The updater preserves a personalized assistant name in the standard consent sentence.

Other edits block the whole update. Review the printed comparison commands privately. Move conflicting files to a private location outside the managed paths, preview again, then apply and merge any desired customizations back by hand. Those edits will trigger another conflict on the next update. Never run two updaters at once.

### Recovery

Before changing files, the updater prints a private directory under `~/.codex/backups/`. Its `manifest.json` lists paths relative to `~/.codex`. A failed write triggers automatic rollback. Individual file replacements are atomic, but a crash or power loss can interrupt the batch.

If interrupted or rollback fails, keep Codex closed. Use the backup for that run. Check for newer local edits before restoring. Copy each `saved` file from `originals/` to its matching live path, restoring hook scripts before `hooks.json`. Move any newly installed files listed in `created` aside if present. Leave unrelated files alone. Run the preview again. If the manifest is incomplete, backup preparation did not finish. Inspect the live files before retrying.

### Maintaining the snapshot

Run `python3 test_restore.py` and `python3 test_update.py` from a full clone. The updater tests exercise historical releases in temporary homes. Keep the installer's explicit file list and the updater's retirement list in sync.

Changes to live settings stay local. To publish a setting, edit the corresponding template, review the staged diff and check the Git author identity. Keep the explicit file list in `.gitignore` narrow. Never force-add private files. Avoid cleanup commands that delete ignored files in a live Codex home.

## What stays private

The snapshot omits credentials, history, databases, caches, project paths, trust decisions, app identifiers, MCP servers, machine-specific launch commands and personal identifiers. It excludes a private advisor profile and other user skills. The repository contains no login state or backups.
