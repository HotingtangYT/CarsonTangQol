CARSON TANG QOL (VATSIM Hong Kong)
==================================

Dedicated Hong Kong plugin (DLL: PushbackColour.dll).

.CARSON panel
-------------
Type .CARSON in chat to open settings (tabbed: General / Alerts / Taxi / Timers).
Changes are saved immediately to CarsonQolSettings.ini next to the DLL
(so they survive EuroScope restart without needing ES "Save settings").

General
- Plugin ON / OFF
- Developer mode ON / OFF  (default OFF; taxiway map lines + digitizer commands)
- Departure request (CREQ) ON / OFF  (default ON from v2.2.0 = Carson CREQ in Lists; OFF = VCH REQ column)
  Upgrading from a build before 2.2.0 turns CREQ ON once (ignores old OFF). After 2.2.0, a manual OFF is kept.
- Version / Check for update

Carson CREQ (readable departure request)
----------------------------------------
VCH REQ cannot be read by plugins. With CREQ ON in .CARSON, replace the Departure/STUP list
REQ column with CREQ (see commented line in Settings\\Lists.txt). If only commented VCH REQ
exists (no CREQ line), the plugin inserts CREQ automatically (v2.2.1+). Same Request menu and
R1C/R2C queue behaviour; state is stored on strip annotation 7 (readable by Carson).
Taxi (RnT) and Departure (RnD) blink on the list (5s + 1s). Use only CREQ or VCH REQ, not both.
Request menu matches VCH: "No request" is a fixed grey footer line.
Auto-drop (queue leaves on completion, like VCH REQ):
  Clearence (RnC) when the strip Clearance box is ticked;
  Startup when STS is no longer STUP;
  Pushback when STS is PUSH or later (TAXI / LUAW / DEPA);
  Taxi when STS is TAXI or later;
  Departure when STS is DEPA and the aircraft is above 2000 ft.
GS/STS changes and the timer refresh queues; clearance ticks trigger immediately.

CDC (push request board by area)
--------------------------------
.CARSON tab CDC: ON/OFF (default OFF). Requires CREQ ON. Opens a separate window (.CDC also opens it).
Shows Push (P) requests only, with per-area R1P/R2P ranks (independent of global list RnP).
Stand for each aircraft is locked when you set Pushback in the Request menu (nearest stand at that moment).
Areas: T1 North (N/R gates), T1 South (S), T1 West (W), Midfield (D), Midfield Cargo + maintenance (L/M and 3-digit X),
South Cargo (1-2 digit X), Unassigned. Tick areas in the window to show/hide columns.
Browser: CDC tab "Open in browser" or command .cdc web starts http://127.0.0.1:<port>/
(read-only, auto-refresh; port CdcHttpPort in CarsonQolSettings.ini, default 18765). Stops when CDC OFF or plugin OFF.

Manual flow control (separate window)
-------------------------------------
.CARSON tab CDC: second block — flow control ON/OFF (default OFF). Requires CREQ ON; independent of push board ON/OFF.
Open flow window for settings (Window / Sep minutes), coloured summary, and expandable push-time list.
Rolling window (default 20 min) and separation (default 2 min) give max push slots = window / sep (e.g. 10).
Counts each VHHH departure when STS becomes PUSH (push clearance), not when CREQ Push is selected.
Summary: count/max; green below 70% utilisation (spare shown), yellow 70-99%, red at 100%+.
Settings and window placement saved in CarsonQolSettings.ini (CdcFoldEnabled, CdcFoldWindow*).

Hand-test flow: with flow control + CREQ on, set four aircraft to STS PUSH within the window — bar shows 4/10 green;
expand list for HH:MM and callsign; push board can stay OFF while flow control counts pushes.

Alerts
- Wait-push amber ON / OFF  (default ON)
- Taxi-hold amber ON / OFF  (default ON)
- Facing check ON / OFF  (default ON)
- Light aircraft LGT ON / OFF  (default ON; WTC=L light-blue radar tag only, click tag to dismiss)
- Route check RTE? ON / OFF  (default ON; on Clearance flag, check SID route vs SidRouteCheck.txt for VHHH DEP 07/25; click tag to dismiss)
- Circle size px  (default 22)
- Circle line width px  (default 3; alert circles only)

Taxi
- Taxi path check TWY? ON / OFF  (default ON; departures need STS=TAXI; arrivals use scratchpad)
- Taxi preview (ASEL) ON / OFF  (default OFF; draw selected aircraft scratchpad route)
- Preview line width px  (default 4)
- Preview colour  (Windows colour picker; default green)

Timers
- GND Timers window ON / OFF  (default ON)
- Pin (always on top) ON / OFF  (default OFF — follows EuroScope; hide with ES)
- Window position/size remembered in CarsonQolSettings.ini
- WAIT PUSH seconds  (default 90)
- WAIT TAXI seconds  (default 300)
- TAXI HOLD seconds  (default 30)

GND Timers window
-----------------
Only aircraft with Origin=VHHH and a correlated radar target.
Three sections (TIME | C/S):
  WAIT PUSH  - granted PUSH, not yet moving
  WAIT TAXI  - moved then stopped (still may be PUSH), waiting for STS=TAXI
  TAXI HOLD  - STS=TAXI but not moving

Overdue rows: C/S cell orange-red.
Click a callsign to circle it on Ground Radar (cyan); click again or blank to clear.

Phase behaviour (1A)
--------------------
1. STS=PUSH (or set BLUE/RED) -> WAIT PUSH timer starts
2. First move -> PUSHING (WAIT PUSH never re-arms)
3. Stop after having moved -> WAIT TAXI (default 5 min)
4. STS=TAXI -> TAXI HOLD if not moving (default 30s)

