using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Pipes;
using System.Text;
using System.Threading;

namespace NaiwaDesktop;

internal static class BridgeSelfTest
{
	private static List<string> log;

	private static void Check(bool value, string name)
	{
		if (!value)
		{
			throw new Exception("FAIL: " + name);
		}
		log.Add("PASS: " + name);
	}

	internal static bool Run(string samplesDir, string outDir)
	{
		Directory.CreateDirectory(outDir);
		log = new List<string>();
		bool ok = true;
		try
		{
			RunAll(samplesDir, outDir);
			log.Add("RESULT: PASS");
		}
		catch (Exception ex)
		{
			log.Add(ex.ToString());
			log.Add("RESULT: FAIL");
			ok = false;
		}
		File.WriteAllLines(Path.Combine(outDir, "bridge-self-test.txt"), log.ToArray(), Encoding.UTF8);
		return ok;
	}

	private static void RunAll(string samplesDir, string outDir)
	{
		Check(!BridgeServer.AnyStarted, "standalone process has no bridge server");
		Check(BridgeIdentity.PipeName.StartsWith("NaiwaGlory.PetBridge.v1.", StringComparison.Ordinal),
			"pipe name carries protocol and user hash");
		Check(BridgeIdentity.PipeName.Length > 30, "pipe name includes a non-empty user hash");

		TestSamples(samplesDir);
		TestFrames();
		TestJsonLimits();
		TestTokenLogic();
		TestSettingsCompatibility();
		TestBubbleSanitize();
		TestFuzz();
		TestPipe();
		TestLogging(outDir);
	}

	private static void TestSamples(string samplesDir)
	{
		string manifestPath = Path.Combine(samplesDir, "manifest.json");
		var manifest = (Dictionary<string, object>)BridgeJson.Parse(File.ReadAllBytes(manifestPath));
		var valid = (List<object>)manifest["valid"];
		foreach (object item in valid)
		{
			string name = (string)item;
			byte[] bytes = File.ReadAllBytes(Path.Combine(samplesDir, "messages", "valid", name + ".json"));
			BridgeMessage message = BridgeMessage.Parse(bytes);
			Check(message.Version == 1 && message.Kind.Length > 0, "valid sample " + name);
		}
		var invalid = (List<object>)manifest["invalid"];
		foreach (object item in invalid)
		{
			var entry = (Dictionary<string, object>)item;
			string name = (string)entry["file"];
			string code = (string)entry["code"];
			byte[] bytes = File.ReadAllBytes(Path.Combine(samplesDir, "messages", "invalid", name + ".json"));
			string actual = "";
			try
			{
				BridgeMessage.Parse(bytes);
			}
			catch (BridgeProtocolException ex)
			{
				actual = ex.Code;
			}
			Check(actual == code, "invalid sample " + name + " -> " + code);
		}
		byte[] badUtf8 = new byte[] { 0x7B, 0x22, 0xFF, 0x22, 0x7D };
		string codeUtf8 = "";
		try
		{
			BridgeMessage.Parse(badUtf8);
		}
		catch (BridgeProtocolException ex)
		{
			codeUtf8 = ex.Code;
		}
		Check(codeUtf8 == BridgeError.InvalidUtf8, "invalid utf-8 rejected");
	}

