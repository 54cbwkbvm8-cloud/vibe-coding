using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Threading;
using System.Windows.Forms;

namespace NaiwaDesktop;

internal static class Program
{
	[STAThread]
	private static void Main(string[] args)
	{
		Native.SetProcessDPIAware();
		Application.EnableVisualStyles();
		Application.SetCompatibleTextRenderingDefault(defaultValue: false);
#if !NAIWA_BUNDLED_PET
		if (Array.Exists(args, arg => arg == "--test-hooks" || arg == "--bridge-self-test" ||
			arg == "--self-test" || arg == "--demo" || arg == "--menu-probe" || arg == "--drop-test"))
		{
			Settings.UseTestProfile();
		}
		if (args.Length >= 2 && args[0] == "--token-probe")
		{
			string line = null;
			try
			{
				line = Console.In.ReadLine();
			}
			catch
			{
			}
			File.WriteAllText(args[1], line == null ? "EMPTY" : "OK " + line.Length,
				new UTF8Encoding(false));
			return;
		}
		if (args.Length >= 3 && args[0] == "--bridge-self-test")
		{
			Environment.ExitCode = BridgeSelfTest.Run(args[1], args[2]) ? 0 : 1;
			return;
		}
		if (args.Length >= 2 && args[0] == "--self-test")
		{
			Tests.Run(args[1]);
			return;
		}
		if (args.Length >= 2 && args[0] == "--demo")
		{
			Tests.Demo(args[1]);
			return;
		}
		if (args.Length >= 3 && args[0] == "--menu-probe")
		{
			Tests.MenuProbe(args[1], args[2] == "1");
			return;
		}
		if (args.Length >= 2 && args[0] == "--drop-test")
		{
			Tests.DropTest(args[1]);
			return;
		}
		if (args.Length >= 2 && args[0] == "--probe")
		{
			IntPtr intPtr = Native.FindWindow(null, "NaiwaDesktop.Source.v1");
			Native.GetWindowRect(intPtr, out var r);
			File.WriteAllText(args[1], "Found=" + (intPtr != IntPtr.Zero) + "\r\nVisible=" + Native.IsWindowVisible(intPtr) + "\r\nBounds=" + r.Left + "," + r.Top + "," + r.Right + "," + r.Bottom + "\r\nState=" + Native.SendMessage(intPtr, 32770, IntPtr.Zero, IntPtr.Zero), Encoding.UTF8);
			return;
		}
		if (args.Length == 1 && args[0] == "--quit")
		{
			Native.PostMessage(Native.FindWindow(null, "NaiwaDesktop.Source.v1"), 16, IntPtr.Zero, IntPtr.Zero);
			return;
		}
		if (args.Length == 1 && args[0] == "--hungry")
		{
			IntPtr intPtr2 = Native.FindWindow(null, "NaiwaDesktop.Source.v1");
			bool flag = Native.PostMessage(intPtr2, 32771, IntPtr.Zero, IntPtr.Zero);
			try
			{
				File.AppendAllText(Path.Combine(Settings.Folder, "hungry.log"), DateTime.Now.ToString("s") + " SEND hwnd=" + intPtr2 + " ok=" + flag + Environment.NewLine);
				return;
			}
			catch
			{
				return;
			}
		}
#endif
		bool bridge = false;
		bool bridgeTokenStdin = false;
		int parentPid = 0;
		int captureWatchdogMs = 10000;
		bool testHooks = false;
		for (int i = 0; i < args.Length; i++)
		{
			if (args[i] == "--bridge")
			{
				bridge = true;
			}
			else if (args[i] == "--bridge-token-stdin")
			{
				bridgeTokenStdin = true;
			}
			else if (args[i] == "--parent-pid" && i + 1 < args.Length)
			{
				int.TryParse(args[i + 1], out parentPid);
			}
#if !NAIWA_BUNDLED_PET
			else if (args[i] == "--capture-watchdog-ms" && i + 1 < args.Length)
			{
				int.TryParse(args[i + 1], out captureWatchdogMs);
			}
			else if (args[i] == "--test-hooks")
			{
				testHooks = true;
			}
#endif
		}
		string token = null;
		if (bridge && bridgeTokenStdin)
		{
			try
			{
				token = Console.In.ReadLine();
				if (token != null)
				{
					token = token.Trim();
				}
			}
			catch
			{
				token = null;
			}
		}
		bool createdNew;
		using (new Mutex(initiallyOwned: true, "Local\\NaiwaDesktop.Source.v1", out createdNew))
		{
			if (!createdNew)
			{
				Native.PostMessage(Native.FindWindow(null, "NaiwaDesktop.Source.v1"), 32769, IntPtr.Zero, IntPtr.Zero);
				return;
			}
			Application.ThreadException += (object s, ThreadExceptionEventArgs e2) =>
			{
				Report(e2.Exception);
				Environment.ExitCode = 1;
				Application.Exit();
			};
			BridgeServer server = null;
			Process owner = null;
			try
			{
				using Assets a = new Assets(AppDomain.CurrentDomain.BaseDirectory);
				bool ownedByAssistant = bridge && parentPid > 0 && !string.IsNullOrEmpty(token);
				using PetWindow mainForm = new PetWindow(a, test: false, ownedByAssistant: ownedByAssistant);
				if (bridge)
				{
					try
					{
						BridgeServer created = new BridgeServer(
							BridgeIdentity.PipeName, parentPid, token, DateTime.UtcNow,
							captureWatchdogMs, testHooks);
						created.AttachHost(mainForm);
						created.ConnectionChanged += mainForm.SetBridgeConnected;
						created.QuitRequested += mainForm.RequestBridgeQuit;
						mainForm.SetBridgeMode(true);
						mainForm.SetEventSink(delegate(string name, Dictionary<string, object> payload)
						{
							created.EmitEvent(name, payload);
						});
						// Create the window handle before the bridge thread can post UI work.
						IntPtr readyHandle = mainForm.Handle;
						if (parentPid > 0 && !string.IsNullOrEmpty(token))
						{
							try
							{
								owner = Process.GetProcessById(parentPid);
								owner.Exited += delegate { mainForm.RequestBridgeQuit(); };
								owner.EnableRaisingEvents = true;
								if (owner.HasExited)
								{
									return;
								}
							}
							catch (ArgumentException)
							{
								return;
							}
						}
						created.Start();
						server = created;
					}
					catch (BridgeProtocolException)
					{
						// Silent mode: keep running standalone, the failure is in bridge.log.
						server = null;
					}
				}
				Application.Run(mainForm);
			}
			catch (Exception e)
			{
				Report(e);
				Environment.ExitCode = 1;
			}
			finally
			{
				if (owner != null)
				{
					owner.Dispose();
				}
				if (server != null)
				{
					server.Dispose();
				}
			}
		}
	}

	private static void Report(Exception e)
	{
		try
		{
			Directory.CreateDirectory(Settings.Folder);
			File.AppendAllText(Path.Combine(Settings.Folder, "error.log"), string.Concat(DateTime.Now.ToString("s"), " ", e, Environment.NewLine));
		}
		catch
		{
		}
		MessageBox.Show("奶蛙暂时没能启动。请将程序、素材.nwp 和原版笑声.wav 放在同一个文件夹。\n\n" + e.Message, "奶蛙桌宠", MessageBoxButtons.OK, MessageBoxIcon.Asterisk);
	}
}
