using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Text;
using System.Windows.Forms;

namespace NaiwaDesktop;

internal sealed class BubbleBlock
{
	internal string Type = "p";
	internal List<BubbleRun> Runs = new List<BubbleRun>();
}

internal sealed class BubbleRun
{
	internal string Text = "";
	internal bool Bold;
	internal bool Italic;
	internal bool Code;
}

internal sealed class BubbleLine
{
	internal float Y;
	internal float Height;
	internal List<BubblePiece> Pieces = new List<BubblePiece>();
	internal bool Code;
}

internal sealed class BubblePiece
{
	internal string Text = "";
	internal Font Font;
	internal Color Color;
	internal float X;
	internal float Width;
}

internal sealed class BubbleWindow : Form
{
	private const int MaxWidth = 520;
	private const int MinWidth = 280;
	private const int Pad = 14;
	private const int Arrow = 10;
	private const int MaxBlocks = 200;
	private const int MaxText = 65536;
	private const int MaxBlock = 8192;

	private readonly LayeredSurface surface = new LayeredSurface();
	private readonly Timer followTimer = new Timer();
	private readonly Timer hideTimer = new Timer();
	private readonly Timer heightTimer = new Timer();
	private readonly Stopwatch heightClock = new Stopwatch();
	private readonly List<BubbleBlock> blocks = new List<BubbleBlock>();
	private readonly List<BubbleLine> lines = new List<BubbleLine>();
	private readonly ContextMenuStrip menu;

	private Bitmap cache;
	private Font bodyFont;
	private Font bodyBoldFont;
	private Font codeFont;
	private Font codeBoldFont;
	private Font headingFont;
	private bool resourcesDisposed;
	private bool dirty = true;
	private bool streaming;
	private bool liveStream;
	private bool animateStreamHeight;
	private bool stopRequested;
	private string cue = "";
	private BubbleBlock streamParagraph;
	private StringBuilder streamText;
	private int heightFrom;
	private int heightTarget;
	private bool hovering;
	private long lastAppend;
	private int scroll;
	private int contentHeight;
	private int width = 380;
	private int height = 80;
	private string placement = "above";
	private Rectangle petBounds = Rectangle.Empty;
	private string theme = "light";
	private bool dimmed;

	private static long NowMs()
	{
		return DateTime.UtcNow.Ticks / TimeSpan.TicksPerMillisecond;
	}
	private Rectangle copyRect;
	private Rectangle viewRect;
	private Rectangle closeRect;
	private float headerScale = 1f;
	private int HeaderPixels(int value) => (int)Math.Round(value * headerScale);
	private int ContentTop => Pad + HeaderPixels(24);
	private readonly Timer fadeTimer = new Timer();
	private int fadeAlpha = 255;
	private int fadeTarget = 255;
	private double fadeOffset;
	private bool fadeHideOnDone;

	internal event Action<string> ActionRequested;

	internal bool HasContent => blocks.Count > 0;
	internal bool CaptureHidden { get; private set; }

	protected override CreateParams CreateParams
	{
		get
		{
			CreateParams createParams = base.CreateParams;
			createParams.ExStyle |= 134742144;
			createParams.ClassStyle |= 8;
			return createParams;
		}
	}

	internal BubbleWindow()
	{
		FormBorderStyle = FormBorderStyle.None;
		ShowInTaskbar = false;
		StartPosition = FormStartPosition.Manual;
		TopMost = true;
		AutoScaleMode = AutoScaleMode.None;
		SetStyle(ControlStyles.UserPaint, true);
		menu = new ContextMenuStrip();
		menu.Items.Add("复制本条", null, delegate { Copy(); });
		menu.Items.Add("在主窗口查看完整回答", null, delegate { RequestFullAnswer(); });
		menu.Items.Add(new ToolStripSeparator());
		menu.Items.Add("关闭", null, delegate { CloseByUser(); });
		followTimer.Interval = 50;
		followTimer.Tick += delegate { Follow(); };
		hideTimer.Interval = 500;
		hideTimer.Tick += delegate { AutoHideTick(); };
		fadeTimer.Interval = 15;
		fadeTimer.Tick += delegate { FadeTick(); };
		heightTimer.Interval = 16;
		heightTimer.Tick += delegate { HeightTick(); };
	}