	private static void TestFrames()
	{
		byte[] body = Encoding.UTF8.GetBytes("{\"v\":1,\"kind\":\"evt\",\"name\":\"x\",\"payload\":{}}");
		byte[] frame = BridgeFrame.Encode(body);
		using (var stream = new MemoryStream(frame))
		{
			byte[] decoded = BridgeFrame.Read(stream);
			Check(decoded != null && decoded.Length == body.Length, "frame roundtrip");
			Check(BridgeFrame.Read(stream) == null, "clean eof at frame boundary");
		}
		using (var stream = new MemoryStream(new byte[] { 0, 0, 0, 0 }))
		{
			string code = "";
			try
			{
				BridgeFrame.Read(stream);
			}
			catch (BridgeProtocolException ex)
			{
				code = ex.Code;
			}
			Check(code == BridgeError.EmptyFrame, "zero length frame rejected");
		}
		using (var stream = new MemoryStream(new byte[] { 0x00, 0x10, 0x00, 0x01 }))
		{
			string code = "";
			try
			{
				BridgeFrame.Read(stream);
			}
			catch (BridgeProtocolException ex)
			{
				code = ex.Code;
			}
			Check(code == BridgeError.FrameTooLarge, "oversized frame rejected");
		}
		using (var stream = new MemoryStream(new byte[] { 0, 0, 0, 5, 1, 2 }))
		{
			string code = "";
			try
			{
				BridgeFrame.Read(stream);
			}
			catch (BridgeProtocolException ex)
			{
				code = ex.Code;
			}
			Check(code == BridgeError.TruncatedFrame, "truncated body rejected");
		}
		using (var stream = new MemoryStream(new byte[] { 0, 0 }))
		{
			string code = "";
			try
			{
				BridgeFrame.Read(stream);
			}
			catch (BridgeProtocolException ex)
			{
				code = ex.Code;
			}
			Check(code == BridgeError.TruncatedFrame, "truncated header rejected");
		}
		using (var stream = new MemoryStream())
		{
			stream.Write(frame, 0, frame.Length);
			stream.Write(frame, 0, frame.Length);
			stream.Position = 0;
			Check(BridgeFrame.Read(stream).Length == body.Length, "sticky frame one");
			Check(BridgeFrame.Read(stream).Length == body.Length, "sticky frame two");
		}
	}

	private static void TestJsonLimits()
	{
		ExpectCode("{\"v\":1,\"id\":1,\"kind\":\"cmd\",\"name\":\"ping\",\"payload\":{\"a\":{\"b\":{\"c\":{\"d\":{\"e\":{\"f\":{\"g\":{\"h\":{\"i\":1}}}}}}}}}}}",
			BridgeError.DepthExceeded, "depth limit");
		ExpectCode("{\"v\":1,\"id\":1,\"kind\":\"cmd\",\"name\":\"ping\",\"name\":\"pong\",\"payload\":{}}",
			BridgeError.DuplicateKey, "duplicate key");
		ExpectCode("{\"v\":1,\"id\":1,\"kind\":\"cmd\",\"name\":\"ping\",\"payload\":{\"text\":\"" + new string('a', 70000) + "\"}}",
			BridgeError.StringTooLong, "string limit");
		ExpectCode("{\"v\":1,\"id\":99999999999999999999,\"kind\":\"cmd\",\"name\":\"ping\",\"payload\":{}}",
			BridgeError.NumberOverflow, "number overflow");
		ExpectCode("{\"v\":1,\"id\":1,\"kind\":\"cmd\",\"name\":\"ping\",\"payload\":[]}",
			BridgeError.BadPayload, "payload must be object");
	}

	private static void ExpectCode(string text, string expected, string name)
	{
		string actual = "";
		try
		{
			BridgeMessage.Parse(Encoding.UTF8.GetBytes(text));
		}
		catch (BridgeProtocolException ex)
		{
			actual = ex.Code;
		}
		Check(actual == expected, name);
	}

	private static void TestTokenLogic()
	{
		var server = new BridgeServer("x", 0, "secret-token", DateTime.UtcNow);
		Check(server.TestToken(null, 100) == BridgeError.TokenRequired, "missing token rejected");
		Check(server.TestToken("wrong", 100) == BridgeError.TokenMismatch, "wrong token rejected");
		Check(server.TestToken("secret-token", 100) == null, "correct token accepted");
		Check(server.TestToken("secret-token", 200) == BridgeError.TokenConsumed, "replayed token rejected");
		Check(server.TestToken("secret-token", 100) == null, "same process may reconnect");
		var expired = new BridgeServer("x", 0, "secret-token", DateTime.UtcNow.AddSeconds(-11));
		Check(expired.TestToken("secret-token", 100) == BridgeError.TokenExpired, "expired token rejected");
		using (var pipe = new BridgeServer("NaiwaGlory.PetBridge.v1.selftest." + Guid.NewGuid().ToString("N").Substring(0, 8), 0, "pipe-token", DateTime.UtcNow))
		{
			pipe.Start();
			using (NamedPipeClientStream client = Connect(pipe.PipeName))
			{
				Send(client, "{\"v\":1,\"id\":1,\"kind\":\"cmd\",\"name\":\"hello\",\"payload\":{\"protocol\":1}}");
				BridgeMessage err = Read(client);
				Check(err.Kind == "err" && err.Code == BridgeError.TokenRequired, "pipe hello without token rejected");
			}
			using (NamedPipeClientStream client = Connect(pipe.PipeName))
			{
				Send(client, "{\"v\":1,\"id\":2,\"kind\":\"cmd\",\"name\":\"hello\",\"payload\":{\"protocol\":1,\"token\":\"pipe-token\"}}");
				BridgeMessage ack = Read(client);
				Check(ack.Kind == "ack" && ack.Payload["trusted"] is bool && (bool)ack.Payload["trusted"],
					"pipe hello with token is trusted");
			}
		}
	}

