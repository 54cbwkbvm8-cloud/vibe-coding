using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Security.Cryptography;
using System.Security.Principal;
using System.Text;

namespace NaiwaDesktop;

internal static class BridgeError
{
	internal const string InvalidJson = "invalid_json";
	internal const string InvalidUtf8 = "invalid_utf8";
	internal const string DuplicateKey = "duplicate_key";
	internal const string DepthExceeded = "depth_exceeded";
	internal const string StringTooLong = "string_too_long";
	internal const string NumberOverflow = "number_overflow";
	internal const string TooLarge = "too_large";
	internal const string NotObject = "not_object";
	internal const string MissingField = "missing_field";
	internal const string UnknownField = "unknown_field";
	internal const string BadVersion = "bad_version";
	internal const string BadKind = "bad_kind";
	internal const string BadId = "bad_id";
	internal const string BadName = "bad_name";
	internal const string BadPayload = "bad_payload";
	internal const string EmptyFrame = "empty_frame";
	internal const string FrameTooLarge = "frame_too_large";
	internal const string TruncatedFrame = "truncated_frame";
	internal const string RateLimited = "rate_limited";
	internal const string DuplicateId = "duplicate_id";
	internal const string VersionMismatch = "version_mismatch";
	internal const string UnknownCommand = "unknown_command";
	internal const string AlreadyHello = "already_hello";
	internal const string IdleTimeout = "idle_timeout";
	internal const string IdentityMismatch = "identity_mismatch";
	internal const string HelloRequired = "hello_required";
	internal const string PipeUnavailable = "pipe_unavailable";
	internal const string TokenRequired = "token_required";
	internal const string TokenMismatch = "token_mismatch";
	internal const string TokenExpired = "token_expired";
	internal const string TokenConsumed = "token_consumed";
	internal const string CommandForbidden = "command_forbidden";
	internal const string BadState = "bad_state";
}

internal sealed class BridgeProtocolException : Exception
{
	internal string Code { get; private set; }

	internal BridgeProtocolException(string code)
		: base(code)
	{
		Code = code;
	}
}

internal static class BridgeJson
{
	internal const int MaxDepth = 8;
	internal const int MaxString = 65536;
	internal const int MaxItems = 256;
	internal const int MaxInput = 1024 * 1024;

	private sealed class Parser
	{
		private readonly string text;
		private int index;

		internal Parser(string text)
		{
			this.text = text;
		}

		internal bool Eof => index >= text.Length;

		internal void SkipWs()
		{
			while (index < text.Length)
			{
				char c = text[index];
				if (c != ' ' && c != '\t' && c != '\r' && c != '\n')
				{
					break;
				}
				index++;
			}
		}

		internal object ParseValue(int depth)
		{
			if (depth > MaxDepth)
			{
				throw new BridgeProtocolException(BridgeError.DepthExceeded);
			}
			SkipWs();
			if (Eof)
			{
				throw new BridgeProtocolException(BridgeError.InvalidJson);
			}
			char c = text[index];
			switch (c)
			{
			case '{':
				return ParseObject(depth);
			case '[':
				return ParseArray(depth);
			case '"':
				return ParseString();
			case 't':
				Expect("true");
				return true;
			case 'f':
				Expect("false");
				return false;
			case 'n':
				Expect("null");
				return null;
			default:
				if (c == '-' || (c >= '0' && c <= '9'))
				{
					return ParseNumber();
				}
				throw new BridgeProtocolException(BridgeError.InvalidJson);
			}
		}

		private void Expect(string literal)
		{
			if (index + literal.Length > text.Length ||
				string.CompareOrdinal(text, index, literal, 0, literal.Length) != 0)
			{
				throw new BridgeProtocolException(BridgeError.InvalidJson);
			}
			index += literal.Length;
		}

		private Dictionary<string, object> ParseObject(int depth)
		{
			index++;
			var map = new Dictionary<string, object>(StringComparer.Ordinal);
			SkipWs();
			if (!Eof && text[index] == '}')
			{
				index++;
				return map;
			}
			while (true)
			{
				SkipWs();
				if (Eof || text[index] != '"')
				{
					throw new BridgeProtocolException(BridgeError.InvalidJson);
				}
				string key = ParseString();
				if (map.ContainsKey(key))
				{
					throw new BridgeProtocolException(BridgeError.DuplicateKey);
				}
				if (map.Count >= MaxItems)
				{
					throw new BridgeProtocolException(BridgeError.TooLarge);
				}
				SkipWs();
				if (Eof || text[index] != ':')
				{
					throw new BridgeProtocolException(BridgeError.InvalidJson);
				}
				index++;
				map.Add(key, ParseValue(depth + 1));
				SkipWs();
				if (Eof)
				{
					throw new BridgeProtocolException(BridgeError.InvalidJson);
				}
				char c = text[index++];
				if (c == '}')
				{
					return map;
				}
				if (c != ',')
				{
					throw new BridgeProtocolException(BridgeError.InvalidJson);
				}
			}
		}

