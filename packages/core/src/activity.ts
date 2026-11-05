import {
  GetCommand,
  PutCommand,
  QueryCommand,
  TransactWriteCommand,
  UpdateCommand,
} from "@aws-sdk/lib-dynamodb";
import { ddb, tableName } from "./db.ts";
import { userPk, USER_ID } from "./user.ts";
import type { StoredBest } from "./bestEfforts.ts";
import type { Metrics, Split } from "./track.ts";
import { scopesForDate, statsKey } from "./stats.ts";
import { routeThumb } from "./routeThumb.ts";

export type { Split } from "./track.ts";

export type ActivitySource = "strava" | "garmin" | "apple" | "manual";

export type Activity = {
  source: ActivitySource;
  externalId: string;
  userId: string;
  startDate: string;
  name: string;
  sportType: string;
  distance: number;
  movingTime: number;
  elapsedTime: number;
  elevationGain: number;
  avgSpeed: number;
  maxSpeed: number;
  avgHr?: number;
  maxHr?: number;
  avgCadence?: number;
  hasHr: boolean;
  splits: Split[];
  polyline?: string;
  /**
   * The route simplified to a few dozen points (encoded at precision 4), for
   * the thumbnails in the run list and calendar. Unlike `polyline` it is small
   * enough to ship with list responses.
   */
  thumb?: string;
  /** True for runs with no GPS track (treadmill / manual). */
  indoor?: boolean;
  /**
   * This run's fastest window at each standard distance, computed once at
   * ingest. Small enough to project into list responses, which is what makes
   * the all-time records a single query instead of one read per run.
   */
  bestEfforts?: StoredBest[];
  createdAt: string;
  updatedAt: string;
};

const activitySk = (source: string, externalId: string) =>
  `ACTIVITY#${source}#${externalId}`;

const activityGsi1pk = (pk: string) => `${pk}#ACTIVITY`;

export function buildActivity(args: {
  source: ActivitySource;
  externalId: string;
  name: string;
  sportType: string;
  metrics: Metrics;
  bestEfforts?: StoredBest[];
  userId?: string;
}): Activity {
  const now = new Date().toISOString();
  return {
    source: args.source,
    externalId: args.externalId,
    userId: args.userId ?? USER_ID,
    startDate: args.metrics.startTime,
    name: args.name,
    sportType: args.sportType,
    distance: args.metrics.distance,
    movingTime: args.metrics.movingTime,
    elapsedTime: args.metrics.elapsedTime,
    elevationGain: args.metrics.elevationGain,
    avgSpeed: args.metrics.avgSpeed,
    maxSpeed: args.metrics.maxSpeed,
    avgHr: args.metrics.avgHr,
    maxHr: args.metrics.maxHr,
    avgCadence: args.metrics.avgCadence,
    hasHr: args.metrics.hasHr,
    splits: args.metrics.splits,
    polyline: args.metrics.polyline,
    thumb: routeThumb(args.metrics.polyline),
    indoor: args.metrics.polyline ? undefined : true,
    bestEfforts: args.bestEfforts?.length ? args.bestEfforts : undefined,
    createdAt: now,
    updatedAt: now,
  };
}

/**
 * Atomically write activity and increment rollup stats. If the activity already
 * exists (same source+externalId), the put is rejected and stats are NOT
 * incremented — making this idempotent under retries / re-runs.
 */
export async function putActivity(activity: Activity) {
  const pk = userPk(activity.userId);
  const sk = activitySk(activity.source, activity.externalId);
  const scopes = scopesForDate(activity.startDate);

  const updateStats = scopes.map((scope) => ({
    Update: {
      TableName: tableName(),
      Key: statsKey(scope, activity.userId),
      UpdateExpression:
        "ADD #c :one, distance :d, movingTime :m, elapsedTime :e, elevationGain :g " +
        "SET #s = if_not_exists(#s, :scope)",
      ExpressionAttributeNames: { "#c": "count", "#s": "scope" },
      ExpressionAttributeValues: {
        ":one": 1,
        ":d": activity.distance,
        ":m": activity.movingTime,
        ":e": activity.elapsedTime,
        ":g": activity.elevationGain,
        ":scope": scope,
      },
    },
  }));

  try {
    await ddb.send(
      new TransactWriteCommand({
        TransactItems: [
          {
            Put: {
              TableName: tableName(),
              Item: {
                pk,
                sk,
                gsi1pk: activityGsi1pk(pk),
                gsi1sk: activity.startDate,
                ...activity,
              },
              ConditionExpression: "attribute_not_exists(pk)",
            },
          },
          ...updateStats,
        ],
      }),
    );
    return { created: true };
  } catch (err) {
    if ((err as { name?: string }).name === "TransactionCanceledException") {
      // Likely the condition failed (activity already exists). Skip stats update.
      return { created: false };
    }
    throw err;
  }
}