	private static void TestSettingsCompatibility()
	{
		string[] legacy =
		{
			"scale=80", "x=1", "y=2", "sound=True", "top=True",
			"fullscreen=True", "alpha=100", "mirror=False", "reminder=0",
			"chime=False", "autorun=False", "edge=False", "recycle=True",
			"edgeInset=80", "hunger=5", "hungerStamp=0", "volume=100"
		};
		Settings parsed = Settings.Parse(legacy);
		Check(parsed.Scale == 80 && parsed.Volume == 100, "legacy ini parses");
		Check(parsed.ClickChat && parsed.DoubleClickActions && parsed.ClickDelayMs == 350,
			"legacy ini gets new defaults");
		string[] lines = new Settings().ToLines();
		Check(lines.Length == 20, "new ini has 20 keys");
		string[] legacyKeys =
		{
			"scale=", "x=", "y=", "sound=", "top=", "fullscreen=", "alpha=",
			"mirror=", "reminder=", "chime=", "autorun=", "edge=", "recycle=",
			"edgeInset=", "hunger=", "hungerStamp=", "volume="
		};
		foreach (string key in legacyKeys)
		{
			Check(Array.Exists(lines, line => line.StartsWith(key, StringComparison.Ordinal)),
				"new ini keeps " + key.TrimEnd('='));
		}
		Settings roundtrip = Settings.Parse(lines);
		Check(roundtrip.ClickChat && roundtrip.DoubleClickActions && roundtrip.ClickDelayMs == 350,
			"new ini roundtrip keeps defaults");
	}

	private static void TestBubbleSanitize()
	{
		string dirty = "a\u0001b\u202Ec\u2066d";
		Check(BubbleWindow.SanitizeForTest(dirty) == "abcd", "bubble strips control and bidi characters");
		string limited = BubbleWindow.LimitForTest(new string('x', 9000), 8192);
		Check(limited.Length > 8192 && limited.Contains("已截断"), "bubble marks truncated content");
	}

	private static void TestFuzz()
	{
		var random = new Random(20261118);
		var watch = Stopwatch.StartNew();
		byte[] baseFrame = BridgeFrame.Encode(Encoding.UTF8.GetBytes(
			"{\"v\":1,\"id\":7,\"kind\":\"cmd\",\"name\":\"ping\",\"payload\":{\"x\":1}}"));
		for (int i = 0; i < 5000; i++)
		{
			byte[] data;
			if (i % 3 == 0)
			{
				data = new byte[random.Next(0, 256)];
				random.NextBytes(data);
			}
			else if (i % 3 == 1)
			{
				data = (byte[])baseFrame.Clone();
				int flips = 1 + random.Next(4);
				for (int f = 0; f < flips; f++)
				{
					data[random.Next(data.Length)] = (byte)random.Next(256);
				}
			}
			else
			{
				int keep = random.Next(0, baseFrame.Length);
				data = new byte[keep];
				Array.Copy(baseFrame, data, keep);
			}
			try
			{
				BridgeMessage.Parse(data);
			}
			catch (BridgeProtocolException)
			{
			}
			try
			{
				using (var stream = new MemoryStream(data))
				{
					BridgeFrame.Read(stream);
				}
			}
			catch (BridgeProtocolException)
			{
			}
		}
		Check(watch.ElapsedMilliseconds < 30000, "5000 fuzz iterations finish quickly");
		log.Add("METRIC: fuzz iterations 5000, elapsed " + watch.ElapsedMilliseconds + " ms");
	}

