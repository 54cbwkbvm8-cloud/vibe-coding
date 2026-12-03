using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Pipes;
using System.Security.AccessControl;
using System.Security.Principal;
using System.Text;
using System.Threading;

namespace NaiwaDesktop;

internal interface IPetHost
{
	void ToggleVisibility();
	void OpenPetMenu();
	Dictionary<string, object> QueryPet();
	Dictionary<string, object> ApplyPetSet(Dictionary<string, object> values);
	void ReloadSettings();
	void SetAiState(string state);
	void ShowBubble(List<object> blocks, string theme);
	void AppendBubble(List<object> blocks);
	void SetBubbleTheme(string theme);
	void UpdateBubbleStream(string phase, string value, bool animate);
	void HideBubble();
	void HideForCapture();
	void RestoreAfterCapture();
	string BubbleText();
	bool BubbleExport(string path, bool dim);
	void SetBubbleDimmed(bool value);
}

internal sealed class BridgeServer : IDisposable
{
	internal const int ProtocolVersion = 1;

	private const int ReadTimeoutMs = 2000;
	private const int FrameDeadlineMs = 10000;
	private const int RatePerSecond = 100;
	private const int RateBurst = 200;
	private const int RecentIdLimit = 256;

	private readonly string pipeName;
	private readonly int parentPid;
	private readonly string token;
	private readonly DateTime tokenCreatedAt;
	private readonly object sync = new object();
	private readonly object sendLock = new object();
	private readonly HashSet<string> subscriptions = new HashSet<string>();
	private NamedPipeServerStream pipe;
	private NamedPipeServerStream clientPipe;
	private Thread thread;
	private volatile bool stopping;
	private bool started;
	private bool tokenUsed;
	private bool trusted;
	private uint trustedPid;
	private IPetHost host;
	private bool captureActive;
	private long captureLastMs;
	private Timer captureTimer;
	private readonly int captureWatchdogMs;
#if !NAIWA_BUNDLED_PET
	private readonly bool testHooks;
#endif

	internal static bool AnyStarted { get; private set; }

	internal bool HasClient => clientPipe != null;

	internal event Action<bool> ConnectionChanged;
	internal event Action QuitRequested;

	internal BridgeServer(string pipeName, int parentPid)
		: this(pipeName, parentPid, null, DateTime.UtcNow)
	{
	}

	internal BridgeServer(
		string pipeName, int parentPid, string token, DateTime tokenCreatedAt,
		int captureWatchdogMs = 10000, bool testHooks = false)
	{
		this.pipeName = pipeName;
		this.parentPid = parentPid;
		this.token = token;
		this.tokenCreatedAt = tokenCreatedAt;
		this.captureWatchdogMs = captureWatchdogMs < 100 ? 100 : captureWatchdogMs;
#if !NAIWA_BUNDLED_PET
		this.testHooks = testHooks;
#endif
	}

	internal void AttachHost(IPetHost value)
	{
		host = value;
	}

	internal string PipeName => pipeName;

	internal void Start()
	{
		lock (sync)
		{
			if (started)
			{
				return;
			}
			pipe = CreatePipe();
			started = true;
			AnyStarted = true;
			thread = new Thread(AcceptLoop)
			{
				IsBackground = true,
				Name = "NaiwaBridge"
			};
			thread.Start();
			BridgeLog.Event("bridge_started", "");
		}
	}

	private NamedPipeServerStream CreatePipe()
	{
		try
		{
			return new NamedPipeServerStream(
				pipeName,
				PipeDirection.InOut,
				1,
				PipeTransmissionMode.Byte,
				PipeOptions.Asynchronous,
				65536,
				65536,
				BuildSecurity());
		}
		catch (Exception)
		{
			BridgeLog.Event("bridge_create_failed", BridgeError.PipeUnavailable);
			throw new BridgeProtocolException(BridgeError.PipeUnavailable);
		}
	}