	internal void SetTheme(string value)
	{
		theme = (value == "dark") ? "dark" : "light";
		dirty = true;
		if (Visible)
		{
			Follow();
		}
	}

	internal string PlainText()
	{
		if (streamText != null)
		{
			return streamText.ToString().TrimEnd();
		}
		var builder = new StringBuilder();
		foreach (BubbleBlock block in blocks)
		{
			foreach (BubbleRun run in block.Runs)
			{
				builder.Append(run.Text);
			}
			builder.AppendLine();
		}
		return builder.ToString().TrimEnd();
	}

	internal void ShowBlocks(List<object> raw, string newTheme, Rectangle pet)
	{
		OpenBubble(raw, newTheme, pet, false, false, "");
	}

	internal void BeginStream(string newTheme, Rectangle pet, bool animate)
	{
		OpenBubble(null, newTheme, pet, true, animate, "");
	}

	internal void ShowListeningCue(string newTheme, Rectangle pet)
	{
		OpenBubble(null, newTheme, pet, false, false, "正在聆听…");
	}

	internal void DismissListeningCue()
	{
		if (cue.Length != 0)
		{
			cue = "";
			HideAnimated();
		}
	}

	private void OpenBubble(List<object> raw, string newTheme, Rectangle pet,
		bool live, bool animate, string label)
	{
		blocks.Clear();
		scroll = 0;
		cue = label;
		liveStream = live;
		animateStreamHeight = animate;
		stopRequested = false;
		streamParagraph = null;
		streamText = live ? new StringBuilder() : null;
		hovering = false;
		if (!string.IsNullOrEmpty(newTheme))
		{
			theme = (newTheme == "dark") ? "dark" : "light";
		}
		AppendParsed(raw);
		petBounds = pet;
		streaming = true;
		lastAppend = NowMs();
		dirty = true;
		Follow();
		ShowBubbleWindow();
		followTimer.Start();
		hideTimer.Start();
	}

	internal void AppendStream(string text)
	{
		if (!liveStream)
		{
			return;
		}
		string clean = Sanitize(text);
		clean = clean.Substring(0, Math.Min(clean.Length, MaxText - streamText.Length));
		streamText.Append(clean);
		string[] paragraphs = clean.Split('\n');
		int remaining = MaxText - TotalText();
		for (int index = 0; index < paragraphs.Length && remaining > 0; index++)
		{
			string part = paragraphs[index];
			if (part.Length != 0 && streamParagraph == null)
			{
				if (blocks.Count >= MaxBlocks)
				{
					break;
				}
				streamParagraph = new BubbleBlock();
				blocks.Add(streamParagraph);
			}
			int length = Math.Min(part.Length, remaining);
			for (int offset = 0; offset < length;)
			{
				List<BubbleRun> runs = streamParagraph.Runs;
				BubbleRun tail = runs.Count > 0 ? runs[runs.Count - 1] : null;
				if (tail == null || tail.Text.Length == MaxBlock)
				{
					tail = new BubbleRun();
					runs.Add(tail);
				}
				int take = Math.Min(length - offset, MaxBlock - tail.Text.Length);
				tail.Text += part.Substring(offset, take);
				offset += take;
			}
			remaining -= length;
			if (index < paragraphs.Length - 1)
			{
				streamParagraph = null;
			}
		}
		dirty = true;
		Follow();
	}

	internal void EndStream(string outcome)
	{
		if (!liveStream)
		{
			return;
		}
		if (outcome != "completed" || !HasContent)
		{
			string status = outcome == "cancelled" ? "已停止生成" :
				outcome == "failed" ? "请求失败，请重试" : "没有收到回答";
			AppendStream("\n" + status);
		}
		liveStream = false;
		streamParagraph = null;
		lastAppend = NowMs();
		dirty = true;
		Follow();
	}

	internal void Append(List<object> raw)
	{
		AppendParsed(raw);
		streaming = true;
		lastAppend = NowMs();
		dirty = true;
		Follow();
	}