/** Upsert without touching stats. Used for backfilling stats from existing data. */
export async function putActivityRaw(activity: Activity) {
  const pk = userPk(activity.userId);
  const sk = activitySk(activity.source, activity.externalId);
  await ddb.send(
    new PutCommand({
      TableName: tableName(),
      Item: {
        pk,
        sk,
        gsi1pk: activityGsi1pk(pk),
        gsi1sk: activity.startDate,
        ...activity,
      },
    }),
  );
}

/** Update only the stored display name (e.g. after renaming on Strava). */
export async function renameActivity(
  source: ActivitySource,
  externalId: string,
  name: string,
  userId: string = USER_ID,
) {
  await ddb.send(
    new UpdateCommand({
      TableName: tableName(),
      Key: { pk: userPk(userId), sk: activitySk(source, externalId) },
      UpdateExpression: "SET #n = :n, updatedAt = :now",
      ExpressionAttributeNames: { "#n": "name" },
      ExpressionAttributeValues: {
        ":n": name,
        ":now": new Date().toISOString(),
      },
    }),
  );
}

/**
 * Overwrite a run's stored best efforts. Used by the backfill and by resync,
 * which is how a run that only had splits gains its exact sample-based records.
 */
export async function setActivityBestEfforts(
  source: ActivitySource,
  externalId: string,
  bestEfforts: StoredBest[],
  userId: string = USER_ID,
) {
  await ddb.send(
    new UpdateCommand({
      TableName: tableName(),
      Key: { pk: userPk(userId), sk: activitySk(source, externalId) },
      UpdateExpression: "SET bestEfforts = :b, updatedAt = :now",
      ExpressionAttributeValues: {
        ":b": bestEfforts,
        ":now": new Date().toISOString(),
      },
    }),
  );
}

export async function setActivityThumb(
  source: ActivitySource,
  externalId: string,
  thumb: string,
  userId: string = USER_ID,
) {
  await ddb.send(
    new UpdateCommand({
      TableName: tableName(),
      Key: { pk: userPk(userId), sk: activitySk(source, externalId) },
      UpdateExpression: "SET thumb = :t, updatedAt = :now",
      ExpressionAttributeValues: {
        ":t": thumb,
        ":now": new Date().toISOString(),
      },
    }),
  );
}

/**
 * Overwrite a run's route and its thumbnail. Used by resync, so a route
 * stored wrong (e.g. before a parser fix) can be redrawn from the samples.
 */
export async function setActivityRoute(
  source: ActivitySource,
  externalId: string,
  polyline: string,
  userId: string = USER_ID,
) {
  await ddb.send(
    new UpdateCommand({
      TableName: tableName(),
      Key: { pk: userPk(userId), sk: activitySk(source, externalId) },
      UpdateExpression: "SET polyline = :p, thumb = :t, updatedAt = :now",
      ExpressionAttributeValues: {
        ":p": polyline,
        ":t": routeThumb(polyline),
        ":now": new Date().toISOString(),
      },
    }),
  );
}

export async function getActivity(
  source: ActivitySource,
  externalId: string,
  userId: string = USER_ID,
) {
  const res = await ddb.send(
    new GetCommand({
      TableName: tableName(),
      Key: {
        pk: userPk(userId),
        sk: activitySk(source, externalId),
      },
    }),
  );
  return res.Item as Activity | undefined;
}

export async function findActivitiesOnDate(
  date: string,
  userId: string = USER_ID,
): Promise<Activity[]> {
  const res = await ddb.send(
    new QueryCommand({
      TableName: tableName(),
      IndexName: "gsi1",
      KeyConditionExpression:
        "gsi1pk = :pk AND begins_with(gsi1sk, :date)",
      ExpressionAttributeValues: {
        ":pk": activityGsi1pk(userPk(userId)),
        ":date": date,
      },
    }),
  );
  return (res.Items ?? []) as Activity[];
}

