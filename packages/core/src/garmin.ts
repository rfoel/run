import { GetCommand, PutCommand } from "@aws-sdk/lib-dynamodb";
import { createHmac, randomBytes } from "node:crypto";
import { Resource } from "sst";
import type {
  Duration,
  StepKind,
  StepSpec,
  StructuredWorkout,
  WorkoutElement,
} from "./workoutTypes.ts";
import { ddb, tableName } from "./db.ts";
import { exercise } from "./exercises.ts";
import { userPk, USER_ID } from "./user.ts";
import type { PlannedRun } from "./plan.ts";
import { isStrengthActivity, planTitle } from "./plan.ts";

/**
 * Garmin Connect client — login, token persistence and workout creation.
 *
 * Garmin has no official consumer API, so this drives the same unofficial flow
 * the mobile app uses (modelled on florianpasteur/garmin-connect and matin/garth):
 *
 *   1. SSO login (email+password) → a short-lived `ticket`
 *   2. ticket → OAuth1 token   (GET  oauth-service/oauth/preauthorized, OAuth1-signed)
 *   3. OAuth1 → OAuth2 bearer  (POST oauth-service/oauth/exchange/user/2.0)
 *   4. Bearer token authenticates connectapi.garmin.com calls.
 *
 * The email/password (from SST secrets) is only used for step 1 on first login
 * or when the stored OAuth1 token has expired. Day-to-day we refresh the OAuth2
 * bearer from the stored OAuth1 token — no password round-trip.
 *
 * Caveat: this does NOT support two-factor auth. If your account has 2FA the
 * login step fails with a clear error.
 */

const DOMAIN = "garmin.com";
const SSO_ORIGIN = `https://sso.${DOMAIN}`;
const SSO = `${SSO_ORIGIN}/sso`;
const SSO_EMBED = `${SSO_ORIGIN}/sso/embed`;
const SIGNIN_URL = `${SSO}/signin`;
const GC_API = `https://connectapi.${DOMAIN}`;
const OAUTH_URL = `${GC_API}/oauth-service/oauth`;
const GC_MODERN = `https://connect.${DOMAIN}/modern`;

const WORKOUT_URL = (id?: string | number) =>
  id ? `${GC_API}/workout-service/workout/${id}` : `${GC_API}/workout-service/workout`;
const SCHEDULE_WORKOUT_URL = (id: number) =>
  `${GC_API}/workout-service/schedule/${id}`;

// Public OAuth1 consumer credentials extracted from the Garmin Connect Mobile
// app. These are well-known (see matin/garth) and stable for years, so we embed
// them rather than fetch from a third-party S3 bucket at runtime.
const OAUTH_CONSUMER = {
  key: "fc3e99d2-118c-44b8-8ae3-03370dde24c0",
  secret: "E08WAR897WEy2knn7aFBrvegVAf0AFdWBBF",
} as const;

const UA_BROWSER =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 " +
  "(KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36";
const UA_MOBILE = "com.garmin.android.apps.connectmobile";