	private static PipeSecurity BuildSecurity()
	{
		var security = new PipeSecurity();
		var network = new SecurityIdentifier(WellKnownSidType.NetworkSid, null);
		security.AddAccessRule(new PipeAccessRule(
			network, PipeAccessRights.FullControl, AccessControlType.Deny));
		using (WindowsIdentity identity = WindowsIdentity.GetCurrent())
		{
			if (identity.User != null)
			{
				security.AddAccessRule(new PipeAccessRule(
					identity.User, PipeAccessRights.FullControl, AccessControlType.Allow));
			}
		}
		var system = new SecurityIdentifier(WellKnownSidType.LocalSystemSid, null);
		security.AddAccessRule(new PipeAccessRule(
			system, PipeAccessRights.Read, AccessControlType.Allow));
		return security;
	}

	private void AcceptLoop()
	{
		while (!stopping)
		{
			try
			{
				pipe.WaitForConnection();
				ServeClient(pipe);
			}
			catch (BridgeProtocolException ex)
			{
				BridgeLog.Event("bridge_error", ex.Code);
			}
			catch (Exception ex)
			{
				BridgeLog.Event("bridge_error", "io_" + ex.GetType().Name);
			}
			finally
			{
				ClosePipe();
				if (!stopping)
				{
					try
					{
						pipe = CreatePipe();
					}
					catch (BridgeProtocolException)
					{
						stopping = true;
					}
				}
			}
		}
	}

	private void ServeClient(NamedPipeServerStream stream)
	{
		uint clientPid;
		if (!Native.GetNamedPipeClientProcessId(
			stream.SafePipeHandle.DangerousGetHandle(), out clientPid))
		{
			BridgeLog.Event("bridge_client_rejected", BridgeError.IdentityMismatch);
			return;
		}
		if (parentPid > 0 && clientPid != (uint)parentPid)
		{
			BridgeLog.Event("bridge_client_rejected", BridgeError.IdentityMismatch);
			return;
		}
		string clientSid = Native.ProcessUserSid(clientPid);
		if (clientSid.Length == 0 ||
			!string.Equals(clientSid, BridgeIdentity.CurrentSid(), StringComparison.OrdinalIgnoreCase))
		{
			BridgeLog.Event("bridge_client_rejected", BridgeError.IdentityMismatch);
			return;
		}
		BridgeLog.Event("bridge_client_connected", "");

		clientPipe = stream;
		trusted = false;
		subscriptions.Clear();
		Action<bool> changed = ConnectionChanged;
		if (changed != null)
		{
			try
			{
				changed(true);
			}
			catch
			{
			}
		}
		try
		{
			ServeLoop(stream, clientPid);
		}
		finally
		{
			StopCaptureWatchdog();
			if (captureActive)
			{
				captureActive = false;
				if (host != null)
				{
					host.RestoreAfterCapture();
				}
				BridgeLog.Event("capture_restored_on_disconnect", "");
			}
			clientPipe = null;
			subscriptions.Clear();
			if (changed != null)
			{
				try
				{
					changed(false);
				}
				catch
				{
				}
			}
		}
	}