	private void AppendParsed(List<object> raw)
	{
		if (raw == null)
		{
			return;
		}
		foreach (object item in raw)
		{
			if (blocks.Count >= MaxBlocks)
			{
				break;
			}
			var map = item as Dictionary<string, object>;
			if (map == null)
			{
				continue;
			}
			string type = map.ContainsKey("type") ? map["type"] as string : "p";
			if (type != "p" && type != "h" && type != "code" && type != "list" &&
				type != "quote" && type != "divider")
			{
				type = "p";
			}
			var block = new BubbleBlock { Type = type };
			object runsValue;
			if (type == "divider")
			{
				blocks.Add(block);
				continue;
			}
			if (map.TryGetValue("runs", out runsValue) && runsValue is List<object> runs)
			{
				foreach (object runItem in runs)
				{
					var runMap = runItem as Dictionary<string, object>;
					if (runMap == null)
					{
						continue;
					}
					string text = runMap.ContainsKey("text") ? Sanitize(runMap["text"] as string) : "";
					if (text.Length == 0)
					{
						continue;
					}
					block.Runs.Add(new BubbleRun
					{
						Text = Limit(text, MaxBlock),
						Bold = runMap.ContainsKey("bold") && runMap["bold"] is bool && (bool)runMap["bold"],
						Italic = runMap.ContainsKey("italic") && runMap["italic"] is bool && (bool)runMap["italic"],
						Code = runMap.ContainsKey("code") && runMap["code"] is bool && (bool)runMap["code"]
					});
				}
			}
			else if (map.TryGetValue("text", out object textValue))
			{
				string text = Sanitize(textValue as string);
				if (text.Length > 0)
				{
					block.Runs.Add(new BubbleRun { Text = Limit(text, MaxBlock) });
				}
			}
			if (block.Runs.Count > 0)
			{
				blocks.Add(block);
			}
		}
		if (TotalText() > MaxText)
		{
			TruncateTo(MaxText);
		}
	}

	internal static string SanitizeForTest(string value)
	{
		return Sanitize(value);
	}

	internal static string LimitForTest(string value, int max)
	{
		return Limit(value, max);
	}

	private static string Sanitize(string value)
	{
		if (string.IsNullOrEmpty(value))
		{
			return "";
		}
		var builder = new StringBuilder(value.Length);
		foreach (char c in value)
		{
			if (c == '\n' || c == '\t')
			{
				builder.Append(c);
				continue;
			}
			if (c < ' ')
			{
				continue;
			}
			if ((c >= '‪' && c <= '‮') || (c >= '⁦' && c <= '⁩') ||
				c == '‎' || c == '‏')
			{
				continue;
			}
			builder.Append(c);
		}
		return builder.ToString();
	}

	private static string Limit(string value, int max)
	{
		if (value.Length <= max)
		{
			return value;
		}
		return value.Substring(0, max) + "…（内容过长，已截断）";
	}

	private int TotalText()
	{
		int total = 0;
		foreach (BubbleBlock block in blocks)
		{
			foreach (BubbleRun run in block.Runs)
			{
				total += run.Text.Length;
			}
		}
		return total;
	}

	private void TruncateTo(int max)
	{
		int total = 0;
		foreach (BubbleBlock block in blocks)
		{
			for (int i = 0; i < block.Runs.Count; i++)
			{
				BubbleRun run = block.Runs[i];
				if (total + run.Text.Length > max)
				{
					run.Text = run.Text.Substring(0, Math.Max(0, max - total)) + "…（内容过长，已截断）";
					total = max;
				}
				else
				{
					total += run.Text.Length;
				}
			}
		}
	}

	internal void ShowBubbleWindow()
	{
		if (!Visible)
		{
			fadeAlpha = 0;
			fadeOffset = 6;
			fadeTarget = 255;
			fadeHideOnDone = false;
			Show();
			RenderBubble();
			fadeTimer.Start();
		}
		else
		{
			fadeTarget = 255;
			fadeHideOnDone = false;
			if (!fadeTimer.Enabled)
			{
				fadeTimer.Start();
			}
		}
	}

	internal void HideAnimated()
	{
		if (!Visible)
		{
			return;
		}
		fadeTarget = 0;
		fadeHideOnDone = true;
		liveStream = false;
		streamParagraph = null;
		heightTimer.Stop();
		fadeTimer.Start();
	}

