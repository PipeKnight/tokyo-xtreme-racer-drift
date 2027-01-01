# Tokyo Xtreme Racer Drift

**[Download the Windows x64 EXE](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/download/v1.0.4/TXRDriftRecomp-Windows-x64.exe)** · [Easy Setup ZIP](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/download/v1.0.4/TXRDriftRecomp-v1.0.4-Windows-x64.zip) · [v1.0.4 release notes](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/tag/v1.0.4)

Prepare a native runner from your own PlayStation 2 disc with [ps2-native-recomp](https://github.com/exoteric33/ps2-native-recomp/tree/157e1781de61c1b338986a8f6350024838c048f1). The launcher, patches and tests build on the R: Racing Evolution and WRC projects. Keep the game, generated code, cache, logs and memory cards in ignored local storage.

## Changes in v1.0.4

[Release files](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/tag/v1.0.4)

**No more compiling while you drive.** The game moves its graphics work through many small programs. Until now many of them were compiled only when the game first needed them, often in the middle of a race. Setup now finds them on your disc and compiles them beforehand, 200 on the American disc used for the tests. That takes a few minutes more. If setup cannot prepare every program, it says so and goes on, and the game compiles the rest while you play.

**A failed preparation no longer holds up every start.** If the step that plays the start of the game unseen failed or was interrupted, the game tried it again before every start, for up to 20 minutes. Now it starts at once and compiles the rest while you play. Running the setup again repeats the step. Starts from RecompLauncher were not affected.

**A clearer picture at every resolution.** The game draws two kinds of pictures in turn, and every second one sits half a line lower. The window laid them on top of each other at the same height, so edges and letters were double, even at 6x. What moved was visible twice. Now each picture sits where it belongs, and only what stands still is mixed.

**Auto keeps its higher resolution through the first minutes.** While programs are being compiled, the game is slow for another reason than the graphics card. **Auto (2x to 1x)** took that for a slow card, went down to 1x and stayed there until you closed the game. Such moments no longer count.

**The log says what a slow second was spent on.** If the game still stutters, please send the log from the `logs` folder. It names the disc, the graphics card, the compiler or the processor for each slow second.

**Not tried: the Japanese edition.** I do not have it, so the new setup step and the picture were tested with the American disc.

**Wrong colours and a dark triangle are gone.** Advertising boards beside the road could have a wrong tint, such as a yellow board that should be white. In the replay of a run on Hakone a dark triangle stood in the sky. The drawing data left the PS2's vector unit one step too early. I checked a race and a replay on Hakone, not every course.

**Display settings in the game.** Press **F1** and choose **Display settings**: full screen, window size, VSync, less input lag and a line with the speed. Your choice is kept in `keys.ini`. A choice in RecompLauncher or on the command line wins, and its line in the menu is then locked. Less input lag needs a computer with some speed to spare.

**On Windows, setup says how far a download is.** It shows the megabytes every five seconds, names the check of the build tools and says at the start how long the first setup usually takes. A slow connection looked like a program that hangs.

**Setup works in folders with square brackets,** such as `Games [PS2]`. It used to stop because it found no compiler.

**On Linux and macOS, closing the game now ends its compilers too.** The game translates some code while you play. If you closed it at such a moment, the compilers went on for a while and slowed down the computer.

**On Linux, setup deletes the old build tools** once the new ones are in place. They used to stay, about 1.5 GB each time setup had to install them again, for example after you moved the data folder.

Setup builds the game once more after this update, so keep the disc image at hand. Your memory card, keys and settings stay.

## Changes in v1.0.3

[Release files](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/tag/v1.0.3)

**Setup works with an EXE from the browser.** Windows marks files that a browser saved. With such an EXE the setup stopped at the build tools with a message about a "network location". This affected v0.1.17 to v1.0.2. It works now, and you do not need to unblock the file.

**A virus scanner no longer ends the setup** when it looks at new build tools for a moment. Setup tries for up to ten seconds to put them in place.

**A second start no longer takes the memory card away.** Whoever started the game again while it was already running got a second window. That window had no memory card, so nothing played there could be saved. Now the second start says that the game is already running.

**Setup shows how far it is in its last long step.** It plays the start of the game unseen and stood at 90 % the whole time. Now it names the picture it has reached.

**On Windows, ending the program ends everything with it.** Whoever ended only the EXE in the Task Manager left the setup or the game running in the background. Now they end together with it.

Setup does not build the game again after an update from v1.0.2. Your memory card, keys and settings stay.

## Changes in v1.0.2

On Windows, if Direct3D 12 falls back to the older FXC shader compiler, startup now skips shaders for unused resolutions. The first manual switch to a different scale can take longer. Auto keeps its fast return to 1×. DXC, Vulkan and Metal keep their existing behavior.

[Release files](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/tag/v1.0.2)

**The game starts from RecompLauncher on every Windows PC.** On some it stopped after a finished setup with "Windows direct launch failed. [WinError 50] The request is not supported". The mistake was in this program, not in RecompLauncher: it closed its console and still handed on the input of it, which Windows can refuse. The game does not use that input any more.

**An interrupted setup now recovers.** If setup was closed while it unpacked the graphics library, half of the library stayed behind. Every later setup took it for complete, and the game could not be built. Setup now unpacks each library into a temporary folder and moves it into place only when it is complete. It also replaces a half-unpacked library that an earlier version left behind. I tested this on a real Windows with my Tokyo Xtreme Racer Drift 2 port, which has the same setup.

**Setup shows what it is doing.** The progress used to stay at one number while the game was built. Now each build tool, each library and the steps of the build have their own line. The first setup can still take long on a slow processor.

**Setup asks less of small computers.** It starts at most one compiler for each thread of the processor, and fewer when there is little memory. Before, it started up to eight on most computers. Set `PS2_JOBS` to choose the number yourself on Linux.

**Setup keeps the three libraries it downloads** in `cache/setup/downloads`, so a later update does not load them again. It checks them each time before it uses them.

**The game starts without a usable sound driver.** It used to quit at once. Now it plays without sound and says so in the log. Without sound, the game keeps its own speed. Both parts come from my Battle Gear 3 port.

**An incomplete disc image** is now refused at the start of setup, for example after an interrupted copy.

**After an update, setup prepares the opening again when it has to.** The game compiles parts of itself, and setup does that ahead for the first race. Some updates, 1.0.1 among them, cannot use what an older version prepared. Setup did not notice, and the game had to compile while you played, which costs speed on a slow processor. This concerns the American disc `SLUS-21236`, the only one that setup prepares.

**On Linux with an NVIDIA card,** the game could suddenly drop to a few pictures a second and stay there until you closed it. It could also happen during setup, which then gave up preparing the opening. The game now notices this within a fraction of a second and goes on at its normal speed. This fix comes from my Battle Gear 3 port.

**Setup on a slow PC** no longer stops preparing the opening while the game is still getting on. If the time is not enough after all, setup finishes, and the last line now says so on Windows too. The game then compiles that part while you play.

Setup builds the game once more after this update, so keep the disc image at hand. Your memory card, keys and settings stay.

## Changes in v1.0.1

[Release files](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/tag/v1.0.1)

On Apple Silicon, the new macOS ZIP puts the RecompLauncher profile next to the app. It tells the launcher which app to open for setup and play, so it can find the memory cards in the managed data folder. The DMG remains available for standalone installs. Existing save filenames and locations are unchanged.

This build also updates how the recompiler handles VU0 arithmetic flags at the end of a block.

## Changes in v1.0.0

[Release files](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/tag/v1.0.0) · [release notes](docs/RELEASE-1.0.0.md)

The keyboard is now made for driving. W and S are throttle and brake, A and D or the left and right arrow keys steer, and Space is the side brake. The brake is no longer on the mouse. If you have changed any keys, yours stay; otherwise the new ones replace the old ones at the next start.

For five seconds at the start the game says **F1: menu and quit**.

Controllers that the game does not know by their model now work. Many get their button layout from the community's list. One that is not on the list joins when you press a button on it. If its buttons are in the wrong places, swap them under **F1 → Change keys → Gamepad buttons**.

A controller that comes back after an empty battery or a loose cable belongs to the same player as before. A message says whose controller is gone or back. The last line under Gamepad buttons, Controllers, lets the players swap.

On Linux without a window manager, full screen now fills the screen.

Setup now also lets the graphics driver compile the game's shaders, so the first start no longer waits for them behind a black window. Setup takes a little longer for it.

On a PC without a graphics card that supports Direct3D 12 or Vulkan, Windows offers only a stand-in driver of its own, and the start could crash in it. The game now leaves that driver alone: the processor draws the picture, and a note on the screen names the cause. That is usually too slow to play, so a card with Direct3D 12 or Vulkan (Metal on a Mac) is still needed.

On Linux and macOS, setup no longer fails when preparing the opening takes too long on a slow PC. The game then compiles that part while you play.

Setup builds each version in a folder of its own and removes the ones of older versions when the new one is ready. Updates no longer pile up on the disk, and an update can no longer fail over the files of the version before. If the new build fails, the old files are still there. Your disc and saves are not in these folders.

When the game is too slow, the log now says how busy the processor was and how long the game waited for the graphics card.

Setup runs once more after this update. Your disc and saves stay in place.

## Changes in v0.1.19

[Release files](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/tag/v0.1.19)

**Linux:** If RecompLauncher stopped with "Linux tools are missing, outdated or damaged" after a complete setup, this update repairs the installation by itself during its setup, and your memory card stays as it is.

Setup on Linux now also works on systems without `ar` and the other binutils programs, such as SteamOS. When you open the game without RecompLauncher, the disc can also be chosen with KDE's file dialog.

When RecompLauncher starts the game on Windows, no empty console window stays beside it any more. The console can still flash for a moment at the start. The launcher profile now also says that **Play** opens the game directly.

After a save, the copy of the memory card is prepared over several frames instead of all at once. This is meant to shorten the pause that can follow a save.

The Windows, Linux and macOS packages now carry the same icon as the Quiver page.

Setup runs once more after this update. Your disc and saves stay in place.

## Changes in v0.1.18

[Release files](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/tag/v0.1.18)

The audio queue can now keep playing through a brief stall even when the game is already below full speed. This reduces short gaps in the sound. Sustained slowdowns can still interrupt playback.

Edge smoothing takes the output pixel footprint into account when reducing the image size.

On Windows, choose **Skip this screen next time** in the portable disc picker. Hold **Shift** when opening the EXE to change settings or select another disc. If the image moves, the picker opens again.

## Changes in v0.1.17

[Release files](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/tag/v0.1.17)

Windows now checks the installed build tools before use. If direct launch detects damage, run setup again to restore the affected tools from verified archives. The portable Linux SDK now checks installed files and compiler wrappers. Run `--prepare` once after updating to refresh an older SDK. Your disc and saves stay in place.

## Changes in v0.1.16

[Release files](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/tag/v0.1.16)

The runtime now handles common linear transfers and repeated row fills more efficiently. New optional audio diagnostics distinguish inactive voices from voices running at zero register volume. These changes do not guarantee higher frame rates. The standalone Windows disc picker now remembers fullscreen or windowed mode and the race camera, 16:9 request or original 4:3 setting. A standalone play launch with --disc uses these preferences, initially fullscreen with a wide race camera. Explicit display flags override the defaults. Managed and direct launches keep their own settings.

## Changes in v0.1.15

[Release files](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/tag/v0.1.15)

At 2× and higher, small indexed HUD sprites that shrink their source textures can keep fine strokes inside each pixel. This does not replace the original fonts. Native-scale GPU readback now shares a submission with preceding draws when possible. The desktop runtime also gains stereo voice diagnostics. Manual resolution changes can reuse shader pipelines at 1× through 4×.

## Changes in v0.1.14

[Release files](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/tag/v0.1.14)

Choose 6× Ultra or 8× Extreme for higher internal resolution. The new road and mip filtering options help tune texture detail at a distance. The renderer checks GPU limits, warms up shaders and can return to 1× if a high scale fails. Windows setup also checks and repairs cached launcher files.

## Changes in v0.1.13

[Release files](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/tag/v0.1.13)

Windows launch reports now show brief drops in refresh rate and how long audio playback needed tempo correction. With optional hitch tracing enabled, the report separates event polling, graphics submission and presentation delays.

## Changes in v0.1.12

[Release files](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/tag/v0.1.12)

Windows setup and direct play now restore a missing libwinpthread-1.dll from the local toolchain for runners built with RetroAchievements. The repair retries brief file locks. Diagnostic logs capture graphics stalls and audio interruptions. Keep your existing data folder and saves when updating.

## Changes in v0.1.11

[Release files](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/tag/v0.1.11)

Press **F10** in the game window to sign in to RetroAchievements in Casual mode. **Shift+F10** signs out. Use an in-game memory card to continue. Loading a save state disables achievements until restart. The client is optional and requires a recognized disc and an active set. [Setup and limitations](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/blob/v0.1.11/docs/retroachievements.md).

Low Spec and state restores now finish mipmap shader compilation before the first frame to avoid an in-race stall. Startup can take longer.

## Changes in v0.1.10

[Release files](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/tag/v0.1.10)

Open **F1 → Change keys → Gamepad buttons** to swap any two face buttons, shoulder buttons or stick clicks. The layout is saved across restarts. The quick menu keeps its original controls so you can always undo a swap. Classic and Racing Triggers both support the new layout. Analog pressure now rounds to the nearest byte.

Windows setup now recovers from interrupted extraction of the runtime sources.

## Perspective texture filtering

Use Auto for dynamic scaling or Low Spec for reduced GPU load. For a fixed scale, choose 1× through 4×, **6× Ultra** (--render-scale 6) or **8× Extreme** (--render-scale 8). The last two are session-only in the F1 menu. They reserve 576 MiB and 1024 MiB respectively for scale-dependent buffers, in addition to normal graphics memory. If the device rejects that reservation, the game starts at 1× or keeps the previous scale during play. A successful allocation does not guarantee full speed. Try 4× if the game clock slows down.

Starting at 6× or 8× prepares both high-scale shader sets and a return to 1× when the device supports them. Set `PS2_PREWARM_ULTRA=0` to prepare only the selected scale for a shorter startup. Set `PS2_PREWARM_ULTRA=1` to prepare both high scales when starting at a fixed 1×–4×. Live switches can still pause during graphics memory transfers.

If the graphics driver rejects a built-in shader during validation, the game skips further attempts at that scale until you restart. A failed memory allocation can be retried in the same session.

In builds made from this checkout, try `--road-filter 2` or `--road-filter 4` to sample distant road textures along their projected major axis. Use `--road-filter off` to restore original sampling. These options work independently of internal resolution. They can affect other perspective textures and increase GPU load. The default is off.

Use `--mip-filter guest` for the game's own mip settings, `base` for level zero or `blend` to interpolate existing levels. The last option has no effect on a surface with only a base texture.

## Changes in v0.1.9

[Release files](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/tag/v0.1.9)

Choose **Low Spec (1x, fewer workers)** or **Low Spec (1x, single core)** under Internal resolution. On Windows and Linux you can also use `--render-scale low-spec` or `--render-scale low-spec-single`. Both limit background work and default to a 640 x 480 window unless you choose another size or fullscreen. Game effects and timing stay enabled. Compare with Native 1x on the same course. The single-core option combines drawing and game logic on one thread. Use it only if it improves frame times on your computer.

## Changes in v0.1.8

[Release files](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/releases/tag/v0.1.8)

Download the Windows portable EXE or Easy Setup ZIP, Linux x64 AppImage or tarball, or the new macOS 15+ Apple Silicon DMG. Each package prepares the game from your own PS2 ISO.

Linux packages target x86-64. SteamOS gameplay is unverified. On macOS, install the Xcode command line tools and Homebrew under /opt/homebrew, then run `brew install bash coreutils gnu-sed cmake ninja sdl2 pkgconf python`. The app uses ad hoc signing without Apple notarization. CI checks the mounted app and launcher. A full race and save reload on a Mac still need testing.

## Changes in v0.1.7

Fix a VU1 compiler error in the previous release. Ordinary vector multiplies could emit two results with the same variable name, forcing the runtime to interpret the program. The exact SIMD path now runs only for instructions that request it. Install this build and let setup finish before playing.

## Changes in v0.1.6

The quick menu preserves buffered audio. The keyboard guide now shows the correct PS2 button labels. SDL presentation now overlaps drawing and downloads at high render scales. At 3x and 4x, eligible interlaced frames transfer half as many bytes while preserving every output row.

## Changes in v0.1.5

RecompLauncher Easy Setup now checks the disc boot ID and the root file `BUILD.TOC`. The game still verifies its own archives and program before building. No whole-disc hash is required.

If Easy Setup rejects a different pressing, try the portable EXE directly. It still checks the disc structure independently of the launcher ID list. Please report the boot ID and region, without uploading game files.

Known boot IDs for Easy Setup include `SLUS-21236`, `SLPM-65246`, `SLKA-25063`. Regional IDs are candidates for recognition. They do not certify gameplay on every release. See the [RecompLauncher input guide](https://github.com/elripalda/RecompLauncher/blob/main/docs/DEVELOPERS.md#ids-for-each-console) and [PCSX2 game index](https://github.com/PCSX2/pcsx2/blob/master/bin/resources/GameIndex.yaml).

## Changes in v0.1.4

On Windows, fullscreen now requests physical pixels from SDL on scaled displays. An explicit SDL DPI setting still takes precedence. Render scale and monitor resolution remain independent.

Windows setup retries a failed tar extraction of portable tools with .NET. A native build failure now saves the first detected error and up to 100 recent lines in logs/last-build-error.txt under your data folder. Remove personal paths before sharing it.

The window title now shows the guest refresh target. Windows launcher reports group measured refresh rates by internal render size. A refresh can repeat an animation frame.

## Checking FPS and internal resolution

In windowed mode, compare fixed 1x and 2x on the same stretch of road.
The title shows the measured guest refresh rate and its 50 or 60 Hz target.
A refresh can repeat a picture. Use the rendered dimensions to check internal
resolution separately from the window size.

After a Windows session, look for a `[report]` line in the launcher output.
For example, `refresh-2x=1024x896/59.9of60Hz/n=12` means a median of 59.9
refreshes per second across 12 samples at that render size. Sampling skips
startup, the F1 menu and scale transitions. For long logs only the beginning
and end are read. Missing samples do not imply a zero frame rate.

## Wide race camera

Choose **Picture format → Wide race camera (fit window)** in RecompLauncher or run the EXE with `--wide-camera --fullscreen`. For a window try `--wide-camera --window-size 1680x720`. Run setup again before using `--direct`.

This option expands the horizontal field of view to fit the window up to 32:9. The original vertical framing is preserved. The HUD stays near the center. Render scale and frame timing are independent. The default 4:3 mode and the old `--widescreen` request are still available.

I compared a race camera at 21:9 with the same scene at 4:3 on Windows. Menus, replays, other cameras and other disc editions may differ. Objects near the edges can appear late if the game culls them. Use 4:3 to restore the original framing.

The [PCSX2 widescreen patch collection](https://github.com/PCSX2/pcsx2_patches) provided useful background on the original camera parameters. This implementation checks the paired camera data at runtime and computes the width from the current window.

## Window presentation

If the first few frames stall on Windows, try **Window presentation → SDL compatibility** in RecompLauncher or launch with `--presentation sdl`. The GPU still renders the game. SDL handles the final window copy, which can add overhead. Compare the same section at 1× first. Choose **Standard** or `--presentation standard` to return to direct presentation.

Use `--vsync auto` for the default, `--vsync on` to request synchronization or `--vsync off` to request immediate output. The display driver may override the request. This setting preserves the original game speed.

## Unreleased changes

The runner now writes a snapshot of the memory card in the background after 50 quiet frames. Normal exit waits for pending saves. Existing card files and backups keep their format. Set `PS2_CARD_TIMING=1` to log validation, backup and replacement times.

Open **F1 → Reset picture filters** and confirm the reset to restore the default picture look and text filter. The picture look changes immediately. The text filter takes effect on restart. Launch overrides, resolution, fullscreen mode and controller bindings stay in place.

If loud sounds crackle, try **F1 → Mix headroom**. Start with 3 dB and raise it to 6, 9 or 12 dB if needed. Higher values make the whole mix quieter so peaks have more room before clipping. The change takes effect on resume and is saved as `mix_headroom_db` in `keys.ini`. Choose 0 dB for original volume. This setting cannot restore distortion in the original recording or prevent stalls.

The audio player can slow down sooner when a frame blocks sound production. It shortens the search for matching audio samples when the buffer is nearly empty and reduces the extra latency after a stall. This helps with brief interruptions. A long graphics or disk stall can still cause silence.

## Portable Windows build

The primary download is TXRDriftRecomp-Windows-x64.exe. The Easy Setup ZIP contains that same executable and recomplauncher.json. Both need an extracted PS2 DVD ISO and network access to download build tools on first use. Neither contains a game, compiled game code or a memory card.

To build from source, run these commands from the repository root in PowerShell on Windows x64. The packaging script verifies the upstream archive against the project's pinned digest.

~~~powershell
$rev = '157e1781de61c1b338986a8f6350024838c048f1'
$archive = Join-Path (New-Item -ItemType Directory -Force -Path .\local).FullName "ps2-native-recomp-$rev.zip"
Invoke-WebRequest -Uri "https://codeload.github.com/exoteric33/ps2-native-recomp/zip/$rev" -OutFile $archive
.\scripts\New-WindowsRelease.ps1 -BackendArchive $archive
python -B .\scripts\Check-Package.py .\build\windows-release-x64
~~~

Python on PATH is only needed for the package check. To try the packaged launcher, start the EXE and select the ISO, or supply the paths explicitly.

~~~powershell
$exe = '.\build\windows-release-x64\TXRDriftRecomp-Windows-x64.exe'
$disc = 'C:\Games\TXRDriftRecomp.iso'
$data = 'C:\Games\TXRDriftRecompData'
& $exe --inspect-disc --disc $disc --data-dir $data
& $exe --prepare --disc $disc --data-dir $data
& $exe --direct --disc $disc --data-dir $data --controller-layout racing-triggers
~~~

Use the same writable data folder on each launch. Keep the ISO available. Direct play uses the prepared tools and runner without opening PowerShell. Repeat preparation after changing programs or replacing a broken cache. If Windows has disabled short file names and the installation path contains square brackets, pass the same short, bracket-free --setup-dir on every command. This keeps the compiler files separate from the player folder.

### Reproduce the installation check

Use an unused local folder. This test provisions tools, builds the game and writes a private test cache. Reserve several GB. The ZIP is unpacked in a path containing both spaces and brackets. The test exercises the profile arguments, verifies 200 frames of direct play, removes one test library from the cache, runs setup again and checks 200 frames through the standalone EXE. It preserves the logs under the test folder. Treat the folder as private.

~~~powershell
python -B .\scripts\Check-Installation.py .\build\windows-release-x64 $disc .\local\fresh-check
~~~

For a faster follow-up, point --setup-dir at a separate test installation with the same backend. Record that reuse when reporting results.

## First run from source

Use 64-bit PowerShell on Windows. Supply an extracted DVD ISO and keep it available for subsequent launches. If you have a compatible portable toolchain, add `-ToolsDirectory 'C:\path\to\portable'` to each command. Otherwise setup provisions tools locally.

~~~powershell
$disc = 'C:\Games\TXRD.iso'
.\scripts\Run-Windows.ps1 -Disc $disc -Mode Inspect
.\scripts\Run-Windows.ps1 -Disc $disc -Mode Prepare
.\scripts\Run-Windows.ps1 -Disc $disc -Mode Play -Direct
~~~

The inspector reads SYSTEM.CNF, the boot executable, BUILD.TOC, BUILD.DAT and MOV/MV1/KAIDO_OP.PSS. It checks the MIPS ELF and compares the selected program bytes when reusing local runners. The checksum in the setup script authenticates the backend download only. An alternate layout with a different opening movie path needs separate review.

## Options and limitations

- For windowed or full-screen play, use `-VSync Auto` (default), `-VSync On` (FIFO) or `-VSync Off` (immediate if supported). Check `[gpu] presenting with` in the runner log for the actual mode. The game keeps its original PAL or NTSC speed limit in all three modes. Headless checks do not exercise VSync.
- Use `-ControllerLayout classic`, `racing-triggers` or `wheel`. The trigger layout maps RT and LT to pressure on Cross and Square. Face buttons remain available. For the original R2 or L2 action, hold Back (View) and press RB or LB within 300 ms. Release both to return to the normal bumper controls. Tap Back alone for Select. Physical adaptive resistance is pending.
- F6 calibrates the wheel and pedals. Leave physical output disabled. For simulated PS2 USB feedback, set `$env:PS2_WHEEL_FFB = 'trace'` before launching with the wheel layout. This records requests without driving the motor.
- `-WindowSize 3440x1440`, `-Fullscreen`, `-Widescreen` and `-RenderScale 1` through `4` are separate controls. Widescreen requests 16:9. Wider windows retain the picture aspect. Expanded horizontal FOV is pending.
- The player directory defaults to `local/player`. Use a separate `-DataDirectory` for tests. The opening warm-up uses temporary state. Only the SLUS-21236 1.00 opening currently has a test route. Other revisions use live compilation.
- If the NVIDIA Direct3D 12 driver faults during preparation, setup tries Vulkan in a fresh directory. A successful Vulkan recovery records a local preference. An explicit `PS2_GPU_BACKEND` on a play command takes priority. A graphics fault while playing is not automatically retried.

## Checks

~~~powershell
python -B -m unittest discover -s scripts
$tools = 'C:\path\to\portable'
$native = 'C:\path\to\backend\build\native-txrd-slus-21236-0001'
.\scripts\Test-Controls.ps1 -NativeDirectory $native -ToolsDirectory $tools
~~~

The control checks use SDL virtual devices, guest pad responses and a mock motor. The test pauses the guest, verifies that input is suppressed and closes the menu before measuring pressure. The default quick menu selects Resume with A, so the test uses X to verify suppression and B to exit.

## Virtual wheel driving check

After Prepare, run one Windows test at a time with the same disc, setup and tools directories.

~~~powershell
.\scripts\Test-Route.ps1 -Disc $disc -VirtualWheel
~~~

This test opens an SDL window and uses a separate card and calibration under `local/qa`. Leave physical controllers and the keyboard idle. It uses the virtual controller identity from the pinned Windows SDL2 build. A change to that identity requires checking the test calibration. The menu inputs come from the normal scripted route. On the road, the wheel profile maps two independent stick axes to pedals and a third to steering. The script checks half and full throttle, left and right lock, return to center, braking, unplug with the brake held, brake input after reconnect and final release. Inspect the four frames for acceleration and stopping. A log alone cannot prove that the car moved.

The test forces USB trace mode and leaves physical output off. Startup calibration requests are counted separately from later commands. A startup sweep alone does not establish steering feedback. The test runs without a frame limit on presentation speed and is unsuitable for measuring sound or frame pacing.

In a separate test build, the game polled the virtual Driving Force over USB. Simulated Start and Cross on that endpoint did not complete the menu route. With pad input through the menus and only USB input on the road, the transmission stayed in neutral. The trace contained nine blocked initialization commands and no subsequent force commands. Use the pad-based wheel path for driving. Physical force feedback remains unverified.

### Output resolution check

After updating the launcher, run Prepare again to rebuild any runner that ignored `--window-size`. The update leaves memory cards in place. The accepted window range is 320–7680 pixels wide and 240–4320 pixels high. Without an explicit size, the default is 960×720 or 1280×720 with `--widescreen`. Desktop fullscreen uses the current display mode. Internal render scale is independent.

For example, run the following check from the repository root with the prepared EXE, ISO and setup directory. Add `--tools-dir` if Prepare used an external toolchain.

~~~powershell
python -B .\scripts\Check-Display.py $exe $disc $setup --fullscreen
~~~

This launches short, visible tests with saves disabled. The script compares the requested dimensions with the SDL client area and the actual WebGPU surface and viewport. On a 3440×1440 surface, the expected centered image is 1920×1440 at 4:3 and 2560×1440 at 16:9. The rest of the window contains side bars. This check covers presentation geometry. Check game cameras, HUD, mirrors and road visibility separately during play.

## Checking the render size

After rebuilding the Windows runner from this source, check the window title during gameplay. The GPU path shows the active multiplier and the size of the image it generates before fitting it to the window. For example, `2x 1024x896` means the game supplied a 512 by 448 picture. The title samples the renderer about once a second. A brief transition can occur between samples.

The window dimensions, the picture aspect ratio and the internal render scale are independent. Changing the output size alone cannot widen the camera view. When reporting a display issue, include the title reading, the scene and whether you used Auto. Remove personal paths before sharing logs.

## Automatic render scale

Select **Auto (2x to 1x)** under render scale or pass `--render-scale auto` after preparing the updated runner. The GPU renderer starts at 2x and compiles the 1x shaders before gameplay. Startup takes longer. The output window and aspect ratio stay unchanged.

If the median refresh interval exceeds the original timing budget by more than 3% for two consecutive one-second windows, the renderer requests 1x for the rest of the session. A pause or interval above 100 ms resets the measurement. The test covers menus as well as racing. It measures timing, so CPU or storage delays can influence the decision. A lower scale cannot fix those delays.

Auto never writes the fallback into `keys.ini`. Choosing a resolution in F1 returns to manual control when you close the menu. Only the final choice takes effect. The first use of a new manual scale may still take time to compile shaders. Restart with Auto to try 2x again. For a fixed scale use `--render-scale 1` or `--render-scale 2`. This option does not change the default. The game may draw some HUD elements at a different internal resolution after the switch.

## Frame pacing and sound

Run the following command after preparing the disc. Use the same setup and tool directories as Prepare. Keep the game window active and close other games.

~~~powershell
.\scripts\Test-Route.ps1 -Disc $disc -MeasurePacing -WithSetup -RecordGameAudio -RenderScale 1 -VSync Off -WindowSize 1280x720
~~~

This plays the scripted route at the original speed limit in a new local QA profile. Omit `-WithSetup` for an empty translation cache. The test writes per-frame timings and a standard error log, including the actual GPU and the audio summary. With a GPU submission worker (normally at 3x and 4x), use the frame log to find stalls. The script keeps the worker active and logs individual SDL operations taking at least 250 ms. Without a worker it records detailed stalls above 100 ms. `-RecordGameAudio` optionally writes the game's own stereo output, including silence, to a local WAV file. No microphone or system audio is recorded. Keep the recording private. A missing audio summary fails this check. Inspect reported stalls and listen for interruptions.

Timing runs skip screenshots, visual checks and the second boot. Repeat the normal capture route separately for those checks. The uncapped virtual wheel test cannot measure normal frame pacing.

## Repeatable capture

After Prepare, run `.\scripts\Test-Route.ps1 -Disc $disc` with the same setup and tool directories. The script starts at frame zero in a fresh profile and counts blocking EE compilations during play. It checks for a clean stop and capture files. By default the profile starts cold. Add `-WithSetup` to run setup in another fresh profile first. Check the setup log for warm-up coverage on your disc revision. Inspect the frames manually. The script sends guest buttons directly. A successful capture says nothing about physical pedals or force feedback.

## Development checks on 15 December 2026

Windows x64, NVIDIA RTX 4070, headless Vulkan, 1×. These checks cover the supplied disc variants only. Separate cold builds shared development tools and backend source on this PC. The disc inspector selected only the intended game across five local images.

- Category Challenge loaded the Daihatsu Mira L502S and started a daytime Hakone downhill battle. The scripted drive lost on SP at 00:23.366. A second 11,930-frame run on a fresh profile reproduced the same result and reached the replay menu.
- The initial 1,500 frames contained no VU1 gameplay. Setup now opens the Category Challenge showroom. A separate 4,700-frame run produced four EE files and five VU files. A second call reused the cache.
- On a disposable memory card, Replay Save wrote slot 1. After process exit, a new process using a copy of that card went to Replay Theater, Category Challenge and displayed the same car, route and time. Selecting the replay loaded Hakone and showed both cars from multiple trackside cameras. A replay is separate from career progression.
- One local developer snapshot failed on Windows with a sharing violation. The new run from frame zero reached the result without that snapshot. The route script uses no snapshots.
- Pending game checks include Conquest save and reload, a winning run and checking replay timing through the entire loop.

Setup and unattended captures now start up to two VU compiler jobs at normal priority. Raising the priority of a compiler wrapper after launch can leave its child processes at low priority. Interactive play keeps the backend defaults.

### Presentation smoke test

A Vulkan launch requesting a 1280×720 window on the RTX 4070 reached the 200-frame limit with VSync On at 1× (FIFO). The runner log confirmed the requested presentation mode. This short run does not measure race performance or audio sync.

### Save and watch a Category Challenge replay

Run `.\scripts\Test-Route.ps1 -Disc $disc -Replay` after preparation. The test finishes a Hakone battle, saves the replay in slot 1 on a disposable card and exits. A new process opens Replay Theater → Category Challenge using only a copy of that card. Compare the time and vehicle at reload frame 5580 with the original result. Review frames 8060 through 11700 for camera changes and moving cars. The script checks card writes during the first run, reads without writes on reload and identical card contents after playback.

On Windows x64 with Vulkan at 1× and 2×, SLUS-21236 reached 18,700 frames and saved the Daihatsu Mira L502S run at 00:23.366. The 11,800-frame restart read 929 pages and wrote none. Both processes used a fresh cache. Each blocked on four EE translations at frames 0 and 14, before driving. This replay does not verify a Conquest career save.

### Shared setup and short captures

When another setup owns the same build directory, the Windows setup script waits up to five minutes for the exclusive file handle. It reports progress every 20 seconds. Let the other setup finish before retrying. Keep the lock file in place. The file may exist when no process owns it. Other file errors still stop setup immediately.

`Test-Route.ps1` waits for queued VU jobs before the runner exits. Short captures previously interrupted the last compiler or linker processes, which could leave a code 1 message after the frame limit. The PowerShell runner enables this wait for headless frame captures and the existing setup warm-up. Exclude shutdown time from frame-time measurements.

### Local package check

Setup used a fresh player profile and a shared QA toolchain. A separate first build created the game runner from the disc in the same build tree. The packaged profile passed preparation, 200 frames of direct play, repair after a missing VU library and 200 frames of normal portable play without rewriting the completed cache marker. The check used Vulkan on Windows x64. No player memory card was created.

### Windows v0.1.0 verification

The [GitHub Actions build](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/actions/runs/49550081970) produced the portable EXE and Easy Setup ZIP. Both files passed provenance verification against the source commit. The published file digests matched the build. The ZIP contains the identical executable and its launcher profile.

On Windows 11 x64, a fresh player directory with spaces and brackets reused a dedicated test toolchain. The ZIP prepared the game and started a 200-frame test. After removal of one generated VU library, setup repaired the cache. The portable EXE then started without repeating the warm-up. A separate upgrade test restored the 00:23.366 Category Challenge replay at Hakone from a copy of an earlier test card. The original and copy retained the same checksum.

The released executable used Vulkan in a test profile with the recovery preference present, Direct3D 12 with an explicit override and Vulkan again after the override was removed. The 3× and 4× checks covered 500 opening frames each. For racing, start at 1×. Ultrawide windows preserve the requested aspect ratio with side bars.

### Changes in v0.1.3

Auto Scale starts at 2x and can switch to 1x during play. The renderer prepares the 1x shaders at startup to reduce pauses. The F1 menu applies the final resolution choice when you finish adjusting it.

### Changes in v0.1.1

Source builds also honor `PS2_GPU_BACKEND` and the saved Vulkan preference during cache repair. An explicit choice takes priority for that run. If repair fails after a library goes missing, setup leaves the cache incomplete and retries on the next preparation. The original release files have not changed.

### Release v0.1.19

Published on 27 December 2026 from `186ce56`, built in [run 52002305700](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/actions/runs/52002305700).

- [x] v0.1.19 on Linux in an empty folder, with only the programs that SteamOS has: the setup and two starts with `--direct`. The repair of an installation that refuses to start was tested with Tokyo Xtreme Racer Zero, which uses the same setup script.
- [x] Pictures of the opening from the same installation, looked at.
- [x] The update of the patched sources from the last five releases in Windows PowerShell, on GitHub, without a disc and without building the game.
- [x] The finished EXE under Wine: its files, its disc check with the right disc and a wrong one, and no console window beside a stand-in for the game.
- [ ] The whole setup and the game on a real Windows PC, a Steam Deck and a Mac.
- [ ] Whether the pauses after a save are shorter in this game.

### Release v1.0.2

Published on 29 December 2026 from `4308752`, built in [run 52527487635](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/actions/runs/52527487635). The commits after it are not part of this version.

Checked with the finished files and the American disc `SLUS-21236`, on Linux with an NVIDIA card:

- [x] Checksums, and the contents of the packages against the commit.
- [x] The update from v1.0.1: memory card and keys stayed as they were, and a quick save from v1.0.1 still loads.
- [x] The whole setup, a start, the preparation of the graphics card and a start with each of the 34 choices of the launcher settings.
- [x] One race against a rival up to the result, its replay and the save of the replay: 374 of 374 pictures, the sound and the memory card are the same as in v1.0.1. The program only held the throttle and lost the race.
- [x] A restart with this card, which loads and plays the replay: 200 of 200 pictures and the sound are the same too.
- [x] The finished EXE under Wine: its disc check with the right disc and a wrong one, and the begin of the setup.
- [x] The start with an input as broken as on the affected PCs, on Windows on GitHub. A small program stood in for the game.
- [x] Why single sounds started one picture (17 ms) later in some test drives with v1.0.1 and v1.0.2. It was my test, not the game. The test pressed the buttons in real time, so a press could reach the game one picture later. With each press set at an exact picture, both versions gave the same sound, byte for byte.
- [ ] The dark patch that appears in the sky for a moment in the replay at Hakone. v1.0.1 shows it too.
- [ ] How long the first switch to another scale takes with the FXC shader compiler in this game.
- [ ] The whole setup and the game on a real Windows PC, a Steam Deck and a Mac.
- [ ] The discs `SLPM-65246` and `SLKA-25063`.
- [ ] AMD and Intel graphics cards, real controllers and wheels.

### Release v1.0.3

Published on 31 December 2026 from `1885a9e`, built in [run 52646149802](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/actions/runs/52646149802). The commits after it are not part of this version.

Checked with the finished files and the American disc `SLUS-21236`, on Linux with an NVIDIA card:

- [x] Checksums, and the contents of all packages against the commit.
- [x] The whole setup into an empty folder, and two starts.
- [x] The update from v1.0.2: it does not build the game again. Memory card and keys stayed as they were, a quick save from v1.0.2 still loads, and all compared pictures are the same as in v1.0.2.
- [x] A second start while the game runs: it is refused, the first game goes on and its memory card stays as it was.
- [x] The finished EXE under Wine: its version, its disc check with the right disc and a wrong one, and the begin of the setup. A stand-in took the place of the game.
- [x] The finished EXE, marked as a file from a browser, on Windows on GitHub with a made-up disc: the setup installs its tools. It ended before the compiler, because the site of one tool (BusyBox) did not answer GitHub's machine.
- [ ] A race, the sound, the choices of the launcher settings and the preparation of the graphics card. They were checked in v1.0.2, and the game is the same.
- [ ] The whole setup and the game on a real Windows PC, a Steam Deck and a Mac.
- [ ] AMD and Intel graphics cards, real controllers and wheels.

### Release v1.0.4

Published on 1 January 2027 from `ebb7dad`, built in [run 53144918253](https://github.com/PipeKnight/tokyo-xtreme-racer-drift/actions/runs/53144918253). The commits after it are not part of this version.

Checked with the finished files and the American disc `SLUS-21236`, on Linux with an NVIDIA card (RTX 4000 SFF Ada):

- [x] Checksums, and the contents of the Linux and macOS packages and of the EXE against the commit.
- [x] Setup from an empty folder: 200 vector programs, no place left out. The update from the public v1.0.3: memory card and keys stayed as they were, and two starts after it.
- [x] The recorded race and a restart with the saved card: the whole sound is identical to v1.0.3. The pictures differ there, because this version repairs them: all 374 compared pictures of the race are the same as in the earlier build in which I checked these repairs.
- [x] The replay after that restart differs from v1.0.3 in the same way. I looked at these pictures: a grey box in the sky and a reddish patch on the road are gone, and everything else looks the same.
- [x] The same race with only the new search for graphics programs: nothing was left to compile on the way.
- [x] Pictures of the real window at 4x and 6x, on the result page of a race, without and with the new picture: the double edges of letters and boxes are gone.
- [x] Auto, in TOCA Race Driver 3 with the same change: from a cold start it stayed at 2x until the compiling was over, where the old version went down to 1x at once.
- [x] All 34 choices of the launcher settings on the graphics card, a quick save from v1.0.3, the preparation of the graphics card, and a second start while the game runs: it is refused, and the first game goes on.
- [x] F1 with real keys, the controller and wheel tests, and closing the game while it compiles: gone after 0.5 seconds on the graphics card, all compilers ended.
- [x] The finished EXE under Wine: its version, its disc check with the right disc and a wrong one, and the begin of the setup. A stand-in took the place of the game.
- [ ] Closing from the menu quickly with processor drawing on a very busy computer: it took 24 seconds there. Nothing stayed behind.
- [ ] The Japanese disc `SLPM-65246` with the new setup step and the new picture.
- [ ] The speed of the clearer picture on a weak graphics card.
- [ ] The whole setup and the game on a real Windows PC, a Steam Deck and a Mac.
- [ ] AMD and Intel graphics cards, real controllers and wheels.

### Launcher Features in RecompLauncher

RecompLauncher counts four features since December 2026. Results out of six in older notes use the previous scale.

On 26 December 2026 the Developer Hub showed 3 of 4 for this game with Easy Setup, Game Settings and Cloud Saves. Straight to Game was missing because the profile did not say what Play opens.

- [x] Start the released v0.1.18 packages with the launcher's own arguments and list every window. The Linux AppImage and the Windows EXE under Wine open the game without the disc picker. A small test window stood in for the compiled game. As a control, a normal start of the EXE showed the picker.
- [x] Add `"opens": "game"` to `start` in `recomplauncher.json` and cover it with a unit test.
- [x] Close the empty console window that stayed beside the game when RecompLauncher started the Windows EXE. It can still flash at the start. Messages and the exit code reach the launcher as before.
- [ ] Repeat the start in RecompLauncher on Windows and with the macOS package.
- [ ] Confirm 4 of 4 on the Hub card. RecompLauncher reads the profile inside the release; v0.1.19 is the first with the entry.

### Checks still open

Test the published listing in the RecompLauncher desktop client once available. Check sustained performance on other GPUs, additional career events and physical wheel calibration. Keep physical force feedback off until steering forces and motor stops are verified on hardware.

## Low Spec settings

See [Low Spec and single-core settings](docs/low-spec.md) for the two optional CPU profiles and a comparison procedure.

## Gamepad button swaps

Open **F1 → Change keys → Gamepad buttons**. On a controller, hold Select (Back) and press Start to open the quick menu. Use the D-pad to highlight a physical button, press the bottom face button to select it, then do the same for the second button. The two PS2 actions trade places. For example, swapping Bottom and Right moves Cross to the right face button and Circle to the bottom one.

The right face button or Esc cancels an unfinished swap. **Restore gamepad buttons** asks for confirmation. The quick menu always uses the original controls, even if you swap Cross and Circle. The game's own menus use your swapped buttons.

The four face buttons, both shoulders and both stick clicks share one layout across both ports. The game stores the layout as `pad_buttons` in `keys.ini`. Keyboard bindings, wheel calibration, analog triggers, Start, Select, D-pad and stick axes stay independent. The classic and racing trigger presets still work. With racing triggers, pressing the newly assigned Cross or Square overrides the corresponding partial trigger until you release the digital button.

The Back + LB and Back + RB shortcuts still use the physical shoulders for L2 and R2 in the racing preset.

### Windows setup recovery

Setup checks the pinned backend archive before unpacking it in a temporary directory. If Windows tar fails, setup retries with .NET. A previously interrupted backend missing required files is moved aside as `incomplete-*` in the same setup folder once the replacement is ready. This recovery leaves your game image and saves in place.

The folder of the patched sources is named after the archive and all patches, `backend-` on Windows, `linux-backend-` and `mac-backend-` with twelve digits. Setup removes other folders with such a name once the new build is ready. Under a link it touches nothing.

[RetroAchievements sign-in and race startup](docs/retroachievements.md)

The button layouts of controllers that SDL does not know come from the community's [SDL_GameControllerDB](https://github.com/mdqinc/SDL_GameControllerDB) at commit `70f82c2cf9390c3f0add552eb36b60d360c4f91d`, unchanged, under the [zlib licence](third_party/gamecontrollerdb/LICENSE).

The patch that hands over the vector unit's drawing data one instruction later (`kick-delay`) is by ripsnort, from [ps2-native-recomp](https://github.com/exoteric33/ps2-native-recomp) commit `ae0af58a`, with the follow-up `97be0401` by exoteric33 where it applies, both under the MIT licence. It was fitted to the pinned backend for Kaido Battle 2 and adjusted here to a neighbouring patch.

How the console finds the smaller levels of a texture (`mip-addresses`) was measured by TellowKrinkle, F0bes and refractionpcsx2 in [a PCSX2 discussion](https://github.com/PCSX2/pcsx2/discussions/5604). The patch follows their findings and contains no code from PCSX2.