	private void ServeLoop(NamedPipeServerStream stream, uint clientPid)
	{
		bool hello = false;
		var limiter = new RateLimiter(RatePerSecond, RateBurst);
		var recent = new HashSet<uint>();
		while (!stopping)
		{
			byte[] frame;
			try
			{
				frame = BridgeFrame.Read(stream, FrameDeadlineMs);
			}
			catch (BridgeProtocolException ex)
			{
				SendError(stream, 0, ex.Code);
				EmitEvent("pet.error", ErrorPayload(ex.Code));
				BridgeLog.Event("bridge_protocol_error", ex.Code);
				return;
			}
			catch (IOException)
			{
				BridgeLog.Event("bridge_disconnected", "");
				return;
			}
			if (frame == null)
			{
				BridgeLog.Event("bridge_disconnected", "");
				return;
			}

			BridgeMessage message;
			try
			{
				message = BridgeMessage.Parse(frame);
			}
			catch (BridgeProtocolException ex)
			{
				SendError(stream, 0, ex.Code);
				EmitEvent("pet.error", ErrorPayload(ex.Code));
				BridgeLog.Event("bridge_protocol_error", ex.Code);
				return;
			}

			if (!limiter.Allow())
			{
				SendError(stream, message.Id, BridgeError.RateLimited);
				BridgeLog.Event("bridge_rate_limited", "");
				return;
			}
			if (message.Kind != "evt" && !recent.Add(message.Id))
			{
				SendError(stream, message.Id, BridgeError.DuplicateId);
				BridgeLog.Event("bridge_duplicate_id", "");
				return;
			}
			if (recent.Count > RecentIdLimit)
			{
				recent.Clear();
			}

			if (!hello)
			{
				if (message.Kind != "cmd" || message.Name != "hello")
				{
					SendError(stream, message.Id, BridgeError.HelloRequired);
					BridgeLog.Event("bridge_hello_required", "");
					return;
				}
				object protocolValue;
				int protocol = 0;
				if (message.Payload.TryGetValue("protocol", out protocolValue) &&
					protocolValue is long)
				{
					protocol = (int)(long)protocolValue;
				}
				if (protocol != ProtocolVersion)
				{
					SendError(stream, message.Id, BridgeError.VersionMismatch);
					BridgeLog.Event("bridge_version_mismatch", "");
					return;
				}
				string tokenError = CheckToken(message, clientPid);
				if (tokenError != null)
				{
					SendError(stream, message.Id, tokenError);
					BridgeLog.Event("bridge_token_rejected", tokenError);
					return;
				}
				hello = true;
				BridgeMessage ack = BridgeMessage.Ack(message.Id, "hello");
				ack.Payload["protocol"] = (long)ProtocolVersion;
				ack.Payload["pet"] = "naiwa-desktop-pet";
				ack.Payload["bridge"] = "1";
				ack.Payload["trusted"] = trusted;
				ack.Payload["bubble_stream"] = true;
				Send(stream, ack);
				BridgeLog.Event("bridge_hello", trusted ? "trusted" : "reduced");
				continue;
			}

			if (message.Kind == "evt")
			{
				continue;
			}
			if (message.Kind != "cmd")
			{
				SendError(stream, message.Id, BridgeError.UnknownCommand);
				continue;
			}
			switch (message.Name)
			{
			case "ping":
				Send(stream, BridgeMessage.Ack(message.Id, "ping"));
				break;
			case "hello":
				SendError(stream, message.Id, BridgeError.AlreadyHello);
				break;
			case "quit":
				if (!trusted)
				{
					SendError(stream, message.Id, BridgeError.CommandForbidden);
					break;
				}
				Send(stream, BridgeMessage.Ack(message.Id, "quit"));
				BridgeLog.Event("bridge_quit_requested", "");
				QuitRequested?.Invoke();
				return;
			case "state.set":
				HandleStateSet(stream, message);
				break;
			case "pet.query":
				HandleQuery(stream, message);
				break;
			case "pet.set":
				HandlePetSet(stream, message);
				break;
			case "pet.toggle_visibility":
			case "pet.open_menu":
				if (!trusted)
				{
					SendError(stream, message.Id, BridgeError.CommandForbidden);
					break;
				}
				if (message.Name == "pet.toggle_visibility")
				{
					host?.ToggleVisibility();
				}
				else
				{
					host?.OpenPetMenu();
				}
				Send(stream, BridgeMessage.Ack(message.Id, message.Name));
				break;
			case "settings.reload":
				if (host != null)
				{
					host.ReloadSettings();
				}
				Send(stream, BridgeMessage.Ack(message.Id, "settings.reload"));
				break;
			case "event.subscribe":
				HandleSubscribe(stream, message);
				break;
			case "bubble.show":
				HandleBubbleShow(stream, message);
				break;
			case "bubble.theme":
				HandleBubbleTheme(stream, message);
				break;
			case "bubble.append":
				HandleBubbleAppend(stream, message);
				break;
			case "bubble.stream":
				HandleBubbleStream(stream, message);
				break;
			case "bubble.hide":
				if (host != null)
				{
					host.HideBubble();
				}
				Send(stream, BridgeMessage.Ack(message.Id, "bubble.hide"));
				break;
#if !NAIWA_BUNDLED_PET
			case "bubble.query":
				HandleBubbleQuery(stream, message);
				break;
			case "bubble.export":
				HandleBubbleExport(stream, message);
				break;
			case "bubble.dim":
				HandleBubbleDim(stream, message);
				break;
#endif
			case "capture.hide":
				HandleCaptureHide(stream, message);
				break;
			case "capture.restore":
				HandleCaptureRestore(stream, message);
				break;
			default:
				SendError(stream, message.Id, BridgeError.UnknownCommand);
				break;
			}
		}
	}