	private void FadeTick()
	{
		int step = 18;
		if (fadeAlpha < fadeTarget)
		{
			fadeAlpha = Math.Min(fadeTarget, fadeAlpha + step);
		}
		else if (fadeAlpha > fadeTarget)
		{
			fadeAlpha = Math.Max(fadeTarget, fadeAlpha - step);
		}
		if (fadeOffset > 0)
		{
			fadeOffset = Math.Max(0, fadeOffset - 1);
		}
		RenderBubble();
		if (fadeAlpha == fadeTarget)
		{
			fadeTimer.Stop();
			if (fadeHideOnDone && fadeTarget == 0)
			{
				Hide();
				followTimer.Stop();
				hideTimer.Stop();
				fadeAlpha = 255;
			}
		}
	}

	internal void Follow(Rectangle pet)
	{
		petBounds = pet;
		Follow();
	}

	private void Follow()
	{
		if (petBounds.IsEmpty)
		{
			return;
		}
		Screen screen = Screen.FromRectangle(petBounds);
		Rectangle work = screen.WorkingArea;
		int nextWidth = Math.Min(MaxWidth, Math.Max(MinWidth, work.Width / 2));
		if (width != nextWidth)
		{
			width = nextWidth;
			dirty = true;
		}
		LayoutContent();
		int maxHeight = (int)(work.Height * 0.6);
		int nextHeight = Math.Min(Math.Max(contentHeight + Pad * 2, 64), maxHeight);
		if (Visible && animateStreamHeight && !fadeHideOnDone && nextHeight != height)
		{
			if (!heightTimer.Enabled || heightTarget != nextHeight)
			{
				heightFrom = height;
				heightTarget = nextHeight;
				heightClock.Restart();
				heightTimer.Start();
			}
		}
		else
		{
			heightTimer.Stop();
			height = nextHeight;
		}
		ApplyBounds(work);
	}

	private void HeightTick()
	{
		double t = Math.Min(1.0, heightClock.Elapsed.TotalMilliseconds / 160.0);
		height = heightFrom + (int)Math.Round((heightTarget - heightFrom) * (1 - Math.Pow(1 - t, 3)));
		ApplyBounds(Screen.FromRectangle(petBounds).WorkingArea);
		if (t >= 1 || height == heightTarget)
		{
			heightTimer.Stop();
		}
	}

	private void ApplyBounds(Rectangle work)
	{
		int x = petBounds.Left + petBounds.Width / 2 - width / 2;
		int y = petBounds.Top - height - Arrow - 6;
		placement = "above";
		if (y < work.Top)
		{
			y = petBounds.Bottom + Arrow + 6;
			placement = "below";
		}
		if (petBounds.Right >= work.Right - 8)
		{
			x = petBounds.Left - width - Arrow - 6;
			placement = "left";
			y = Math.Max(work.Top, Math.Min(y, work.Bottom - height));
		}
		x = Math.Max(work.Left, Math.Min(x, work.Right - width));
		y = Math.Max(work.Top, Math.Min(y, work.Bottom - height));
		Bounds = new Rectangle(x, y, width, height);
		int maxScroll = Math.Max(0, contentHeight - (height - Pad));
		int nextScroll = liveStream && !hovering ? maxScroll : Math.Min(scroll, maxScroll);
		if (nextScroll != scroll)
		{
			scroll = nextScroll;
			dirty = true;
		}
		if (dirty || cache == null || cache.Width != width || cache.Height != height)
		{
			RenderBubble();
			dirty = false;
		}
	}

