/**
 * Forwards the API server's Gemini calls to Google from Vercel's US region. Google refuses Gemini requests from
 * some hosting regions ("User location is not supported"), including the API's, so the server sets
 * GEMINI_BASE_URL to https://<site>/gemini. Only requests carrying GEMINI_PROXY_SECRET are forwarded; without
 * that variable, or with the wrong secret, the route answers 404 as if it didn't exist.
 */
import { timingSafeEqual } from 'node:crypto';

export const runtime = 'nodejs';
export const preferredRegion = 'iad1'; // Washington, D.C.: Gemini is available there
export const maxDuration = 60; // the server gives each model 20 s and may try two
export const dynamic = 'force-dynamic';

const GOOGLE = 'https://generativelanguage.googleapis.com';
const PASSED_ON = ['content-type', 'x-goog-api-key', 'x-goog-api-client', 'user-agent'];

const notFound = () => new Response('Not found', { status: 404 });

const sameSecret = (given: string | null, expected: string) => {
  const a = Buffer.from(given ?? '');
  const b = Buffer.from(expected);
  return a.length === b.length && timingSafeEqual(a, b);
};

async function forward(request: Request, { params }: { params: Promise<{ path: string[] }> }) {
  const secret = process.env.GEMINI_PROXY_SECRET;
  if (!secret || !sameSecret(request.headers.get('x-mojo-proxy-secret'), secret)) return notFound();
  const { path } = await params;
  if (!/^v\d/.test(path[0] ?? '')) return notFound(); // only Google's versioned API paths (v1/…, v1beta/…)

  const headers = new Headers();
  for (const name of PASSED_ON) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  const upstream = await fetch(`${GOOGLE}/${path.join('/')}${new URL(request.url).search}`, {
    method: request.method,
    headers,
    body: request.method === 'GET' ? undefined : await request.arrayBuffer(),
  });
  return new Response(upstream.body, {
    status: upstream.status,
    headers: { 'content-type': upstream.headers.get('content-type') ?? 'application/json' },
  });
}

export { forward as GET, forward as POST };
