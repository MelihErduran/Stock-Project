import { fetchHealth } from "@/lib/api";

export default async function Home() {
  let apiStatus = "error";
  let apiMessage = "Unable to reach API";

  try {
    const health = await fetchHealth();
    apiStatus = health.status === "ok" ? "ok" : "error";
    apiMessage = `API responded with status: ${health.status}`;
  } catch (error) {
    apiMessage =
      error instanceof Error ? error.message : "Unable to reach API";
  }

  return (
    <div className="flex min-h-full flex-col items-center justify-center bg-zinc-50 px-6 py-16 font-sans dark:bg-black">
      <main className="w-full max-w-xl rounded-2xl border border-zinc-200 bg-white p-10 shadow-sm dark:border-zinc-800 dark:bg-zinc-950">
        <p className="text-sm font-medium uppercase tracking-[0.2em] text-zinc-500">
          SignalOS
        </p>
        <h1 className="mt-3 text-3xl font-semibold tracking-tight text-zinc-950 dark:text-zinc-50">
          Market intelligence dashboard
        </h1>
        <p className="mt-4 text-base leading-7 text-zinc-600 dark:text-zinc-400">
          Day 1 setup is running locally. The frontend checks the FastAPI health
          endpoint on startup.
        </p>

        <div className="mt-8 flex items-center gap-3 rounded-xl border border-zinc-200 px-4 py-3 dark:border-zinc-800">
          <span
            className={`h-3 w-3 rounded-full ${
              apiStatus === "ok" ? "bg-emerald-500" : "bg-red-500"
            }`}
          />
          <div>
            <p className="text-sm font-medium text-zinc-950 dark:text-zinc-50">
              API status: {apiStatus}
            </p>
            <p className="text-sm text-zinc-600 dark:text-zinc-400">
              {apiMessage}
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
