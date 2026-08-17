import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

/** Spec §22: v1 UI routes redirect to v3. API tables remain until a later migration. */
const V1_UI_REDIRECTS: Array<{ prefix: string; target: string }> = [
  { prefix: "/dashboard", target: "/v3/dashboard" },
  { prefix: "/onboarding", target: "/v3/onboarding" },
  { prefix: "/paper-trades", target: "/v3/dashboard" },
  { prefix: "/signals", target: "/v3/dashboard" },
  { prefix: "/admin", target: "/v3/admin/evidence" },
  { prefix: "/evidence", target: "/v3/admin/evidence" },
];

const PROTECTED_PREFIXES = [
  "/v3/dashboard",
  "/v3/onboarding",
  "/v3/portfolios",
  "/v3/positions",
  "/v3/brokers",
  "/v3/admin",
];

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  for (const { prefix, target } of V1_UI_REDIRECTS) {
    if (pathname === prefix || pathname.startsWith(`${prefix}/`)) {
      return NextResponse.redirect(new URL(target, request.url));
    }
  }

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
    "/v3/brokers",
    "/v3/brokers/:path*",
    "/v3/admin/:path*",
  ],
};
