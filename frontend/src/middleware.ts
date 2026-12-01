import { NextResponse, type NextRequest } from "next/server";

const PROTECTED = [
  "/dashboard", "/search", "/auctions", "/saved-searches", "/favorites",
  "/notifications", "/deals", "/cost-profiles", "/team", "/settings", "/plans", "/admin", "/my-cars", "/listing",
];

/**
 * Cheap pre-check before rendering the cabinet. The refresh cookie is scoped to /api/v1/auth,
 * so the page only sees the access token or the long-lived CSRF cookie that marks a session.
 * Real authorization happens in the API; the client redirects on 401 as well.
 */
export function middleware(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  if (!PROTECTED.some((p) => pathname === p || pathname.startsWith(p + "/"))) return NextResponse.next();
  if (request.cookies.has("access_token") || request.cookies.has("csrf_token")) return NextResponse.next();
  const url = request.nextUrl.clone();
  url.pathname = "/login";
  url.search = `?next=${encodeURIComponent(pathname + search)}`;
  return NextResponse.redirect(url);
}

export const config = { matcher: ["/((?!api|_next|favicon.ico).*)"] };
