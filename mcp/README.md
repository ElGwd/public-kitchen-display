# Kitchen display MCP connector

Lets an AI app on your computer use the kitchen display, e.g. *"put the karaage recipe on the
kitchen screen"*, *"add milk and eggs to the shopping list"*, *"start a 12 minute timer for rice"*.

It runs **on your computer** (not the Pi) and talks to the Pi over your home Wi-Fi.

## Tools
| Tool | Does |
| --- | --- |
| `show_on_kitchen_screen` | Shows any link (recipes open in recipe mode) |
| `list_our_recipes` / `cook_our_recipe` | Lists your recipe cards / opens one by name |
| `save_recipe_card` | Saves a recipe as a new card in the house style, e.g. *"save this as a recipe card"* with a photo or link |
| `start_kitchen_timer` / `list_kitchen_timers` | Timers on the screen |
| `add_to_shopping_list` / `get_shopping_list` | The shared shopping list |
| `kitchen_screen_home` | Back to the dashboard |

## Set up with Claude Desktop (Windows)
1. Install Python from python.org (tick **Add python.exe to PATH**), then in a terminal: `pip install mcp`
2. Copy this `mcp` folder somewhere on your computer, e.g. `C:\Users\YOU\kitchen-mcp\`.
3. In Claude Desktop: **Settings → Developer → Edit Config**, and add:
   ```json
   {
     "mcpServers": {
       "kitchen": {
         "command": "python",
         "args": ["C:\\Users\\YOU\\kitchen-mcp\\kitchen_mcp.py"],
         "env": { "KITCHEN_URL": "http://kitchen.local", "KITCHEN_KEY": "the master key" }
       }
     }
   }
   ```
   The master key lets the connector save recipe cards: on the Pi, `cat ~/.local/share/kitchen-display/master_key`.
   Without it everything else still works. If `kitchen.local` doesn't work on your PC, use the number address shown on the dashboard,
   e.g. `"http://192.168.0.42"`.
4. Restart Claude Desktop. "kitchen" shows in its connectors list.

Any other app that supports MCP servers works the same way.

## Away from home: Tailscale
With [Tailscale](https://tailscale.com) on the Pi and your computer (same account), use the Pi's Tailscale name
instead of `kitchen.local`, e.g. `"KITCHEN_URL": "http://kitchen.tailXXXX.ts.net"` (shown by `tailscale status`).
It then works from anywhere, and the Pi still isn't open to the internet.

## Limits
- Without Tailscale your computer must be on the same Wi-Fi as the Pi. Never open the Pi to the internet
  to get around that: its API has no password.
- Newer Claude Desktop versions keep their config in `%LOCALAPPDATA%\Claude-Data\claude_<id>\claude_desktop_config.json`,
  not `%APPDATA%\Claude`; *Settings → Developer → Edit Config* always opens the right file.
- The connector needs Python 3.10 or newer; if `python` on your PC is older, put the full path to a newer
  `python.exe` in `"command"`.