	internal string TestToken(string presented, uint clientPid)
	{
		var message = new BridgeMessage();
		if (presented != null)
		{
			message.Payload["token"] = presented;
		}
		return CheckToken(message, clientPid);
	}

	private string CheckToken(BridgeMessage message, uint clientPid)
	{
		if (token == null)
		{
			trusted = false;
			return null;
		}
		if (tokenUsed)
		{
			if (clientPid == trustedPid)
			{
				trusted = true;
				return null;
			}
			return BridgeError.TokenConsumed;
		}
		if ((DateTime.UtcNow - tokenCreatedAt).TotalSeconds > 10.0)
		{
			return BridgeError.TokenExpired;
		}
		object value;
		string presented = message.Payload.TryGetValue("token", out value)
			? value as string
			: null;
		if (presented == null)
		{
			return BridgeError.TokenRequired;
		}
		if (!FixedEquals(presented, token))
		{
			return BridgeError.TokenMismatch;
		}
		tokenUsed = true;
		trustedPid = clientPid;
		trusted = true;
		return null;
	}

	private static bool FixedEquals(string left, string right)
	{
		byte[] a = Encoding.UTF8.GetBytes(left ?? "");
		byte[] b = Encoding.UTF8.GetBytes(right ?? "");
		int diff = a.Length ^ b.Length;
		int count = Math.Max(a.Length, b.Length);
		for (int i = 0; i < count; i++)
		{
			byte x = i < a.Length ? a[i] : (byte)0;
			byte y = i < b.Length ? b[i] : (byte)0;
			diff |= x ^ y;
		}
		return diff == 0;
	}

	private void HandleStateSet(NamedPipeServerStream stream, BridgeMessage message)
	{
		object value;
		string state = message.Payload.TryGetValue("state", out value)
			? value as string
			: null;
		if (state != "idle" && state != "thinking" && state != "listening" &&
			state != "responding" && state != "error")
		{
			SendError(stream, message.Id, BridgeError.BadState);
			return;
		}
		if (host != null)
		{
			host.SetAiState(state);
		}
		BridgeMessage ack = BridgeMessage.Ack(message.Id, "state.set");
		ack.Payload["state"] = state;
		Send(stream, ack);
	}

	private void HandleQuery(NamedPipeServerStream stream, BridgeMessage message)
	{
		BridgeMessage ack = BridgeMessage.Ack(message.Id, "pet.query");
		if (host != null)
		{
			ack.Payload = host.QueryPet();
		}
		Send(stream, ack);
	}

	private void HandlePetSet(NamedPipeServerStream stream, BridgeMessage message)
	{
		object value;
		var values = message.Payload.TryGetValue("values", out value)
			? value as Dictionary<string, object>
			: null;
		if (values == null)
		{
			SendError(stream, message.Id, BridgeError.BadPayload);
			return;
		}
		if (!trusted && values.ContainsKey("autorun"))
		{
			SendError(stream, message.Id, BridgeError.CommandForbidden);
			return;
		}
		BridgeMessage ack = BridgeMessage.Ack(message.Id, "pet.set");
		if (host != null)
		{
			ack.Payload = host.ApplyPetSet(values);
		}
		Send(stream, ack);
	}

	private void HandleSubscribe(NamedPipeServerStream stream, BridgeMessage message)
	{
		object value;
		var items = message.Payload.TryGetValue("events", out value)
			? value as List<object>
			: null;
		var next = new HashSet<string>();
		if (items != null)
		{
			foreach (object item in items)
			{
				string name = item as string;
				if (!string.IsNullOrEmpty(name) && name.Length <= 64)
				{
					next.Add(name);
				}
			}
		}
		subscriptions.Clear();
		foreach (string name in next)
		{
			subscriptions.Add(name);
		}
		BridgeMessage ack = BridgeMessage.Ack(message.Id, "event.subscribe");
		ack.Payload["count"] = (long)subscriptions.Count;
		Send(stream, ack);
	}

	private static long NowMs()
	{
		return DateTime.UtcNow.Ticks / TimeSpan.TicksPerMillisecond;
	}