	private void LayoutContent()
	{
		if (!dirty)
		{
			return;
		}
		lines.Clear();
		using (var probe = new Bitmap(1, 1))
		using (Graphics graphics = Graphics.FromImage(probe))
		{
			graphics.TextRenderingHint = System.Drawing.Text.TextRenderingHint.AntiAliasGridFit;
			headerScale = Math.Min(graphics.DpiX / 96f, width / 134f);
			float x = Pad;
			float y = ContentTop;
			float maxWidth = width - Pad * 2;
			foreach (BubbleBlock block in blocks)
			{
				if (block.Type == "divider")
				{
					var dividerLine = new BubbleLine { Y = y, Height = 9 };
					dividerLine.Pieces.Add(new BubblePiece
					{
						Text = "",
						Font = BodyFont(false),
						Color = LineColor(),
						X = x,
						Width = maxWidth
					});
					lines.Add(dividerLine);
					y += 9;
					continue;
				}
				Font font = FontFor(block);
				float lineHeight = font.GetHeight(graphics) + 6;
				float startX = (block.Type == "list") ? Pad + 12 : Pad;
				if (block.Type == "quote")
				{
					startX = Pad + 10;
				}
				float currentX = startX;
				var line = new BubbleLine { Y = y, Height = lineHeight, Code = block.Type == "code" };
				foreach (BubbleRun run in block.Runs)
				{
					Font runFont = run.Code ? CodeFont(run.Bold) : font;
					float runWidth;
					using (StringFormat typographic = StringFormat.GenericTypographic)
					{
						runWidth = graphics.MeasureString(run.Text, runFont, PointF.Empty, typographic).Width;
					}
					bool wholeRun = !run.Code && runWidth <= width - Pad - currentX - 12;
					foreach (char c in run.Text)
					{
						string piece = c.ToString();
						float w;
						using (StringFormat typographic = StringFormat.GenericTypographic)
						{
							w = graphics.MeasureString(piece, runFont, PointF.Empty, typographic).Width;
						}
						if (!wholeRun && currentX + w > width - Pad - 16 && currentX > startX)
						{
							lines.Add(line);
							y += line.Height;
							line = new BubbleLine { Y = y, Height = lineHeight, Code = block.Type == "code" };
							currentX = startX;
						}
						line.Pieces.Add(new BubblePiece
						{
							Text = piece,
							Font = runFont,
							Color = InkColor(),
							X = currentX,
							Width = w
						});
						currentX += w;
					}
				}
				lines.Add(line);
				y += lineHeight + 2;
			}
			if (!HasContent && (liveStream || cue.Length != 0))
			{
				y += BodyFont(false).GetHeight(graphics) + 6;
			}
			contentHeight = (int)Math.Ceiling(y);
		}
	}

	private Font FontFor(BubbleBlock block)
	{
		if (block.Type == "h")
		{
			if (headingFont == null)
			{
				headingFont = new Font(BubbleColors.BodyFontName, BubbleColors.HeadingFontSize, FontStyle.Bold);
			}
			return headingFont;
		}
		if (block.Type == "code")
		{
			return CodeFont(false);
		}
		return BodyFont(false);
	}

	private Font BodyFont(bool bold)
	{
		if (bold)
		{
			if (bodyBoldFont == null)
			{
				bodyBoldFont = new Font(BubbleColors.BodyFontName, BubbleColors.BodyFontSize, FontStyle.Bold);
			}
			return bodyBoldFont;
		}
		if (bodyFont == null)
		{
			bodyFont = new Font(BubbleColors.BodyFontName, BubbleColors.BodyFontSize, FontStyle.Regular);
		}
		return bodyFont;
	}

	private Font CodeFont(bool bold)
	{
		if (bold)
		{
			if (codeBoldFont == null)
			{
				codeBoldFont = new Font(BubbleColors.CodeFontName, BubbleColors.CodeFontSize, FontStyle.Bold);
			}
			return codeBoldFont;
		}
		if (codeFont == null)
		{
			codeFont = new Font(BubbleColors.CodeFontName, BubbleColors.CodeFontSize, FontStyle.Regular);
		}
		return codeFont;
	}

	private Color InkColor()
	{
		return theme == "dark" ? BubbleColors.DarkInk : BubbleColors.LightInk;
	}

	private Color BackgroundColor()
	{
		return theme == "dark" ? BubbleColors.DarkBackground : BubbleColors.LightBackground;
	}

	private Color LineColor()
	{
		return theme == "dark" ? BubbleColors.DarkLine : BubbleColors.LightLine;
	}

	private Color CodeBackground()
	{
		return theme == "dark" ? BubbleColors.DarkCodeBackground : BubbleColors.LightCodeBackground;
	}

