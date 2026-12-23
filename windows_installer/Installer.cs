using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Windows.Forms;
using Microsoft.Win32;

namespace NowsheraSeedsSetup
{
    internal static class Program
    {
        [STAThread]
        private static void Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            if (args != null && args.Length > 0 &&
                (args[0].Equals("/uninstall", StringComparison.OrdinalIgnoreCase) ||
                 args[0].Equals("--uninstall", StringComparison.OrdinalIgnoreCase)))
            {
                RunUninstall();
                return;
            }

            Application.Run(new SetupForm());
        }

        private static void RunUninstall()
        {
            DialogResult confirm = MessageBox.Show(
                "Are you sure you want to uninstall Nowshera Seeds Portal from this computer?",
                "Uninstall Nowshera Seeds Portal",
                MessageBoxButtons.YesNo,
                MessageBoxIcon.Question
            );

            if (confirm != DialogResult.Yes)
                return;

            try
            {
                string desktopShortcut = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),
                    "Nowshera Seeds Portal.lnk"
                );
                if (File.Exists(desktopShortcut))
                    File.Delete(desktopShortcut);

                string startMenuFolder = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.Programs),
                    "Nowshera Seeds Portal"
                );
                if (Directory.Exists(startMenuFolder))
                    Directory.Delete(startMenuFolder, true);

                Registry.CurrentUser.DeleteSubKeyTree(
                    @"Software\Microsoft\Windows\CurrentVersion\Uninstall\NowsheraSeedsPortal",
                    false
                );

                string installDir = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                    "NowsheraSeedsPortal"
                );

                if (Directory.Exists(installDir))
                {
                    Process.Start(new ProcessStartInfo
                    {
                        FileName = "cmd.exe",
                        Arguments = string.Format("/c ping 127.0.0.1 -n 3 > nul & rmdir /s /q \"{0}\"", installDir),
                        WindowStyle = ProcessWindowStyle.Hidden,
                        CreateNoWindow = true
                    });
                }

                MessageBox.Show(
                    "Nowshera Seeds Portal has been uninstalled.",
                    "Uninstall Complete",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Information
                );
            }
            catch (Exception ex)
            {
                MessageBox.Show(
                    "Failed to uninstall completely: " + ex.Message,
                    "Uninstall Error",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error
                );
            }
        }
    }

    internal sealed class SetupForm : Form
    {
        private readonly TextBox _pathBox;
        private readonly CheckBox _desktopCheck;
        private readonly CheckBox _startMenuCheck;
        private readonly CheckBox _launchCheck;
        private readonly Button _installButton;
        private readonly Button _cancelButton;
        private readonly ProgressBar _progressBar;
        private readonly Label _statusLabel;

        public SetupForm()
        {
            Text = "Nowshera Seeds Portal — Setup";
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = true;
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = new Size(520, 410);
            BackColor = Color.FromArgb(253, 251, 246);
            Font = new Font("Segoe UI", 9.5f);

            using (Stream iconStream = Assembly.GetExecutingAssembly().GetManifestResourceStream("icon.ico"))
            {
                if (iconStream != null)
                    Icon = new Icon(iconStream);
            }

            // Header panel
            Panel header = new Panel
            {
                Dock = DockStyle.Top,
                Height = 96,
                BackColor = Color.FromArgb(10, 42, 32)
            };

            PictureBox logo = new PictureBox
            {
                Location = new Point(24, 20),
                Size = new Size(56, 56),
                SizeMode = PictureBoxSizeMode.Zoom,
                BackColor = Color.White,
                Padding = new Padding(4)
            };
            using (Stream pngStream = Assembly.GetExecutingAssembly().GetManifestResourceStream("icon.png"))
            {
                if (pngStream != null)
                    logo.Image = Image.FromStream(pngStream);
            }
            header.Controls.Add(logo);

            Label title = new Label
            {
                Text = "Nowshera Seeds Portal",
                ForeColor = Color.White,
                Font = new Font("Segoe UI", 15f, FontStyle.Bold),
                Location = new Point(94, 21),
                AutoSize = true
            };
            header.Controls.Add(title);

            Label subtitle = new Label
            {
                Text = "Nowshera Seeds Corporation • Standalone Windows Setup",
                ForeColor = Color.FromArgb(233, 189, 102),
                Font = new Font("Segoe UI", 9f, FontStyle.Bold),
                Location = new Point(96, 52),
                AutoSize = true
            };
            header.Controls.Add(subtitle);

            Controls.Add(header);

            Label intro = new Label
            {
                Text = "This wizard will install the Nowshera Seeds Portal desktop application on your computer and create a quick-launch icon on your Desktop.",
                Location = new Point(24, 114),
                Size = new Size(472, 42),
                ForeColor = Color.FromArgb(47, 66, 57)
            };
            Controls.Add(intro);

            Label pathLabel = new Label
            {
                Text = "Installation Folder:",
                Location = new Point(24, 168),
                AutoSize = true,
                Font = new Font("Segoe UI", 9f, FontStyle.Bold),
                ForeColor = Color.FromArgb(17, 32, 26)
            };
            Controls.Add(pathLabel);

            string defaultDir = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "NowsheraSeedsPortal"
            );

            _pathBox = new TextBox
            {
                Text = defaultDir,
                Location = new Point(24, 190),
                Size = new Size(382, 26)
            };
            Controls.Add(_pathBox);

            Button browseButton = new Button
            {
                Text = "Browse...",
                Location = new Point(414, 189),
                Size = new Size(82, 27),
                FlatStyle = FlatStyle.System
            };
            browseButton.Click += (s, e) =>
            {
                using (FolderBrowserDialog fbd = new FolderBrowserDialog())
                {
                    fbd.SelectedPath = _pathBox.Text;
                    if (fbd.ShowDialog() == DialogResult.OK)
                        _pathBox.Text = Path.Combine(fbd.SelectedPath, "NowsheraSeedsPortal");
                }
            };
            Controls.Add(browseButton);

            _desktopCheck = new CheckBox
            {
                Text = "Create a Desktop shortcut icon (Nowshera Seeds Portal)",
                Checked = true,
                Location = new Point(24, 234),
                AutoSize = true,
                ForeColor = Color.FromArgb(17, 32, 26)
            };
            Controls.Add(_desktopCheck);

            _startMenuCheck = new CheckBox
            {
                Text = "Create a Start Menu shortcut",
                Checked = true,
                Location = new Point(24, 260),
                AutoSize = true,
                ForeColor = Color.FromArgb(17, 32, 26)
            };
            Controls.Add(_startMenuCheck);

            _launchCheck = new CheckBox
            {
                Text = "Launch Nowshera Seeds Portal after installation",
                Checked = true,
                Location = new Point(24, 286),
                AutoSize = true,
                ForeColor = Color.FromArgb(17, 32, 26)
            };
            Controls.Add(_launchCheck);

            _statusLabel = new Label
            {
                Text = "Ready to install.",
                Location = new Point(24, 320),
                Size = new Size(472, 20),
                ForeColor = Color.FromArgb(95, 112, 104)
            };
            Controls.Add(_statusLabel);

            _progressBar = new ProgressBar
            {
                Location = new Point(24, 342),
                Size = new Size(472, 12),
                Style = ProgressBarStyle.Continuous,
                Minimum = 0,
                Maximum = 100
            };
            Controls.Add(_progressBar);

            _installButton = new Button
            {
                Text = "Install",
                Location = new Point(316, 368),
                Size = new Size(88, 30),
                BackColor = Color.FromArgb(23, 122, 88),
                ForeColor = Color.White,
                FlatStyle = FlatStyle.Flat,
                Font = new Font("Segoe UI", 9.5f, FontStyle.Bold)
            };
            _installButton.FlatAppearance.BorderSize = 0;
            _installButton.Click += OnInstallClick;
            Controls.Add(_installButton);

            _cancelButton = new Button
            {
                Text = "Cancel",
                Location = new Point(412, 368),
                Size = new Size(84, 30),
                FlatStyle = FlatStyle.System
            };
            _cancelButton.Click += (s, e) => Close();
            Controls.Add(_cancelButton);

            AcceptButton = _installButton;
            CancelButton = _cancelButton;
        }

        private void OnInstallClick(object sender, EventArgs e)
        {
            string installDir = (_pathBox.Text ?? string.Empty).Trim();
            if (string.IsNullOrEmpty(installDir))
            {
                MessageBox.Show("Please select an installation folder.", "Invalid Folder", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            _installButton.Enabled = false;
            _cancelButton.Enabled = false;

            try
            {
                _statusLabel.Text = "Creating installation folder...";
                _progressBar.Value = 20;
                Application.DoEvents();

                Directory.CreateDirectory(installDir);

                string exePath = Path.Combine(installDir, "NowsheraSeedsPortal.exe");
                string icoPath = Path.Combine(installDir, "icon.ico");
                string uninstallPath = Path.Combine(installDir, "Uninstall.exe");

                _statusLabel.Text = "Extracting Nowshera Seeds Portal files...";
                _progressBar.Value = 45;
                Application.DoEvents();

                ExtractResource("NowsheraSeedsPortal.exe", exePath);
                ExtractResource("icon.ico", icoPath);

                string selfPath = Assembly.GetExecutingAssembly().Location;
                if (!string.Equals(selfPath, uninstallPath, StringComparison.OrdinalIgnoreCase))
                {
                    File.Copy(selfPath, uninstallPath, true);
                }

                _statusLabel.Text = "Creating shortcuts...";
                _progressBar.Value = 75;
                Application.DoEvents();

                if (_desktopCheck.Checked)
                {
                    string desktopLink = Path.Combine(
                        Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),
                        "Nowshera Seeds Portal.lnk"
                    );
                    CreateShortcut(desktopLink, exePath, "", installDir, icoPath, "Nowshera Seeds Corporation ERP Portal");
                }

                if (_startMenuCheck.Checked)
                {
                    string startMenuDir = Path.Combine(
                        Environment.GetFolderPath(Environment.SpecialFolder.Programs),
                        "Nowshera Seeds Portal"
                    );
                    Directory.CreateDirectory(startMenuDir);
                    CreateShortcut(
                        Path.Combine(startMenuDir, "Nowshera Seeds Portal.lnk"),
                        exePath, "", installDir, icoPath, "Nowshera Seeds Corporation ERP Portal"
                    );
                    CreateShortcut(
                        Path.Combine(startMenuDir, "Uninstall Nowshera Seeds Portal.lnk"),
                        uninstallPath, "/uninstall", installDir, icoPath, "Uninstall Nowshera Seeds Portal"
                    );
                }

                _statusLabel.Text = "Registering application...";
                _progressBar.Value = 90;
                Application.DoEvents();

                RegisterUninstaller(installDir, exePath, icoPath, uninstallPath);

                _progressBar.Value = 100;
                _statusLabel.Text = "Installation completed successfully!";
                Application.DoEvents();

                if (_launchCheck.Checked)
                {
                    Process.Start(new ProcessStartInfo
                    {
                        FileName = exePath,
                        WorkingDirectory = installDir,
                        UseShellExecute = true
                    });
                }

                MessageBox.Show(
                    "Nowshera Seeds Portal has been installed successfully!\n\nYou can launch it anytime from your Desktop icon.",
                    "Setup Complete",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Information
                );
                Close();
            }
            catch (Exception ex)
            {
                _installButton.Enabled = true;
                _cancelButton.Enabled = true;
                _statusLabel.Text = "Installation failed.";
                MessageBox.Show("Installation failed: " + ex.Message, "Setup Error", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }

        private static void ExtractResource(string resourceName, string outputPath)
        {
            using (Stream stream = Assembly.GetExecutingAssembly().GetManifestResourceStream(resourceName))
            {
                if (stream == null)
                    throw new InvalidOperationException("Missing embedded resource: " + resourceName);

                using (FileStream fs = new FileStream(outputPath, FileMode.Create, FileAccess.Write))
                {
                    stream.CopyTo(fs);
                }
            }
        }

        private static void CreateShortcut(string shortcutPath, string targetPath, string arguments, string workingDir, string iconPath, string description)
        {
            Type shellType = Type.GetTypeFromProgID("WScript.Shell");
            object shell = Activator.CreateInstance(shellType);
            object shortcut = shellType.InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, shell, new object[] { shortcutPath });
            Type scType = shortcut.GetType();
            scType.InvokeMember("TargetPath", BindingFlags.SetProperty, null, shortcut, new object[] { targetPath });
            if (!string.IsNullOrEmpty(arguments))
                scType.InvokeMember("Arguments", BindingFlags.SetProperty, null, shortcut, new object[] { arguments });
            scType.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, shortcut, new object[] { workingDir });
            scType.InvokeMember("IconLocation", BindingFlags.SetProperty, null, shortcut, new object[] { iconPath + ",0" });
            scType.InvokeMember("Description", BindingFlags.SetProperty, null, shortcut, new object[] { description });
            scType.InvokeMember("Save", BindingFlags.InvokeMethod, null, shortcut, null);
        }

        private static void RegisterUninstaller(string installDir, string exePath, string icoPath, string uninstallPath)
        {
            using (RegistryKey key = Registry.CurrentUser.CreateSubKey(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\NowsheraSeedsPortal"))
            {
                if (key == null) return;
                key.SetValue("DisplayName", "Nowshera Seeds Portal");
                key.SetValue("DisplayVersion", "1.0.0");
                key.SetValue("Publisher", "Nowshera Seeds Corporation");
                key.SetValue("DisplayIcon", icoPath);
                key.SetValue("InstallLocation", installDir);
                key.SetValue("UninstallString", "\"" + uninstallPath + "\" /uninstall");
                key.SetValue("NoModify", 1, RegistryValueKind.DWord);
                key.SetValue("NoRepair", 1, RegistryValueKind.DWord);
            }
        }
    }
}
