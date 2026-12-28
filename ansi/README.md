# ansi

Safe Craft terminal control helpers:

- style sequences: `reset`, `bold`, `dim`, `italic`, `underline`, `reverse`, `hidden`, `strikethrough`, `fg_basic`, `bg_basic`, `fg_rgb`, `bg_rgb`
- cursor/display control: `clear_screen`, `clear_line`, `cursor_home`, `cursor_to`, `cursor_up/down/left/right`, `hide_cursor`, `show_cursor`
- escape scanning: `is_control_byte`, `find_control`, `sequence_end`, `strip`, `strip_into`

All functions are safe Craft with no `unsafe`, `cinclude`, or raw pointers.