	private void HandleBubbleShow(NamedPipeServerStream stream, BridgeMessage message)
	{
		object value;
		var blocks = message.Payload.TryGetValue("blocks", out value)
			? value as List<object>
			: null;
		if (blocks == null)
		{
			SendError(stream, message.Id, BridgeError.BadPayload);
			return;
		}
		string theme = message.Payload.ContainsKey("theme")
			? message.Payload["theme"] as string
			: "light";
		if (host != null)
		{
			host.ShowBubble(blocks, theme);
		}
		Send(stream, BridgeMessage.Ack(message.Id, "bubble.show"));
	}

	private void HandleBubbleTheme(NamedPipeServerStream stream, BridgeMessage message)
	{
		object value;
		string theme = message.Payload.TryGetValue("theme", out value) ? value as string : null;
		if (theme != "light" && theme != "dark")
		{
			SendError(stream, message.Id, BridgeError.BadPayload);
			return;
		}
		if (host != null)
		{
			host.SetBubbleTheme(theme);
		}
		Send(stream, BridgeMessage.Ack(message.Id, "bubble.theme"));
	}

	private void HandleBubbleAppend(NamedPipeServerStream stream, BridgeMessage message)
	{
		object value;
		var blocks = message.Payload.TryGetValue("blocks", out value)
			? value as List<object>
			: null;
		if (blocks == null)
		{
			SendError(stream, message.Id, BridgeError.BadPayload);
			return;
		}
		if (host != null)
		{
			host.AppendBubble(blocks);
		}
		Send(stream, BridgeMessage.Ack(message.Id, "bubble.append"));
	}

	private void HandleBubbleStream(NamedPipeServerStream stream, BridgeMessage message)
	{
		string phase = message.Payload.TryGetValue("phase", out object phaseValue)
			? phaseValue as string : null;
		string field = phase == "begin" ? "theme" : phase == "delta" ? "text" : "outcome";
		string value = message.Payload.TryGetValue(field, out object raw) ? raw as string : null;
		bool valid = phase == "begin" && (value == "light" || value == "dark") ||
			phase == "delta" && value != null && value.Length <= 8192 ||
			phase == "end" && (value == "completed" || value == "cancelled" || value == "failed");
		if (!valid)
		{
			SendError(stream, message.Id, BridgeError.BadPayload);
			return;
		}
		if (host != null)
		{
			bool animate = message.Payload.TryGetValue("animate", out object rawAnimate)
				&& rawAnimate is bool && (bool)rawAnimate;
			host.UpdateBubbleStream(phase, value, animate);
		}
		Send(stream, BridgeMessage.Ack(message.Id, "bubble.stream"));
	}

#if !NAIWA_BUNDLED_PET
	private void HandleBubbleQuery(NamedPipeServerStream stream, BridgeMessage message)
	{
		if (!testHooks)
		{
			SendError(stream, message.Id, BridgeError.UnknownCommand);
			return;
		}
		BridgeMessage ack = BridgeMessage.Ack(message.Id, "bubble.query");
		ack.Payload["text"] = host != null ? host.BubbleText() : "";
		Send(stream, ack);
	}

	private void HandleBubbleExport(NamedPipeServerStream stream, BridgeMessage message)
	{
		if (!testHooks)
		{
			SendError(stream, message.Id, BridgeError.UnknownCommand);
			return;
		}
		object value;
		string path = message.Payload.TryGetValue("path", out value) ? value as string : null;
		if (string.IsNullOrEmpty(path) || path.Length > 512 || !path.EndsWith(".png", StringComparison.OrdinalIgnoreCase))
		{
			SendError(stream, message.Id, BridgeError.BadPayload);
			return;
		}
		object dimValue;
		bool dim = message.Payload.TryGetValue("dim", out dimValue) && dimValue is bool && (bool)dimValue;
		bool ok = host != null && host.BubbleExport(path, dim);
		BridgeMessage ack = BridgeMessage.Ack(message.Id, "bubble.export");
		ack.Payload["ok"] = ok;
		Send(stream, ack);
	}

