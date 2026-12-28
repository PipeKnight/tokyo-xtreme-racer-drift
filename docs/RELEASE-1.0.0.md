**Happy New Year!** 🎄

This is version 1.0.0 of my independent port of Tokyo Xtreme Racer Drift, one of the New Year releases of all my racing ports. Thank you to everyone who played, sent logs and told me what was broken. Many of the fixes in these games started with your reports.

1.0.0 doesn't mean finished. It's a new starting point, and I'll keep improving the games in the new year. Have a great 2027, and drive carefully, at least outside the game!

### What is new since 0.1.19

- **A keyboard made for driving.** W and S are throttle and brake, A and D or the left and right arrow keys steer, and Space is the side brake. The brake is no longer on the mouse. If you have changed any keys, yours stay; otherwise the new ones replace the old ones at the next start. The table is below.
- **The first start after setup no longer waits behind a black window.** Setup now lets the graphics driver prepare the game's shaders. Setup takes a little longer for this.
- **How to leave the game.** For five seconds at the start it says **F1: menu and quit**.
- **Controllers that the game does not know by their model** now work. Many get their layout from a list that players keep together. One that is not on it joins when you press a button. If its buttons are in the wrong places, swap them under **F1 → Change keys → Gamepad buttons**.
- **A controller that comes back** after an empty battery or a loose cable belongs to the same player as before. This game does not pause by itself then: the car rolls on, and you can press Esc for the pause.
- **No usable graphics card:** the game needs Direct3D 12 or Vulkan, on a Mac Metal. Without them it could crash at the start on Windows. Now it starts, says so, and lets the processor draw the picture, which is usually too slow to play. Intel graphics of the 4th Core generation (2013) and older are such a case on Windows.
- **Setup on a slow PC:** on Linux and macOS, setup could stop when preparing the opening took too long. It now finishes. The game then compiles that part while you play.
- **Updates** no longer pile up on the disk, and one that fails leaves the old files in place.
- **Full screen on Linux** also fills the screen without a window manager.
- **For your reports:** when the game is too slow, the log now says how busy the processor was and how long the game waited for the graphics card.

### Start here

You need an ISO file of your disc. I tested with the American disc `SLUS-21236`, version 1.00. The setup also recognizes `SLPM-65246` and `SLKA-25063`, but I have not tried them with this version.

Setup builds the game on your computer. Later starts go straight to the game.

- **Windows x64:** [download the portable EXE](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/download/v1.0.0/TXRDriftRecomp-Windows-x64.exe), run it and choose the disc image. The [Easy Setup ZIP](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/download/v1.0.0/TXRDriftRecomp-v1.0.0-Windows-x64.zip) is for RecompLauncher.
- **Linux x64:** [AppImage](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/download/v1.0.0/TXRDriftRecomp-v1.0.0-Linux-x64.AppImage) or [tar.gz](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/download/v1.0.0/TXRDriftRecomp-v1.0.0-Linux-x64.tar.gz).
- **Apple Silicon:** [DMG](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/download/v1.0.0/TXRDriftRecomp-v1.0.0-macOS-arm64.dmg). Install the Xcode command line tools and Homebrew under `/opt/homebrew`, then run `brew install bash coreutils gnu-sed cmake ninja sdl2 pkgconf python`. The app is signed ad hoc, without Apple's notarization.

**Coming from an older version:** the setup builds the game once more, so keep the disc image at hand. Your memory card, keys and settings stay.

### Driving

| | Keyboard | Controller |
| --- | --- | --- |
| Throttle, brake | W and S | Cross and Square |
| Steer | A and D, or Left and Right | Left stick or D-pad |
| Side brake | Space | R2 |
| Gear down, gear up | Q, E | L1, R1 |
| Reverse | B | Circle |
| Change view | C | Triangle |
| Look back | V | R3 |
| Passing lights | F | L2 |
| Pause | Esc | Start |
| Menu of this program: picture, keys, quit | F1 | Hold Select, then press Start |

In the menus, the arrow keys move, Enter chooses and Backspace goes back.

### What I tested

I tested with programs that press the buttons and take pictures, on Linux.

- The whole setup from my own disc, and the starts that RecompLauncher makes.
- The update from version 0.1.19: the memory card with its saved game and the settings stayed as they were.
- The setup and a start with an NVIDIA graphics card. I tried the starts without a usable card in Tokyo Xtreme Racer 3, which uses the same code.
- The first part of a race, in which the controller disappears and comes back.
- The controls: I pressed the buttons in a race and took a few from a [button list](https://almarsguides.com/retro/walkthroughs/ps2/games/tokyoxtremeracerdrift/misc/controls/) on Almar's Guides. The new keys were tested through the game's controller port.
- The Windows program under Wine: it takes the disc and begins the setup.

### Known limits

- **Nobody has driven with the new keys by hand yet.** Please tell me how they feel. F1, Change keys changes them.
- Not tried: the game on a real Windows PC with this version, a Mac, a Steam Deck, AMD and Intel graphics cards, real controllers and wheels.
- I did not play whole races or championships again for this version.
- The buttons in the game's own texts are still those of the PlayStation controller.
- After an update of the graphics driver, the first start can show a black window for longer once.

If something is wrong, please [open an issue](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/issues) with your system, your graphics card and the log. Please do not post disc data.

I use AI coding tools to help implement and test the port.

[Setup and controls](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/blob/v1.0.0/README.md) · [Checksums](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/download/v1.0.0/SHA256SUMS)
