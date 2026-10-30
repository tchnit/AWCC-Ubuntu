# LED studio — preview, local draft and guarded one-frame apply

The LED tab is between Fans and Settings. It is a standalone `LedPage` widget.
Drafts and animation remain local until the operator presses the separate
one-frame hardware button. Existing fan/profile clients and gates are
unchanged. After explicit operator approval,the reviewed desktop and both
privileged helper/policy sets were installed from source with recoverable
backups. Installation and smoke testing did not invoke either helper or send an
LED report.

The operator confirms their x17 R1 has no illuminated touchpad. Regions are
keyboard, power button, lid logo and multichannel Stadium. The keyboard follows
the US ANSI 85-key x17 R1 form shown in the supplied top-down profile: sixteen
evenly spaced Esc/F1–F12/Home–Delete keys, staggered rows, wide Backspace/Tab/
Caps/Shift/Enter/Space, a symbolic media column ordered Mic/Mute/Vol+/Vol− and filled-triangle
inverted-T arrows. Quarter-key grid units and a fixed720px design width preserve
the photographed proportions. The function row also shows the documented x17 R1
Full Speed,macro A–E,keyboard-light,external-display,Bluetooth/display-brightness
and touchpad legends below Esc/F1–F12;
narrow windows scroll the keyboard horizontally. The tested `0d62:babc`
keyboard now carries photo-verified logical LED IDs for all 84 illuminated zones
from the bounded 0–95 and96–135 trials. Space stayed dark in every high-ID frame;
the operator confirmed that it has no independent LED. Other regional layouts are not
implemented.
The chassis mapping is now verified on the tested machine:logo ID1,and ten
Stadium IDs10–19. ID10 starts at the center of the top edge and IDs increase
clockwise. The preview uses this ten-segment order in a rear-view chassis card
inspired by the supplied back photograph:neutral lid,centered Alien logo,
decorative17 mark,and a dark rear vent/port deck inside the Stadium outline.
The17 mark,ports and vents are decoration only;they are not selectable zones or
hardware claims.

References: [Dell keyboard specifications](https://www.dell.com/support/manuals/en-ie/alienware-x17-r1-laptop/alienware-x17-r1-setup-and-specifications/keyboard?guid=guid-f4d96b7c-8a4a-4f24-8b88-1f81d17905bb&lang=en-us)
and [x17 R1 top-down product photograph](https://media.ldlc.com/bo/images/fiches/pc_portables/dell/alienware_x17_r1/804.jpg).

Click individual preview parts to toggle selection, or select a region and
use Select whole region. Selection can span regions by clicking the model.
HEX/palette and brightness edit selected parts only. Invalid HEX does not
change colors. Reset restores the whole preview, not the saved file. Initial
color is violet, separate from the application's accent selection. Dynamic
preview offers Rainbow Wave, Breathing, Spectrum Cycle, Knight Rider and
Radial Ripple with0.5×–3× speed and four direction choices. It regenerates
preview CSS at about30FPS only while active. Space is forced dark because it has
no LED. Effects never modify the saved static draft. The hardware button may
capture the currently displayed effect as one snapshot;it never streams the
animation timer to a helper.

## Guarded one-frame hardware apply (installed)

The destructive action sends only the currently selected region:all84 verified
BABC keyboard IDs,logo ID1,or all Stadium IDs10–19. The power-button preview is
disabled with a visible reason because it has no verified hardware mapping.
Brightness is folded into each RGB tuple before transport. Space is omitted.

`LedControlClient` requires root-protected,executable wrappers and exact
source-matching installed helper modules. It launches one PolicyKit helper in a
worker thread,uses a bounded JSON payload,and accepts only an exact operation,
zone list,transport and acknowledgement count. Root helpers independently
limit payload size,reject duplicate/unknown fields,require complete region
maps and RGB integers0–255,recheck the reviewed device identity and descriptor,
take an exclusive lock,reject competing handles,and use a short deadline.
There is no retry,loop,startup apply,persistence/firmware save,or claim of color
read-back. Interruption does not invent a recovery color;the previous physical
state cannot be read or restored. Installation is complete,but the first UI
click remains a separate explicit physical action.

## Local draft (second stage)

One named draft can be saved explicitly; saving replaces the previously saved
draft. Default file is `$XDG_CONFIG_HOME/alienware-control-center/led-draft.json`
(fallback `~/.config/alienware-control-center/led-draft.json`). Dashboard uses
the same directory as its settings store; tests use temporary directories.
Draft names are labels only, never file paths. File mode is0600, written via
unique same-directory temporary file, flush/fsync then atomic replace. A failed
save preserves the prior file. Concurrent app windows use last successful save.

The versioned JSON pins the US85 preview layout and exact current zone set,
including verified Stadium IDs10–19. The layout version moved to v2 when the
old12-segment illustration was replaced;v1 drafts are rejected rather than
silently mis-mapped. Load rejects incompatible layout,
unknown/missing zones,invalid HEX,brightness outside0–100/noninteger/bool,
invalid name,malformed/oversized/deeply nested data. File limit64KiB.

No autosave or automatic load on startup. Open saved replaces only the preview
after full validation;errors leave preview unchanged. Mixed per-zone colors
survive load without editor callbacks overwriting them. Editing after save/open
shows unsaved status. Loading or saving never applies a hardware frame.

Native buttons/entries/scale expose keyboard and accessibility labels. The
keyboard can scroll horizontally on a narrow screen instead of forcing the
whole window wider. Five-tab navigation fits 480px. Light/dark and 125% text
are included in screenshot QA. The dynamic timer stops on unmap/close and
resumes on map only when the effect switch remains active.

Tests cover region selection, multiselect, reset, invalid input, isolated
color/brightness changes, process/file-open tripwires while editing and
dashboard integration/no helper calls without the explicit action,effect math,
Space remaining dark,start/stop/reset/close,pause/resume across visibility
changes,payload validation and exact one-frame dispatch. The
existing navigation test includes the fifth tab. Render fixtures use fake
clients.

Passive controller identification is now recorded in
[LED discovery](LED_DISCOVERY_2026-10-28.md): two observed USB devices,ten
upstream candidate Stadium channels and a different keyboard PID in the
reference map. Subsequent bounded trials verified logo ID1,Stadium IDs10–19,
RGB order,and the clockwise Stadium layout on the tested machine. A separate
three-pattern photo trials verified 73 IDs in0–95 and11 additional IDs in
96–135. The photographed BABC Left Windows ID103 differs from the CABC
reference ID102. Space intentionally has no LED mapping; general production
AlienFX keyboard support remains unverified.
