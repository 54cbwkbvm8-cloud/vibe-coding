using System;
using System.Collections.Generic;
using System.IO;
using System.Threading;

namespace NaiwaDesktop;

internal sealed class Settings
{
	internal int Scale = 50;

	internal int X;

	internal int Y;

	internal bool Position;

	internal bool Sound = true;

	internal bool OnTop = true;

	internal bool AutoHide = true;

	internal int Volume = 100;

	internal int Alpha = 100;

	internal int ReminderMinutes;

	internal bool Mirror;

	internal bool Chime;

	internal bool AutoRun;

	internal bool Edge;

	internal bool Recycle = true;

	internal int EdgeInset = 80;

	internal int Hunger = 5;

	internal long HungerStamp;

	internal bool ClickChat = true;

	internal bool DoubleClickActions = true;

	internal int ClickDelayMs = 350;

	private Timer saveTimer;

	private bool dirty;

	private static string testFolder;

	internal static string Folder => testFolder ??
		Path.Combine(GetLocalApplicationData(), "NaiwaDesktopPet");

	private static string GetLocalApplicationData()
	{
		string local = Environment.GetEnvironmentVariable("LOCALAPPDATA");
		return !string.IsNullOrWhiteSpace(local) && Path.IsPathRooted(local)
			? local : Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
	}

	internal static void UseTestProfile()
	{
		string fixture = Environment.GetEnvironmentVariable("NAIWA_PET_TEST_PROFILE");
		testFolder = string.IsNullOrWhiteSpace(fixture)
			? Path.Combine(Path.GetTempPath(), "NaiwaDesktopPet.Tests", Guid.NewGuid().ToString("N"))
			: Path.GetFullPath(fixture);
	}

	internal static Settings Load()
	{
		try
		{
			string path = Path.Combine(Folder, "settings.ini");
			if (!File.Exists(path))
			{
				return new Settings();
			}
			return Parse(File.ReadAllLines(path));
		}
		catch
		{
			return new Settings();
		}
	}

	internal static Settings Parse(IEnumerable<string> lines)
	{
		Settings settings = new Settings();
		try
		{
			foreach (string text in lines)
			{
				string[] array2 = text.Split('=');
				if (array2.Length == 2)
				{
					if (array2[0] == "scale" && int.TryParse(array2[1], out var result))
					{
						settings.Scale = Math.Max(50, Math.Min(150, result));
					}
					if (array2[0] == "x" && int.TryParse(array2[1], out result))
					{
						settings.X = result;
						settings.Position = true;
					}
					if (array2[0] == "y" && int.TryParse(array2[1], out result))
					{
						settings.Y = result;
					}
					if (array2[0] == "sound")
					{
						settings.Sound = array2[1] == "True";
					}
					if (array2[0] == "top")
					{
						settings.OnTop = array2[1] != "False";
					}
					if (array2[0] == "fullscreen")
					{
						settings.AutoHide = array2[1] != "False";
					}
					if (array2[0] == "alpha" && int.TryParse(array2[1], out result))
					{
						settings.Alpha = Math.Max(40, Math.Min(100, result));
					}
					if (array2[0] == "mirror")
					{
						settings.Mirror = array2[1] == "True";
					}
					if (array2[0] == "reminder" && int.TryParse(array2[1], out result))
					{
						settings.ReminderMinutes = result;
					}
					if (array2[0] == "chime")
					{
						settings.Chime = array2[1] == "True";
					}
					if (array2[0] == "autorun")
					{
						settings.AutoRun = array2[1] == "True";
					}
					if (array2[0] == "edge")
					{
						settings.Edge = array2[1] == "True";
					}
					if (array2[0] == "recycle")
					{
						settings.Recycle = array2[1] != "False";
					}
					if (array2[0] == "edgeInset" && int.TryParse(array2[1], out result))
					{
						settings.EdgeInset = Math.Max(0, Math.Min(160, result));
					}
					if (array2[0] == "volume" && int.TryParse(array2[1], out result))
					{
						settings.Volume = Math.Max(0, Math.Min(100, result));
					}
					if (array2[0] == "hunger" && int.TryParse(array2[1], out result))
					{
						settings.Hunger = Math.Max(0, Math.Min(10, result));
					}
					if (array2[0] == "hungerStamp" && long.TryParse(array2[1], out var result2))
					{
						settings.HungerStamp = result2;
					}
					if (array2[0] == "clickChat")
					{
						settings.ClickChat = array2[1] != "False";
					}
					if (array2[0] == "doubleClickActions")
					{
						settings.DoubleClickActions = array2[1] != "False";
					}
					if (array2[0] == "clickDelayMs" && int.TryParse(array2[1], out result))
					{
						settings.ClickDelayMs = Math.Max(250, Math.Min(600, result));
					}
				}
			}
		}
		catch
		{
		}
		return settings;
	}

	internal string[] ToLines()
	{
		return new string[20]
		{
			"scale=" + Scale,
			"x=" + X,
			"y=" + Y,
			"sound=" + Sound,
			"top=" + OnTop,
			"fullscreen=" + AutoHide,
			"alpha=" + Alpha,
			"mirror=" + Mirror,
			"reminder=" + ReminderMinutes,
			"chime=" + Chime,
			"autorun=" + AutoRun,
			"edge=" + Edge,
			"recycle=" + Recycle,
			"edgeInset=" + EdgeInset,
			"hunger=" + Hunger,
			"hungerStamp=" + HungerStamp,
			"volume=" + Volume,
			"clickChat=" + ClickChat,
			"doubleClickActions=" + DoubleClickActions,
			"clickDelayMs=" + ClickDelayMs
		};
	}

	internal void CopyFrom(Settings other)
	{
		Scale = other.Scale;
		X = other.X;
		Y = other.Y;
		Position = other.Position;
		Sound = other.Sound;
		OnTop = other.OnTop;
		AutoHide = other.AutoHide;
		Volume = other.Volume;
		Alpha = other.Alpha;
		ReminderMinutes = other.ReminderMinutes;
		Mirror = other.Mirror;
		Chime = other.Chime;
		AutoRun = other.AutoRun;
		Edge = other.Edge;
		Recycle = other.Recycle;
		EdgeInset = other.EdgeInset;
		Hunger = other.Hunger;
		HungerStamp = other.HungerStamp;
		ClickChat = other.ClickChat;
		DoubleClickActions = other.DoubleClickActions;
		ClickDelayMs = other.ClickDelayMs;
	}

	internal void Save()
	{
		dirty = true;
		if (saveTimer == null)
		{
			saveTimer = new Timer(delegate { Flush(); }, null, 500, Timeout.Infinite);
		}
		else
		{
			saveTimer.Change(500, Timeout.Infinite);
		}
	}

	internal void Flush()
	{
		lock (this)
		{
			if (!dirty)
			{
				return;
			}
			dirty = false;
			WriteNow();
			if (saveTimer != null)
			{
				saveTimer.Dispose();
				saveTimer = null;
			}
		}
	}

	private void WriteNow()
	{
		string path = Path.Combine(Folder, "settings.ini");
		string temp = path + ".tmp";
		try
		{
			Directory.CreateDirectory(Folder);
			File.WriteAllLines(temp, ToLines());
			if (File.Exists(path))
			{
				File.Replace(temp, path, null);
			}
			else
			{
				File.Move(temp, path);
			}
		}
		catch
		{
			try
			{
				if (File.Exists(temp))
				{
					File.Copy(temp, path, true);
					File.Delete(temp);
				}
			}
			catch
			{
			}
		}
	}
}