	private static void TestPipe()
	{
		string name = "NaiwaGlory.PetBridge.v1.selftest." + Guid.NewGuid().ToString("N").Substring(0, 8);
		using (var server = new BridgeServer(name, 0))
		{
			server.Start();
			Check(BridgeServer.AnyStarted, "bridge server can start");
			using (NamedPipeClientStream client = Connect(name))
			{
				Send(client, "{\"v\":1,\"id\":1,\"kind\":\"cmd\",\"name\":\"hello\",\"payload\":{\"protocol\":1,\"client\":\"selftest\"}}");
				BridgeMessage ack = Read(client);
				Check(ack.Kind == "ack" && ack.Id == 1, "hello acknowledged");
				Check(ack.Payload.ContainsKey("bubble_stream") && Equals(ack.Payload["bubble_stream"], true),
					"hello advertises streaming bubble");
				Send(client, "{\"v\":1,\"id\":2,\"kind\":\"cmd\",\"name\":\"ping\",\"payload\":{}}");
				BridgeMessage pong = Read(client);
				Check(pong.Kind == "ack" && pong.Id == 2, "ping acknowledged");
				Send(client, "{\"v\":1,\"id\":3,\"kind\":\"cmd\",\"name\":\"bubble.theme\",\"payload\":{\"theme\":\"dark\"}}");
				BridgeMessage themeAck = Read(client);
				Check(themeAck.Kind == "ack" && themeAck.Name == "bubble.theme", "bubble.theme acknowledged");
				Send(client, "{\"v\":1,\"id\":4,\"kind\":\"cmd\",\"name\":\"bubble.theme\",\"payload\":{\"theme\":\"invalid\"}}");
				BridgeMessage themeError = Read(client);
				Check(themeError.Kind == "err" && themeError.Code == BridgeError.BadPayload, "invalid bubble.theme rejected");
				Send(client, "{\"v\":1,\"id\":5,\"kind\":\"cmd\",\"name\":\"bubble.stream\",\"payload\":{\"phase\":\"begin\",\"theme\":\"light\",\"animate\":true}}");
				Check(Read(client).Kind == "ack", "bubble stream begin acknowledged");
				Send(client, "{\"v\":1,\"id\":6,\"kind\":\"cmd\",\"name\":\"bubble.stream\",\"payload\":{\"phase\":\"delta\",\"text\":\"synthetic\"}}");
				Check(Read(client).Kind == "ack", "bubble stream delta acknowledged");
				Send(client, "{\"v\":1,\"id\":7,\"kind\":\"cmd\",\"name\":\"bubble.stream\",\"payload\":{\"phase\":\"end\",\"outcome\":\"cancelled\"}}");
				Check(Read(client).Kind == "ack", "bubble stream end acknowledged");
				Send(client, "{\"v\":1,\"id\":8,\"kind\":\"cmd\",\"name\":\"bubble.stream\",\"payload\":{\"phase\":\"delta\",\"text\":\"" + new string('a', 8193) + "\"}}");
				Check(Read(client).Code == BridgeError.BadPayload, "oversized streaming delta rejected");
				Send(client, "{\"v\":1,\"id\":9,\"kind\":\"cmd\",\"name\":\"bubble.stream\",\"payload\":{\"phase\":\"end\",\"outcome\":\"unknown\"}}");
				Check(Read(client).Code == BridgeError.BadPayload, "unknown stream outcome rejected");
			}

			using (NamedPipeClientStream client = Connect(name))
			{
				Send(client, "{\"v\":1,\"id\":3,\"kind\":\"cmd\",\"name\":\"ping\",\"payload\":{}}");
				BridgeMessage err = Read(client);
				Check(err.Kind == "err" && err.Code == BridgeError.HelloRequired, "command before hello rejected");
			}

			using (NamedPipeClientStream client = Connect(name))
			{
				Send(client, "{\"v\":1,\"id\":4,\"kind\":\"cmd\",\"name\":\"hello\",\"payload\":{\"protocol\":1}}");
				Read(client);
				client.Write(new byte[] { 0, 0, 0, 0 }, 0, 4);
				client.Flush();
				BridgeMessage err = Read(client);
				Check(err.Kind == "err" && err.Code == BridgeError.EmptyFrame, "empty frame gets error code");
			}

			using (NamedPipeClientStream client = Connect(name))
			{
				Send(client, "{\"v\":1,\"id\":5,\"kind\":\"cmd\",\"name\":\"hello\",\"payload\":{\"protocol\":1}}");
				Read(client);
				Send(client, "{\"v\":1,\"id\":6,\"kind\":\"cmd\",\"name\":\"ping\",\"payload\":{}}");
				Read(client);
				Send(client, "{\"v\":1,\"id\":6,\"kind\":\"cmd\",\"name\":\"ping\",\"payload\":{}}");
				BridgeMessage err = Read(client);
				Check(err.Kind == "err" && err.Code == BridgeError.DuplicateId, "duplicate id rejected");
			}

			using (NamedPipeClientStream client = Connect(name))
			{
				Send(client, "{\"v\":1,\"id\":8,\"kind\":\"cmd\",\"name\":\"hello\",\"payload\":{\"protocol\":1}}");
				Read(client);
				for (int i = 0; i < 260; i++)
				{
					Send(client, "{\"v\":1,\"id\":" + (1000 + i) + ",\"kind\":\"cmd\",\"name\":\"ping\",\"payload\":{}}");
				}
				bool limited = false;
				try
				{
					for (int i = 0; i < 260; i++)
					{
						BridgeMessage message = Read(client);
						if (message.Kind == "err" && message.Code == BridgeError.RateLimited)
						{
							limited = true;
							break;
						}
					}
				}
				catch (IOException)
				{
					limited = true;
				}
				catch (BridgeProtocolException)
				{
					limited = true;
				}
				Check(limited, "rate limit rejects a flooding client");
			}

			string squat = "NaiwaGlory.PetBridge.v1.selftest." + Guid.NewGuid().ToString("N").Substring(0, 8);
			using (var first = new BridgeServer(squat, 0))
			{
				first.Start();
				bool rejected = false;
				try
				{
					using (var second = new BridgeServer(squat, 0))
					{
						second.Start();
					}
				}
				catch (BridgeProtocolException ex)
				{
					rejected = ex.Code == BridgeError.PipeUnavailable;
				}
				Check(rejected, "second server on same name is rejected");
			}
		}
	}

