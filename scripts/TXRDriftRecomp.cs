using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Forms;

[assembly: AssemblyTitle("Tokyo Xtreme Racer Drift Recomp")]
[assembly: AssemblyDescription("Portable launcher for Tokyo Xtreme Racer Drift Recomp")]
[assembly: AssemblyCompany("PipeKnight")]
[assembly: AssemblyProduct("Tokyo Xtreme Racer Drift Recomp")]
[assembly: AssemblyVersion(TXRDriftRecomp.Version + ".0")]
[assembly: AssemblyFileVersion(TXRDriftRecomp.Version + ".0")]
[assembly: AssemblyInformationalVersion(TXRDriftRecomp.Version)]

internal static class TXRDriftRecomp
{
    internal const string Version = "1.0.4";
    private const string Backend = "ps2-native-recomp-157e1781de61c1b338986a8f6350024838c048f1.zip";
    private const string Help =
        "Tokyo Xtreme Racer Drift Recomp\n\n" +
        "TXRDriftRecomp-Windows-x64.exe [--disc PATH] [--data-dir PATH] [--setup-dir PATH]\n" +
        "              [--prepare | --inspect-disc | --direct]\n" +
        "              [--fullscreen | --windowed] [--original-aspect | --widescreen | --wide-camera]\n" +
        "              [--presentation standard|sdl]\n" +
        "              [--road-filter off|2|4] [--mip-filter guest|base|blend] [--window-size WIDTHxHEIGHT] [--render-scale 1..4|6|8|auto|low-spec|low-spec-single]\n" +
        "              [--controller-layout classic|racing-triggers|wheel]\n" +
        "              [--vsync auto|on|off]\n" +
        "              [--frame-limit N] [--headless] [--no-save]\n\n" +
        "Choose a retail PlayStation 2 ISO. The launcher builds the runner locally.\n" +
        "Developers can point --tools-dir PATH to an existing portable compiler suite.\n" +
        "Use --version to print the launcher version.";

    [DllImport("kernel32.dll")]
    private static extern uint GetConsoleProcessList(uint[] list, uint size);

