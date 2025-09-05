import { NextResponse } from 'next/server'
import type { NextRequest } from 'next/server'

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl
  
  // Check if user has auth cookie
  const authToken = request.cookies.get('auth_token')?.value
  
  // Public routes that don't require authentication
  const publicRoutes = ['/', '/login', '/health', '/api/health']
  const isPublicRoute = publicRoutes.some(route => pathname.startsWith(route))
  
  // API routes that don't require auth
  const isApiRoute = pathname.startsWith('/api/')
  const isPublicApiRoute = pathname.startsWith('/api/health') || pathname.startsWith('/api/backend/health')
  
  // If it's a public route or public API route, allow access
  if (isPublicRoute || isPublicApiRoute) {
    return NextResponse.next()
  }
  
  // If accessing protected routes without auth, redirect to login
  if (!authToken && (pathname.startsWith('/workspace') || pathname.startsWith('/arbeitsbereich') || pathname.startsWith('/suche'))) {
    const loginUrl = new URL('/', request.url)
    return NextResponse.redirect(loginUrl)
  }
  
  // If user is authenticated and trying to access login page, redirect to search
  if (authToken && (pathname === '/' || pathname === '/login')) {
    const searchUrl = new URL('/suche', request.url)
    return NextResponse.redirect(searchUrl)
  }
  
  return NextResponse.next()
}

export const config = {
  matcher: [
    /*
     * Match all request paths except for the ones starting with:
     * - _next/static (static files)
     * - _next/image (image optimization files)
     * - favicon.ico (favicon file)
     * - public folder
     */
    '/((?!_next/static|_next/image|favicon.ico|public/).*)',
  ],
}