	private void RenderBubble()
	{
		if (cache != null && cache.Width == width && cache.Height == height && !dirty)
		{
			surface.Update(Handle, cache,
				new Point(Location.X, Location.Y + (int)Math.Round(fadeOffset)),
				fadeAlpha * (dimmed ? BubbleColors.SleepAlpha : 255) / 255);
			return;
		}
		if (cache != null)
		{
			cache.Dispose();
		}
		cache = new Bitmap(width, height, PixelFormat.Format32bppArgb);
		using (Graphics graphics = Graphics.FromImage(cache))
		{
			graphics.Clear(Color.Transparent);
			graphics.SmoothingMode = SmoothingMode.AntiAlias;
			graphics.TextRenderingHint = System.Drawing.Text.TextRenderingHint.AntiAliasGridFit;
			var rect = new Rectangle(1, 1, width - 2, height - 2);
			using (var path = RoundedRect(rect, BubbleColors.Radius))
			using (var brush = new SolidBrush(BackgroundColor()))
			using (var pen = new Pen(LineColor(), 1f))
			{
				graphics.FillPath(brush, path);
				graphics.DrawPath(pen, path);
			}
			DrawArrow(graphics, rect);
			DrawButtons(graphics);
			graphics.SetClip(new Rectangle(Pad, ContentTop, width - Pad * 2,
				Math.Max(0, height - ContentTop - Pad)));
			if (!HasContent && (liveStream || cue.Length != 0))
			{
				using (var brush = new SolidBrush(InkColor()))
				{
					graphics.DrawString(liveStream ? "正在思考…" : cue, BodyFont(false),
						brush, Pad, ContentTop);
				}
			}
			foreach (BubbleLine line in lines)
			{
				int y = (int)(line.Y - scroll);
				if (y + line.Height < Pad || y > height)
				{
					continue;
				}
				if (line.Code)
				{
					using (var brush = new SolidBrush(CodeBackground()))
					{
						graphics.FillRectangle(brush, Pad - 4, y, width - Pad * 2 + 8, line.Height);
					}
				}
				int pieceIndex = 0;
				while (pieceIndex < line.Pieces.Count)
				{
					BubblePiece piece = line.Pieces[pieceIndex];
					if (piece.Text == "")
					{
						using (var pen = new Pen(LineColor(), 1f))
						{
							graphics.DrawLine(pen, Pad, y + 4, width - Pad, y + 4);
						}
						pieceIndex++;
						continue;
					}
					var run = new StringBuilder();
					float startX = piece.X;
					float expectedX = piece.X;
					Font runFont = piece.Font;
					Color runColor = piece.Color;
					while (pieceIndex < line.Pieces.Count)
					{
						BubblePiece current = line.Pieces[pieceIndex];
						if (current.Text == "" || !ReferenceEquals(current.Font, runFont) ||
							current.Color != runColor || Math.Abs(current.X - expectedX) > 0.6f)
						{
							break;
						}
						run.Append(current.Text);
						expectedX = current.X + current.Width;
						pieceIndex++;
					}
					using (var brush = new SolidBrush(runColor))
					using (StringFormat typographic = StringFormat.GenericTypographic)
					{
						graphics.DrawString(run.ToString(), runFont, brush, startX, y, typographic);
					}
				}
			}
			graphics.ResetClip();
			DrawScrollbar(graphics, rect);
		}
		surface.Update(Handle, cache,
			new Point(Location.X, Location.Y + (int)Math.Round(fadeOffset)),
			fadeAlpha * (dimmed ? BubbleColors.SleepAlpha : 255) / 255);
	}

	private static GraphicsPath RoundedRect(Rectangle rect, int radius)
	{
		var path = new GraphicsPath();
		int d = radius * 2;
		path.AddArc(rect.Left, rect.Top, d, d, 180, 90);
		path.AddArc(rect.Right - d, rect.Top, d, d, 270, 90);
		path.AddArc(rect.Right - d, rect.Bottom - d, d, d, 0, 90);
		path.AddArc(rect.Left, rect.Bottom - d, d, d, 90, 90);
		path.CloseFigure();
		return path;
	}

