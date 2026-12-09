/**
 * Access token is held in memory only (never localStorage/sessionStorage).
 * On reload, the session is recovered via the httpOnly refresh cookie.
 */
let accessToken: string | null = null;

export function getAccessToken(): string | null {
  return accessToken;
}

export function setAccessToken(token: string | null): void {
  accessToken = token;
}