const CSRF_RE = /name="_csrf"\s+value="(.+?)"/;
const TICKET_RE = /ticket=([^"]+)"/;

/**
 * fetch with backoff on Garmin's rate limiting. Garmin throttles this
 * unofficial flow hard from datacenter IPs (429), and occasionally 503s.
 * Honours Retry-After when present, else exponential backoff. This smooths
 * transient bursts; it cannot defeat a sustained per-IP block (run the push
 * from a residential IP for that).
 */
async function fetchRetry(
  url: string,
  init: RequestInit = {},
  tries = 4,
): Promise<Response> {
  let res!: Response;
  for (let i = 0; i < tries; i++) {
    res = await fetch(url, init);
    if (res.status !== 429 && res.status < 500) return res;
    if (i === tries - 1) break;
    const ra = Number(res.headers.get("retry-after"));
    const waitMs =
      Number.isFinite(ra) && ra > 0 ? ra * 1000 : Math.min(8000, 500 * 2 ** i);
    await new Promise((r) => setTimeout(r, waitMs));
  }
  return res;
}

// --- token types & persistence ---------------------------------------------

export type GarminOauth1 = {
  oauth_token: string;
  oauth_token_secret: string;
  [k: string]: string;
};

export type GarminOauth2 = {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  refresh_token_expires_in: number;
  /** epoch seconds, computed on receipt */
  expires_at: number;
};

export type GarminTokens = {
  oauth1: GarminOauth1;
  oauth2: GarminOauth2;
};

const tokenSk = () => "GARMIN#TOKENS";

export async function saveTokens(
  tokens: GarminTokens,
  userId: string = USER_ID,
) {
  await ddb.send(
    new PutCommand({
      TableName: tableName(),
      Item: { pk: userPk(userId), sk: tokenSk(), ...tokens },
    }),
  );
}

export async function loadTokens(
  userId: string = USER_ID,
): Promise<GarminTokens | undefined> {
  const res = await ddb.send(
    new GetCommand({
      TableName: tableName(),
      Key: { pk: userPk(userId), sk: tokenSk() },
    }),
  );
  if (!res.Item) return undefined;
  const { oauth1, oauth2 } = res.Item as GarminTokens;
  return oauth1 && oauth2 ? { oauth1, oauth2 } : undefined;
}

// --- OAuth1 signing ----------------------------------------------------------

// RFC-3986 percent-encoding (stricter than encodeURIComponent).
function pct(s: string): string {
  return encodeURIComponent(s).replace(
    /[!*'()]/g,
    (c) => "%" + c.charCodeAt(0).toString(16).toUpperCase(),
  );
}

/**
 * Produce the signed `oauth_*` parameters for a request. `query` holds any
 * request query params that must be folded into the signature base. `token`
 * is the OAuth1 token (omitted for the preauthorized step that mints one).
 */
function signOauth1(
  method: string,
  baseUrl: string,
  query: Record<string, string> = {},
  token?: { key: string; secret: string },
): Record<string, string> {
  const oauth: Record<string, string> = {
    oauth_consumer_key: OAUTH_CONSUMER.key,
    oauth_nonce: randomBytes(16).toString("hex"),
    oauth_signature_method: "HMAC-SHA1",
    oauth_timestamp: Math.floor(Date.now() / 1000).toString(),
    oauth_version: "1.0",
  };
  if (token) oauth.oauth_token = token.key;

  const all = { ...query, ...oauth };
  const paramString = Object.keys(all)
    .sort()
    .map((k) => `${pct(k)}=${pct(all[k] ?? "")}`)
    .join("&");
  const base = [method.toUpperCase(), pct(baseUrl), pct(paramString)].join("&");
  const signingKey = `${pct(OAUTH_CONSUMER.secret)}&${pct(token?.secret ?? "")}`;
  oauth.oauth_signature = createHmac("sha1", signingKey)
    .update(base)
    .digest("base64");
  return oauth;
}

function authHeader(oauth: Record<string, string>): string {
  return (
    "OAuth " +
    Object.keys(oauth)
      .map((k) => `${pct(k)}="${pct(oauth[k] ?? "")}"`)
      .join(", ")
  );
}

// --- cookie jar (native fetch has none) -------------------------------------

class CookieJar {
  private jar = new Map<string, string>();
  store(res: Response) {
    // getSetCookie is available on undici's Headers (Node 18.14+).
    const cookies = (res.headers as Headers & { getSetCookie?: () => string[] })
      .getSetCookie?.();
    for (const c of cookies ?? []) {
      const pair = c.split(";")[0] ?? "";
      const eq = pair.indexOf("=");
      if (eq <= 0) continue;
      this.jar.set(pair.slice(0, eq).trim(), pair.slice(eq + 1).trim());
    }
  }
  header(): string {
    return [...this.jar].map(([k, v]) => `${k}=${v}`).join("; ");
  }
}

// --- login flow --------------------------------------------------------------

async function getLoginTicket(
  jar: CookieJar,
  email: string,
  password: string,
): Promise<string> {
  // Step 1: hit the embed page to seed SSO cookies.
  const step1 = new URLSearchParams({
    clientId: "GarminConnect",
    locale: "en",
    service: GC_MODERN,
  });
  const r1 = await fetchRetry(`${SSO_EMBED}?${step1}`, {
    headers: { "User-Agent": UA_BROWSER },
  });
  jar.store(r1);

  // Step 2: fetch the signin widget to read the CSRF token.
  const step2 = new URLSearchParams({
    id: "gauth-widget",
    embedWidget: "true",
    locale: "en",
    gauthHost: SSO_EMBED,
  });
  const r2 = await fetchRetry(`${SIGNIN_URL}?${step2}`, {
    headers: { "User-Agent": UA_BROWSER, Cookie: jar.header() },
  });
  jar.store(r2);
  const html2 = await r2.text();
  const csrf = CSRF_RE.exec(html2)?.[1];
  if (!csrf) throw new Error("Garmin login: CSRF token not found");

  // Step 3: post credentials, parse the ticket out of the response HTML.
  const step3 = new URLSearchParams({
    id: "gauth-widget",
    embedWidget: "true",
    clientId: "GarminConnect",
    locale: "en",
    gauthHost: SSO_EMBED,
    service: SSO_EMBED,
    source: SSO_EMBED,
    redirectAfterAccountLoginUrl: SSO_EMBED,
    redirectAfterAccountCreationUrl: SSO_EMBED,
  });
  const form = new URLSearchParams({
    username: email,
    password,
    embed: "true",
    _csrf: csrf,
  });
  const r3 = await fetchRetry(`${SIGNIN_URL}?${step3}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
      Origin: SSO_ORIGIN,
      Referer: `${SIGNIN_URL}?${step2}`,
      "User-Agent": UA_BROWSER,
      Cookie: jar.header(),
    },
    body: form,
  });
  jar.store(r3);
  const html3 = await r3.text();

  if (/account is locked/i.test(html3)) {
    throw new Error(
      "Garmin login failed: account locked — sign in on the website to unlock.",
    );
  }
  const ticket = TICKET_RE.exec(html3)?.[1];
  if (!ticket) {
    throw new Error(
      "Garmin login failed: no ticket (wrong email/password, or 2FA is enabled — 2FA is not supported).",
    );
  }
  return ticket;
}

async function getOauth1Token(ticket: string): Promise<GarminOauth1> {
  const base = `${OAUTH_URL}/preauthorized`;
  const query = {
    ticket,
    "login-url": SSO_EMBED,
    "accepts-mfa-tokens": "true",
  };
  const oauth = signOauth1("GET", base, query, undefined);
  const url = `${base}?${new URLSearchParams(query)}`;
  const res = await fetchRetry(url, {
    headers: { Authorization: authHeader(oauth), "User-Agent": UA_MOBILE },
  });
  if (!res.ok) {
    throw new Error(`Garmin OAuth1 request failed: ${res.status}`);
  }
  const parsed = Object.fromEntries(
    new URLSearchParams(await res.text()),
  ) as GarminOauth1;
  if (!parsed.oauth_token || !parsed.oauth_token_secret) {
    throw new Error("Garmin OAuth1 response missing token");
  }
  return parsed;
}

async function exchange(oauth1: GarminOauth1): Promise<GarminOauth2> {
  const base = `${OAUTH_URL}/exchange/user/2.0`;
  const oauth = signOauth1("POST", base, {}, {
    key: oauth1.oauth_token,
    secret: oauth1.oauth_token_secret,
  });
  const url = `${base}?${new URLSearchParams(oauth)}`;
  const res = await fetchRetry(url, {
    method: "POST",
    headers: {
      "User-Agent": UA_MOBILE,
      "Content-Type": "application/x-www-form-urlencoded",
    },
  });
  if (!res.ok) {
    throw new Error(`Garmin OAuth2 exchange failed: ${res.status}`);
  }
  const json = (await res.json()) as Omit<GarminOauth2, "expires_at">;
  return { ...json, expires_at: Math.floor(Date.now() / 1000) + json.expires_in };
}

/** Full login from credentials. Returns fresh tokens (does not persist). */
export async function login(
  email: string,
  password: string,
): Promise<GarminTokens> {
  const jar = new CookieJar();
  const ticket = await getLoginTicket(jar, email, password);
  const oauth1 = await getOauth1Token(ticket);
  const oauth2 = await exchange(oauth1);
  return { oauth1, oauth2 };
}

/**
 * Return a valid OAuth2 bearer token, refreshing or re-logging in as needed,
 * and persisting whatever changed. Credentials come from SST secrets.
 */
export async function getValidAccessToken(
  userId: string = USER_ID,
): Promise<string> {
  const now = Math.floor(Date.now() / 1000);
  const tokens = await loadTokens(userId);

  if (tokens && tokens.oauth2.expires_at - 60 > now) {
    return tokens.oauth2.access_token;
  }

  // OAuth2 expired but OAuth1 still good → cheap refresh, no password.
  if (tokens) {
    try {
      const oauth2 = await exchange(tokens.oauth1);
      await saveTokens({ oauth1: tokens.oauth1, oauth2 }, userId);
      return oauth2.access_token;
    } catch {
      // OAuth1 likely expired too — fall through to full login.
    }
  }

  const fresh = await login(
    Resource.GarminEmail.value,
    Resource.GarminPassword.value,
  );
  await saveTokens(fresh, userId);
  return fresh.oauth2.access_token;
}

async function garminFetch<T>(
  url: string,
  accessToken: string,
  init: RequestInit = {},
): Promise<T> {
  const res = await fetchRetry(url, {
    ...init,
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
      "User-Agent": UA_MOBILE,
      ...init.headers,
    },
  });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`Garmin ${url} -> ${res.status} ${body}`);
  }
  // Some endpoints (DELETE, schedule) reply with an empty body — don't choke.
  const text = await res.text();
  return (text ? JSON.parse(text) : undefined) as T;
}

/** GET a connectapi path (e.g. "/hrv-service/hrv/2026-10-12") as JSON. */
export function garminGet<T>(path: string, accessToken: string): Promise<T> {
  return garminFetch<T>(`${GC_API}${path}`, accessToken);
}

// --- training & wellness metrics ---------------------------------------------
//
// What the watch itself concluded about fitness and recovery. Every field is
// optional: each endpoint is fetched independently, and nights without the
// watch on simply leave sleep/HRV empty.

export type GarminTrainingSnapshot = {
  date: string;
  vo2max?: number;
  /** e.g. "PRODUCTIVE", "MAINTAINING", "UNPRODUCTIVE", "DETRAINING", "PEAKING", "OVERREACHING". */
  trainingStatus?: string;
  load?: {
    /** Garmin's 7-day acute load and 28-day chronic load. */
    acute?: number;
    chronic?: number;
    chronicMin?: number;
    chronicMax?: number;
    ratio?: number;
    /** e.g. "LOW", "OPTIMAL", "HIGH", "VERY_HIGH". */
    status?: string;
  };
  /** Last 4 weeks of load by type vs. Garmin's target ranges. */
  loadBalance?: {
    aerobicLow?: number;
    aerobicLowTarget?: [number, number];
    aerobicHigh?: number;
    aerobicHighTarget?: [number, number];
    anaerobic?: number;
    anaerobicTarget?: [number, number];
    /** e.g. "BALANCED", "ANAEROBIC_SHORTAGE", "AEROBIC_HIGH_SHORTAGE". */
    feedback?: string;
  };
  readiness?: {
    score?: number;
    level?: string;
    feedback?: string;
    recoveryHours?: number;
  };
  /** Predicted race times, seconds. */
  racePredictions?: {
    fiveK?: number;
    tenK?: number;
    half?: number;
    marathon?: number;
  };
  /** The heart-rate zones configured on the watch. */
  hrZones?: {
    method?: string;
    restingHr?: number;
    lactateThresholdHr?: number;
    maxHr?: number;
    /** Lower bound of zones 1–5, bpm. */
    floors: number[];
  };
  sleep?: { seconds?: number; score?: number; needMinutes?: number };
  hrv?: { lastNightAvg?: number; weeklyAvg?: number; status?: string };
  restingHr?: number;
  /** Endpoints that failed, so callers can tell "no data" from "not fetched". */
  unavailable: string[];
};

type Obj = Record<string, any>;

let cachedDisplayName: string | undefined;

async function displayName(token: string): Promise<string> {
  if (!cachedDisplayName) {
    const profile = await garminGet<{ displayName: string }>(
      "/userprofile-service/socialProfile",
      token,
    );
    cachedDisplayName = profile.displayName;
  }
  return cachedDisplayName;
}

const num = (v: unknown): number | undefined =>
  typeof v === "number" && Number.isFinite(v) ? v : undefined;

/** "PRODUCTIVE_7" → "PRODUCTIVE". */
const phrase = (v: unknown): string | undefined =>
  typeof v === "string" ? v.replace(/_\d+$/, "") : undefined;

/** The entry for the primary device in Garmin's per-device maps. */
function primary(map: unknown): Obj | undefined {
  if (!map || typeof map !== "object") return undefined;
  const entries = Object.values(map as Obj) as Obj[];
  return entries.find((e) => e?.primaryTrainingDevice) ?? entries[0];
}

export async function fetchTrainingSnapshot(
  date: string,
  token: string,
): Promise<GarminTrainingSnapshot> {
  const out: GarminTrainingSnapshot = { date, unavailable: [] };
  const name = await displayName(token).catch(() => undefined);

  const get = async (label: string, path: string | undefined) => {
    if (!path) {
      out.unavailable.push(label);
      return undefined;
    }
    try {
      return await garminGet<Obj | Obj[] | undefined>(path, token);
    } catch {
      out.unavailable.push(label);
      return undefined;
    }
  };

  const [status, readiness, predictions, zones, sleep, hrv, summary] =
    await Promise.all([
      get("trainingStatus", `/metrics-service/metrics/trainingstatus/aggregated/${date}`),
      get("readiness", `/metrics-service/metrics/trainingreadiness/${date}`),
      get("racePredictions", name && `/metrics-service/metrics/racepredictions/latest/${name}`),
      get("hrZones", "/biometric-service/heartRateZones"),
      get("sleep", name && `/wellness-service/wellness/dailySleepData/${name}?date=${date}&nonSleepBufferMinutes=60`),
      get("hrv", `/hrv-service/hrv/${date}`),
      get("dailySummary", name && `/usersummary-service/usersummary/daily/${name}?calendarDate=${date}`),
    ]);

  const st = status as Obj | undefined;
  out.vo2max = num(st?.mostRecentVO2Max?.generic?.vo2MaxPreciseValue);
  const ts = primary(st?.mostRecentTrainingStatus?.latestTrainingStatusData);
  if (ts) {
    out.trainingStatus = phrase(ts.trainingStatusFeedbackPhrase);
    const acwr = ts.acuteTrainingLoadDTO as Obj | undefined;
    if (acwr) {
      out.load = {
        acute: num(acwr.dailyTrainingLoadAcute),
        chronic: num(acwr.dailyTrainingLoadChronic),
        chronicMin: num(acwr.minTrainingLoadChronic),
        chronicMax: num(acwr.maxTrainingLoadChronic),
        ratio: num(acwr.dailyAcuteChronicWorkloadRatio),
        status: typeof acwr.acwrStatus === "string" ? acwr.acwrStatus : undefined,
      };
    }
  }
  const lb = primary(st?.mostRecentTrainingLoadBalance?.metricsTrainingLoadBalanceDTOMap);
  if (lb) {
    const range = (lo: unknown, hi: unknown): [number, number] | undefined => {
      const a = num(lo);
      const b = num(hi);
      return a != null && b != null ? [a, b] : undefined;
    };
    out.loadBalance = {
      aerobicLow: num(lb.monthlyLoadAerobicLow),
      aerobicLowTarget: range(lb.monthlyLoadAerobicLowTargetMin, lb.monthlyLoadAerobicLowTargetMax),
      aerobicHigh: num(lb.monthlyLoadAerobicHigh),
      aerobicHighTarget: range(lb.monthlyLoadAerobicHighTargetMin, lb.monthlyLoadAerobicHighTargetMax),
      anaerobic: num(lb.monthlyLoadAnaerobic),
      anaerobicTarget: range(lb.monthlyLoadAnaerobicTargetMin, lb.monthlyLoadAnaerobicTargetMax),
      feedback: phrase(lb.trainingBalanceFeedbackPhrase),
    };
  }

  const rd = Array.isArray(readiness) ? (readiness[0] as Obj | undefined) : undefined;
  if (rd) {
    const recoveryMin = num(rd.recoveryTime);
    out.readiness = {
      score: num(rd.score),
      level: typeof rd.level === "string" ? rd.level : undefined,
      feedback: typeof rd.feedbackShort === "string" ? rd.feedbackShort : undefined,
      recoveryHours: recoveryMin != null ? Math.round(recoveryMin / 60) : undefined,
    };
  }

  const pr = predictions as Obj | undefined;
  if (pr) {
    out.racePredictions = {
      fiveK: num(pr.time5K),
      tenK: num(pr.time10K),
      half: num(pr.timeHalfMarathon),
      marathon: num(pr.timeMarathon),
    };
  }

  const zs = Array.isArray(zones)
    ? ((zones as Obj[]).find((z) => z.sport === "RUNNING") ??
      (zones as Obj[]).find((z) => z.sport === "DEFAULT"))
    : undefined;
  if (zs) {
    const floors = [1, 2, 3, 4, 5]
      .map((n) => num(zs[`zone${n}Floor`]))
      .filter((v): v is number => v != null);
    if (floors.length === 5) {
      out.hrZones = {
        method: typeof zs.trainingMethod === "string" ? zs.trainingMethod : undefined,
        restingHr: num(zs.restingHeartRateUsed),
        lactateThresholdHr: num(zs.lactateThresholdHeartRateUsed),
        maxHr: num(zs.maxHeartRateUsed),
        floors,
      };
    }
  }

  const sl = (sleep as Obj | undefined)?.dailySleepDTO as Obj | undefined;
  if (sl) {
    const seconds = num(sl.sleepTimeSeconds);
    const score = num(sl.sleepScores?.overall?.value);
    const needMinutes = num(sl.sleepNeed?.actual);
    if (seconds != null || score != null || needMinutes != null) {
      out.sleep = { seconds, score, needMinutes };
    }
  }

  const hs = (hrv as Obj | undefined)?.hrvSummary as Obj | undefined;
  if (hs) {
    out.hrv = {
      lastNightAvg: num(hs.lastNightAvg),
      weeklyAvg: num(hs.weeklyAvg),
      status: typeof hs.status === "string" ? hs.status : undefined,
    };
  }

  out.restingHr = num((summary as Obj | undefined)?.restingHeartRate);
  return out;
}

export type {
  Duration,
  StepKind,
  StepSpec,
  StructuredWorkout,
  WorkoutElement,
} from "./workoutTypes.ts";

// --- workout building --------------------------------------------------------

type Json = Record<string, unknown>;

const RUNNING_SPORT = {
  sportTypeId: 1,
  sportTypeKey: "running",
  displayOrder: 1,
};

const STRENGTH_SPORT = {
  sportTypeId: 5,
  sportTypeKey: "strength_training",
  displayOrder: 5,
};

// Step types as Garmin keys/ids.
const STEP_TYPE = {
  warmup: { stepTypeId: 1, stepTypeKey: "warmup", displayOrder: 1 },
  cooldown: { stepTypeId: 2, stepTypeKey: "cooldown", displayOrder: 2 },
  run: { stepTypeId: 3, stepTypeKey: "interval", displayOrder: 3 },
  recovery: { stepTypeId: 4, stepTypeKey: "recovery", displayOrder: 4 },
  rest: { stepTypeId: 5, stepTypeKey: "rest", displayOrder: 5 },
  // A strength set is an "interval" step carrying the exercise.
  exercise: { stepTypeId: 3, stepTypeKey: "interval", displayOrder: 3 },
} as const satisfies Record<StepKind, Json>;



function endCondition(d: Duration): Json {
  switch (d.kind) {
    case "time":
      return {
        endCondition: {
          conditionTypeId: 2,
          conditionTypeKey: "time",
          displayOrder: 1,
          displayable: true,
        },
        endConditionValue: d.seconds,
        preferredEndConditionUnit: null,
      };
    case "distance":
      return {
        endCondition: {
          conditionTypeId: 3,
          conditionTypeKey: "distance",
          displayOrder: 3,
          displayable: true,
        },
        endConditionValue: d.meters,
        preferredEndConditionUnit: { unitKey: "kilometer" },
      };
    case "reps":
      return {
        endCondition: {
          conditionTypeId: 10,
          conditionTypeKey: "reps",
          displayOrder: 10,
          displayable: true,
        },
        endConditionValue: d.reps,
        preferredEndConditionUnit: null,
      };
    case "lap":
      return {
        endCondition: {
          conditionTypeId: 1,
          conditionTypeKey: "lap.button",
          displayOrder: 1,
          displayable: true,
        },
        endConditionValue: null,
        preferredEndConditionUnit: null,
      };
  }
}

/**
 * Pace target from a sec/km pace plus a ± margin (also sec/km). Garmin stores
 * the target as a speed *range* in metres/second.
 */
function paceTarget(secPerKm: number, marginSecPerKm: number): Json {
  const slower = secPerKm + marginSecPerKm; // bigger pace = slower = lower m/s
  const faster = secPerKm - marginSecPerKm;
  return {
    targetType: {
      workoutTargetTypeId: 6,
      workoutTargetTypeKey: "pace.zone",
      displayOrder: 6,
    },
    targetValueOne: 1000 / slower, // slowest speed (m/s)
    targetValueTwo: 1000 / faster, // fastest speed (m/s)
    targetValueUnit: null,
  };
}

/**
 * Pace target from an explicit band (faster + slower bound, both sec/km). Used
 * when the prescription gives a range like "4:30–4:45/km" directly, so we don't
 * widen it with a margin the way {@link paceTarget} does for a single pace.
 */
function paceTargetRange(fasterSecPerKm: number, slowerSecPerKm: number): Json {
  // Guard against a swapped band: faster must be the smaller sec/km.
  const fast = Math.min(fasterSecPerKm, slowerSecPerKm);
  const slow = Math.max(fasterSecPerKm, slowerSecPerKm);
  return {
    targetType: {
      workoutTargetTypeId: 6,
      workoutTargetTypeKey: "pace.zone",
      displayOrder: 6,
    },
    targetValueOne: 1000 / slow, // slowest speed (m/s)
    targetValueTwo: 1000 / fast, // fastest speed (m/s)
    targetValueUnit: null,
  };
}

/**
 * Heart-rate target: one of the watch's own zones (1–5), or an explicit bpm
 * band. Garmin uses the same target type for both; `zoneNumber` picks a zone,
 * while targetValueOne/Two carry a custom band.
 */
function hrTarget(
  zone: number | undefined,
  lowBpm: number | undefined,
  highBpm: number | undefined,
): Json {
  const targetType = {
    workoutTargetTypeId: 4,
    workoutTargetTypeKey: "heart.rate.zone",
    displayOrder: 4,
  };
  if (lowBpm && highBpm) {
    return {
      targetType,
      targetValueOne: Math.min(lowBpm, highBpm),
      targetValueTwo: Math.max(lowBpm, highBpm),
      targetValueUnit: null,
      zoneNumber: null,
    };
  }
  return {
    targetType,
    targetValueOne: null,
    targetValueTwo: null,
    targetValueUnit: null,
    zoneNumber: zone,
  };
}

const NO_TARGET: Json = {
  targetType: {
    workoutTargetTypeId: 1,
    workoutTargetTypeKey: "no.target",
    displayOrder: 1,
  },
};

export type WorkoutStep = {
  kind: StepKind;
  duration: Duration;
  target?: Json;
  notes?: string;
};

function buildStep(step: WorkoutStep, order: number): Json {
  return {
    type: "ExecutableStepDTO",
    stepId: order,
    stepOrder: order,
    stepType: STEP_TYPE[step.kind],
    childStepId: null,
    description: step.notes ?? null,
    ...endCondition(step.duration),
    ...(step.target ?? NO_TARGET),
  };
}

export type WorkoutInput = {
  name: string;
  description?: string;
  steps: WorkoutStep[];
};

/** Build the IWorkoutDetail payload Garmin's workout-service expects. */
export function buildWorkout(input: WorkoutInput): Json {
  return {
    sportType: RUNNING_SPORT,
    subSportType: null,
    workoutName: input.name,
    description: input.description ?? null,
    estimatedDistanceUnit: { unitKey: null },
    avgTrainingSpeed: null,
    estimatedDurationInSecs: 0,
    estimatedDistanceInMeters: 0,
    estimateType: null,
    isWheelchair: false,
    workoutSegments: [
      {
        segmentOrder: 1,
        sportType: RUNNING_SPORT,
        workoutSteps: input.steps.map((s, i) => buildStep(s, i + 1)),
      },
    ],
  };
}

// --- structured workouts -----------------------------------------------------
//
// A richer model than WorkoutInput: a flat sequence of *elements*, where each
// element is either a single step or a repeat block (Garmin "5x …"). This is
// what the LLM interpreter emits from a plan's free-text prescription, and what
// gets cached on the PlannedRun. Pace can be given as an explicit band
// (paceFastSec/paceSlowSec, sec/km) or a single center pace (paceTargetSec).



function specTarget(s: StepSpec, margin: number): Json {
  if (
    s.paceFastSec &&
    s.paceFastSec > 0 &&
    s.paceSlowSec &&
    s.paceSlowSec > 0
  ) {
    return paceTargetRange(s.paceFastSec, s.paceSlowSec);
  }
  if (s.paceTargetSec && s.paceTargetSec > 0) {
    return paceTarget(s.paceTargetSec, margin);
  }
  if ((s.hrLowBpm && s.hrHighBpm) || (s.hrZone && s.hrZone >= 1 && s.hrZone <= 5)) {
    return hrTarget(s.hrZone, s.hrLowBpm, s.hrHighBpm);
  }
  return NO_TARGET;
}

/**
 * Build the Garmin IWorkoutDetail payload from a structured workout, emitting
 * RepeatGroupDTO blocks so reps render as "5x …" on the watch. stepId/stepOrder
 * are a single running counter across the whole workout (the repeat group itself
 * consumes one); each repeat block gets a distinct childStepId that its nested
 * steps share. `paceMargin` widens a single center pace (sec/km).
 */
export function buildStructuredWorkout(
  w: StructuredWorkout,
  opts: { paceMargin?: number } = {},
): Json {
  const margin = opts.paceMargin ?? 8;
  let stepId = 0;
  let groupId = 0;

  const sport = w.sport === "strength" ? STRENGTH_SPORT : RUNNING_SPORT;

  const executable = (s: StepSpec, childStepId: number | null): Json => {
    stepId++;
    const ex = exercise(s.exercise);
    return {
      type: "ExecutableStepDTO",
      stepId,
      stepOrder: stepId,
      stepType: STEP_TYPE[s.kind],
      childStepId,
      // Without a cue from the coach, how to do the move: workouts pushed
      // through the API get no exercise animations on the watch.
      description: s.notes ?? ex?.how ?? null,
      ...endCondition(s.duration),
      ...specTarget(s, margin),
      // The watch names the move and counts its reps from these.
      ...(ex ? { category: ex.category, exerciseName: ex.name } : {}),
    };
  };

  const steps: Json[] = [];
  for (const el of w.elements) {
    if (el.repeat && el.repeat > 1 && el.steps && el.steps.length > 0) {
      stepId++;
      const repeatStepId = stepId;
      groupId++;
      const childStepId = groupId;
      const children = el.steps.map((s) => executable(s, childStepId));
      // "5x1000m com 2min de trote" means rest *between* reps, so drop the
      // trailing recovery/rest after the final rep when the block ends on one.
      const last = el.steps[el.steps.length - 1];
      const skipLastRestStep =
        last?.kind === "recovery" || last?.kind === "rest";
      steps.push({
        type: "RepeatGroupDTO",
        stepId: repeatStepId,
        stepOrder: repeatStepId,
        stepType: { stepTypeId: 6, stepTypeKey: "repeat", displayOrder: 6 },
        childStepId,
        numberOfIterations: el.repeat,
        smartRepeat: false,
        skipLastRestStep,
        endCondition: {
          conditionTypeId: 7,
          conditionTypeKey: "iterations",
          displayOrder: 7,
          displayable: false,
        },
        endConditionValue: el.repeat,
        preferredEndConditionUnit: null,
        workoutSteps: children,
      });
    } else if (el.kind && el.duration) {
      steps.push(executable(el as StepSpec, null));
    }
    // Elements that are neither a valid repeat nor a valid step are skipped.
  }

  return {
    sportType: sport,
    subSportType: null,
    workoutName: w.name,
    description: w.description ?? null,
    estimatedDistanceUnit: { unitKey: null },
    avgTrainingSpeed: null,
    estimatedDurationInSecs: 0,
    estimatedDistanceInMeters: 0,
    estimateType: null,
    isWheelchair: false,
    workoutSegments: [
      {
        segmentOrder: 1,
        sportType: sport,
        workoutSteps: steps,
      },
    ],
  };
}

/**
 * Map one of this app's PlannedRun rows to a Garmin running workout.
 *
 * The base plan model is a single prescribed run (no structured reps), so we
 * emit a single run step: ended by distance if set, else by time, else
 * lap-button. A pace target is attached when the plan carries one. `paceMargin`
 * widens the pace band (sec/km) so the watch alert isn't impossibly tight.
 *
 * This is the fallback path; structured interval workouts are built from a
 * {@link StructuredWorkout} via {@link buildStructuredWorkout} instead.
 */
export function planToWorkout(
  plan: PlannedRun,
  opts: { paceMargin?: number } = {},
): WorkoutInput {
  const margin = opts.paceMargin ?? 8;
  let duration: Duration;
  if (plan.distance && plan.distance > 0) {
    duration = { kind: "distance", meters: plan.distance };
  } else if (plan.durationSec && plan.durationSec > 0) {
    duration = { kind: "time", seconds: plan.durationSec };
  } else {
    duration = { kind: "lap" };
  }
  const target =
    plan.paceTargetSec && plan.paceTargetSec > 0
      ? paceTarget(plan.paceTargetSec, margin)
      : undefined;
  return {
    name: planTitle(plan),
    description: plan.notes,
    steps: [{ kind: "run", duration, target, notes: plan.notes }],
  };
}

// --- workout API -------------------------------------------------------------

export type CreatedWorkout = { workoutId: number; workoutName: string };

/**
 * Normalise the three accepted forms into the raw Garmin payload:
 *   - StructuredWorkout (has `elements`) -> buildStructuredWorkout
 *   - WorkoutInput (has `steps`)         -> buildWorkout
 *   - already-built Json                 -> passed through
 */
function toWorkoutPayload(
  workout: WorkoutInput | StructuredWorkout | Json,
): Json {
  if ("elements" in workout)
    return buildStructuredWorkout(workout as StructuredWorkout);
  if ("steps" in workout) return buildWorkout(workout as WorkoutInput);
  return workout as Json;
}

export async function createWorkout(
  workout: WorkoutInput | StructuredWorkout | Json,
  accessToken: string,
): Promise<CreatedWorkout> {
  return garminFetch<CreatedWorkout>(WORKOUT_URL(), accessToken, {
    method: "POST",
    body: JSON.stringify(toWorkoutPayload(workout)),
  });
}

/**
 * Overwrite an existing workout in place (PUT), keeping its id and any calendar
 * schedule. Used to re-sync the name/steps after the plan's title changes.
 */
export async function updateWorkout(
  workoutId: number,
  workout: WorkoutInput | StructuredWorkout | Json,
  accessToken: string,
): Promise<CreatedWorkout> {
  const payload = toWorkoutPayload(workout);
  const res = await garminFetch<CreatedWorkout | undefined>(
    WORKOUT_URL(workoutId),
    accessToken,
    {
      method: "PUT",
      body: JSON.stringify({ ...payload, workoutId }),
    },
  );
  // A successful PUT replies 204 with no body — synthesise a result from what
  // we sent so callers always get a usable { workoutId, workoutName }.
  return res ?? { workoutId, workoutName: String(payload.workoutName ?? "") };
}

/** Fetch a workout's full detail payload (used to inspect what Garmin stored). */
export async function getWorkout(
  workoutId: number,
  accessToken: string,
): Promise<Json> {
  return garminFetch<Json>(WORKOUT_URL(workoutId), accessToken, {
    method: "GET",
  });
}

/** Delete a workout (and any calendar schedule for it). */
export async function deleteWorkout(
  workoutId: number,
  accessToken: string,
): Promise<unknown> {
  return garminFetch(WORKOUT_URL(workoutId), accessToken, {
    method: "DELETE",
  });
}

/** Schedule an existing workout onto a calendar date (YYYY-MM-DD). */
export async function scheduleWorkout(
  workoutId: number,
  date: string,
  accessToken: string,
): Promise<unknown> {
  return garminFetch(SCHEDULE_WORKOUT_URL(workoutId), accessToken, {
    method: "POST",
    body: JSON.stringify({ date }),
  });
}

// --- activity reads ----------------------------------------------------------
//
// Garmin has no push/webhook on this unofficial API, so activities are pulled:
// list recent activities, then fetch per-activity sample streams for the ones
// we don't have yet. Endpoints mirror what Garmin Connect Mobile calls.

const ACTIVITYLIST_URL = (start: number, limit: number) =>
  `${GC_API}/activitylist-service/activities/search/activities?start=${start}&limit=${limit}`;
const ACTIVITY_DETAILS_URL = (id: number | string, maxChart: number) =>
  `${GC_API}/activity-service/activity/${id}/details?maxChartSize=${maxChart}&maxPolylineSize=${maxChart}`;

/**
 * Activity summary as returned by the list endpoint. Only the fields we consume
 * are typed; the payload carries many more. Times are Garmin's naive strings
 * (`"2024-06-01 09:30:00"`), distance/speed in metric base units (m, m/s).
 */
export type GarminActivitySummary = {
  activityId: number;
  activityName: string | null;
  activityType: { typeKey: string };
  startTimeGMT: string; // "YYYY-MM-DD HH:mm:ss" in UTC, no zone suffix
  startTimeLocal: string;
  distance: number; // meters
  duration: number; // elapsed seconds
  movingDuration: number | null;
  elapsedDuration: number | null;
  elevationGain: number | null;
  averageSpeed: number | null; // m/s
  maxSpeed: number | null;
  averageHR: number | null;
  maxHR: number | null;
  averageRunningCadenceInStepsPerMinute: number | null;
  hasPolyline?: boolean;
};

export type GarminActivityDetails = {
  activityId: number;
  metricDescriptors: { metricsIndex: number; key: string }[];
  activityDetailMetrics: { metrics: (number | null)[] }[];
};

/** List activities newest-first. `start` is an offset for paging. */
export async function fetchActivities(
  accessToken: string,
  opts: { start?: number; limit?: number } = {},
): Promise<GarminActivitySummary[]> {
  const start = opts.start ?? 0;
  const limit = opts.limit ?? 20;
  return garminFetch<GarminActivitySummary[]>(
    ACTIVITYLIST_URL(start, limit),
    accessToken,
    { method: "GET" },
  );
}

// ---- Activity extras (full DTO, laps, zones, weather) ----------------------
// Everything else Garmin computed for a run beyond the sample streams: watch
// laps with the structured-workout step they executed, athlete-entered
// RPE/feel, training effect/load, running dynamics, HR/power zone times and
// the weather at start. Only the fields we consume are typed.

export type GarminActivityFull = {
  activityId: number;
  metadataDTO?: { associatedWorkoutId: number | null };
  summaryDTO?: {
    averagePower?: number | null;
    maxPower?: number | null;
    normalizedPower?: number | null;
    averageRunCadence?: number | null;
    maxRunCadence?: number | null;
    groundContactTime?: number | null;
    strideLength?: number | null; // cm
    verticalOscillation?: number | null; // cm
    verticalRatio?: number | null;
    trainingEffect?: number | null; // aerobic
    anaerobicTrainingEffect?: number | null;
    trainingEffectLabel?: string | null;
    activityTrainingLoad?: number | null;
    calories?: number | null;
    moderateIntensityMinutes?: number | null;
    vigorousIntensityMinutes?: number | null;
    directWorkoutRpe?: number | null; // 0-100 (athlete-entered, RPE x10)
    directWorkoutFeel?: number | null; // 0-100 (athlete-entered)
    directWorkoutComplianceScore?: number | null; // 0-100
    differenceBodyBattery?: number | null;
    avgGradeAdjustedSpeed?: number | null; // m/s
  };
};

export type GarminLap = {
  lapIndex: number;
  distance: number | null; // meters
  duration: number | null; // seconds
  movingDuration: number | null;
  averageSpeed: number | null; // m/s
  averageHR: number | null;
  maxHR: number | null;
  averagePower: number | null;
  averageRunCadence: number | null;
  elevationGain: number | null;
  elevationLoss: number | null;
  intensityType: string | null; // ACTIVE | REST | WARMUP | COOLDOWN | RECOVERY | INTERVAL...
  wktStepIndex: number | null; // structured-workout step this lap executed
  directWorkoutComplianceScore?: number | null;
};

export type GarminZone = {
  zoneNumber: number;
  secsInZone: number;
  zoneLowBoundary: number;
};

export type GarminWeather = {
  temp: number | null; // Fahrenheit
  apparentTemp: number | null;
  relativeHumidity: number | null;
  windSpeed: number | null; // mph
  windDirectionCompassPoint: string | null;
  weatherTypeDTO: { desc: string | null } | null;
};

/** Full activity DTO — summary metrics beyond the list endpoint. */
export async function fetchActivityFull(
  activityId: number | string,
  accessToken: string,
): Promise<GarminActivityFull> {
  return garminFetch<GarminActivityFull>(
    `${GC_API}/activity-service/activity/${activityId}`,
    accessToken,
    { method: "GET" },
  );
}

/** Watch laps, each tagged with the structured-workout step it executed. */
export async function fetchActivityLaps(
  activityId: number | string,
  accessToken: string,
): Promise<GarminLap[]> {
  const res = await garminFetch<{ lapDTOs?: GarminLap[] }>(
    `${GC_API}/activity-service/activity/${activityId}/splits`,
    accessToken,
    { method: "GET" },
  );
  return res.lapDTOs ?? [];
}

/** Seconds spent in each HR zone (empty when the run has no HR). */
export async function fetchHrTimeInZones(
  activityId: number | string,
  accessToken: string,
): Promise<GarminZone[]> {
  return (
    (await garminFetch<GarminZone[] | undefined>(
      `${GC_API}/activity-service/activity/${activityId}/hrTimeInZones`,
      accessToken,
      { method: "GET" },
    )) ?? []
  );
}

/** Seconds spent in each running-power zone. */
export async function fetchPowerTimeInZones(
  activityId: number | string,
  accessToken: string,
): Promise<GarminZone[]> {
  return (
    (await garminFetch<GarminZone[] | undefined>(
      `${GC_API}/activity-service/activity/${activityId}/powerTimeInZones`,
      accessToken,
      { method: "GET" },
    )) ?? []
  );
}

/** Weather observed near the start point/time. */
export async function fetchActivityWeather(
  activityId: number | string,
  accessToken: string,
): Promise<GarminWeather | undefined> {
  return garminFetch<GarminWeather | undefined>(
    `${GC_API}/activity-service/activity/${activityId}/weather`,
    accessToken,
    { method: "GET" },
  );
}

/** Fetch one activity's per-sample metric streams (for the pace/HR chart). */
export async function fetchActivityDetails(
  activityId: number | string,
  accessToken: string,
  maxChart = 2000,
): Promise<GarminActivityDetails> {
  return garminFetch<GarminActivityDetails>(
    ACTIVITY_DETAILS_URL(activityId, maxChart),
    accessToken,
    { method: "GET" },
  );
}

/** Parse Garmin's naive-UTC start string to epoch seconds. */
export function garminStartEpochSec(startTimeGMT: string): number {
  // "2024-06-01 09:30:00" -> ISO with explicit UTC zone.
  return Math.floor(new Date(startTimeGMT.replace(" ", "T") + "Z").getTime() / 1000);
}

const GARMIN_RUN_TYPE_KEYS = new Set([
  "running",
  "treadmill_running",
  "indoor_running",
  "trail_running",
  "track_running",
  "virtual_run",
  "obstacle_run",
]);

/**
 * True when a Garmin activity type can fulfil a planned strength session.
 * These aren't imported as runs; sync only links them to the day's plan.
 */
export function isGarminStrength(typeKey: string): boolean {
  return isStrengthActivity({ sportType: typeKey });
}

/** True when a Garmin activity type is a run we want to import. */
export function isGarminRun(typeKey: string): boolean {
  return GARMIN_RUN_TYPE_KEYS.has(typeKey);
}

