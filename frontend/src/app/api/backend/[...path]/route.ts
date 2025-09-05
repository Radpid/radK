import { NextRequest } from "next/server";

const API_BASE = process.env.API_BASE_URL || "http://localhost:8000";

export async function GET(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const params = await ctx.params;
  return proxy(req, params);
}
export async function POST(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const params = await ctx.params;
  return proxy(req, params);
}
export async function PUT(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const params = await ctx.params;
  return proxy(req, params);
}
export async function DELETE(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const params = await ctx.params;
  return proxy(req, params);
}

async function proxy(req: NextRequest, { path }: { path: string[] }) {
  try {
    const token = req.cookies.get("auth_token")?.value;
    const url = `${API_BASE}/${path.join("/")}${req.nextUrl.search}`;
    
    console.log(`Proxy: ${req.method} ${url}`);
    console.log(`Token present: ${!!token}`);
    
    const init: RequestInit = {
      method: req.method,
      headers: {
        "Content-Type": req.headers.get("content-type") || "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: ["GET", "HEAD"].includes(req.method) ? undefined : await req.text(),
    };
    
                const res = await fetch(url, init);
            const body = await res.text();
            
            console.log(`Proxy response: ${res.status} ${res.statusText}`);
            
            // Handle authentication errors
            if (res.status === 401) {
              console.log('Authentication failed - token may be expired');
              return new Response(JSON.stringify({ error: 'Authentication failed', details: 'Token may be expired' }), { 
                status: 401,
                headers: { 'Content-Type': 'application/json' }
              });
            }
            
            return new Response(body, { 
              status: res.status, 
              headers: {
                ...res.headers,
                'Content-Type': 'application/json'
              }
            });
  } catch (error) {
    console.error('Proxy error:', error);
    return new Response(JSON.stringify({ error: 'Proxy error', details: String(error) }), { 
      status: 500,
      headers: { 'Content-Type': 'application/json' }
    });
  }
}
