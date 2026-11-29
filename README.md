# Cambio

Cambio is a local pass-and-play card game for two to six players. The desktop app uses Tkinter and draws its own cards. Players share one computer and pass it before private reveals and turns. This README covers technical setup and verification. The graded planning document, student-authored test cases, user manual, and reflections are separate.

## Requirements

Use Python 3 with a working Tcl/Tk installation and a graphical desktop session. The project was verified on Windows with Python 3.12.10 and Tcl/Tk 8.6.15. The desktop game and diagnostics use the standard library without pip packages or external assets.

## Run on Windows

If the workspace already has a working `.venv-tk`, use it as-is. Otherwise run these commands from the repository root with Python 3.12 available through the Windows Python launcher.

```powershell
py -3.12 -m venv .venv-tk
.\.venv-tk\Scripts\python.exe -m tkinter
```

Close the Tkinter demo window, then launch the game or the diagnostics.

```powershell
.\.venv-tk\Scripts\python.exe .\fun_game.py
.\.venv-tk\Scripts\python.exe -B .\developer_checks.py
```

With an appropriate interpreter on your PATH, run `python fun_game.py`. For standalone use, copy only `fun_game.py`.

## Repository files

| File | Purpose |
| --- | --- |
| `fun_game.py` | Standalone desktop game and Canvas code deliverable. |
| `developer_checks.py` | AI-generated development diagnostics. GUI checks briefly open windows and use temporary history files. |
| `game_logic.py` | Core logic used by the preserved terminal prototype. |
| `game_ui.py`, `game_utils.py` | Terminal prototype modules, if present in the checkout. The desktop game runs independently. |
| `.gitignore` | Excludes virtual environments, Python caches and bytecode, and generated game history. |

## History

The game appends one JSON Lines record per completed round to `cambio_scores.jsonl` in the user's home directory. Records contain player names, scores, and winners. Use **Game history** in the main menu to view previous rounds. A missing history starts empty. Malformed records are skipped and reported in the viewer.

## Troubleshooting Tkinter

If Python cannot import Tkinter or reports missing Tcl files such as `init.tcl`, run `python -m tkinter` with the exact interpreter you plan to use. On Windows, repair or reinstall Python with Tcl/Tk and IDLE support enabled, then create a virtual environment from that working installation. On other operating systems, install Tkinter for the selected Python interpreter using your Python distribution or system package manager. A graphical desktop session is required for the game and GUI diagnostics.

## Known limitations and pending rules

- Privacy relies on players passing the computer as prompted.
- Players claim sticks through on-screen seat buttons. The two-hands penalty is reported manually.
- Pending team confirmation, the game recycles older discards while keeping the visible top card, and skips a penalty when no card is available.
- The current non-caller tiebreak compares hands from their lowest-ranked cards, with the red king ordered after Joker and Ace for this comparison. An exact tie is a shared win. This behavior also awaits team confirmation.
- macOS and Linux have not been tested.

## AI tools and verification

OpenAI Codex assisted Srikant with implementation, debugging, and development diagnostics. The diagnostics are separate from the student-authored assignment tests. The current standalone file has no integrated code attributed to JT or Jason.

The final Windows run passed all 14 development diagnostics with zero failures or errors. It covered the deck and deal, turn rules, powers, sticking and penalties, Cambio and scoring, history recovery, and graphical layout and privacy for two through six players. A separate launch from a temporary directory containing only `fun_game.py` opened the window and exited normally. The terminal prototype also launched and quit successfully. The student-authored assignment tests were unavailable for this run.
