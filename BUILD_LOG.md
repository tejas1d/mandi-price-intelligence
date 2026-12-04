# Build Log

Problems hit, what was tried, what worked. (Interview material: for each one, be able to explain the cause and how it was found.)

---

## 2026-12-04 — `python` "not found", although Python is installed

- **Symptom:** `python --version` printed "Python was not found; run without arguments to install from the Microsoft Store".
- **Cause:** Windows ships "App execution aliases" that redirect `python` to the Microsoft Store when no Python is on `PATH`. The real installs (3.12 and 3.14) are reachable through the `py` launcher.
- **Fix:** Use `py -3.12 -m venv .venv` to create the venv, then use the venv's own Python (`.venv\Scripts\python.exe`). Inside the venv, the version is fixed and `PATH` doesn't matter.

## 2026-12-04 — pip broken right after creating the venv (`No module named 'pip._internal.utils'`)

- **Symptom:** `py -3.12 -m venv .venv` failed in `ensurepip`, and every later `pip` command crashed with `ModuleNotFoundError: No module named 'pip._internal.utils'`.
- **Hypothesis:** The error is inside pip itself, so the code isn't the problem: pip's files didn't get copied. The project folder had a very long path, so maybe it hit Windows' 260-character path limit (MAX_PATH).
- **Evidence:**
  - `site-packages` path length = 204 characters.
  - A deep pip file path = 262 characters (> 260).
  - Registry `LongPathsEnabled` = 0, so the limit is active.
  - The folder `pip\_internal\utils` did not exist.
- **Fix:** Moved the project to a short path, `C:\dev\mandi-price-intelligence`, and recreated the venv. pip installed fine. (Alternative: enable `LongPathsEnabled` in the registry. Rejected because it changes the whole system and some tools ignore it anyway.)
- **Lesson:** When an installer reports a module missing *from the tool itself*, check the files on disk (paths, permissions, disk space) before blaming code.
