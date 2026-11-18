using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Pipes;
using System.Security.AccessControl;
using System.Security.Principal;
using System.Threading;

namespace NaiwaDesktop;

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
	private readonly object sync = new object();
	private NamedPipeServerStream pipe;
	private Thread thread;
	private volatile bool stopping;
	private bool started;

	internal static bool AnyStarted { get; private set; }

	internal BridgeServer(string pipeName, int parentPid)
	{
		this.pipeName = pipeName;
		this.parentPid = parentPid;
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
			catch (Exception)
			{
				BridgeLog.Event("bridge_error", "io");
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
				BridgeLog.Event("bridge_protocol_error", ex.Code);
				return;
			}

			if (!limiter.Allow())
			{
				SendError(stream, message.Id, BridgeError.RateLimited);
				BridgeLog.Event("bridge_rate_limited", "");
				return;
			}
			if (message.Kind != "evt")
			{
				if (!recent.Add(message.Id))
				{
					SendError(stream, message.Id, BridgeError.DuplicateId);
					BridgeLog.Event("bridge_duplicate_id", "");
					return;
				}
				if (recent.Count > RecentIdLimit)
				{
					recent.Clear();
				}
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
				hello = true;
				BridgeMessage ack = BridgeMessage.Ack(message.Id, "hello");
				ack.Payload["protocol"] = (long)ProtocolVersion;
				ack.Payload["pet"] = "naiwa-desktop-pet";
				ack.Payload["bridge"] = "1";
				Send(stream, ack);
				BridgeLog.Event("bridge_hello", "");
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
				Send(stream, BridgeMessage.Ack(message.Id, "quit"));
				BridgeLog.Event("bridge_quit_requested", "");
				return;
			default:
				SendError(stream, message.Id, BridgeError.UnknownCommand);
				break;
			}
		}
	}

	private static void Send(NamedPipeServerStream stream, BridgeMessage message)
	{
		try
		{
			byte[] frame = BridgeFrame.Encode(message.ToBytes());
			stream.Write(frame, 0, frame.Length);
			stream.Flush();
		}
		catch (IOException)
		{
		}
	}

	private static void SendError(NamedPipeServerStream stream, uint id, string code)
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