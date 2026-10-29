# LED studio — preview and local draft

The LED tab is between Fans and Settings. It is a standalone `LedPage` widget
with no backend, hardware discovery, helper, subprocess, permission change
or automatic application of colors. Existing fan/profile
clients and gates are unchanged. Not installed into the user desktop yet.

The operator confirms their x17 R1 has no illuminated touchpad. Regions are
keyboard, power button, lid logo and multichannel Stadium. The keyboard follows
the US ANSI 85-key x17 R1 form shown in the supplied top-down profile: sixteen
evenly spaced Esc/F1–F12/Home–Delete keys, staggered rows, wide Backspace/Tab/
Caps/Shift/Enter/Space, a monochrome symbolic media column and filled-triangle
inverted-T arrows. Quarter-key grid units and a fixed720px design width preserve
the photographed proportions. The function row also shows the documented x17 R1
Full Speed,macro A–E,keyboard-light,external-display,Bluetooth/display-brightness
and touchpad legends below Esc/F1–F12;
narrow windows scroll the keyboard horizontally. This is visual geometry,
not firmware key/LED mapping. Other regional layouts are not implemented.
The chassis mapping is now verified on the tested machine:logo ID1,and ten
Stadium IDs10–19. ID10 starts at the center of the top edge and IDs increase
clockwise. The preview uses this ten-segment order in a rear-view chassis card
inspired by the supplied back photograph:neutral lid,centered Alien logo,
decorative17 mark,and a dark rear vent/port deck inside the Stadium outline.
The17 mark,ports and vents are decoration only;they are not selectable zones or
hardware claims. Keyboard geometry is still not firmware key/LED mapping.

References: [Dell keyboard specifications](https://www.dell.com/support/manuals/en-ie/alienware-x17-r1-laptop/alienware-x17-r1-setup-and-specifications/keyboard?guid=guid-f4d96b7c-8a4a-4f24-8b88-1f81d17905bb&lang=en-us)
and [x17 R1 top-down product photograph](https://media.ldlc.com/bo/images/fiches/pc_portables/dell/alienware_x17_r1/804.jpg).

Click individual preview parts to toggle selection, or select a region and
use Select whole region. Selection can span regions by clicking the model.
HEX/palette and brightness edit selected parts only. Invalid HEX does not
change colors. Reset restores the whole preview, not the saved file. Initial
color is violet, separate from the application's accent selection. Only static
color preview exists; effects and real hardware support are deferred.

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
shows unsaved status. No real LED mapping or settings are stored or applied.

Native buttons/entries/scale expose keyboard and accessibility labels. The
keyboard can scroll horizontally on a narrow screen instead of forcing the
whole window wider. Five-tab navigation fits 480px. Light/dark and 125% text
are included in screenshot QA. Preview uses no animation or additional timer.

Tests cover region selection, multiselect, reset, invalid input, isolated
color/brightness changes, process/file-open tripwires while editing and
dashboard integration/no helper calls at 480px. The existing navigation test
now includes the fifth tab. Render fixtures use fake clients.

Passive controller identification is now recorded in
[LED discovery](LED_DISCOVERY_2026-10-28.md): two observed USB devices,ten
upstream candidate Stadium channels and a different keyboard PID in the
reference map. Subsequent bounded trials verified logo ID1,Stadium IDs10–19,
RGB order,and the clockwise Stadium layout on the tested machine. Keyboard
mapping and general AlienFX hardware support remain unverified.