		private List<object> ParseArray(int depth)
		{
			index++;
			var list = new List<object>();
			SkipWs();
			if (!Eof && text[index] == ']')
			{
				index++;
				return list;
			}
			while (true)
			{
				if (list.Count >= MaxItems)
				{
					throw new BridgeProtocolException(BridgeError.TooLarge);
				}
				list.Add(ParseValue(depth + 1));
				SkipWs();
				if (Eof)
				{
					throw new BridgeProtocolException(BridgeError.InvalidJson);
				}
				char c = text[index++];
				if (c == ']')
				{
					return list;
				}
				if (c != ',')
				{
					throw new BridgeProtocolException(BridgeError.InvalidJson);
				}
			}
		}

		private string ParseString()
		{
			index++;
			var builder = new StringBuilder();
			while (true)
			{
				if (Eof)
				{
					throw new BridgeProtocolException(BridgeError.InvalidJson);
				}
				char c = text[index++];
				if (c == '"')
				{
					return builder.ToString();
				}
				if (c < ' ')
				{
					throw new BridgeProtocolException(BridgeError.InvalidJson);
				}
				if (c != '\\')
				{
					builder.Append(c);
					CheckLength(builder);
					continue;
				}
				if (Eof)
				{
					throw new BridgeProtocolException(BridgeError.InvalidJson);
				}
				char esc = text[index++];
				switch (esc)
				{
				case '"':
				case '\\':
				case '/':
					builder.Append(esc);
					break;
				case 'b':
					builder.Append('\b');
					break;
				case 'f':
					builder.Append('\f');
					break;
				case 'n':
					builder.Append('\n');
					break;
				case 'r':
					builder.Append('\r');
					break;
				case 't':
					builder.Append('\t');
					break;
				case 'u':
					if (index + 4 > text.Length)
					{
						throw new BridgeProtocolException(BridgeError.InvalidJson);
					}
					int code = 0;
					for (int i = 0; i < 4; i++)
					{
						int digit = HexValue(text[index + i]);
						if (digit < 0)
						{
							throw new BridgeProtocolException(BridgeError.InvalidJson);
						}
						code = (code << 4) | digit;
					}
					index += 4;
					builder.Append((char)code);
					break;
				default:
					throw new BridgeProtocolException(BridgeError.InvalidJson);
				}
				CheckLength(builder);
			}
		}

		private static void CheckLength(StringBuilder builder)
		{
			if (builder.Length > MaxString)
			{
				throw new BridgeProtocolException(BridgeError.StringTooLong);
			}
		}

		private static int HexValue(char c)
		{
			if (c >= '0' && c <= '9')
			{
				return c - '0';
			}
			if (c >= 'a' && c <= 'f')
			{
				return c - 'a' + 10;
			}
			if (c >= 'A' && c <= 'F')
			{
				return c - 'A' + 10;
			}
			return -1;
		}

		private object ParseNumber()
		{
			int start = index;
			bool floating = false;
			if (text[index] == '-')
			{
				index++;
			}
			while (index < text.Length)
			{
				char c = text[index];
				if (c >= '0' && c <= '9')
				{
					index++;
				}
				else if (c == '.' || c == 'e' || c == 'E' || c == '+' || c == '-')
				{
					floating = true;
					index++;
				}
				else
				{
					break;
				}
			}
			string token = text.Substring(start, index - start);
			if (token.Length == 0 || token == "-")
			{
				throw new BridgeProtocolException(BridgeError.InvalidJson);
			}
			if (!floating)
			{
				long value;
				if (!long.TryParse(token, NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out value))
				{
					throw new BridgeProtocolException(BridgeError.NumberOverflow);
				}
				return value;
			}
			double dbl;
			if (!double.TryParse(token, NumberStyles.Float, CultureInfo.InvariantCulture, out dbl) ||
				double.IsNaN(dbl) || double.IsInfinity(dbl))
			{
				throw new BridgeProtocolException(BridgeError.NumberOverflow);
			}
			return dbl;
		}
	}