    [DllImport("kernel32.dll")]
    private static extern bool FreeConsole();

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode)]
    private static extern IntPtr CreateJobObject(IntPtr security, string name);

    [DllImport("kernel32.dll")]
    private static extern bool SetInformationJobObject(IntPtr job, int kind, byte[] limits, uint size);

    [DllImport("kernel32.dll")]
    private static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);

    // Whoever ends this program, for example in the Task Manager, ends only this one process. Windows then ends the setup or the
    // game with it, because nobody else holds the job. From my port of the first WRC (1c14f6d).
    private static IntPtr together;

    private static bool EndTogether(bool wanted)
    {
        var limits = new byte[144];  // JOBOBJECT_EXTENDED_LIMIT_INFORMATION of a 64-bit program
        if (wanted) limits[17] = 0x20;  // LimitFlags at 16: JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE, 0x2000
        return SetInformationJobObject(together, 9, limits, (uint)limits.Length);
    }

    private static void TieTogether()
    {
        together = CreateJobObject(IntPtr.Zero, null);
        if (together == IntPtr.Zero || !EndTogether(true) || !AssignProcessToJobObject(together, Process.GetCurrentProcess().Handle))
            Console.Error.WriteLine("The parts of the setup are not tied together");
    }

    [STAThread]
    private static int Main(string[] args)
    {
        if (args.Length == 1 && args[0] == "--version")
        {
            Console.WriteLine("Tokyo Xtreme Racer Drift Recomp " + Version);
            return 0;
        }
        if (args.Length == 1 && args[0] == "--help")
        {
            Console.WriteLine(Help);
            return 0;
        }
        try { return Run(args); }
        catch (ArgumentException error) { Console.Error.WriteLine(error.Message); return 2; }
        catch (IOException error) { Console.Error.WriteLine(error.Message); return 3; }
        catch (UnauthorizedAccessException error) { Console.Error.WriteLine(error.Message); return 3; }
        catch (Win32Exception error) { Console.Error.WriteLine(error.Message); return 3; }
    }

    private static int Run(string[] args)
    {
        string disc = null;
        string data = Environment.GetEnvironmentVariable("RECOMPLAUNCHER_DATA");
        string setup = null;
        string mode = "Play";
        string tools = null;
        bool direct = false;
        string display = null, picture = null;
        var options = new List<string>();
        for (int i = 0; i < args.Length; i++)
        {
            switch (args[i])
            {
                case "--disc":
                    if (disc != null) throw new ArgumentException("Only one disc can be selected.");
                    disc = Value(args, ref i);
                    break;
                case "--data-dir": data = Value(args, ref i); break;
                case "--setup-dir": setup = Value(args, ref i); break;
                case "--tools-dir": tools = Path.GetFullPath(Value(args, ref i)); break;
                case "--vsync":
                    string sync = Value(args, ref i).ToLowerInvariant();
                    if (sync != "auto" && sync != "on" && sync != "off")
                        throw new ArgumentException("VSync must be auto, on or off.");
                    AddOption(options, "-VSync", sync);
                    break;
                case "--prepare": mode = "Prepare"; break;
                case "--inspect-disc": mode = "Inspect"; break;
                case "--direct": direct = true; break;
                case "--fullscreen":
                case "--windowed": display = args[i]; break;
                case "--wide-camera":
                case "--original-aspect":
                case "--widescreen": picture = args[i]; break;
                case "--no-save": options.Add("-NoSave"); break;
                case "--headless": options.Add("-Headless"); break;
                case "--frame-limit": AddOption(options, "-FrameLimit", Value(args, ref i)); break;
                case "--presentation":
                    string presentation = Value(args, ref i).ToLowerInvariant();
                    if (presentation != "standard" && presentation != "sdl")
                        throw new ArgumentException("Presentation must be standard or sdl.");
                    AddOption(options, "-Presentation", presentation);
                    break;
                case "--road-filter":
                    string road = Value(args, ref i);
                    if (road != "off" && road != "2" && road != "4") throw new ArgumentException("Choose --road-filter off, 2 or 4.");
                    AddOption(options, "-RoadFilter", road);
                    break;
                case "--mip-filter":
                    string mip = Value(args, ref i);
                    if (mip != "guest" && mip != "base" && mip != "blend") throw new ArgumentException("Choose --mip-filter guest, base or blend.");
                    AddOption(options, "-MipFilter", mip);
                    break;
                case "--render-scale": AddOption(options, "-RenderScale", Value(args, ref i)); break;
                case "--controller-layout":
                    string layout = Value(args, ref i);
                    if (layout != "classic" && layout != "racing-triggers" && layout != "wheel")
                        throw new ArgumentException("Controller layout must be classic, racing-triggers or wheel.");
                    AddOption(options, "-ControllerLayout", layout);
                    break;
                case "--window-size":
                    string size = Value(args, ref i).ToLowerInvariant();
                    if (!System.Text.RegularExpressions.Regex.IsMatch(size, @"\A[0-9]{3,4}x[0-9]{3,4}\z"))
                        throw new ArgumentException("Use a window size such as 1920x1080.");
                    string[] dimensions = size.Split('x');
                    int width = int.Parse(dimensions[0]), height = int.Parse(dimensions[1]);
                    if (width < 320 || width > 7680 || height < 240 || height > 4320)
                        throw new ArgumentException("Use a width of 320 to 7680 and a height of 240 to 4320.");
                    AddOption(options, "-WindowSize", size);
                    break;
                default:
                    if (args[i].StartsWith("-", StringComparison.Ordinal) || disc != null)
                        throw new ArgumentException("Unknown argument " + args[i]);
                    disc = args[i];
                    break;
            }
        }

        // A launcher starts the finished game: no empty console window of our own beside it. One that somebody else
        // uses, such as a terminal, stays. (Taken from our Wangan Midnight launcher.)
        bool quiet = direct && GetConsoleProcessList(new uint[2], 2) < 2;
        if (quiet) FreeConsole();

        data = Path.GetFullPath(String.IsNullOrEmpty(data)
            ? Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "TXRDriftRecompData") : data);
        setup = Path.GetFullPath(String.IsNullOrEmpty(setup) ? Path.Combine(data, "cache", "setup") : setup);
        bool portable = !direct && mode == "Play" && !options.Contains("-Headless") &&
            Environment.GetEnvironmentVariable("RECOMPLAUNCHER") != "1";
        var screen = new DiscDisplay(data, portable || (disc == null && !direct && mode == "Play"),
                                     display, picture, options.Contains("-WindowSize"));
        string lastDisc = Path.Combine(data, "disc.txt");
        if (disc == null && !direct && mode == "Play")
        {
            string previous = File.Exists(lastDisc) ? File.ReadAllText(lastDisc).Trim() : "";
            disc = screen.SelectDisc(previous, "Tokyo Xtreme Racer Drift", "PS2 DVD images (*.iso)|*.iso", portable && args.Length == 0);
            if (disc == null) return 0;
        }
        if (disc == null || !File.Exists(disc) || !String.Equals(Path.GetExtension(disc), ".iso", StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("Choose a readable retail PS2 DVD ISO.");
        if (direct && mode != "Play") throw new ArgumentException("--direct is a play option.");
        bool fullscreen = screen.Mode == "--fullscreen";
        if (screen.Picture == "--wide-camera") options.Add("-WideCamera");
        if (screen.Picture == "--widescreen") options.Add("-Widescreen");
        if (portable && !fullscreen && (options.Contains("-WideCamera") || options.Contains("-Widescreen")) &&
            !options.Contains("-WindowSize") && !options.Contains("low-spec") && !options.Contains("low-spec-single") &&
            String.IsNullOrEmpty(Environment.GetEnvironmentVariable("PS2_WINDOW_SIZE")))
            AddOption(options, "-WindowSize", "1280x720");


        if (tools != null) AddOption(options, "-ToolsDirectory", tools);
        TieTogether();
        string support;
        if (direct)
        {
            ToolIntegrity.Verify(tools ?? Path.Combine(setup, "portable"));
            string python = Path.Combine(tools ?? Path.Combine(setup, "portable"), "python", "python.exe");
            if (!File.Exists(python)) throw new IOException("Run --prepare with this disc before using --direct.");
            support = InstallSupport(data);
            var prepared = new List<string> {
                "-B", "-I", Path.Combine(support, "scripts", "Run-PreparedWindows.py"),
                "-Disc", Path.GetFullPath(disc), "-DataDirectory", data, "-SetupDirectory", setup
            };
            prepared.AddRange(options);
            if (fullscreen) prepared.Add("-Fullscreen");
            return RunProcess(python, prepared, data, quiet);
        }

        support = InstallSupport(data);
        var command = new List<string> {
            "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "RemoteSigned", "-File", Path.Combine(support, "scripts", "Run-Windows.ps1"),
            "-LauncherAssembly", typeof(TXRDriftRecomp).Assembly.Location,
            "-Disc", Path.GetFullPath(disc), "-Mode", mode, "-DataDirectory", data, "-SetupDirectory", setup,
            "-BackendArchive", Path.Combine(support, "sources", Backend)
        };
        command.AddRange(options);
        if (fullscreen) command.Add("-Fullscreen");
        if (mode != "Inspect") File.WriteAllText(lastDisc, Path.GetFullPath(disc), Encoding.UTF8);
        string powershell = Path.Combine(Environment.SystemDirectory, "WindowsPowerShell", "v1.0", "powershell.exe");
        return RunProcess(powershell, command, data) == 0 ? 0 : 3;
    }

    private static int RunProcess(string program, List<string> command, string data, bool quiet = false)
    {
        var start = new ProcessStartInfo(program) {
            UseShellExecute = false,
            Arguments = String.Join(" ", command.ConvertAll(Quote)),
            WorkingDirectory = data,
            CreateNoWindow = quiet, RedirectStandardOutput = quiet, RedirectStandardError = quiet
        };
        // Windows PowerShell 5.1 expands wildcard ranges even with -File. For
        // bracketed paths, pass all values as data and escape the script path once.
        if (command.Count > 5 && command[4] == "-File" && command[5].IndexOfAny(new[] { '[', ']', '`' }) >= 0)
        {
            start.EnvironmentVariables["TXR_SCRIPT"] = command[5];
            int count = 0;
            for (int i = 6; i < command.Count; i++)
            {
                string key = command[i].Substring(1);
                bool flag = key == "Fullscreen" || key == "WideCamera" || key == "Widescreen" || key == "Headless" || key == "NoSave";
                start.EnvironmentVariables["TXR_KEY_" + count] = key;
                start.EnvironmentVariables["TXR_ARG_" + count] = flag ? "" : command[++i];
                count++;
            }
            start.EnvironmentVariables["TXR_COUNT"] = count.ToString();
            const string script = "$ErrorActionPreference='Stop'; $p=@{}; " +
                "for($n=0;$n -lt [int]$env:TXR_COUNT;$n++){" +
                "$key=[Environment]::GetEnvironmentVariable('TXR_KEY_'+$n); " +
                "$v=[Environment]::GetEnvironmentVariable('TXR_ARG_'+$n); " +
                "if([string]::IsNullOrEmpty($v)){$p[$key]=$true}else{$p[$key]=$v}}; " +
                "& ([Management.Automation.WildcardPattern]::Escape($env:TXR_SCRIPT)) @p";
            start.Arguments = "-NoProfile -NonInteractive -ExecutionPolicy RemoteSigned -Command " + Quote(script);
        }
        // Let Windows PowerShell construct its module path even when launched from PowerShell 7.
        start.EnvironmentVariables.Remove("PSModulePath");
        using (var process = Process.Start(start))
        {
            if (quiet)
            {
                // Without a console the messages have to be passed on to whoever started this program.
                var said = new[] {
                    process.StandardOutput.BaseStream.CopyToAsync(Console.OpenStandardOutput()),
                    process.StandardError.BaseStream.CopyToAsync(Console.OpenStandardError())
                };
                try { Task.WaitAll(said); } catch (AggregateException) { }
            }
            process.WaitForExit();
            // An editor that the player opened from the game with keys.ini belongs to the job too. It stays open.
            EndTogether(false);
            return process.ExitCode;
        }
    }

    private static string Value(string[] args, ref int index)
    {
        if (++index == args.Length || String.IsNullOrWhiteSpace(args[index]) || args[index].StartsWith("--", StringComparison.Ordinal))
            throw new ArgumentException("Missing value for " + args[index - 1]);
        return args[index];
    }

    private static void AddOption(List<string> args, string name, string value)
    {
        args.Add(name);
        args.Add(value);
    }

    private static string InstallSupport(string data)
    {
        Assembly assembly = typeof(TXRDriftRecomp).Assembly;
        // Resolve short Windows names before comparing the root with full resource paths.
        string location = Path.GetFullPath(Path.Combine(data, "support",
            Version + "-" + assembly.ManifestModule.ModuleVersionId.ToString("N")));
        // A second launch can arrive while Windows is replacing a damaged file.
        using (var gate = new System.Threading.Mutex(false,
            @"Local\RecompSupport-" + assembly.ManifestModule.ModuleVersionId.ToString("N")))
        {
            try
            {
                if (!gate.WaitOne(TimeSpan.FromSeconds(30)))
                    throw new IOException("Timed out waiting for another launcher to finish setup.");
            }
            catch (System.Threading.AbandonedMutexException)
            {
                // The previous launcher exited. We own the mutex and must check every file.
            }
            try { RestoreSupport(assembly, location); }
            finally { gate.ReleaseMutex(); }
        }
        return location;
    }

    private static void RestoreSupport(Assembly assembly, string location)
    {
        foreach (string name in assembly.GetManifestResourceNames())
        {
            if (!name.StartsWith("support/", StringComparison.Ordinal)) continue;
            string file = Path.GetFullPath(Path.Combine(location, name.Substring("support/".Length)));
            if (!file.StartsWith(location + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
                throw new IOException("Invalid launcher resource path.");
            using (Stream source = assembly.GetManifestResourceStream(name))
            using (var contents = new MemoryStream())
            {
                if (source == null) throw new IOException("Missing launcher resource: " + name);
                source.CopyTo(contents);
                WriteSupportFile(file, contents.ToArray());
            }
        }
    }

    private static void WriteSupportFile(string file, byte[] contents)
    {
        if (MatchesSupportFile(file, contents)) return;

        Directory.CreateDirectory(Path.GetDirectoryName(file));
        string temporary = Path.Combine(Path.GetDirectoryName(file), Guid.NewGuid().ToString("N") + ".tmp");
        try
        {
            File.WriteAllBytes(temporary, contents);
            if (File.Exists(file))
                File.Replace(temporary, file, null, true);
            else
                File.Move(temporary, file);
        }
        catch (IOException)
        {
            // Another launch may have published the same complete file while this copy was being written.
            if (!MatchesSupportFile(file, contents)) throw;
        }
        finally
        {
            File.Delete(temporary);
        }
    }

    private static bool MatchesSupportFile(string file, byte[] contents)
    {
        try
        {
            using (var saved = new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.Read | FileShare.Delete))
            {
                if (saved.Length != contents.Length) return false;
                byte[] buffer = new byte[Math.Min(contents.Length, 65536)];
                int offset = 0;
                while (offset < contents.Length)
                {
                    int count = saved.Read(buffer, 0, Math.Min(buffer.Length, contents.Length - offset));
                    if (count == 0) return false;
                    for (int i = 0; i < count; ++i)
                        if (buffer[i] != contents[offset + i]) return false;
                    offset += count;
                }
                return true;
            }
        }
        catch (FileNotFoundException) { return false; }
        catch (DirectoryNotFoundException) { return false; }
    }

    private static string Quote(string value)
    {
        var result = new StringBuilder("\"");
        int slashes = 0;
        foreach (char character in value)
        {
            if (character == '\\') { slashes++; continue; }
            if (character == '"') result.Append('\\', slashes * 2 + 1);
            else result.Append('\\', slashes);
            result.Append(character);
            slashes = 0;
        }
        result.Append('\\', slashes * 2);
        return result.Append('"').ToString();
    }
}

// Standalone display preferences. Managed and diagnostic launches keep their own defaults.
internal sealed class DiscDisplay
{
    internal string Mode, Picture;
    readonly string file;
    readonly bool fixedMode, fixedPicture;
    ComboBox modes, pictures;
    static readonly string[] Modes = { "--fullscreen", "--windowed" };
    static readonly string[] Pictures = { "--wide-camera", "--widescreen", "--original-aspect" };

    internal DiscDisplay(string data, bool standalone, string mode, string picture, bool sized)
    {
        file = Path.Combine(data, "display.txt");
        Mode = mode;
        Picture = picture;
        if (!standalone) return;
        fixedMode = mode != null || sized;
        fixedPicture = picture != null;
        string[] saved = File.Exists(file) ? File.ReadAllLines(file) : new string[0];
        if (Mode == null)
            Mode = sized ? Modes[1] : saved.Length == 2 && Array.IndexOf(Modes, saved[0]) >= 0 ? saved[0] : Modes[0];
        if (!fixedPicture)
            Picture = saved.Length == 2 && Array.IndexOf(Pictures, saved[1]) >= 0 ? saved[1] : Pictures[0];
    }

    internal void Attach(FlowLayoutPanel panel)
    {
        modes = new ComboBox { Width = 340, DropDownStyle = ComboBoxStyle.DropDownList, Enabled = !fixedMode };
        modes.Items.AddRange(new[] { "Display: Fullscreen", "Display: Windowed" });
        modes.SelectedIndex = Array.IndexOf(Modes, Mode);
        pictures = new ComboBox { Width = 340, DropDownStyle = ComboBoxStyle.DropDownList, Enabled = !fixedPicture };
        pictures.Items.AddRange(new[] { "Picture: Fit race camera to screen (up to 32:9)",
                                        "Picture: Request 16:9", "Picture: Original 4:3" });
        pictures.SelectedIndex = Array.IndexOf(Pictures, Picture);
        panel.Controls.Add(modes);
        panel.Controls.Add(pictures);
    }

    internal void Accept()
    {
        if (!fixedMode) Mode = Modes[modes.SelectedIndex];
        if (!fixedPicture) Picture = Pictures[pictures.SelectedIndex];
        if (fixedMode || fixedPicture) return;
        Directory.CreateDirectory(Path.GetDirectoryName(file));
        File.WriteAllLines(file, new[] { Mode, Picture });
    }

    string QuickFile { get { return Path.Combine(Path.GetDirectoryName(file), "quick-play.txt"); } }

    // Only skip the form. Keep the same disc checks, runner selection and update path.
    internal bool CanResume(string previous, bool shift, bool allowChd)
    {
        if (shift || String.IsNullOrEmpty(previous) || !File.Exists(QuickFile)) return false;
        if (!previous.EndsWith(".iso", StringComparison.OrdinalIgnoreCase) &&
            !(allowChd && previous.EndsWith(".chd", StringComparison.OrdinalIgnoreCase))) return false;
        try {
            return String.Equals(File.ReadAllText(QuickFile), previous, StringComparison.OrdinalIgnoreCase)
                && File.Exists(previous);
        }
        catch (IOException) { return false; }
        catch (UnauthorizedAccessException) { return false; }
    }

    internal void RememberChoice(string path, bool enabled)
    {
        if (enabled || File.Exists(QuickFile))
            File.WriteAllText(QuickFile, enabled ? Path.GetFullPath(path) : "");
    }

    internal string SelectDisc(string previous, string title, string filter, bool quickAllowed)
    {
        bool resume = quickAllowed && CanResume(previous, false, filter.Contains("*.chd"));
        if (resume && (Control.ModifierKeys & Keys.Shift) == 0) return previous;
        Application.EnableVisualStyles();
        using (var form = new Form { Text = title, StartPosition = FormStartPosition.CenterScreen,
            FormBorderStyle = FormBorderStyle.FixedDialog, MaximizeBox = false, MinimizeBox = false,
            AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink, AutoScaleMode = AutoScaleMode.Font })
        {
            var panel = new FlowLayoutPanel { FlowDirection = FlowDirection.TopDown, WrapContents = false,
                Padding = new Padding(14), AutoSize = true, Dock = DockStyle.Fill };
            form.Controls.Add(panel);
            panel.Controls.Add(new Label { Text = "PS2 disc image", AutoSize = true });
            var path = new TextBox { Text = previous, Width = 340 };
            panel.Controls.Add(path);
            var browse = new Button { Text = "Browse...", Width = 110, Height = 30 };
            browse.Click += delegate {
                using (var picker = new OpenFileDialog { Title = title, Filter = filter, RestoreDirectory = true })
                {
                    if (File.Exists(path.Text)) picker.FileName = path.Text;
                    if (picker.ShowDialog(form) == DialogResult.OK) path.Text = picker.FileName;
                }
            };
            panel.Controls.Add(browse);
            Attach(panel);
            var quick = new CheckBox { Text = "Skip this screen next time (hold Shift for settings)",
                                       AutoSize = true, Checked = resume };
            if (quickAllowed) panel.Controls.Add(quick);
            var play = new Button { Text = "Play", Width = 340, Height = 36 };
            play.Click += delegate {
                string value = path.Text.Trim().Trim('"');
                string ext = Path.GetExtension(value).ToLowerInvariant();
                if (File.Exists(value) && (ext == ".iso" || (ext == ".chd" && filter.Contains("*.chd"))))
                {
                    path.Text = value;
                    form.DialogResult = DialogResult.OK;
                }
                else MessageBox.Show(form, "Choose an existing disc image.", title);
            };
            panel.Controls.Add(play);
            form.AcceptButton = play;
            if (form.ShowDialog() != DialogResult.OK) return null;
            Accept();
            if (quickAllowed) RememberChoice(path.Text, quick.Checked);
            return path.Text;
        }
    }
}
