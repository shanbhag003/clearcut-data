// Telegram webhook -> R2 inbox -> GitHub Actions, in a few hundred milliseconds.
// The Worker only stores the update and wakes the bot workflow; all logic lives in
// pipeline/reelbot/bot.py. Storing first means nothing is lost if a run is queued.

// Cloudflare cron -> GitHub workflow (see [triggers] in wrangler.toml).
const SCHEDULE = {
  "30 1 * * *": ["make.yml", { daily: "true" }], // 7:00 AM IST: make the day's reel (skips if one is waiting)
  "30 7 * * *": ["bot.yml", {}], // 1:00 PM IST: post what's approved
  "0 6 * * 1": ["ideas.yml", {}], // Mondays: new topic ideas
};

export default {
  async scheduled(event, env, ctx) {
    const [workflow, inputs] = SCHEDULE[event.cron] ?? [];
    if (workflow) ctx.waitUntil(dispatch(env, workflow, inputs));
  },

  async fetch(request, env, ctx) {
    if (request.method !== "POST") return new Response("clearcut.data bot");
    if (new URL(request.url).pathname === "/illustrate") return illustrate(request, env);
    if (request.headers.get("X-Telegram-Bot-Api-Secret-Token") !== env.WEBHOOK_SECRET) {
      return new Response("forbidden", { status: 403 });
    }
    const update = await request.json();
    const from = update.callback_query?.from?.id ?? update.message?.from?.id;
    if (String(from) !== env.TELEGRAM_CHAT_ID) return new Response("ignored");

    const key = `inbox/${String(update.update_id).padStart(12, "0")}.json`;
    await env.BUCKET.put(key, JSON.stringify(update), { httpMetadata: { contentType: "application/json" } });

    if (update.callback_query) ctx.waitUntil(answerTap(env, update.callback_query.id));
    ctx.waitUntil(wakeBot(env));
    return new Response("ok");
  },
};

// Free AI illustration for the pipeline (Workers AI daily allowance). Same shared secret as the
// webhook, sent by our own render job; returns {"image": "<base64 jpeg>"}.
async function illustrate(request, env) {
  if (request.headers.get("X-Clearcut-Secret") !== env.WEBHOOK_SECRET) return new Response("forbidden", { status: 403 });
  const { prompt, steps = 6, model = "flux" } = await request.json();
  try {
    if (model === "phoenix") {
      // Leonardo Phoenix follows prompts (specific landmarks) more closely; it returns raw image bytes.
      const bytes = await env.AI.run("@cf/leonardo/phoenix-1.0", { prompt, width: 1024, height: 1024, num_steps: 25, guidance: 4 });
      const buf = new Uint8Array(await new Response(bytes).arrayBuffer());
      let bin = "";
      for (let i = 0; i < buf.length; i += 0x8000) bin += String.fromCharCode(...buf.subarray(i, i + 0x8000));
      return Response.json({ image: btoa(bin) });
    }
    const result = await env.AI.run("@cf/black-forest-labs/flux-1-schnell", { prompt, steps });
    return Response.json(result);
  } catch (e) {
    return Response.json({ error: String(e?.message ?? e) }, { status: 502 });
  }
}

// Stops the button spinner straight away; Telegram only allows this for a few minutes.
function answerTap(env, id) {
  return fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/answerCallbackQuery`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ callback_query_id: id, text: "Got it ⏳" }),
  });
}

function wakeBot(env) {
  return dispatch(env, "bot.yml", {});
}

async function dispatch(env, workflow, inputs) {
  const r = await fetch(`https://api.github.com/repos/${env.GITHUB_REPO}/actions/workflows/${workflow}/dispatches`, {
    method: "POST",
    headers: {
      authorization: `Bearer ${env.GITHUB_TOKEN}`,
      accept: "application/vnd.github+json",
      "user-agent": "clearcut-bot-worker",
    },
    body: JSON.stringify({ ref: "main", inputs }),
  });
  if (!r.ok) console.log("dispatch failed", workflow, r.status, await r.text());
}