	internal static object Parse(byte[] utf8)
	{
		if (utf8 == null || utf8.Length == 0)
		{
			throw new BridgeProtocolException(BridgeError.InvalidJson);
		}
		if (utf8.Length > MaxInput)
		{
			throw new BridgeProtocolException(BridgeError.TooLarge);
		}
		string text;
		try
		{
			text = new UTF8Encoding(false, true).GetString(utf8);
		}
		catch (DecoderFallbackException)
		{
			throw new BridgeProtocolException(BridgeError.InvalidUtf8);
		}
		var parser = new Parser(text);
		object value = parser.ParseValue(0);
		parser.SkipWs();
		if (!parser.Eof)
		{
			throw new BridgeProtocolException(BridgeError.InvalidJson);
		}
		return value;
	}

	internal static string Serialize(object value)
	{
		if (value == null)
		{
			return "null";
		}
		if (value is string)
		{
			return Quote((string)value);
		}
		if (value is bool)
		{
			return ((bool)value) ? "true" : "false";
		}
		if (value is int || value is long || value is uint)
		{
			return Convert.ToInt64(value, CultureInfo.InvariantCulture)
				.ToString(CultureInfo.InvariantCulture);
		}
		if (value is double)
		{
			double number = (double)value;
			if (double.IsNaN(number) || double.IsInfinity(number))
			{
				return "null";
			}
			return number.ToString("R", CultureInfo.InvariantCulture);
		}
		var map = value as Dictionary<string, object>;
		if (map != null)
		{
			var builder = new StringBuilder("{");
			bool first = true;
			foreach (KeyValuePair<string, object> pair in map)
			{
				if (!first)
				{
					builder.Append(',');
				}
				first = false;
				builder.Append(Quote(pair.Key)).Append(':').Append(Serialize(pair.Value));
			}
			return builder.Append('}').ToString();
		}
		var list = value as System.Collections.IEnumerable;
		if (list != null)
		{
			var builder = new StringBuilder("[");
			bool first = true;
			foreach (object item in list)
			{
				if (!first)
				{
					builder.Append(',');
				}
				first = false;
				builder.Append(Serialize(item));
			}
			return builder.Append(']').ToString();
		}
		return Quote(value.ToString());
	}

	internal static string Quote(string value)
	{
		var builder = new StringBuilder(value.Length + 2);
		builder.Append('"');
		foreach (char c in value)
		{
			switch (c)
			{
			case '"':
				builder.Append("\\\"");
				break;
			case '\\':
				builder.Append("\\\\");
				break;
			case '\b':
				builder.Append("\\b");
				break;
			case '\f':
				builder.Append("\\f");
				break;
			case '\n':
				builder.Append("\\n");
				break;
			case '\r':
				builder.Append("\\r");
				break;
			case '\t':
				builder.Append("\\t");
				break;
			default:
				if (c < ' ')
				{
					builder.Append("\\u");
					builder.Append(((int)c).ToString("x4", CultureInfo.InvariantCulture));
				}
				else
				{
					builder.Append(c);
				}
				break;
			}
		}
		builder.Append('"');
		return builder.ToString();
	}
}

internal sealed class BridgeMessage
{
	internal int Version = 1;
	internal uint Id;
	internal string Kind = "";
	internal string Name = "";
	internal bool Ok = true;
	internal string Code = "";
	internal Dictionary<string, object> Payload = new Dictionary<string, object>(StringComparer.Ordinal);

