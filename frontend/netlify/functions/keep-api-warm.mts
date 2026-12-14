// Netlify Scheduled Function: keeps the Render free API awake.
// Render free web services sleep after about 15 minutes without traffic and
// take about a minute to wake. A GET every 10 minutes keeps the API warm so
// the first visitor gets an instant answer.
// https://docs.netlify.com/build/functions/scheduled-functions/

const API_HEALTH_URL =
  process.env.KEEP_WARM_URL ?? "https://docs-chat-rag-api.onrender.com/health";

export default async (req: Request) => {
  const started = Date.now();
  let nextRun: string | undefined;
  try {
    nextRun = (await req.json())?.next_run;
  } catch {
    // Manual invocations have no body.
  }
  try {
    // Scheduled functions stop after 30 seconds. A cold start can take longer,
    // but the request alone is enough to start waking the service.
    const res = await fetch(API_HEALTH_URL, {
      headers: { "user-agent": "atrium-keep-warm" },
      signal: AbortSignal.timeout(25_000),
    });
    console.log(`keep-warm: ${res.status} in ${Date.now() - started}ms (next run ${nextRun ?? "n/a"})`);
  } catch (error) {
    console.log(`keep-warm: no answer after ${Date.now() - started}ms: ${String(error)}`);
  }
  return new Response(null, { status: 204 });
};

export const config = {
  schedule: "*/10 * * * *",
};
