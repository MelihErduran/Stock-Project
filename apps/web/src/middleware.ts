import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

const PROTECTED_PREFIXES = [
  "/dashboard",
  "/onboarding",
  "/paper-trades",
  "/signals",
  "/admin",
  "/evidence",
  "/v3/dashboard",
  "/v3/onboarding",
  "/v3/portfolios",
  "/v3/positions",
  "/v3/admin",
];

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const isProtected = PROTECTED_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`),
  );

  if (!isProtected) {
    return NextResponse.next();
  }

  const session = request.cookies.get("session");
  if (!session) {
    const loginUrl = new URL("/login", request.url);
    loginUrl.searchParams.set("next", pathname);
    return NextResponse.redirect(loginUrl);
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    "/dashboard",
    "/dashboard/:path*",
    "/onboarding",
    "/onboarding/:path*",
    "/paper-trades",
    "/paper-trades/:path*",
    "/signals",
    "/signals/:path*",
    "/admin",
    "/admin/:path*",
    "/evidence",
    "/evidence/:path*",
    "/v3/dashboard",
    "/v3/dashboard/:path*",
    "/v3/onboarding",
    "/v3/onboarding/:path*",
    "/v3/portfolios/:path*",
    "/v3/positions/:path*",
    "/v3/admin/:path*",
  ],
};
