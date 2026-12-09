export interface ApiErrorInit {
  status: number;
  code: number;
  message: string;
  details?: unknown;
  requestId?: string;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: number;
  readonly details?: unknown;
  readonly requestId?: string;

  constructor(init: ApiErrorInit) {
    super(init.message);
    this.name = "ApiError";
    this.status = init.status;
    this.code = init.code;
    this.details = init.details;
    this.requestId = init.requestId;
  }
}

export function toUserMessage(error: unknown): string {
  if (error instanceof ApiError) {
    const details = error.details;
    if (details && typeof details === "object") {
      const first = Object.values(details as Record<string, unknown>)
        .flatMap((value) => (Array.isArray(value) ? value : [value]))
        .find((value) => typeof value === "string");
      if (typeof first === "string" && first) {
        return `${error.message}: ${first}`;
      }
    }
    return error.message;
  }
  if (error instanceof Error) return error.message;
  return "Unexpected error. Please try again.";
}