/**
 * Atomically delete activity and decrement rollup stats. If the activity does
 * not exist, the delete is a no-op and stats are NOT decremented.
 */
export async function deleteActivity(
  source: ActivitySource,
  externalId: string,
  userId: string = USER_ID,
): Promise<{ deleted: boolean }> {
  const existing = await getActivity(source, externalId, userId);
  if (!existing) return { deleted: false };
  const pk = userPk(userId);
  const sk = activitySk(source, externalId);
  const scopes = scopesForDate(existing.startDate);

  const updateStats = scopes.map((scope) => ({
    Update: {
      TableName: tableName(),
      Key: statsKey(scope, userId),
      UpdateExpression:
        "ADD #c :negOne, distance :negD, movingTime :negM, elapsedTime :negE, elevationGain :negG",
      ExpressionAttributeNames: { "#c": "count" },
      ExpressionAttributeValues: {
        ":negOne": -1,
        ":negD": -existing.distance,
        ":negM": -existing.movingTime,
        ":negE": -existing.elapsedTime,
        ":negG": -existing.elevationGain,
      },
    },
  }));

  try {
    await ddb.send(
      new TransactWriteCommand({
        TransactItems: [
          {
            Delete: {
              TableName: tableName(),
              Key: { pk, sk },
              ConditionExpression: "attribute_exists(pk)",
            },
          },
          ...updateStats,
        ],
      }),
    );
    return { deleted: true };
  } catch (err) {
    if ((err as { name?: string }).name === "TransactionCanceledException") {
      return { deleted: false };
    }
    throw err;
  }
}

// Summary view of an activity: everything except the heavy `polyline` and
// `splits` fields. Listing endpoints (and the MCP/stats callers) never read
// those, so we project them out at the DynamoDB level — this avoids reading and
// shipping kilobytes per item across potentially hundreds of activities.
const SUMMARY_FIELDS = [
  "source",
  "externalId",
  "userId",
  "startDate",
  "name",
  "sportType",
  "distance",
  "movingTime",
  "elapsedTime",
  "elevationGain",
  "avgSpeed",
  "maxSpeed",
  "avgHr",
  "maxHr",
  "avgCadence",
  "hasHr",
  "indoor",
  // A few dozen points; what the list and calendar draw the route from.
  "thumb",
  // Projected despite the "summary" framing: it's a handful of numbers, and
  // having it here is what lets /records aggregate in one query.
  "bestEfforts",
  "createdAt",
  "updatedAt",
] as const;

const summaryNames = Object.fromEntries(
  SUMMARY_FIELDS.map((f, i) => [`#p${i}`, f]),
);
const summaryProjection = Object.keys(summaryNames).join(", ");

export async function listActivities(opts: {
  userId?: string;
  limit?: number;
  from?: string;
  to?: string;
  /** Include the heavy `polyline` and `splits` fields. Defaults to false. */
  full?: boolean;
} = {}) {
  const userId = opts.userId ?? USER_ID;
  const limit = opts.limit ?? 1000;
  const { from, to } = opts;
  const items: Activity[] = [];
  let lastKey: Record<string, unknown> | undefined;

  const useRange = Boolean(from || to);
  const keyExpr = useRange
    ? from && to
      ? "gsi1pk = :pk AND gsi1sk BETWEEN :from AND :toEnd"
      : from
        ? "gsi1pk = :pk AND gsi1sk >= :from"
        : "gsi1pk = :pk AND gsi1sk <= :toEnd"
    : "gsi1pk = :pk";
  const values: Record<string, string> = {
    ":pk": activityGsi1pk(userPk(userId)),
  };
  if (from) values[":from"] = from;
  if (to) values[":toEnd"] = `${to}T23:59:59.999Z`;

  do {
    const res = await ddb.send(
      new QueryCommand({
        TableName: tableName(),
        IndexName: "gsi1",
        KeyConditionExpression: keyExpr,
        ExpressionAttributeValues: values,
        ScanIndexForward: false,
        ExclusiveStartKey: lastKey,
        ...(opts.full
          ? {}
          : {
              ProjectionExpression: summaryProjection,
              ExpressionAttributeNames: summaryNames,
            }),
      }),
    );
    items.push(...((res.Items ?? []) as Activity[]));
    lastKey = res.LastEvaluatedKey;
    if (items.length >= limit) break;
  } while (lastKey);
  return items.slice(0, limit);
}