Amber radar circle: WAIT PUSH overdue (if stall ON) and TAXI HOLD overdue (if taxi-hold ON).
WAIT TAXI overdue is Timer-window only (no amber).

Departure List PB
-----------------
Left-click: BLUE / RED / GREEN / Clear
Right-click: snooze WaitPush/TaxiHold +30s; dismiss FACE?

Optional tag item (not installed by default):
  CARSON TANG QOL / PB Direction — expected facing (N/NE/E/…) for current BLUE/RED.
  Add via Departure List → columns setup → Tag item type.

Push facing check
-----------------
See PushbackFacing.txt (N NE E SE S SW W NW). ALT lines list extra acceptable headings
(e.g. W61 Blue NW) without changing the primary facing or which colours can be selected.
FacingTagOverlay is experimental.

SID route check (Clearance)
---------------------------
When Clearance flag turns on, plugin reads active VHHH DEP runway (07* or 25*).
Matches FP SID + route tokens against SidRouteCheck.txt (editable next to DLL).
Consecutive token match required (e.g. DUMEP V631 ENVAR). RAMEN*/RUMSY* = ANY.
Unknown SID or mixed/unknown runway config = no RTE?. Radar yellow circle + RTE? tag.

Taxi path check (scratchpad)
----------------------------
Departures (Origin=VHHH): Ground Status = TAXI + correlated target.
Arrivals (Dest=VHHH): scratchpad taxi route only — no STS=TAXI (not available);
skipped while still airborne (pressure alt > 300 ft).
Put taxi instructions in the scratchpad (colour tokens at the end are ignored), e.g.:

  B B7 #A     taxi via B then B7; hold short of A
  A HP        hold / stop on A
  B B7 A HP   via B→B7→A, then stop on A

Uses Taxiways.txt (installed with the plugin) to build a route polyline.
If the aircraft leaves the corridor, enters a hold-short taxiway, fails an HP stop,
turns the wrong way / >45° off a long straight at an intersection, or passes the
planned turn with no rejoin without a 180, Ground Radar shows a red circle + TWY?
tag — click the tag to dismiss. (Correct mid-turn heading swing is ignored.)

Taxi preview: turn ON in .CARSON → Taxi tab, select an aircraft (ASEL) — draws that
scratchpad route on Ground Radar (line width/colour configurable; no Developer mode).
Departures (Origin=VHHH): preview only when Ground Status = TAXI.
Arrivals: scratchpad route only (no STS=TAXI required).

If a VHHH departure is still STS=PUSH and the scratchpad is rewritten to a taxi
clearance that includes # (hold short) or HP/HM, the plugin sets STS=TAXI
automatically (scratch text is kept). Scratch like "R" alone does not trigger this.

Relief handoff
--------------
Type .relief out while logged in as VHHH_DEL (also VHHH__DEL) or VHHH_*_GND
(VHHH_1_GND / VHHH_1__GND).
DEL: re-presses the clearance flag on VHHH departures that already have it.
GND with no DEL online (top-down): same, plus a chat list of STS to re-click
for STUP, PUSH, and TAXI only (LUAW and DEPA are tower).
EuroScope cannot set ground status without opening a menu.
GND while a DEL is online: that STS list only — clearance is left to DEL.
Type .relief all (same roles): all matching VHHH departures in the FP list
(no radar altitude filter). Always re-press clearance where set and list all
STUP/PUSH/TAXI for manual re-click. Does not change CREQ or VCH REQ.
VCH REQ cannot be read. With Carson CREQ OFF, scratchpad is not changed for REQ.
With CREQ ON, request type is saved in CarsonFpRestore (v2) for relief / reconnect.
After reconnect restore, clearing scratchpad is kept (plugin does not re-fill the old route).

Pushback guide
--------------
After BLUE or RED pushback is set, Ground Radar draws a line from the aircraft
to the taxiway it should push onto (same width as the taxi preview). The line points
opposite the nose facing (facing N → the first leg points S). It cuts
diagonally onto the centreline, then keeps going about 0.07 NM, including
onto the next joined taxiway. The line stays ahead of the aircraft until
push is finished (WaitTaxi phase), the colour is cleared, or ground state becomes TAXI.
If several taxiways are in
reach, the one whose axis matches that push direction (nearer one on a tie)
is used. GREEN has no facing, so no line. The line goes away when the colour
is cleared or ground state becomes TAXI.

Developer mode
--------------
OFF by default. When ON, .TAXIEDIT / .TAXISHOW and related commands work, and the full
taxiway map can be drawn on Ground Radar. Digitizer command details live in the
comments at the top of Taxiways.txt (next to the DLL).

Installer Advanced / GitHub branches
------------------------------------
Install downloads from github.com/HotingtangYT/CarsonTangQol.
Leave Branch blank or main = stable release. Set developer (or event-*) for
special builds. If GitHub is unreachable, the installer falls back to its
embedded payload. developer ships CarsonDebug.on → CarsonDebug.log (TWY? events).
Account verification in Advanced is Not Supported Yet (INOP).

Debug log (beta)
----------------
2.2.0 (beta branch) writes CarsonDebug.log in the plugin folder by default (next to the DLL).
Create CarsonDebug.off in that folder to disable. CarsonDebug.on still forces logging
on any build. Send CarsonDebug.log after crashes — includes pushGuide, cdcHttp, phase,
and fatal exception code when possible.

Build
-----
msbuild PushbackColour.vcxproj /p:Configuration=Release /p:Platform=Win32
