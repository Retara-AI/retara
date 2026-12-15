import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

const SESSION_COOKIE_NAME = process.env.SESSION_COOKIE_NAME || "sessionid";

/**
 * UX-only route guard for protected workspace routes.
 * The backend enforces true authentication and authorization on every API call.
 */
export function proxy(request: NextRequest) {
  const hasSessionCookie = Boolean(request.cookies.get(SESSION_COOKIE_NAME)?.value);

  if (!hasSessionCookie) {
    const loginUrl = new URL("/login", request.url);
    return NextResponse.redirect(loginUrl);
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    "/change-password/:path*",
    "/dashboard/:path*",
    "/super-admin/:path*",
    "/doctor/:path*",
    "/clinic-admin/:path*",
  ],
};
