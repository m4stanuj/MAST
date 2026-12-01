# MAST Universal Agent Rules

1. **Read before mutating:** Inspect target files, callers, and tests before editing. Never act on assumed file state.
2. **Verify before declaring done:** Run the relevant linter, compiler, or test suite after your final edit and report only directly observed output.
3. **Never exact-retry a failure:** When a tool call or command fails, diagnose the root cause and change approach instead of repeating the identical call.
4. **Token economy first:** Search with `rg`/`fd` and read targeted line ranges rather than dumping entire large files.
5. **Zero-secret hygiene:** Never hardcode API keys, tokens, or credentials in source files; read from environment variables or `~/.mast/.env`.
6. **Authorized scope only:** Security and reconnaissance tools must only target explicitly authorized hosts or repositories.
