# claude-arch-tools

Tools that let Claude work directly inside the software architecture students use: **SketchUp** and **AutoCAD**.
Built while designing a 10-story concert hall for a university design studio. Every rule here came out of real drawings and models, including the mistakes.

> 한국어 요약: 건축학과 설계 과제를 하며 만든 도구예요. Claude가 열려 있는 SketchUp 모델을 안전하게 고치고(sketchup-bridge, sketchup-safe-edit), AutoCAD 도면의 털선을 정리하고 가구·동선을 그려 넣게(cad-drafter) 해 줘요. 스킬 본문은 한국어예요.

## What's inside

| Folder | What it does |
|---|---|
| `sketchup-bridge/` | A SketchUp extension (Ruby) plus a PowerShell sender. Claude writes a `.rb` file, `send.ps1` drops it into an inbox, and the running SketchUp executes it on the open model and returns JSON. No SketchUp restart, no copy-paste into the Ruby console. |
| `skills/sketchup-safe-edit/` | A Claude Code skill: the safety procedure for editing a live model. Backup, dry run, no interpenetrating solids, repair before rebuild, verify from the user's view, then save. |
| `skills/cad-drafter/` | A Claude Code skill with Python scripts (ezdxf, shapely, PyMuPDF, pywin32). Finds and removes duplicate lines, tiny stubs, broken dashes and lines hidden under solid hatches; draws furniture, seats, doors, circulation arrows and UP/DN marks to real dimensions. Always works on a copy first and compares before/after plots. |

## Install

**SketchUp bridge (Windows)**
1. Copy `sketchup-bridge/Plugins/*` into `%APPDATA%\SketchUp\SketchUp 20XX\SketchUp\Plugins\`.
2. Create `C:\Users\Public\sketchup-bridge\` and copy `send.ps1` there.
3. Start SketchUp. The bridge polls `inbox/` and writes results to `outbox/`.
4. Test: `powershell -ExecutionPolicy Bypass -File C:\Users\Public\sketchup-bridge\send.ps1 -Path test.rb`

The bridge runs any Ruby file placed in its inbox. Only use it on your own machine.

**Skills (Claude Code)**
Copy the folders in `skills/` into `~/.claude/skills/`. `cad-drafter` needs `pip install ezdxf shapely pymupdf pywin32` and AutoCAD on Windows for plotting and live edits.

## Status

Early. Tested on one large project (29 A3 drawing sheets, a SketchUp model with thousands of faces). Layer names in `cad-drafter/config/default.json` follow one studio's CAD standard; copy and edit it for yours.

## License

MIT. Maintained by [@hankm100977-cmd](https://github.com/hankm100977-cmd).
