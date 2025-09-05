import { NextRequest } from "next/server";

const API_BASE = process.env.API_BASE_URL || "http://localhost:8000";

export async function GET(
  req: NextRequest,
  ctx: { params: Promise<{ source: string; externalId: string }> }
) {
  try {
    const params = await ctx.params;
    const { source, externalId } = params;
    
    const token = req.cookies.get("auth_token")?.value;
    const url = `${API_BASE}/documents/${source}/${externalId}/file`;
    
    console.log(`PDF Proxy: GET ${url}`);
    console.log(`Token present: ${!!token}`);
    
    const res = await fetch(url, {
      method: "GET",
      headers: {
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
    });
    
    if (!res.ok) {
      console.error(`PDF Proxy error: ${res.status} ${res.statusText}`);
      return new Response("File not found", { status: res.status });
    }
    
    const buffer = await res.arrayBuffer();
    
    return new Response(buffer, {
      status: 200,
      headers: {
        "Content-Type": "application/pdf",
        "Content-Disposition": `inline; filename="${externalId}.pdf"`,
        "Cache-Control": "public, max-age=3600",
      },
    });
  } catch (error) {
    console.error("PDF Proxy error:", error);
    return new Response("Internal Server Error", { status: 500 });
  }
}
