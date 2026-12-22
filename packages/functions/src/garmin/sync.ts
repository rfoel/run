import {
  buildActivity,
  putActivity,
  renameActivity,
} from "@run/core/activity";
import { bestEffortsFor } from "@run/core/bestEfforts";
import { linkActivityToPlan, planTitle, updatePlan } from "@run/core/plan";
import { USER_ID } from "@run/core/user";
import { putChartSeries, putExtras } from "@run/core/workout";
import { buildChartSeries } from "@run/core/track";
import {
  fetchActivities as fetchGarminActivities,
  fetchActivityDetails as fetchGarminActivityDetails,
  fetchActivityFull,
  fetchActivityLaps,
  fetchActivityWeather,
  fetchHrTimeInZones,
  fetchPowerTimeInZones,
  garminStartEpochSec,
  getValidAccessToken,
  isGarminRun,
  isGarminStrength,
  type GarminActivitySummary,
} from "@run/core/garmin";
import { garminExtras, garminMetrics } from "@run/core/parsers/garmin";
import { enqueueAnalysis } from "../lib/analyze-queue.ts";

export type SyncResult = {
  fetched: number;
  imported: number;
  skipped: number;
  linked: number;
  errors: string[];
};

/**
 * Pull everything Garmin computed for one run beyond the sample streams —
 * watch laps (with structured-workout step + intensity), HR/power zone times,
 * weather, training effect/load, running dynamics and athlete-entered
 * RPE/feel — and store it as the activity's EXTRAS item. Each endpoint is
 * best-effort: the unofficial API throttles hard, and a missing section just
 * means less context for the UI/analysis.
 */
export async function ingestGarminExtras(
  externalId: string,
  token: string,
): Promise<boolean> {
  const soft = <T>(p: Promise<T>): Promise<T | undefined> =>
    p.catch((e) => {
      console.log(`extras ${externalId}: ${(e as Error).message}`);
      return undefined;
    });
  const [full, laps, hrZones, powerZones, weather] = await Promise.all([
    soft(fetchActivityFull(externalId, token)),
    soft(fetchActivityLaps(externalId, token)),
    soft(fetchHrTimeInZones(externalId, token)),
    soft(fetchPowerTimeInZones(externalId, token)),
    soft(fetchActivityWeather(externalId, token)),
  ]);
  const extras = garminExtras({ full, laps, hrZones, powerZones, weather });
  if (Object.keys(extras).length === 0) return false;
  await putExtras("garmin", externalId, extras);
  return true;
}

/**
 * Mark the day's strength plan done with a Garmin strength/HIIT session. The
 * session itself isn't stored (activities are runs only), so the plan keeps
 * only its snapshot: time, heart rate and name. Returns whether a plan matched.
 */
async function linkStrengthSession(
  summary: GarminActivitySummary,
): Promise<boolean> {
  const startDate = summary.startTimeLocal.replace(" ", "T");
  const plan = await linkActivityToPlan({
    source: "garmin",
    externalId: String(summary.activityId),
    userId: USER_ID,
    startDate,
    name: summary.activityName ?? "Força",
    sportType: summary.activityType.typeKey,
    distance: 0,
    // Timer time, not movingDuration: rests and holds (plank) count as still
    // on the watch but are part of the planned session.
    movingTime: summary.duration,
    avgHr: summary.averageHR ?? undefined,
  });
  return !!plan;
}

/**
 * Pull recent runs from Garmin Connect. The unofficial API has no webhook, so
 * ingestion is polled — from the app's sync button and from the scheduled cron
 * (see infra/cron.ts). Newest-first paging stops once we pass the lookback
 * window.
 *
 * Treadmill/indoor runs import too: their detail samples have no GPS but carry
 * a distance stream, and buildActivity flags a missing polyline as indoor.
 *
 * Safe to run repeatedly: putActivity is idempotent on (source, externalId), so
 * runs already imported come back as `skipped`.
 */
export async function syncGarmin(days = 30): Promise<SyncResult> {
  const cutoff = Math.floor(Date.now() / 1000) - days * 86400;
  const token = await getValidAccessToken();

  const result: SyncResult = {
    fetched: 0,
    imported: 0,
    skipped: 0,
    linked: 0,
    errors: [],
  };

  const perPage = 20;
  let start = 0;
  outer: while (true) {
    const batch = await fetchGarminActivities(token, { start, limit: perPage });
    if (batch.length === 0) break;
    result.fetched += batch.length;

    for (const summary of batch) {
      const startEpochSec = garminStartEpochSec(summary.startTimeGMT);
      // List is newest-first, so once we cross the window we're done.
      if (startEpochSec < cutoff) break outer;
      if (isGarminStrength(summary.activityType.typeKey)) {
        // Not a run: nothing to import, but it can fulfil a strength plan.
        try {
          if (await linkStrengthSession(summary)) result.linked++;
          else result.skipped++;
        } catch (e) {
          result.errors.push(`${summary.activityId}: ${(e as Error).message}`);
        }
        continue;
      }
      if (!isGarminRun(summary.activityType.typeKey)) {
        result.skipped++;
        continue;
      }
      const externalId = String(summary.activityId);
      try {
        // Detail samples power the pace chart + splits; best-effort, since the
        // endpoint is heavily throttled. Fall back to summary-only metrics.
        let details;
        try {
          details = await fetchGarminActivityDetails(summary.activityId, token);
        } catch {
          details = undefined;
        }
        const { metrics, track } = garminMetrics(summary, details);
        // Built here rather than lazily so the run's records are stored with it
        // — recomputing them later would mean re-reading every sample stream.
        const series = track ? buildChartSeries(track) : undefined;
        const activity = buildActivity({
          source: "garmin",
          externalId,
          name: summary.activityName ?? "Corrida",
          sportType: summary.activityType.typeKey,
          metrics,
          bestEfforts: bestEffortsFor({
            series,
            splits: metrics.splits,
            distance: metrics.distance,
          }),
        });
        if (series) {
          await putChartSeries("garmin", externalId, series);
        }
        const { created } = await putActivity(activity);
        if (created) result.imported++;
        else result.skipped++;

        const linkedPlan = await linkActivityToPlan(activity);
        if (linkedPlan) {
          result.linked++;
          const title = planTitle(linkedPlan);
          await renameActivity("garmin", externalId, title);
          await updatePlan(linkedPlan.date, linkedPlan.id, {
            actualName: title,
          });
        }
        if (created) {
          // Laps/zones/weather/RPE — before enqueueing so the analysis sees
          // them. Auto-analyze only runs with a chart series (the analysis
          // needs the trace; summary-only imports can't be analyzed).
          await ingestGarminExtras(externalId, token);
          if (track) await enqueueAnalysis("garmin", externalId);
        }
      } catch (e) {
        result.errors.push(`${externalId}: ${(e as Error).message}`);
      }
    }
    start += perPage;
  }

  return result;
}
