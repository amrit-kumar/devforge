// The catalog API, from the portal's side (DF-01, DF-20).

export type Team = { name: string; description: string };
export type Service = {
  name: string;
  owner: string;
  type: string;
  lifecycle: string;
  description: string;
  registered_at: string;
};
export type Verdict = { check: string; verdict: string; detail: string };
export type Created = { name: string; owner: string; files: number; path: string; catalog: string; scorecard: Verdict[] };

export class ApiError extends Error {
  readonly problems: string[];

  constructor(problems: string[]) {
    super(problems.join("; "));
    this.problems = problems;
  }
}

// FastAPI reports a refusal either as one message or as a list: of strings from the catalog's own checks, of objects
// from request validation. Either way the portal shows every problem, not just the first.
async function problems(response: Response): Promise<string[]> {
  const body = await response.json().catch(() => ({}));
  const detail = body.detail ?? response.statusText;
  if (Array.isArray(detail)) {
    return detail.map((item) => (typeof item === "string" ? item : `${item.loc?.slice(1).join(".")}: ${item.msg}`));
  }
  return [String(detail)];
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  if (!response.ok) {
    throw new ApiError(await problems(response));
  }
  return (await response.json()) as T;
}

export const listTeams = () => call<Team[]>("/teams");

export const listServices = (filters: { owner: string; q: string }) => {
  const query = new URLSearchParams();
  if (filters.owner) query.set("owner", filters.owner);
  if (filters.q) query.set("q", filters.q);
  return call<Service[]>(`/entities?${query}`);
};

export const createService = (service: { name: string; owner: string; description: string }) =>
  call<Created>("/services", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(service),
  });