	private void DrawArrow(Graphics graphics, Rectangle rect)
	{
		using (var brush = new SolidBrush(BackgroundColor()))
		using (var pen = new Pen(LineColor(), 1f))
		{
			Point[] points;
			if (placement == "below")
			{
				points = new[] { new Point(width / 2 - 8, 1), new Point(width / 2, -Arrow + 1), new Point(width / 2 + 8, 1) };
			}
			else if (placement == "left")
			{
				points = new[] { new Point(width - 1, height / 2 - 8), new Point(width + Arrow - 1, height / 2), new Point(width - 1, height / 2 + 8) };
			}
			else
			{
				points = new[] { new Point(width / 2 - 8, height - 1), new Point(width / 2, height + Arrow - 1), new Point(width / 2 + 8, height - 1) };
			}
			graphics.FillPolygon(brush, points);
			graphics.DrawLines(pen, points);
		}
	}

	private void DrawButtons(Graphics graphics)
	{
		closeRect = new Rectangle(width - HeaderPixels(28), HeaderPixels(6),
			HeaderPixels(20), HeaderPixels(24));
		copyRect = new Rectangle(closeRect.Left - HeaderPixels(38), closeRect.Top,
			HeaderPixels(34), closeRect.Height);
		viewRect = new Rectangle(copyRect.Left - HeaderPixels(60), closeRect.Top,
			HeaderPixels(56), closeRect.Height);
		using (var font = new Font(BubbleColors.BodyFontName,
			BubbleColors.HintFontSize * 96f / 72f * headerScale, GraphicsUnit.Pixel))
		using (var brush = new SolidBrush(InkColor()))
		using (var alignment = new StringFormat { Alignment = StringAlignment.Center,
			LineAlignment = StringAlignment.Center, FormatFlags = StringFormatFlags.NoWrap })
		{
			graphics.DrawString("×", font, brush, closeRect, alignment);
			if (cue.Length != 0)
			{
				copyRect = Rectangle.Empty;
				viewRect = Rectangle.Empty;
			}
			else if (liveStream)
			{
				viewRect = Rectangle.Empty;
				graphics.DrawString("停止", font, brush, copyRect, alignment);
			}
			else
			{
				graphics.DrawString("复制", font, brush, copyRect, alignment);
				graphics.DrawString("查看完整", font, brush, viewRect, alignment);
			}
		}
	}

	private void DrawScrollbar(Graphics graphics, Rectangle rect)
	{
		int track = height - ContentTop - Pad;
		int maxScroll = contentHeight - (height - Pad);
		if (track < 20 || maxScroll <= 0)
		{
			return;
		}
		int thumb = Math.Max(20, track * track / (track + maxScroll));
		int pos = ContentTop + (track - thumb) * scroll / maxScroll;
		using (var brush = new SolidBrush(theme == "dark" ? Color.FromArgb(70, 70, 70) : Color.FromArgb(190, 190, 190)))
		{
			graphics.FillRectangle(brush, width - 6, pos, 3, thumb);
		}
	}

	protected override void WndProc(ref Message m)
	{
		if (m.Msg == 0x84)
		{
			int x = (short)((long)m.LParam & 0xFFFF);
			int y = (short)(((long)m.LParam >> 16) & 0xFFFF);
			Point local = PointToClient(new Point(x, y));
			if (cache == null || local.X < 0 || local.Y < 0 ||
				local.X >= cache.Width || local.Y >= cache.Height ||
				cache.GetPixel(local.X, local.Y).A < 8)
			{
				m.Result = (IntPtr)(-1);
				return;
			}
		}
		base.WndProc(ref m);
	}

	protected override void OnMouseMove(MouseEventArgs e)
	{
		base.OnMouseMove(e);
		hovering = true;
	}

	protected override void OnMouseLeave(EventArgs e)
	{
		base.OnMouseLeave(e);
		hovering = false;
	}

