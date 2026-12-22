// Vercel serverless function: receives the lead form and forwards it to David's Telegram.
// Needs two environment variables in Vercel: TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID.
module.exports = async (req, res) => {
  if (req.method !== "POST") {
    res.setHeader("Allow", "POST");
    return res.status(405).json({ ok: false });
  }
  let b = req.body || {};
  if (typeof b === "string") {
    try { b = JSON.parse(b); } catch (e) { b = {}; }
  }
  const clip = (v, n) => String(v == null ? "" : v).replace(/[<>]/g, "").trim().slice(0, n);
  if (clip(b.website, 50)) return res.status(200).json({ ok: true }); // honeypot: bots fill it, people don't

  const name = clip(b.name, 80);
  const phone = clip(b.phone, 30);
  if (!name || phone.replace(/\D/g, "").length < 7) return res.status(400).json({ ok: false, error: "invalid" });

  const token = process.env.TELEGRAM_BOT_TOKEN;
  const chat = process.env.TELEGRAM_CHAT_ID;
  if (!token || !chat) return res.status(503).json({ ok: false, error: "not_configured" });

  const src = b.src && typeof b.src === "object" ? b.src : {};
  const srcLine = ["utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content"]
    .filter((k) => src[k]).map((k) => `${k.replace("utm_", "")}=${clip(src[k], 80)}`).join(", ");
  const text = [
    "🔔 New lead — binghatti-invest.com",
    `Project: ${clip(b.project, 80)}`,
    `Name: ${name}`,
    `Phone: ${phone}`,
    b.email ? `Email: ${clip(b.email, 120)}` : null,
    b.budget ? `Budget: ${clip(b.budget, 40)}` : null,
    b.contact ? `Contact via: ${clip(b.contact, 30)}` : null,
    b.message ? `Message: ${clip(b.message, 1000)}` : null,
    `Language: ${clip(b.lang, 5)} · Page: ${clip(b.page, 120)}`,
    srcLine ? `Source: ${srcLine}` : (src.gclid ? "Source: Google Ads (gclid)" : src.fbclid ? "Source: Meta (fbclid)" : "Source: direct / organic"),
    `https://wa.me/${phone.replace(/\D/g, "")}`,
  ].filter(Boolean).join("\n");

  try {
    const r = await fetch(`https://api.telegram.org/bot${token}/sendMessage`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chat_id: chat, text, disable_web_page_preview: true }),
    });
    if (!r.ok) return res.status(502).json({ ok: false });
    return res.status(200).json({ ok: true });
  } catch (e) {
    return res.status(502).json({ ok: false });
  }
};
