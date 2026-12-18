const { SSO_ISSUER, SSO_CLIENT_ID, SSO_CLIENT_SECRET, PUBLIC_URL } = process.env;

export const loginUrl = () =>
  `${SSO_ISSUER}/authorize?response_type=code&client_id=${SSO_CLIENT_ID}&redirect_uri=${encodeURIComponent(`${PUBLIC_URL}/sso/callback`)}`;

export async function exchangeCode(code) {
  const r = await fetch(`${SSO_ISSUER}/token`, {
    method: "POST",
    body: new URLSearchParams({ grant_type: "authorization_code", code, client_id: SSO_CLIENT_ID, client_secret: SSO_CLIENT_SECRET }),
  });
  if (!r.ok) throw Object.assign(new Error("login failed"), { status: 401, expose: true });
  const { id, email, roles } = await r.json();
  return { id, email, roles };
}
