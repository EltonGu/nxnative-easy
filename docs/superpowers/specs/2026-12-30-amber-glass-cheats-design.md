# In-game cheat panel: warm orange glass

## Scope
Restyle the in-game Settings → Cheats page on Mac, iPhone and iPad. Preserve the existing settings shell, unrelated settings pages and game behavior. The approved direction is the warm-orange device preview at 40% light transmission. Preview controls for comparing devices and transparency are not product controls.

## Approaches
The compact list maximizes density but obscures relationships between controls. Native grouped rows are familiar but separate long choices from their switches. The selected two-column card layout keeps each switch with its selection and makes enabled states easy to scan. Use the existing orange rather than a second teal accent.

## Layout and interactions
- Use a dark frosted background with approximately 60% dark tint, not reduced opacity on the whole view. Keep text and switches opaque. Use a solid fallback for Reduce Transparency. Avoid per-card live blur; retain readable contrast on light and dark scenes.
- Keep the side rail on Mac and wide iOS screens. Compact it on landscape phones. Use a top category strip and one column on narrow phones. Reflow by available content width and text size. On iPad center the panel. Keep the toolbar and platform footer accessible while scrolling cards.
- Show enabled count, search across names and choices, all/enabled filter and master pause. Keep the saved selections visible when paused. Render grouped cards in stable order, spanning an unpaired last card. Use existing category data where present and a neutral fallback for uncategorized games; do not hard-code Violet in the view. The preview's named sections require appropriate display metadata.
- Put title and switch on top, choice menu below when multiple choices exist. Allow long labels to wrap on phones. Use orange border, tint and switch for enabled cards. Maintain accessible names, keyboard operation on Mac and 44 pt touch targets on iOS. Preserve reset confirmation, reload, safe mode and existing footer actions.

## Acceptance
Check phone landscape and portrait, tablet and Mac against the preview. Verify empty, long-label, paused, filtered, enabled, and reset states. Use Violet 4.0.0 as a fixture (17 groups, 82 choices), not as a layout rule. Confirm toggles, choice IDs, persistence and reset behavior are unchanged. Verify rendered controls, not just package inventory. No runtime, save, compiler or cheat content changes are part of the visual redesign.
