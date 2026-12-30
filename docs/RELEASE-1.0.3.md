### Changes since v1.0.2

**Setup works with an EXE from the browser.** Windows marks files that a browser saved. With such an EXE the setup stopped at the build tools with a message about a "network location". This affected v0.1.17 to v1.0.2. It works now, and you do not need to unblock the file.

**A virus scanner no longer ends the setup** when it looks at new build tools for a moment. Setup tries for up to ten seconds to put them in place.

**A second start no longer takes the memory card away.** Whoever started the game again while it was already running got a second window. That window had no memory card, so nothing played there could be saved. Now the second start says that the game is already running.

**Setup shows how far it is in its last long step.** It plays the start of the game unseen and stood at 90 % the whole time. Now it names the picture it has reached.

**On Windows, ending the program ends everything with it.** Whoever ended only the EXE in the Task Manager left the setup or the game running in the background. Now they end together with it.

Setup does not build the game again after an update from v1.0.2. Your memory card, keys and settings stay.