	private static NamedPipeClientStream Connect(string name)
	{
		var client = new NamedPipeClientStream(".", name, PipeDirection.InOut, PipeOptions.Asynchronous);
		client.Connect(3000);
		return client;
	}

	private static void Send(NamedPipeClientStream client, string json)
	{
		byte[] frame = BridgeFrame.Encode(Encoding.UTF8.GetBytes(json));
		client.Write(frame, 0, frame.Length);
		client.Flush();
	}

	private static BridgeMessage Read(NamedPipeClientStream client)
	{
		byte[] frame = BridgeFrame.Read(client, 5000);
		return BridgeMessage.Parse(frame);
	}

	private static void TestLogging(string outDir)
	{
		string path = Path.Combine(Settings.Folder, "bridge.log");
		long before = File.Exists(path) ? new FileInfo(path).Length : 0;
		const string marker = "SECRET_MARKER_P1_SHOULD_NOT_APPEAR";
		string name = "NaiwaGlory.PetBridge.v1.selftest." + Guid.NewGuid().ToString("N").Substring(0, 8);
		using (var server = new BridgeServer(name, 0))
		{
			server.Start();
			using (NamedPipeClientStream client = Connect(name))
			{
				Send(client, "{\"v\":1,\"id\":9,\"kind\":\"cmd\",\"name\":\"" + marker + "\",\"payload\":{\"text\":\"" + marker + "\"}}");
				try
				{
					Read(client);
				}
				catch (BridgeProtocolException)
				{
				}
			}
		}
		Thread.Sleep(200);
		byte[] bytes = File.Exists(path) ? File.ReadAllBytes(path) : new byte[0];
		string appended = "";
		if (bytes.Length > before)
		{
			appended = Encoding.UTF8.GetString(bytes, (int)before, bytes.Length - (int)before);
		}
		Check(!appended.Contains(marker), "bridge log contains no frame content");
		Check(appended.Contains("bridge_"), "bridge log records event names");
	}
}