	internal static BridgeMessage Parse(byte[] utf8)
	{
		object root = BridgeJson.Parse(utf8);
		var map = root as Dictionary<string, object>;
		if (map == null)
		{
			throw new BridgeProtocolException(BridgeError.NotObject);
		}
		foreach (string key in map.Keys)
		{
			if (key != "v" && key != "id" && key != "kind" && key != "name" &&
				key != "ok" && key != "code" && key != "payload")
			{
				throw new BridgeProtocolException(BridgeError.UnknownField);
			}
		}
		var message = new BridgeMessage();
		object value;
		if (!map.TryGetValue("v", out value))
		{
			throw new BridgeProtocolException(BridgeError.MissingField);
		}
		message.Version = ToInt32(value);
		if (message.Version != 1)
		{
			throw new BridgeProtocolException(BridgeError.BadVersion);
		}
		if (!map.TryGetValue("kind", out value))
		{
			throw new BridgeProtocolException(BridgeError.MissingField);
		}
		message.Kind = value as string;
		if (message.Kind != "cmd" && message.Kind != "ack" && message.Kind != "err" && message.Kind != "evt")
		{
			throw new BridgeProtocolException(BridgeError.BadKind);
		}
		bool needsId = message.Kind != "evt";
		if (needsId)
		{
			if (!map.TryGetValue("id", out value))
			{
				throw new BridgeProtocolException(BridgeError.MissingField);
			}
			message.Id = ToUInt32(value, message.Kind == "err");
		}
		else if (map.TryGetValue("id", out value))
		{
			message.Id = ToUInt32(value, true);
		}
		bool needsName = message.Kind == "cmd" || message.Kind == "evt";
		if (needsName)
		{
			if (!map.TryGetValue("name", out value))
			{
				throw new BridgeProtocolException(BridgeError.MissingField);
			}
			message.Name = value as string;
			if (message.Name == null || message.Name.Length == 0 || message.Name.Length > 64)
			{
				throw new BridgeProtocolException(BridgeError.BadName);
			}
		}
		else if (map.TryGetValue("name", out value))
		{
			message.Name = value as string;
		}
		if (map.TryGetValue("ok", out value) && value is bool)
		{
			message.Ok = (bool)value;
		}
		if (map.TryGetValue("code", out value))
		{
			message.Code = value as string ?? "";
			if (message.Code.Length > 64)
			{
				throw new BridgeProtocolException(BridgeError.BadPayload);
			}
		}
		if (map.TryGetValue("payload", out value))
		{
			var payload = value as Dictionary<string, object>;
			if (payload == null)
			{
				throw new BridgeProtocolException(BridgeError.BadPayload);
			}
			message.Payload = payload;
		}
		return message;
	}

	private static int ToInt32(object value)
	{
		if (!(value is long))
		{
			throw new BridgeProtocolException(BridgeError.BadVersion);
		}
		long number = (long)value;
		if (number < int.MinValue || number > int.MaxValue)
		{
			throw new BridgeProtocolException(BridgeError.BadVersion);
		}
		return (int)number;
	}

	private static uint ToUInt32(object value, bool allowZero)
	{
		if (!(value is long))
		{
			throw new BridgeProtocolException(BridgeError.BadId);
		}
		long number = (long)value;
		long minimum = allowZero ? 0 : 1;
		if (number < minimum || number > uint.MaxValue)
		{
			throw new BridgeProtocolException(BridgeError.BadId);
		}
		return (uint)number;
	}

	internal byte[] ToBytes()
	{
		var builder = new StringBuilder();
		builder.Append("{\"v\":1");
		if (Kind == "evt")
		{
			if (Id != 0)
			{
				builder.Append(",\"id\":").Append(Id.ToString(CultureInfo.InvariantCulture));
			}
		}
		else
		{
			builder.Append(",\"id\":").Append(Id.ToString(CultureInfo.InvariantCulture));
		}
		builder.Append(",\"kind\":").Append(BridgeJson.Quote(Kind));
		if (!string.IsNullOrEmpty(Name))
		{
			builder.Append(",\"name\":").Append(BridgeJson.Quote(Name));
		}
		if (Kind == "ack")
		{
			builder.Append(",\"ok\":").Append(Ok ? "true" : "false");
		}
		if (!string.IsNullOrEmpty(Code))
		{
			builder.Append(",\"code\":").Append(BridgeJson.Quote(Code));
		}
		builder.Append(",\"payload\":").Append(BridgeJson.Serialize(Payload)).Append('}');
		return Encoding.UTF8.GetBytes(builder.ToString());
	}

	internal static BridgeMessage Ack(uint id, string name)
	{
		return new BridgeMessage { Id = id, Kind = "ack", Name = name, Ok = true };
	}

	internal static BridgeMessage Error(uint id, string code)
	{
		return new BridgeMessage { Id = id, Kind = "err", Name = "error", Code = code };
	}

	internal static BridgeMessage Event(string name)
	{
		return new BridgeMessage { Id = 0, Kind = "evt", Name = name };
	}
}

internal static class BridgeFrame
{
	internal const int MaxFrame = 1024 * 1024;

	internal static byte[] Encode(byte[] payload)
	{
		if (payload == null || payload.Length == 0)
		{
			throw new BridgeProtocolException(BridgeError.EmptyFrame);
		}
		if (payload.Length > MaxFrame)
		{
			throw new BridgeProtocolException(BridgeError.FrameTooLarge);
		}
		var frame = new byte[4 + payload.Length];
		uint length = (uint)payload.Length;
		frame[0] = (byte)(length >> 24);
		frame[1] = (byte)(length >> 16);
		frame[2] = (byte)(length >> 8);
		frame[3] = (byte)length;
		Buffer.BlockCopy(payload, 0, frame, 4, payload.Length);
		return frame;
	}