	protected override void OnMouseDown(MouseEventArgs e)
	{
		base.OnMouseDown(e);
		if (e.Button == MouseButtons.Right)
		{
			if (!liveStream && cue.Length == 0)
			{
				menu.Show(Cursor.Position);
			}
			return;
		}
		if (e.Button != MouseButtons.Left)
		{
			return;
		}
		if (closeRect.Contains(e.Location))
		{
			CloseByUser();
		}
		else if (copyRect.Contains(e.Location))
		{
			if (!liveStream)
			{
				Copy();
			}
			else if (!stopRequested)
			{
				stopRequested = true;
				ActionRequested?.Invoke("stop");
			}
		}
		else if (viewRect.Contains(e.Location))
		{
			RequestFullAnswer();
		}
	}

	protected override void OnMouseWheel(MouseEventArgs e)
	{
		base.OnMouseWheel(e);
		int maxScroll = Math.Max(0, contentHeight - (height - Pad));
		scroll = Math.Max(0, Math.Min(maxScroll, scroll - e.Delta));
		RenderBubble();
	}

	private void RequestFullAnswer()
	{
		ActionRequested?.Invoke("show");
	}

	private void Copy()
	{
		string text = PlainText();
		if (text.Length > 0)
		{
			try
			{
				Clipboard.SetText(text);
			}
			catch
			{
			}
		}
		ActionRequested?.Invoke("copy");
	}

	private void CloseByUser()
	{
		if (!Visible || fadeHideOnDone)
		{
			return;
		}
		HideAnimated();
		ActionRequested?.Invoke("close");
	}

	private void AutoHideTick()
	{
		if (liveStream || cue.Length != 0)
		{
			return;
		}
		long now = NowMs();
		if (streaming && now - lastAppend < 700)
		{
			return;
		}
		streaming = false;
		if (Visible && !hovering && !menu.Visible && now - lastAppend > 8000)
		{
			CloseByUser();
		}
	}

	internal void SetDimmed(bool value)
	{
		if (dimmed != value)
		{
			dimmed = value;
			RenderBubble();
		}
	}

	internal void HideForCapture()
	{
		CaptureHidden = Visible;
		Hide();
	}

	internal void RestoreAfterCapture(bool show)
	{
		if (show && CaptureHidden && HasContent)
		{
			ShowBubbleWindow();
		}
		CaptureHidden = false;
	}

	internal bool ExportPng(string path, bool forceDim)
	{
		try
		{
			if (cache == null || dirty)
			{
				LayoutContent();
				RenderBubble();
			}
			if (cache == null)
			{
				return false;
			}
			int dim = (dimmed || forceDim) ? BubbleColors.SleepAlpha : 255;
			using (var copy = new Bitmap(cache.Width, cache.Height, PixelFormat.Format32bppArgb))
			{
				using (Graphics graphics = Graphics.FromImage(copy))
				{
					graphics.DrawImageUnscaled(cache, 0, 0);
				}
				if (dim != 255)
				{
					for (int y = 0; y < copy.Height; y++)
					{
						for (int x = 0; x < copy.Width; x++)
						{
							Color pixel = copy.GetPixel(x, y);
							if (pixel.A > 0)
							{
								copy.SetPixel(x, y, Color.FromArgb(pixel.A * dim / 255, pixel.R, pixel.G, pixel.B));
							}
						}
					}
				}
				copy.Save(path, ImageFormat.Png);
			}
			return true;
		}
		catch (Exception)
		{
			return false;
		}
	}

	internal void CloseAndDispose()
	{
		followTimer.Stop();
		hideTimer.Stop();
		Close();
		Dispose();
	}

	private static void ReleaseFont(ref Font font)
	{
		if (font != null)
		{
			font.Dispose();
			font = null;
		}
	}

	protected override void Dispose(bool disposing)
	{
		if (disposing && !resourcesDisposed)
		{
			resourcesDisposed = true;
			followTimer.Dispose();
			hideTimer.Dispose();
			fadeTimer.Dispose();
			heightTimer.Dispose();
			if (cache != null)
			{
				cache.Dispose();
				cache = null;
			}
			ReleaseFont(ref bodyFont);
			ReleaseFont(ref bodyBoldFont);
			ReleaseFont(ref codeFont);
			ReleaseFont(ref codeBoldFont);
			ReleaseFont(ref headingFont);
			surface.Dispose();
			menu.Dispose();
		}
		base.Dispose(disposing);
	}
}