	private void HandleBubbleDim(NamedPipeServerStream stream, BridgeMessage message)
	{
		if (!testHooks)
		{
			SendError(stream, message.Id, BridgeError.UnknownCommand);
			return;
		}
		object value;
		bool dim = message.Payload.TryGetValue("value", out value) && value is bool && (bool)value;
		if (host != null)
		{
			host.SetBubbleDimmed(dim);
		}
		Send(stream, BridgeMessage.Ack(message.Id, "bubble.dim"));
	}

#endif

	private void HandleCaptureHide(NamedPipeServerStream stream, BridgeMessage message)
	{
		long now = NowMs();
		if (now - captureLastMs < 2000)
		{
			SendError(stream, message.Id, BridgeError.RateLimited);
			return;
		}
		captureLastMs = now;
		if (host == null)
		{
			SendError(stream, message.Id, BridgeError.CommandForbidden);
			return;
		}
		host.HideForCapture();
		captureActive = true;
		StartCaptureWatchdog();
		Send(stream, BridgeMessage.Ack(message.Id, "capture.hide"));
	}

	private void HandleCaptureRestore(NamedPipeServerStream stream, BridgeMessage message)
	{
		StopCaptureWatchdog();
		if (captureActive)
		{
			captureActive = false;
			if (host != null)
			{
				host.RestoreAfterCapture();
			}
		}
		Send(stream, BridgeMessage.Ack(message.Id, "capture.restore"));
	}

	private void StartCaptureWatchdog()
	{
		StopCaptureWatchdog();
		captureTimer = new Timer(delegate
		{
			if (!captureActive)
			{
				return;
			}
			captureActive = false;
			if (host != null)
			{
				host.RestoreAfterCapture();
			}
			EmitEvent("pet.error", ErrorPayload("capture_watchdog"));
			BridgeLog.Event("capture_watchdog", "timeout");
		}, null, captureWatchdogMs, Timeout.Infinite);
	}

	private void StopCaptureWatchdog()
	{
		if (captureTimer != null)
		{
			captureTimer.Dispose();
			captureTimer = null;
		}
	}

	private static Dictionary<string, object> ErrorPayload(string code)
	{
		var payload = new Dictionary<string, object>();
		payload["code"] = code;
		return payload;
	}

	internal void EmitEvent(string name, Dictionary<string, object> payload)
	{
		NamedPipeServerStream stream = clientPipe;
		if (stream == null)
		{
			return;
		}
		if (name != "pet.error" && !subscriptions.Contains(name))
		{
			return;
		}
		BridgeMessage message = BridgeMessage.Event(name);
		if (payload != null)
		{
			message.Payload = payload;
		}
		Send(stream, message);
	}

	private void Send(NamedPipeServerStream stream, BridgeMessage message)
	{
		try
		{
			byte[] frame = BridgeFrame.Encode(message.ToBytes());
			lock (sendLock)
			{
				stream.Write(frame, 0, frame.Length);
				stream.Flush();
			}
		}
		catch (IOException)
		{
		}
	}

	private void SendError(NamedPipeServerStream stream, uint id, string code)
	{
		Send(stream, BridgeMessage.Error(id, code));
	}

	private void ClosePipe()
	{
		try
		{
			if (pipe != null)
			{
				pipe.Dispose();
			}
		}
		catch
		{
		}
		pipe = null;
	}

	public void Dispose()
	{
		stopping = true;
		ClosePipe();
		try
		{
			if (thread != null && thread.IsAlive)
			{
				thread.Join(2000);
			}
		}
		catch
		{
		}
		BridgeLog.Event("bridge_stopped", "");
	}

	private sealed class RateLimiter
	{
		private readonly double rate;
		private readonly double burst;
		private double tokens;
		private long last;

		internal RateLimiter(int perSecond, int burstSize)
		{
			rate = perSecond;
			burst = burstSize;
			tokens = burstSize;
			last = DateTime.UtcNow.Ticks;
		}

		internal bool Allow()
		{
			long now = DateTime.UtcNow.Ticks;
			double elapsed = (now - last) / (double)TimeSpan.TicksPerSecond;
			last = now;
			tokens = Math.Min(burst, tokens + elapsed * rate);
			if (tokens < 1.0)
			{
				return false;
			}
			tokens -= 1.0;
			return true;
		}
	}
}