	/// <summary>Reads one frame. Returns null on a clean EOF at a frame boundary.</summary>
	internal static byte[] Read(Stream stream)
	{
		return Read(stream, 0);
	}

	/// <summary>
	/// Reads one frame with an overall deadline. The stream's own ReadTimeout
	/// keeps a single blocked read bounded; the deadline stops a slow drip.
	/// </summary>
	internal static byte[] Read(Stream stream, int deadlineMs)
	{
		var watch = System.Diagnostics.Stopwatch.StartNew();
		byte[] header = ReadExact(stream, 4, true, deadlineMs, watch);
		if (header == null)
		{
			return null;
		}
		uint length = ((uint)header[0] << 24) | ((uint)header[1] << 16) |
			((uint)header[2] << 8) | header[3];
		if (length == 0)
		{
			throw new BridgeProtocolException(BridgeError.EmptyFrame);
		}
		if (length > MaxFrame)
		{
			throw new BridgeProtocolException(BridgeError.FrameTooLarge);
		}
		byte[] body = ReadExact(stream, (int)length, false, deadlineMs, watch);
		if (body == null)
		{
			throw new BridgeProtocolException(BridgeError.TruncatedFrame);
		}
		return body;
	}

	private static byte[] ReadExact(Stream stream, int count, bool allowEof, int deadlineMs, System.Diagnostics.Stopwatch watch)
	{
		var buffer = new byte[count];
		int offset = 0;
		while (offset < count)
		{
			int remaining = System.Threading.Timeout.Infinite;
			if (deadlineMs > 0)
			{
				long left = deadlineMs - watch.ElapsedMilliseconds;
				if (left <= 0)
				{
					throw new BridgeProtocolException(BridgeError.TruncatedFrame);
				}
				remaining = (int)left;
			}
			IAsyncResult pending = stream.BeginRead(
				buffer, offset, count - offset, null, null);
			if (!pending.AsyncWaitHandle.WaitOne(remaining))
			{
				throw new BridgeProtocolException(BridgeError.TruncatedFrame);
			}
			int read;
			try
			{
				read = stream.EndRead(pending);
			}
			catch (IOException)
			{
				throw new BridgeProtocolException(BridgeError.TruncatedFrame);
			}
			if (read <= 0)
			{
				if (allowEof && offset == 0)
				{
					return null;
				}
				throw new BridgeProtocolException(BridgeError.TruncatedFrame);
			}
			offset += read;
		}
		return buffer;
	}
}

internal static class BridgeIdentity
{
	internal static string CurrentSid()
	{
		using (WindowsIdentity identity = WindowsIdentity.GetCurrent())
		{
			return identity.User == null ? "" : identity.User.Value;
		}
	}

	internal static string SidHash(string sid)
	{
		using (SHA256 sha = SHA256.Create())
		{
			byte[] digest = sha.ComputeHash(Encoding.UTF8.GetBytes(sid.ToUpperInvariant()));
			var builder = new StringBuilder(8);
			for (int i = 0; i < 4; i++)
			{
				builder.Append(digest[i].ToString("x2", CultureInfo.InvariantCulture));
			}
			return builder.ToString();
		}
	}

	internal static string PipeName
	{
		get
		{
			string sid = CurrentSid();
			if (sid.Length == 0)
			{
				throw new BridgeProtocolException(BridgeError.IdentityMismatch);
			}
			return "NaiwaGlory.PetBridge.v1." + SidHash(sid);
		}
	}

	internal static bool SameUser(IntPtr processHandle)
	{
		try
		{
			IntPtr token;
			if (!Native.OpenProcessToken(processHandle, 0x0008, out token))
			{
				return false;
			}
			try
			{
				string sid = Native.TokenUserSid(token);
				return sid.Length > 0 && string.Equals(sid, CurrentSid(), StringComparison.OrdinalIgnoreCase);
			}
			finally
			{
				Native.CloseHandle(token);
			}
		}
		catch
		{
			return false;
		}
	}
}

internal static class BridgeLog
{
	private static readonly object Sync = new object();

	internal static string Folder => Settings.Folder;

	internal static void Event(string name, string code)
	{
		try
		{
			Directory.CreateDirectory(Folder);
			string line = DateTime.UtcNow.ToString("o", CultureInfo.InvariantCulture) +
				" " + name + (string.IsNullOrEmpty(code) ? "" : " " + code) + Environment.NewLine;
			lock (Sync)
			{
				File.AppendAllText(Path.Combine(Folder, "bridge.log"), line, Encoding.UTF8);
			}
		}
		catch
		{
		}
	}
}